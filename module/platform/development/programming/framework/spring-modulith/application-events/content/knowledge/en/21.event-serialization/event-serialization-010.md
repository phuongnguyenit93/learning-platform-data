# Handling application event deserialization errors

Deserialization is the step of converting serialized event data back into an object the application can process. In a Spring Modulith application, this step can occur when the Event Publication Registry reads back a stored publication, when a listener receives an event, or when an adapter decodes a message from a broker. If old data is no longer compatible with current code, the event may fail to reconstruct into an object even though the publication record still exists.

Deserialization errors must be handled according to their root cause. Errors caused by a temporarily unavailable broker can be retried; errors caused by a schema mismatch or renamed class will not resolve themselves through retries. Treating every error as transient can cause an unreadable event to retry indefinitely, piling up pending publications and masking the real incident.

## 1. Identifying where deserialization is occurring

In the application events flow, two boundaries are easily confused:

1. **In-application publication storage:** The Event Publication Registry records publications, and the persistence implementation may store event content as serialized data. When recovering an incomplete publication, the application must deserialize the stored data to reconstruct the event.
2. **Transport across external systems:** The producer serializes the event into a message; the consumer receives bytes or text and deserializes them into the consumer's DTO. Errors here belong to the message contract and integration serializer.

The two boundaries may share a DTO, yet do not necessarily share the same serializer, configuration, or lifecycle. Determine whether the stack trace originates while reading a publication, invoking a listener, or receiving a message in a consumer before changing configuration.

```mermaid
flowchart TD
    A[Application event published] --> B[Event Publication Registry]
    B --> C[Store publication and event data]
    C --> D[Recover publication]
    D --> E[Deserialize event]
    E --> F[Listener processes]
    F --> G[Complete publication]
    A --> H[Externalization adapter]
    H --> I[Serialize message]
    I --> J[Broker]
    J --> K[Consumer deserializes]
```

If the failure occurs at step E, investigate the serializer and payload stored by persistence. If the failure occurs at step K, investigate the message schema, content type, encoding, and the consumer's serializer configuration. Changing a consumer's Kafka or JSON configuration will not fix an old payload that the Event Publication Registry cannot read.

## 2. Common symptoms

Common failures can surface under various exception types:

| Symptom | Likely cause |
|---|---|
| `ClassNotFoundException` or `NoClassDefFoundError` | Event class changed package, was deleted, or its module is no longer on the classpath |
| `InvalidTypeIdException` | Type metadata in JSON points to an unrecognized subtype or one outside the allowlist |
| `MismatchedInputException` | JSON structure does not match current constructor, record components, or data types |
| `UnrecognizedPropertyException` | Old/new payload has a field rejected by the DTO or mapper configuration |
| `InvalidDefinitionException` | Jackson does not know how to instantiate or serialize/deserialize the data type |
| `DateTimeParseException` | Date/time format, timezone, or temporal type violates the contract |
| `InvalidClassException` | Java native serialization hit a class descriptor or `serialVersionUID` mismatch |
| JSON parse error | Truncated payload, wrong encoding, non-JSON content, or corrupted data |
| Invalid enum value | Payload contains an enum name that was deleted or renamed |

Do not draw conclusions solely from the outermost exception. Inspect the `cause` chain to locate the exact failing class, field, token, or byte offset. For example, `MessageConversionException` may simply wrap a deeper Jackson error.

## 3. Distinguishing data errors from infrastructure errors

Before retrying, classify errors by whether they can self-recover:

| Error category | Example | Appropriate action |
|---|---|---|
| Transient infrastructure | Database timeout reading payload, broker unavailable | Retry with backoff and limits |
| Fixable missing configuration | Serializer module unregistered, schema registry temporarily unreachable | Fix config/service then retry cleanly |
| Schema incompatibility | Field type changed, enum deleted, class moved to another package | Use compatibility mapping or migration |
| Invalid payload | Truncated JSON, corrupted bytes, wrong content type | Quarantine and investigate data source |
| Unsafe payload | Type metadata requests a class outside the allowlist | Reject decoding; audit source and type policy |

A deserialization error repeating with the exact same event ID and payload is usually deterministic. Increasing retry counts will not change the outcome. Only retry automatically when there is evidence the underlying cause can disappear without changing the payload.

## 4. Failures caused by changing event classes

A common cause is using an internal Java class as a long-term storage contract. For instance, an application previously stored events with the class name:

```java
package com.acme.orders.events;

public record OrderCompleted(
    UUID orderId,
    BigDecimal total
) {}
```

After a refactoring, the class is moved to another package or renamed to `OrderFinished`. Old publications still contain the old type metadata or class name. When the new application reads the publication, the serializer cannot find the old class to instantiate the object.

