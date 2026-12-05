# Why is serialization needed in Spring Modulith?

In a Spring application, a publisher can emit an application event as a Java object. Listeners within the same process can receive that object directly without converting it into a string or byte array. However, when the application needs to persist a publication to a database, recover events after a restart, transfer events over a message broker, or exchange them with another system, an object sitting on the heap is no longer sufficient. The application needs a data representation that can be stored or transmitted, along with the ability to reconstruct the event from that representation.

The process of converting an object into a data format is called **serialization**. The reverse process, recreating the object from stored or transmitted data, is **deserialization**. In the `SPRING_MODULITH_APPLICATION_EVENTS` module, serialization enables application events to cross time boundaries and process boundaries so that the publication registry, retry, and externalization mechanisms can operate reliably.

## 1. An in-memory object is not yet storable data

When calling `ApplicationEventPublisher.publishEvent(event)`, Spring delivers the event to matching listeners in the application context. For listeners running in the same process, the event can be passed as a Java object. This object has a type, data fields, and references to other objects in memory.

For example:

```java
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

An `OrderCompleted` instance exists on the JVM heap. Once the process stops, that memory region no longer exists. A database cannot directly store a JVM object reference for another process to reuse. A message broker also cannot accept a Java reference as if it were data over the network.

Serialization transforms the necessary state of an object into a representation independent of memory addresses, such as JSON, a byte array, or a binary format with a schema. This representation can be written to a database, sent over a network, or saved in a file. When it needs to be processed again, the application reads the data and deserializes it into the event type that listeners understand.

```mermaid
flowchart LR
    A[Java event object] --> B[Serialization]
    B --> C[JSON or byte array]
    C --> D[Database or message broker]
    D --> E[Read data]
    E --> F[Deserialization]
    F --> G[Restored Java event object]
```

Serialization only converts the data representation. It does not create transactions on its own, does not send messages, does not guarantee that listeners have processed the event, and does not make the event safe or compatible across every application version.

## 2. When do application events need serialization?

Not every application event publication requires serialization. If the publisher and listener run in the same process, the listener handles it immediately, and the application does not need to store or transmit the event, the Java object can be used directly. Serialization becomes necessary when an event must cross a boundary that a heap object cannot cross.

### Persisting publications durably

The Spring Modulith Event Publication Registry tracks event delivery to listeners. When an application uses a persistent storage repository, the registry needs to store publication information and event content so processing can continue after a process restart. Databases store data, not JVM object references; therefore, the event must be serialized before storage.

For example, the order module publishes `OrderCompleted` within a transaction. The inventory update listener is temporarily unavailable. The registry needs to keep the incomplete publication. When the application restarts and the issue is resolved, the event is read from the repository, deserialized, and redelivered to the listener. If the payload cannot be restored to the corresponding event type, the registry cannot perform the replay as expected.

### Retrying after failure or restart

Retries may occur after a few seconds, a few minutes, or after a new deployment. At that point, the original object may be gone and the class version in the application may have changed. Serialization allows event data to be retained across runs, though the application must still maintain the ability to read old data.

### Externalizing via a broker

When an application event is sent externally through Kafka, AMQP, or another adapter, the payload must be converted into data transmitted over the network. The producer serializes the event; the consumer reads the message and deserializes or maps the payload to the consumer's own data type.

### Logging and data integration

Some applications need to store event snapshots, export data, or forward events to analytics systems. These needs also require an explicit data representation. However, logs, audit records, and integration messages may have different format requirements from the payload that the Event Publication Registry uses for listener recovery.

## 3. Where does serialization fit in the publication lifecycle?

Consider a flow with a persistent Event Publication Registry:

1. The publisher creates an event after performing a business change within a transaction.
2. Spring Modulith identifies the listeners that should receive the event and records the publication.
3. The serializer converts the event into a data representation that the repository can store.
4. Transaction commit ensures that business data and the publication are persisted according to the chosen transaction configuration.
5. The listener processes the event; the registry marks the publication as completed when processing succeeds.
6. If the publication remains incomplete after a failure or restart, the application reads the stored payload and deserializes it so the event can be redelivered.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Publication Registry
    participant S as Event Serializer
    participant DB as Database
    participant L as Listener
    P->>R: Publish application event
    R->>S: Serialize event
    S-->>R: Serialized payload
    R->>DB: Store publication and payload
    Note over DB: Transaction commit
    R->>L: Deliver event
    L-->>R: Processing completed
    R->>DB: Mark publication completed
    Note over DB: If delivery is incomplete, stored payload can be read later
```

