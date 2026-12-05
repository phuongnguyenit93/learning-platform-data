# JSON event

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help modules exchange business information through explicit contracts. When an event needs to be stored in the Event Publication Registry or sent across system boundaries, the application must convert the Java object into a data format that can be stored and transmitted. JSON is a popular choice because it is human-readable, supported by many languages, and backed by a rich tooling ecosystem.

Serialization is the process of converting an object into data; deserialization is the process of restoring data into a typed object. For JSON events, the design must answer two questions: how the data is represented and whether consumers can understand that data across multiple application versions. A payload that serializes cleanly in technical terms can still be a poor contract if it depends on internal class names, silently changes semantics, or loses data precision.

## 1. JSON events in the application events flow

JSON is a text-based data representation format. Objects are represented as key/value pairs, collections as arrays, and values can be strings, numbers, booleans, null, objects, or arrays. JSON has no native data types for Java UUID, Instant, BigDecimal, or enums. The application must agree on how those types map to JSON.

In Spring Modulith, an event can be published inside the application and handled by listeners. The Event Publication Registry can track listener publications and persist publications according to the persistence configuration. If payloads are stored as JSON, the application needs a serializer that can convert the event to JSON and restore it when needed. For externalization, JSON can also serve as the payload sent via a messaging adapter to external consumers.

These two purposes are related but not identical:

- Serialization for publication persistence enables the application to store and recover events within the registry lifecycle.
- Serialization for integration contracts creates a stable payload so independent producers and consumers can exchange data.

An internal event can contain data types tailored to the module, whereas an integration event requires a dedicated public DTO. Do not assume the JSON stored in the registry is automatically the contract sent to a broker. Each boundary may need a different structure and versioning policy.

~~~mermaid
flowchart TD
    A["Java application event"] --> B["Event Publication Registry"]
    B --> C["Serializer for persistence"]
    C --> D["Stored JSON"]
    D --> E["Deserialize on recovery"]
    E --> F["Listener continues processing"]
    A --> G["Map to integration DTO"]
    G --> H["JSON integration contract"]
    H --> I["Messaging adapter / broker"]
    I --> J["Consumer deserializes per contract"]
~~~

## 2. Designing JSON payloads with an explicit contract

A payload should describe a business event that has occurred. For example, when an order is confirmed, the producer can publish the information consumers need to update a projection or start the next workflow.

~~~json
{
  "eventId": "9a8b6c30-1d75-4f1a-9a20-4f1c4b4d6a11",
  "eventType": "orders.order-confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T10:15:30Z",
  "aggregateId": "ORD-2026-00125",
  "payload": {
    "total": 125000.00,
    "currency": "VND"
  }
}
~~~

An envelope can be divided into metadata and payload:

| Component | Meaning |
|---|---|
| eventId | Unique identifier of the event, used for deduplication |
| eventType | Stable contract name, independent of Java class names |
| schemaVersion | Version of the payload structure and semantics |
| occurredAt | Timestamp when the business event occurred |
| aggregateId | Identifier of the related business entity |
| payload | Business data that consumers are allowed to use |

Not every application needs the exact envelope structure above. Broker headers can be used for event type, correlation ID, or schema version if integration conventions define them. What matters is that producer and consumer agree on where metadata lives, naming conventions, and how missing fields are handled.

Payloads should be small and contain only necessary data. Do not serialize entire aggregates, JPA entities, or persistence object graphs simply because they are handy. Doing so can expose internal structures, pull in lazy relationships, cause circular references, or make the schema change every time the internal model is refactored.

## 3. Mapping Java types to JSON

JSON does not directly represent every Java type. Establish standard representations right when designing the event.

| Java type | Common JSON representation | Notes |
|---|---|---|
| UUID | String | Use standard UUID format |
| Instant | ISO-8601 UTC string | Avoid timestamps without explicit units |
| LocalDate | String **YYYY-MM-DD** | Do not attach a timezone implicitly |
| BigDecimal | Number or string per contract | Watch precision on the consumer side |
| Enum | Stable string code | Do not use ordinals |
| Collection | Array | Rely on ordering only if defined by contract |
| Optional | Value or absent field | Clarify semantics upfront |
| byte[] | Base64 string | Consider payload size |

**Timestamps.** For events occurring at a specific point in time, Instant is usually appropriate because it represents an absolute instant. Use ISO-8601 with a timezone, typically UTC with the Z suffix. LocalDate suits calendar dates such as birth dates or effective dates and should not be converted to Instant if the business logic does not define a time of day.