Renaming fields or changing field types can also fail. For example, `total` changes from `BigDecimal` to a `Money` object, or `occurredAt` changes from an ISO-8601 string to a custom type. Payloads stored before the change do not automatically transform into the new structure.

Options for handling this:

- Keep the old event class around for as long as pending publications must be read.
- Use stable storage DTOs decoupled from internal entities and models.
- Add a converter from the old schema to the current model.
- Run a controlled data migration if stored payloads must be transformed.
- Remove the old class only after confirming no publications or messages remain that depend on it.

Never change the package or name of a persistently stored event class without a backward compatibility plan for old data.

## 5. Designing stable event contracts

Stored events or integration messages should have a clear, versioned structure with minimal dependence on Java implementation details. An illustrative envelope:

```json
{
  "eventId": "e7fdd2ad-23a4-4d25-89a5-0ac88a90cde1",
  "eventType": "order.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-25T12:30:00Z",
  "payload": {
    "orderId": "b7a5dd77-8104-47c2-a9c4-ff0dbb4d781d",
    "total": "125.50",
    "currency": "VND"
  }
}
```

This is an application-defined contract example, not a mandatory Spring Modulith envelope format. The `eventType` and `schemaVersion` fields allow selecting the right DTO and mapper without inferring from Java class names.

A durable event contract should:

- Use stable event names grounded in business terminology.
- Have an `eventId` unchanged across retries and replays.
- Include a schema version when structures need to be distinguished.
- Use data types with unambiguous representations across versions.
- Specify formats for date/time, timezone, decimals, enums, and nulls.
- Avoid serializing JPA entities, proxies, lazy relations, or objects holding runtime resources.
- Contain no credentials or sensitive data beyond processing needs.

For money, decimal strings paired with a currency code avoid platform-specific numeric representation issues. For timestamps, standardize on ISO-8601 and UTC unless business rules specifically require preserving the original local timezone.

## 6. Managing schema versions and transforming payloads

When event structures change, consumers or serializers must know how to read old versions. For example, version 1 stored the order total as a `total` string, while version 2 separates `amount` and `currency`:

```json
{
  "eventType": "order.completed",
  "schemaVersion": 2,
  "payload": {
    "orderId": "b7a5dd77-8104-47c2-a9c4-ff0dbb4d781d",
    "amount": "125.50",
    "currency": "VND"
  }
}
```

You can define separate DTOs per version and map them into one internal model:

```java
sealed interface OrderCompletedPayload {
    UUID orderId();
}

record OrderCompletedV1(
    UUID orderId,
    String total
) implements OrderCompletedPayload {}

record OrderCompletedV2(
    UUID orderId,
    String amount,
    String currency
) implements OrderCompletedPayload {}

record OrderCompletedCommand(
    UUID orderId,
    BigDecimal amount,
    String currency
) {}
```

The legacy mapper can convert `total` into amount and apply the currency agreed upon in the old schema's specification. Never guess a currency if old payloads lack that information and the system has no reliable business rule for it.

A version-based decoder can be structured like this:

```java
OrderCompletedCommand decode(EventEnvelope envelope) {
    return switch (envelope.schemaVersion()) {
        case 1 -> mapV1(readPayload(envelope, OrderCompletedV1.class));
        case 2 -> mapV2(readPayload(envelope, OrderCompletedV2.class));
        default -> throw new UnsupportedEventVersionException(
            envelope.eventType(), envelope.schemaVersion()
        );
    };
}
```

This is pseudocode illustrating version-based branching; `EventEnvelope`, `readPayload`, and the exception are application-defined types. Validate the schema version before conversion, and explicitly reject unsupported versions instead of trying to deserialize with a "close enough" DTO.

## 7. Configuring Jackson explicitly

If the application uses Jackson for JSON events, the mapper configuration must be consistent between serialization and deserialization. Types such as `Instant`, `LocalDate`, or `OffsetDateTime` need the proper modules. Example of an explicitly configured mapper:

```java
ObjectMapper eventObjectMapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .build();
```

This snippet only illustrates registering Java Time support. Supplying a mapper to Spring Modulith or a transport adapter must follow the extension point of the exact version and integration in use. Do not create new mappers ad hoc per listener, as differing mappers produce inconsistent behavior.

Configuration principles:

- Register modules for all data types used in payloads.
- Use explicit constructors/record creators so DTOs can be instantiated.
- Define unknown-field and required-field policies per schema version.
- Never enable broad polymorphic default typing for data from untrusted sources.
- When using type metadata, restrict permitted subtypes and validate payload origin.
- Keep serialize/deserialize configurations compatible during version transitions.