The diagram illustrates the conceptual roles of the serializer and registry. The exact timing of listener invocation, transaction phase, how the repository writes records, and the recovery mechanism depend on the Spring Modulith configuration and the integration in use.

What must remain clear is that the registry manages publication state, while the serializer converts the event content. A repository storing publications cannot infer how to recreate a Java object without a suitable deserialization mechanism.

## 4. Distinguishing registry serialization from broker serialization

An application can have multiple serialization boundaries within the same event flow:

| Boundary | Purpose | Data reader |
| --- | --- | --- |
| Event Publication Registry | Store events to track and recover publications | Spring Modulith within the same application |
| Message broker | Send integration events over the network and retain messages per broker policy | Consumer in the receiving system |
| Log or audit store | Store information for investigation, auditing, or lookup | Operations tools or audit systems |

These boundaries may use the same format, but they are not required to share the same serializer or schema. The registry may need to reconstruct internal event types to invoke listeners. The broker needs a stable contract understood by both independent producers and consumers. An audit store may only need a normalized record and not need to restore it into an event object.

Do not assume that successful registry serialization means the message broker will understand the payload. Nor should you assume that JSON sent over a broker can be fed straight into the registry to restore an internal event. Clearly define the format, schema, metadata, and compatibility responsibilities at each boundary.

## 5. EventSerializer in Spring Modulith

Spring Modulith provides the `EventSerializer` abstraction for converting events into data and restoring events from serialized data. This abstraction decouples event representation from publication management. Storage integrations can use the serializer to write event content into the repository and read it back when needed.

When choosing or configuring a serializer, you need to answer these questions:

- Does the serializer support the data types used in the event?
- Can serialized data be deserialized after an application restart?
- Can a new application version read payloads created by an older version?
- How does the serializer handle missing fields, new fields, and changed data types?
- By what mechanism is the event type identified when data is restored?
- Are there any size limits, processing time limits, or security rules?

Spring Modulith can be integrated with a Jackson-based serializer or another suitable mechanism depending on dependencies and versions. Check the artifacts, configuration, and APIs of the exact version line used in your project. Do not assume that every Spring Modulith application uses the same default serializer or configuration.

When customization is needed, `EventSerializer` is the extension point to consider. A custom serializer must have consistent serialization and deserialization directions. Being able to write a payload without being able to restore the exact event type does not meet publication recovery requirements.

## 6. Choosing a serialization format

The format must fit the intended use, compatibility needs, operational tooling, and processing cost.

| Format | Advantages | Considerations | Best suited for |
| --- | --- | --- | --- |
| JSON | Human-readable, easy to inspect, widely supported, and convenient for integration | Payloads are usually larger than binary; requires schema and type conventions | APIs, integration events, and multi-platform consumers |
| Avro | Has a schema, supports schema evolution, and compact binary representation | Requires schema management and version compatibility | Event streams with a schema registry or multiple consumers |
| Protocol Buffers | Compact binary, explicit schema, and code generation for many languages | Requires managing `.proto` files, field numbers, and compatibility rules | Service communication with strict schema contracts |
| Java native serialization | Can represent Java objects using the Java platform's built-in mechanism | Tied to Java classes, difficult long-term compatibility, and risky when deserializing untrusted data | Narrow scopes with strict control over classes and data sources |

JSON is often an easy starting choice for integration events because many platforms can read it. Avro or Protocol Buffers are suitable when an organization needs explicit schemas, compact payloads, or centralized schema evolution management. Binary formats are not automatically better: schema overhead, debugging tools, and compatibility workflows must also be accounted for.

Do not choose a format based solely on payload size. Consider publication retention duration, readability across multiple deployments, the number of consumer languages, and observability requirements when errors occur.

## 7. Designing serializable events

An event should be a small and stable data contract. A well-designed event type typically has the following characteristics:

- Uses data fields with clear business meaning.
- Prefers simple value types such as UUID, string, numbers, boolean, standardized enums, and timestamps.
- Uses records or immutable DTOs when appropriate.
- Does not hold references to ORM-managed entities or large object graphs.
- Does not include connections, streams, threads, open resources, or framework objects in the payload.
- Does not depend on lazy-loading proxies or internal persistence context state.
- Keeps constructors, field names, and data semantics compatible while payloads remain stored.

Example of a concise event:

```java
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion
) {}
```

This event contains identifiers, a timestamp, and a contract version. Listeners can use `orderId` to perform business logic within their own ownership. The publisher does not have to serialize the entire `Order` aggregate with unrelated relationships and persistence state.

### Why not serialize entities directly?

ORM entities often have bidirectional relationships, lazy-loading proxies, collections that may not be loaded, and mutable state in the persistence context. Serializing an entity can trigger unexpected queries, create circular references, produce huge payloads, or accidentally expose internal fields.