**Monetary amounts.** BigDecimal preserves decimal precision in Java, but many JavaScript consumers parse JSON numbers into IEEE-754 Numbers and can lose precision with large numbers or certain decimals. Pick a clear convention: use integers in the currency's smallest unit, or decimal strings with a defined format. If using JSON numbers, all consumers must parse them accurately and agree on scale.

**Enums.** Do not serialize enums by ordinal because reordering declarations changes the meaning of old data. Use stable string codes such as **CONFIRMED**, or an explicitly mapped public value. If enum names in code may change, decouple contract codes from Java constant names.

**Collections.** JSON arrays are ordered. If order carries business meaning, document it in the contract. Otherwise, consumers should not infer processing order solely from serialized element order.

## 4. Using Jackson to serialize and deserialize

In Spring Boot applications, Jackson is typically the JSON library used alongside Spring MVC and messaging. Prefer using the Spring-managed ObjectMapper so components share module configuration, naming strategies, date formats, and custom serializers.

Example integration DTO using a record:

~~~java
public record OrderConfirmedEvent(
    UUID eventId,
    String orderId,
    Instant occurredAt,
    int schemaVersion,
    BigDecimal total,
    String currency
) {}
~~~

Jackson can serialize a record to JSON and restore it when the Jackson version supports records (Jackson 2.12 and later):

~~~java
@Component
class OrderEventJsonCodec {

    private final ObjectMapper objectMapper;