Do not set `FAIL_ON_UNKNOWN_PROPERTIES` to false globally just to hide errors. For a schema version whose contract allows extensible fields, apply the ignore-unknown policy specifically on that schema's DTO or dedicated mapper. Wrongly typed or missing required fields must still be caught.

## 8. Spring Modulith and EventSerializer

Spring Modulith provides the `EventSerializer` abstraction to decouple event serialization/deserialization from publication tracking logic. The Event Publication Registry's persistence implementation uses the configured serializer mechanism to store and restore events. Implementation details, defaults, and serializer registration vary depending on the Spring Modulith version and persistence module in use.

When encountering a deserialization error on a stored publication:

1. Identify the running Spring Modulith version and persistence module.
2. Inspect the actually configured serializer and the stored payload format.
3. Capture the event ID, publication metadata, and deepest exception cause.
4. Identify which application version created the payload.
5. Check whether the old event class still exists and whether the serializer can read the exact type.
6. Apply compatibility mapping, restore the old class, or run a migration before attempting recovery.

If a custom `EventSerializer` is required, implement it per the interface and contract of your exact version. Verify both serialization and deserialization directions, ensuring payloads stored by previous versions remain readable. Do not swap serializers across versions and assume all old publications will convert automatically.

The Event Publication Registry tracks publication state; it cannot fix corrupted payloads or infer schema changes on its own. If deserialization fails, the publication may remain incomplete for investigation/recovery per the persistence implementation's mechanism. Never update registry tables directly or mark publications completed via manual SQL just to clear errors unless an approved migration procedure is followed with full understanding of the consequences.

## 9. Distinguishing deserialization errors from listener errors

An event can deserialize cleanly yet still throw an exception during listener processing. The two cases require different investigation paths:

| Stage | Example | Investigation direction |
|---|---|---|
| Reading bytes/text | Malformed JSON, wrong encoding | Inspect payload and content type |
| Restoring event type | Missing class, bad type metadata | Inspect classpath, type mapping, and serializer |
| Schema mapping | Unsupported version, incompatible fields | Inspect schema and version mapper |
| Invoking listener | Business validation or database constraint error | Investigate business logic and data |
| Sending to broker | Authentication, timeout, or destination error | Investigate transport and adapter |

Do not use listener retries to resolve payload parsing errors if the listener was never even invoked. Likewise, do not alter the DTO simply because the listener hit a business error after the event already deserialized cleanly.

## 10. Investigation workflow for a failed publication

When a publication fails to deserialize, collect evidence before mutating any data:

1. Record the event/publication ID and the associated listener or externalization target.
2. Record publication creation time, failure time, and application version.
3. Capture the full exception with its cause chain and failing class/field/token.
4. Identify the actual serializer, content type, schema version, and encoding.
5. Compare the payload against the DTO/schema of the version that produced it and the current version.
6. Check whether the payload was truncated, altered, or corrupted during storage/transport.
7. Choose a verifiable recovery plan and retain the original copy for comparison.

Useful diagnostic metadata includes:

- `eventId` or publication identifier.
- Event type and schema version.
- Serializer name and serializer version if available.
- Application version that created the event and application version reading it.
- Payload size, content type, encoding, and checksum.
- Creation timestamp, attempt count, and failing stage.

Avoid writing full payloads to logs if they contain personal data or sensitive information. Store the original payload in a controlled storage area and log the checksum alongside an access-controlled reference location.

## 11. Retries, quarantine, and recovery

Retries suit transient failures. For deterministic schema errors, prevent infinite retries:

| Error type | Automatic retry? | Recovery approach |
|---|---|---|
| Database temporarily unreadable | Yes, with backoff | Retry once the database stabilizes |
| Schema registry temporarily unreachable | Yes, bounded | Restore service then retry |
| Event class deleted | Do not loop infinitely | Restore old class or use compatibility mapper |
| Unsupported schema version | Do not loop infinitely | Add mapper or upgrade consumer |
| Truncated/corrupted payload | No | Quarantine and investigate corruption source |
| Disallowed type metadata | No | Audit source and allowlist; never relax security arbitrarily |

Quarantine is a place to hold failed events with enough metadata to investigate and replay after resolving the root cause. Preserve the original copy with its checksum, event ID, and action history. Replay workflows must verify the new schema/mapper can read the event and that consumers are idempotent to prevent duplicate business effects.

If the publication is managed by the Event Publication Registry, use the version's supported recovery or incomplete-publication handling APIs after fixing the root cause. Never delete registry records, edit payloads directly, or mark them completed via manual SQL without an approved migration procedure and clear understanding of the impact.

## 12. Migrating stored payloads

When old schemas can no longer be supported by the new application, migration may be necessary. A safe process typically includes:

1. Identify the exact set of remaining old publications/messages.
2. Back up original payloads and metadata, keeping checksums for verification.
3. Write a versioned converter from the old schema to the target schema.
4. Dry-run the converter on a copy and verify counts, critical values, and event IDs.
5. Deploy compatible readers before retiring old writers if there is a rolling phase.
6. Migrate in batches with checkpoints, error logging, and resumability.
7. Read back migrated data and verify consumers process it accurately.
8. Remove old readers/classes only when no payloads remain that require them.

Migrations must preserve business meaning. If an old field has no equivalent data in the new schema, never invent default values that alter event semantics. Define a policy for events missing data: enrich from a trusted historical source, transition to a manual-intervention state, or keep the old schema for compatible consumers.

## 13. Security during deserialization

Deserializing untrusted data can introduce security vulnerabilities, especially when a serializer allows instantiating arbitrary classes from type metadata. Never enable global polymorphic typing for payloads arriving from a broker or external source without a strict allowlist.

Principles to apply:

- Use concrete DTOs per event type rather than deserializing into an arbitrary `Object`.
- Check `eventType` and `schemaVersion` before choosing a DTO.
- Permit only explicitly defined subtypes if polymorphism is genuinely required.
- Limit message size, object nesting depth, and collection element counts.
- Reject payloads with invalid encoding or structures exceeding limits.
- Authenticate producers and protect brokers with TLS/ACLs.
- Never leak secrets in exception messages or payload logs.

Never fix an `InvalidTypeIdException` by allowing all classes. Verify which producer sent the payload, which types belong to the contract, and which mappings need registration.

## 14. Testing deserialization compatibility

Tests must verify more than just reading new payloads. The system must also read old payloads still sitting in the registry or broker during the retention/retry window.

| Scenario | What to verify |
|---|---|
| Serialize then deserialize same version | Restores all fields and values accurately |
| Old version payload | Compatibility mapper produces accurate internal model |
| Unsupported new version payload | Cleanly rejected; never processed as a valid event |
| Missing optional field | Applies default per published schema |
| Wrongly typed required field | Error is detected and cause is recorded |
| Removed enum value | Handled by compatibility policy or quarantine |
| Dates, times, and timezones | Reads exact instant/offset per contract |
| Event class moved to another package | Old payload remains readable via old class or migration |
| Truncated/corrupted payload | Publication is not marked as completed |
| Disallowed type metadata | Deserialization rejected safely |
| Retry after fix | Event is read back and consumer avoids duplicate processing |

Maintain a representative set of sample payloads for published schema versions. Whenever changing serializers, DTOs, or Jackson dependencies, run compatibility tests across all supported fixtures. For the Event Publication Registry, add integration tests with the corresponding persistence backend to verify publications can be read back after an application restart.

## 15. Observability for deserialization errors

Track deserialization errors separately so they do not get lumped together with listener or broker errors:

- Deserialization failure counts by event type, schema version, and serializer.
- Incomplete publications caused by inability to reconstruct the event.
- Age of the oldest failing publication.
- Quarantined payload counts and successful replay counts.
- Error rates by application version after every deployment.
- Time from detection to publication recovery.

Logs and traces should include event ID, publication ID, event type, schema version, serializer, failing stage, and correlation ID. Avoid using event ID or tenant ID as unbounded metric labels due to high cardinality. For sensitive payloads, log checksums and metadata instead of content.

Set alerts when new deserialization errors appear after a deployment, an old schema version starts failing en masse, or pending publications exceed thresholds. Errors concentrated on a single event type usually suggest a schema compatibility issue; widespread errors across many types may indicate mapper configuration or serializer dependency issues.

## 16. Pre-release checklist for event changes

- [ ] Deserialization boundary clearly identified: registry, listener, or transport consumer.
- [ ] Event contract has no unnecessary dependencies on internal entities or packages.
- [ ] Event ID, event type, and schema version follow stable conventions.
- [ ] Serializer is configured explicitly and tested across all data types.
- [ ] Existing old payloads remain readable or have a migration path.
- [ ] Broad polymorphic typing is not enabled for untrusted data.
- [ ] Deterministic schema errors are not retried infinitely.
- [ ] Quarantine and controlled replay procedures are in place.
- [ ] Event Publication Registry is updated only through supported mechanisms/APIs.
- [ ] Compatibility fixtures exist for every active schema version.
- [ ] Dedicated metrics, logs, and alerts exist for deserialization failures.

Deserialization errors usually reflect an incompatibility between stored data and running code. Pinpointing the exact failure boundary, keeping event contracts stable, managing schema versions, and testing old payloads enable reliable publication recovery. Retries should only be used for errors likely to resolve on their own; schema mismatches require compatibility mapping, migration, or quarantine so a deterministic error never turns into a stuck queue.