In addition, entities often change to suit storage needs. If events are stored in the database across multiple deployments, changing the entity structure can make old payloads impossible to deserialize. Event DTOs decouple the event contract from the persistence model and help manage changes intentionally.

## 8. Example of serializing and deserializing with Jackson

The example below illustrates the principle of converting a record into JSON and restoring it. This is a standalone Java/Jackson example to explain serialization, not a complete configuration for the Event Publication Registry of every Spring Modulith version.

```java
ObjectMapper mapper = new ObjectMapper()
        .findAndRegisterModules();

OrderCompleted event = new OrderCompleted(
        UUID.randomUUID(),
        UUID.fromString("a1b2c3d4-1111-4222-8333-123456789abc"),
        Instant.now(),
        1
);

byte[] payload = mapper.writeValueAsBytes(event);

OrderCompleted restored = mapper.readValue(
        payload,
        OrderCompleted.class
);
```

With Jackson, the application needs the appropriate dependencies and modules for the data types being used. For instance, `Instant` typically requires Jackson Java Time support. The actual mapper configuration must be consistent between writing and reading; do not create a mapper with different rules in the two directions.

The JSON output might look like this:

```json
{
  "eventId": "d1b2c3d4-1111-4222-8333-123456789abc",
  "orderId": "a1b2c3d4-1111-4222-8333-123456789abc",
  "occurredAt": "2026-11-25T10:00:00Z",
  "schemaVersion": 1
}
```

Timestamp formatting and UUID representation depend on the serializer configuration. The example only illustrates the data that needs to be restored; actual payloads should be verified against the configuration used in your application.

## 9. Compatibility when events evolve

Serialization produces data that can outlive the object that generated it. A publication might be stored today and only processed after the application has been upgraded. Therefore, backward compatibility is an essential design requirement.

Suppose the initial version has the event:

```java
public record OrderCompleted(UUID orderId) {}
```

A later version adds the completion timestamp:

```java
public record OrderCompleted(
        UUID orderId,
        Instant completedAt
) {}
```

Old payloads do not contain `completedAt`. The new consumer needs a way to handle the missing field, such as using a sensible default value or transforming the old payload via a versioned mapper. Do not assume every serializer automatically assigns default values with valid business semantics.

Some schema evolution guidelines:

- Add new fields in a way that old consumers can ignore them and new consumers can handle their absence.
- Avoid changing the data type or meaning of already-published fields.
- Avoid renaming enum values that are already stored in payloads if old data can still be read.
- Maintain the ability to deserialize old payloads for as long as incomplete publications remain.
- Use explicit versions and transformation mappers when changes cannot be directly compatible.
- Write tests using sample payloads generated by previous versions.

### Event types and class names

To restore an event, the system needs to know which event type a payload corresponds to. Some implementations may store type metadata or rely on class information; the exact approach depends on the serializer and integration. If the data depends entirely on Java package or class names, renaming a package or refactoring a class can make old payloads hard to read.

For integration events, it is best to have a stable `eventType` and schema version managed as a public contract. For internal publications, you need a strategy to preserve class compatibility or migrate old publication data when refactoring. Do not rename persisted event classes without checking incomplete publications in the database.

## 10. Serialization and security

Serialized payloads are still data that must be protected. When reading data from a database, broker, or external source, the application must examine the origin and validity of the data before deserializing and processing it.

Principles to apply:

- Do not deserialize Java native objects from untrusted sources.
- Restrict broad polymorphic typing mechanisms that could allow arbitrary object instantiation.
- Validate the schema, event type, and version before invoking business logic.
- Limit payload size, object depth, and fields that could cause abnormal resource consumption.
- Do not serialize passwords, access tokens, secrets, or unnecessary personal data.
- Grant access to the publication database and topics/queues following the principle of least privilege.
- Use TLS for data in transit and encryption at rest if required by system security policies.

JSON is easier to inspect than Java native serialization, but JSON is not automatically safe. Deserializer configuration, polymorphic type metadata, input size limits, and schema validation remain critical.

Serialization is also not encryption. If payloads need to remain confidential, appropriate encryption mechanisms and separate key management must be used. Base64 encoding or converting an object to JSON does not make data secret.

## 11. Performance and size

Serialization consumes CPU and may allocate temporary memory. Large payloads increase database storage, broker bandwidth, read/write latency, and observability costs. For high-throughput event streams, format choices and payload size directly impact performance.

Ways to keep this under control:

- Include only the data consumers need in the event.
- Avoid repeating nested objects or large lists.
- Do not serialize entity graphs or large binary data if they can be stored in a dedicated store and passed by reference identifier.
- Measure payload size, serialize/deserialize time, and publication write throughput with representative data.
- Choose JSON or binary based on measurements and actual compatibility requirements.
- Configure retention policies for completed publications and message brokers according to operational requirements.

Compression can reduce transmission or storage size, but it increases CPU usage and adds a decompression step. Use it only when benchmarks show a clear benefit. If compressing payloads, limit the decompressed size to prevent compressed data from causing excessive resource consumption.

## 12. Testing serialization

Successfully instantiating an event in a unit test does not prove it can be persisted and restored. Both serialization and deserialization directions, as well as compatibility with existing payloads, must be verified.

Test scenarios you should have:

| Test | What to verify |
| --- | --- |
| Round-trip | Serializing then deserializing produces data equivalent to the original event |
| Data types | UUIDs, timestamps, enums, decimals, and nested types are represented accurately |
| Missing fields | Old payloads missing new fields are handled according to defined rules |
| Unknown fields | Consumers or serializers handle new fields according to compatibility policy |
| Old payloads | The current application version can read sample payloads stored previously |
| Publication registry | Publications can be persisted, read back, and recovered using a persistent repository |
| Malformed payloads | Invalid or schema-violating data is detected and handled in a controlled manner |
| Size limits | Payloads exceeding thresholds are rejected or quarantined per policy |

Example of a round-trip test verifying important fields:

```java
@Test
void serializesAndDeserializesOrderCompleted() throws Exception {
    OrderCompleted original = new OrderCompleted(
            UUID.randomUUID(),
            UUID.randomUUID(),
            Instant.parse("2026-11-25T10:00:00Z"),
            1
    );

    byte[] payload = mapper.writeValueAsBytes(original);
    OrderCompleted restored = mapper.readValue(
            payload,
            OrderCompleted.class
    );

    assertThat(restored).isEqualTo(original);
}
```

This is a Jackson round-trip test example. With Spring Modulith, you also need integration tests against the actual repository and serializer to confirm publications can be recovered across an application context or fresh startup. Testing a standalone mapper does not prove the entire registry configuration works.

## 13. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming Java objects can be stored directly in a database | Unable to restore the object after the process ends | Choose a serializer and store payloads in an explicit format |
| Serializing ORM entities directly | Large payloads, circular references, lazy loading, and data exposure | Use immutable event DTOs |
| Testing only the serialization direction | Can write data but cannot read it back | Test round-trips and old payloads |
| Renaming persisted event classes or packages | Old publications may fail to deserialize | Maintain compatibility or provide migrations/mappers |
| Changing schemas without versioning | Old and new consumers interpret data differently | Manage versions and schema evolution rules |
| Using Java native serialization for broad data exchange | Tied to Java classes and increases security risks | Use a schema-backed, bounded, and controlled format |
| Assuming JSON is safe by default | Deserializers can still receive malicious or oversized data | Validate schemas, types, sizes, and data sources |
| Confusing serialization with encryption | Payloads remain readable if someone accesses the data | Use encryption and separate key management when needed |
| Using the same serializer across all boundaries without evaluation | Internal contracts become coupled to external systems | Define serializers and schemas per boundary |

Another operational mistake is deleting an event class immediately after renaming it without checking incomplete publications. Old records may still reside in the database and need to be deserialized during retries. Data cleanup or payload migration must follow a controlled process to avoid losing publications that still need delivery.

## 14. Process for selecting and implementing serialization

When designing serialization for an application event flow, follow this sequence:

1. Determine whether the event is only processed in memory or must be persisted, retried, or sent over a broker.
2. List every serialization boundary: publication registry, broker, audit store, or integration systems.
3. Design small, immutable event DTOs decoupled from persistence entities.
4. Choose the format based on compatibility, observability, size, and consumer tooling needs.
5. Configure the serializer for both writing and reading, and define how event types are identified.
6. Define versioning and compatibility policies for payloads that may survive across multiple deployments.
7. Control sensitive data, input sources, payload sizes, and storage access permissions.
8. Write round-trip tests, old-payload tests, and integration tests with the Event Publication Registry.
9. Monitor serialization/deserialization errors, payload sizes, and incomplete publications in operations.
10. When changing classes or schemas, handle old payloads before removing the ability to read them.

Serialization is the foundation that lets an event leave memory and persist over time. In Spring Modulith, it enables the Event Publication Registry to store and recover publications; in externalization, it allows producers and consumers to exchange data over a broker. When payloads are kept concise, serializers are consistent in both directions, and schemas are managed across versions, application events can be stored, retried, and integrated without losing business meaning.