    OrderEventJsonCodec(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    String serialize(OrderConfirmedEvent event)
            throws JsonProcessingException {
        return objectMapper.writeValueAsString(event);
    }

    OrderConfirmedEvent deserialize(String json)
            throws JsonProcessingException {
        return objectMapper.readValue(
            json,
            OrderConfirmedEvent.class
        );
    }
}
~~~

When using Instant or java.time date/time types, the ObjectMapper needs Java Time support. In Spring Boot, Jackson auto-configuration usually registers the corresponding module when the proper dependency is present. For applications configuring ObjectMapper manually, you can register JavaTimeModule and standardize writing dates as strings:

~~~java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
~~~

The example above illustrates standalone Jackson configuration. In a Spring Boot application, prefer configuring the shared ObjectMapper via Spring's configuration mechanism rather than creating a separate mapper per listener. Two mappers with different settings can serialize the same event into two different payloads.

JSON output should be treated as a contract. Do not rely on property order in a JSON string because object member order carries no meaning under the JSON specification. When comparing payloads in tests, compare JSON structure or parse into a tree rather than doing verbatim string comparisons, unless verifying canonical JSON is a specific goal.

## 5. Configuring field names and formatting intentionally

Field names are part of the contract. If Java fields use camelCase, JSON typically uses camelCase as well. If an integration system requires snake_case, configure a consistent naming strategy or declare it explicitly with annotations.

~~~java
public record CustomerAddress(
    @JsonProperty("street_name") String streetName,
    @JsonProperty("postal_code") String postalCode
) {}
~~~

Annotations such as JsonProperty, JsonFormat, JsonInclude, and JsonIgnore can alter how data is published. They must be reviewed as part of the contract:

- **JsonProperty** specifies the public field name.
- **JsonFormat** formats dates/times or values according to a specific convention.
- **JsonInclude** decides when a field is omitted from the payload.
- **JsonIgnore** excludes a field from serialization/deserialization per its configuration.

In particular, omitting a null field differs from sending a field with a null value. A consumer might interpret an absent field as not provided or keep the existing value, whereas null means clearing the value. Explicitly define semantics for each field that may be absent.

Do not add annotations merely to shorten payloads without evaluating consumers. For example, configuring Jackson to omit all null fields can change update semantics in a consumer. The contract should specify required, optional, nullable fields, and default values.

## 6. Safe deserialization and handling invalid data

Deserialization is a point of contact with external data. Consumers should never assume JSON is always valid or comes from a trusted producer.

An event ingestion flow should include these steps:

1. Check message size and encoding.
2. Parse JSON and reject invalid syntax.
3. Verify that event type and schema version are supported.
4. Validate required fields, data types, length limits, and value ranges.
5. Verify permissions, tenant, or signature if required by the contract.
6. Convert the DTO into an internal command or model through an adapter.
7. Handle idempotency before performing side effects.

Do not enable Jackson default typing broadly for JSON from untrusted sources. Java class metadata such as **@class** can couple consumers to implementation details and widen the attack surface when polymorphic deserialization is configured unsafely. If multiple event types are needed, use a discriminator such as eventType with an allowlist of permitted types and explicit mapping.

Do not deserialize payloads directly into JPA entities. Parse into a bounded DTO, validate the data, and then invoke a use case to mutate the domain model. This prevents external data from directly controlling persistence state or bypassing business rules.

When parsing fails, log the eventId or message identifier if available, event type, schema version, and cause. Avoid logging the full payload if it contains personal information or secrets. For transient errors, retry according to policy. For malformed JSON or unsupported schemas, continuous retries usually do not help; route to a dead-letter queue or trigger a contract-fix process.

## 7. Schema evolution and version compatibility

JSON events can remain in brokers, registries, archives, or logs longer than the application version that produced them. Producers and consumers may also be deployed at different times. Therefore, modifying a Java DTO is not automatically a compatible change.

Changes that are generally easier to keep compatible:

- Adding a new optional field if old consumers ignore unknown fields.
- Preserving names, types, and meanings of existing fields.
- Maintaining sensible default values when consumers need new fields.
- Allowing consumers to process previously published payload versions during a transition period.

Changes that risk breaking the contract:

- Removing a field that consumers still use.
- Renaming a field or changing its data type.
- Changing units of measurement, timezones, or business meaning.
- Changing enum codes or monetary representation.
- Turning a nullable field into a required one without a migration.

For example, the **total** field previously meant pre-tax total and is now interpreted as post-tax total. The JSON remains valid and data types are unchanged, yet semantics have shifted. That is a breaking change even though the serializer reports no error.

Schemas can be managed using JSON Schema or a schema registry if the system has multiple producers/consumers. A schema describes fields, data types, required flags, nullability, enums, formats, and compatibility rules. Even with schema tooling, development teams must still review semantic changes and test actual consumers.

When a change is incompatible, consider emitting a new event type or bumping the contract's major version. Maintain a parallel run period if consumers must upgrade on their own schedule. Avoid changing a Java class and hoping all consumers adapt automatically.

## 8. Serialization in the Event Publication Registry

The Event Publication Registry tracks publications that need processing by listeners. When using persistent storage, events must be represented for storage and recovery over time. The chosen serializer must support the event types used by the application and must be able to read back written data.

With a JSON serializer, pay attention to:

- Whether the event type can still be determined on deserialization.
- Whether required Jackson modules are available in the application.
- Whether class or package changes affect outstanding publications.
- Whether a new application version can read JSON stored by an older version.
- Whether custom serializers/deserializers remain compatible across upgrades.

In particular, incomplete publications may be recovered after deploying a new application version. If the new version can no longer read old payloads, resubmission can fail even though the old JSON is syntactically valid. Therefore, when changing event classes, packages, or schemas, plan to migrate outstanding publication data or preserve compatible deserialization.

If a custom serializer is needed for publication persistence, use the extension point provided by your Spring Modulith version and verify the active configuration. Do not assume the serializer used for HTTP or a broker is automatically the serializer used by the Event Publication Registry.

Also distinguish marking a publication completed from downstream consumers having finished processing. The registry tracks publication lifecycle within the application and corresponding adapter mechanism; business acknowledgement from another system is a separate contract.

## 9. Serialization and externalization

An application event can cross multiple boundaries:

- Inside the application, the registry stores payloads to support publication tracking and recovery.
- At the system boundary, integration events must be converted into payloads matching the external contract.
- On the consumer side, JSON is parsed and mapped into an internal model.

You do not have to use the same DTO or the same ObjectMapper for all three purposes. Internal events can evolve with the module; integration DTOs need greater stability. Using the exact same class for both means internal edits can inadvertently change public JSON.

An explicit mapping protects the boundary:

~~~java
OrderConfirmedIntegrationEvent toIntegrationEvent(
        OrderConfirmed domainEvent) {
    return new OrderConfirmedIntegrationEvent(
        domainEvent.eventId(),
        domainEvent.orderId().value(),
        domainEvent.occurredAt(),
        1,
        domainEvent.total().amount(),
        domainEvent.total().currency()
    );
}
~~~

The example shows a module converting from a domain event to an integration DTO. The integration DTO can define field names, schema version, and data types suited for consumers. The externalization adapter is responsible for serializing the DTO per the contract and sending it to the configured destination.

## 10. Identity, duplicates, and stability

Serialization does not guarantee an event is delivered only once. When a broker or adapter is uncertain whether a prior send succeeded, the message may be redelivered. Consumers must be idempotent so repeated processing of an event produces no extra side effects.

Principles:

- Generate eventId once when the event is created.
- Keep eventId unchanged across every retry or replay of the same event.
- Record processed eventIds using a unique constraint or inbox table.
- Record processing state and update business data in the same transaction.
- For external APIs, use an idempotency key if the provider supports it.
- Use aggregateId and sequence/version if ordering must be controlled.

An event may serialize to identical JSON across retries if the data does not change, but do not rely on byte-for-byte equality as identity. JSON objects do not mandate property ordering; a serializer may change field order, whitespace, or escaping without altering data semantics. Always use eventId to identify an event.

If a hash or digital signature is required, define how JSON is canonicalized, the algorithm, encoding, and signed fields. Hashes of two JSON strings with different property orders can differ even when representing the same object. Do not use arbitrary JSON strings directly as signed input.

## 11. Observing and handling serialization errors

Serialization errors can occur when an event contains unsupported types, circular references, oversized data, or when a custom serializer throws an exception. Deserialization errors can occur when payloads have invalid syntax, miss required fields, have incompatible schemas, or when data types changed.

Things to monitor:

- Serialization/deserialization failure counts by event type.
- Incomplete publications caused by serializer or adapter failures.
- Age of the oldest outstanding publication.
- Messages rejected due to unsupported schema versions.
- Messages routed to a dead-letter queue.
- Serialization, sending, and deserialization latency for large payloads.

Logs should include eventId, event type, schema version, listener or destination, correlation ID, and exception class. Avoid logging sensitive content. For invalid data errors, store enough diagnostic info for investigation per retention and access control policies.

Distinguish transient errors from permanent errors. Broker connection errors can be retried with backoff. Malformed JSON or unsupported schema versions usually require fixing the producer/consumer or moving to a dead-letter queue for handling. Unbounded retries of an unparseable payload will clog the queue.

## 12. Testing JSON events

Serialization tests must verify both the written output and the ability to read it back. A test checking only that ObjectMapper throws no exception is not enough to prove the contract is right.

Recommended scenarios:

1. **Round-trip:** serialize the DTO then deserialize it back, verifying fields retain their values.
2. **Golden JSON:** compare payloads against a reviewed contract fixture, verifying field names and formats.
3. **Date/time:** confirm Instant is written in the agreed UTC format and reads back to the exact instant.
4. **Decimal:** verify monetary amounts do not lose precision or deviate from expected scale.
5. **Null and absent:** test the difference between absent fields, nulls, and default values.
6. **Enum:** verify stable string codes and deliberate handling of unsupported values.
7. **Unknown fields:** confirm consumers handle new fields per the compatibility policy.
8. **Old payloads:** deserialize fixtures from old contract versions to ensure outstanding publications can be recovered.
9. **Malformed payloads:** confirm syntactically invalid or wrongly typed JSON is rejected and observed.
10. **Security:** verify payloads do not expose internal fields or sensitive data outside the contract.

With Spring Modulith, test the path through publication persistence if the application relies on the registry for event recovery. Testing a standalone serializer does not prove the active registry configuration uses the same serializer or can read data back after an application upgrade.

## 13. Process for designing JSON events

When creating a new JSON event, you can follow this sequence:

1. Determine whether the event is internal or an integration contract.
2. Choose an immutable DTO, avoiding persistence entities and object graphs.
3. Finalize event type, eventId, schema version, and required metadata.
4. Specify representations for timestamps, money, enums, nulls, and collections.
5. Configure the shared Jackson setup and modules for types that need serialization.
6. Configure the Event Publication Registry's persistence serializer if the application stores events durably.
7. Separate integration DTO mapping from the domain model when events leave the application.
8. Define schema evolution policies and readability for old payloads.
9. Test round-trip, golden JSON, compatibility, malformed payloads, and duplicate delivery.
10. Monitor serialization errors, outstanding publications, and dead-lettered messages.

JSON makes application events easy to store and exchange across systems, yet the format does not create a durable contract by itself. When payloads have clear schemas, data types are consistently represented, serializers are configured intentionally, and consumers properly handle versioning and duplicate delivery, events can be stored, recovered, and transmitted across application boundaries reliably.
