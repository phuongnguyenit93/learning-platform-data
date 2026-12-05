# Testing event contracts

An application event is a communication contract between a publishing module and receiving modules. This contract describes what business event occurred, what data is exposed, what each field means, and how consumers must interpret that data. If a producer renames a field, changes event semantics, or removes an enum value without testing consumers, modules may still compile yet fail at runtime or misprocess business logic.

**Testing event contracts** refers to the tests that verify event contracts remain stable across producers, consumers, serialization, and application versions. In Spring Modulith, tests must protect event semantics, module boundaries, and how events are published to listeners. When events are externalized, the contract also includes the wire format used by brokers and external consumers.

## 1. What does an event contract include?

An event contract is more than the Java signature of a class. It includes:

- **Event semantics:** the event describes something that already happened, not an unexecuted request.
- **Identity:** an event ID or equivalent identifier to correlate retries, replays, and audits.
- **Payload schema:** fields, data types, nullability, format, and business meaning.
- **Time semantics:** occurrence timestamp, time zone, and timestamp precision.
- **Versioning:** how consumers recognize and read schema versions.
- **Compatibility:** how producers and consumers on different versions exchange data.
- **Delivery expectations:** publishing timing, redelivery behavior, ordering, and idempotency.
- **Security boundary:** what data is permitted to be published and who is authorized to receive it.

For example, `OrderPlaced` should mean the order was created and the source transaction committed per system conventions. `PlaceOrder`, on the other hand, is a command requesting order creation. Naming events in the past tense as accomplished facts helps consumers understand the state the event guarantees.

| Element | Testing question |
|---|---|
| Name and semantics | Does the event accurately describe a business fact that already occurred? |
| Required fields | Does the consumer receive all necessary data? |
| Optional fields | Do missing/null/default values have clear meaning? |
| Identity | Do retries preserve the event ID? |
| Version | Does the consumer recognize and reject unsupported versions? |
| Serialization | Does payload serialize/deserialize preserve all data? |
| Module API | Do consumers depend only on the exposed contract? |
| Delivery | Is the event published in the right transaction phase and recoverable? |

## 2. Distinguishing internal contracts from wire contracts

In Spring Modulith, an application event may only travel between modules inside the same JVM. In that case, listeners receive Java objects without necessarily crossing a serialization boundary. Once an event is stored in the Event Publication Registry or externalized to Kafka/RabbitMQ, one or more serialization boundaries appear.

Three layers should be distinguished:

1. **Java event API:** the class/record used by the publishing module and internal listeners.
2. **Persistence representation:** the serializer format used to persist and restore publications when the persistence implementation needs to store payloads.
3. **Wire contract:** the bytes, JSON, or schema-based message exchanged across brokers and external consumers.

The three layers can share a DTO, but do not have to be identical by default. A Java package move might not affect the wire contract if an adapter maps to a stable envelope; conversely, renaming a JSON field can break consumers even though the Java class remains source-compatible.

Tests must identify the boundary they protect. Unit-testing a Java class does not prove the JSON schema is unchanged; round-trip serialization does not prove the event is published after commit; a broker test does not prove consumer modules avoid internal packages.

## 3. Designing stable event contracts

Events should be immutable, small, and independent of entity/persistence models. For example:

```java
public record OrderPlaced(
    UUID eventId,
    UUID orderId,
    String orderNumber,
    Instant occurredAt,
    List<OrderLineData> lines
) {}

public record OrderLineData(
    UUID productId,
    int quantity,
    BigDecimal unitPrice
) {}
```

The fields carry clear meaning:

- `eventId` identifies a single event occurrence and stays constant across retries/replays.
- `orderId` links the event to the business aggregate.
- `occurredAt` is when the event happened, not when a consumer received it.
- `lines` is a data snapshot required by consumers, not a live JPA entity.

If an event crosses multiple modules or services, fields such as `schemaVersion`, `correlationId`, `causationId`, or `tenantId` can be added when they have clear semantics and authoritative sources. Avoid adding metadata purely to bloat payloads or depending on runtime objects.

Avoid placing the following types in event contracts:

- JPA entities, Hibernate proxies, or lazy collections.
- `HttpServletRequest`, `Authentication`, `SecurityContext`, or `ThreadLocal`.
- Repositories, services, `EntityManager`, streams, or file handles.
- Credentials, access tokens, passwords, or unnecessary personal data.
- Exception objects or arbitrary class metadata.

## 4. Testing semantics and required fields

Producer tests should verify that the event is built from the right business state. For instance, after an order commits, the event must carry the right order ID, totals/line items per contract, and timestamp.

```java
@Test
void createsOrderPlacedWithContractFields() {
    var event = orderEventFactory.from(placedOrder);

    assertThat(event.eventId()).isNotNull();
    assertThat(event.orderId()).isEqualTo(placedOrder.id());
    assertThat(event.orderNumber()).isEqualTo(placedOrder.number());
    assertThat(event.occurredAt()).isNotNull();
    assertThat(event.lines()).hasSize(placedOrder.lines().size());
}
```

This is a unit test for factory/producer mapping. In real applications, also verify money rounding rules, currency, time zones, enums, nullability, and sensitive fields. Do not check only that a field is populated; verify that its value carries the right business meaning.

Key assertions:

- Event type and field names match the published contract.
- Required fields are not null or empty outside policy.
- Collections are bounded and contain no invalid elements.
- Decimals are not converted through floating point causing precision loss.
- Timestamps preserve instant and time zone semantics.
- Events contain no entities or unauthorized data.

## 5. Testing serialization round-trips

Round-trip tests verify that an object retains contract data after serialization and deserialization. With Jackson, use a mapper configured identically to the application:

```java
@SpringBootTest
class OrderPlacedSerializationTests {

    @Autowired
    ObjectMapper eventObjectMapper;

    @Test
    void preservesContractWhenSerializedAndReadBack() throws Exception {
        var original = TestEvents.orderPlaced();

        byte[] payload = eventObjectMapper.writeValueAsBytes(original);
        var restored = eventObjectMapper.readValue(payload, OrderPlaced.class);

        assertThat(restored).isEqualTo(original);
    }
}
```

This example assumes the event is a Java record and the mapper includes modules for types such as `Instant`. If the application configures a dedicated serializer for the Event Publication Registry or transport adapters, test that exact serializer; injecting a different `ObjectMapper` does not prove real integration uses the same configuration.

Round-trip tests should cover:

- UUIDs, decimals, enums, dates/times, and Unicode.
- Optional fields both present and absent.
- Empty collections, single-element collections, and sizes near limits.
- Boundary values such as zero quantities or valid business extremes.
- UTF-8 encoding and content type.
- Ensuring internal fields or sensitive data are not accidentally serialized.

Single-version round-trip tests are not enough to verify schema evolution. Include fixtures from previously released versions.

## 6. Testing schemas with JSON fixtures

For JSON wire contracts, store sample payloads in test resources or declare them inline to verify consumers can read published schemas. Example version 1 payload:

```json
{
  "eventId": "f34b3a4a-9b1f-4c7f-9c8e-7e31a2b7b4e1",
  "eventType": "order.placed",
  "schemaVersion": 1,
  "orderId": "d48a8e64-bad8-4a87-9e7c-5e4b70d0a40f",
  "occurredAt": "2026-11-25T10:15:30Z",
  "currency": "VND",
  "total": "125000.00"
}
```

Consumer contract tests can verify that fixtures map accurately into DTOs or internal models. Use `JsonNode` or a schema validator to check field names, types, and required fields without relying on JSON property order.

Do not compare JSON using raw string equality when field order and whitespace are not part of the contract. Compare JSON structure or deserialize and assert semantics. Only assert exact byte representations when canonical JSON or digital signatures require a specific byte layout.

## 7. Schema evolution and compatibility

Events can remain persisted in the publication registry, outbox, broker, or dead-letter queue for a long time. Newer consumer versions may need to read events created by older producers; older consumers may also continue running during rolling deployments.

Distinguish two concepts:

- **Backward compatibility:** newer readers/consumers can read data written by older writers/producers.
- **Forward compatibility:** older readers/consumers can read data written by newer writers/producers.

Actual compatibility depends on schema format and reader configuration. For instance, adding an optional field with a default can be backward compatible; however, an older Jackson consumer with strict unknown-property handling enabled may reject the new field. Therefore, you cannot rely solely on whether a new field is optional.

| Change | Risk | Required tests |
|---|---|---|
| Adding an optional field | Older readers may reject unknown fields | Older consumer reading new payload |
| Adding a required field | Older consumers lack the value | Compatibility tests and migration plan |
| Removing a field | Older consumers may still depend on it | Older consumer with new payload |
| Changing a field type | Parsing or mapping failures | Old/new fixtures and conversion tests |
| Changing field semantics | No parse error, but wrong business logic | Semantic contract tests |
| Removing an enum value | Old payloads may fail deserialization | Fixtures containing old enum values |
| Renaming event/type | Routing or type resolution breaks | Event type and adapter mapping tests |
| Changing class package | Old type metadata may fail to resolve | Tests reading old publications or stable mappings |

Include a `schemaVersion` or equivalent versioning mechanism when consumers must pick different mappers. Never alter a field's meaning while keeping the same version. If a version is unsupported, consumers should reject it explicitly and route the message to error handling rather than interpreting it under a similar schema.

## 8. Testing fixtures from older versions

A compatibility fixture suite should preserve representative payloads for every schema version still supported. Whenever DTOs, serializers, or dependencies change, tests for the new consumer should re-read all fixtures.

```java
@Test
void readsPreviouslyPublishedV1Payload() throws Exception {
    String payload = """
        {
          "eventId": "f34b3a4a-9b1f-4c7f-9c8e-7e31a2b7b4e1",
          "eventType": "order.placed",
          "schemaVersion": 1,
          "orderId": "d48a8e64-bad8-4a87-9e7c-5e4b70d0a40f",
          "total": "125000.00"
        }
        """;

    var envelope = eventObjectMapper.readValue(payload, EventEnvelope.class);
    var command = eventDecoder.decode(envelope);

    assertThat(command.total()).isEqualByComparingTo("125000.00");
}
```

`EventEnvelope`, `eventDecoder`, and `command` are application-defined types/adapters. This example illustrates verifying an old payload via a compatibility mapping; it is not a standard Spring Modulith envelope class.

Fixtures should be managed as part of the released contract. Do not edit old fixtures solely to make tests pass when a new change breaks compatibility; if an old version must be retired, verify no remaining publications/messages need it and document a clear migration policy.

## 9. Testing consumer expectations

A producer may emit a schema-valid payload while a consumer still misinterprets semantics. Therefore, consumer tests need to verify what the consumer expects from an event:

- Which event types are handled.
- Which fields are mandatory for the use case.
- How missing optional fields are handled.
- How unrecognized enums or reason codes are handled.
- Whether event versions newer than the consumer supports are explicitly rejected.
- Whether duplicate or out-of-order events corrupt state.
- That consumers do not read internal data outside the publisher module's contract.

Do not force consumers to depend on every producer field. Contracts should stay small, and each consumer should rely only on what it needs. If a producer adds an unrelated field, consumers should not fail when policy permits ignoring extension fields.

## 10. Testing events published at the right time

An event contract also covers timing semantics. For events describing committed changes, verify the event is not processed as successful if the source transaction rolls back.

A service test can invoke a real transactional method and verify the event is published after commit. With `@TransactionalEventListener`, commit and rollback branches can be tested separately. If a test method opens its own transaction and rolls back by default, `AFTER_COMMIT` listeners may not run; design the test to commit transactions intentionally when testing the success branch.

Scenarios to verify:

1. Transaction commits: event is published per contract.
2. Transaction rolls back: no event representing a committed change is acted upon.
3. Listener fails after commit: source transaction remains committed and publication failure is observed separately.
4. Event is redelivered: consumers do not duplicate business side effects.
5. Event has multiple listeners: each listener receives the right event per contract with independent publication state.

Do not conflate event payload tests with Event Publication Registry tests. A test verifying a payload does not prove the registry recovers publications; a registry test does not prove payload fields carry the right business meaning.

## 11. Testing with Spring Modulith `Scenario`

Spring Modulith provides test support for testing event interactions across modules. `@ApplicationModuleTest` builds a test context for the selected module; `Scenario` triggers actions and waits for expected events without `Thread.sleep`.

Example:

```java
@ApplicationModuleTest
class OrdersModuleEventTests {

    @Autowired
    Scenario scenario;

    @Autowired
    OrderManagement orders;

    @Test
    void publishesOrderPlacedWithExpectedIdentity() {
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() -> orders.placeOrder(orderId))
            .andWaitForEventOfType(OrderPlaced.class)
            .matching(event -> event.orderId().equals(orderId))
            .toArrive();
    }
}
```

This example follows the Spring Modulith Scenario API; service types, order creation, and assertions should match your actual module. The test verifies the event is published with the right correlated data. If all fields need checking, capture the event in the assertion or test the event factory/consumer separately.

`Scenario` is especially useful for asynchronous listeners because it waits for event conditions within a configured timeout instead of guessing durations with sleep. It does not replace serialization or schema fixture tests.

## 12. Recording application events in tests

For tests needing to observe events emitted inside a Spring test context, you can use Spring Test's `@RecordApplicationEvents` and `ApplicationEvents`:

```java
@SpringBootTest
@RecordApplicationEvents
class OrderEventPublicationTests {

    @Autowired
    ApplicationEvents applicationEvents;

    @Autowired
    OrderManagement orders;

    @Test
    void publishesOneOrderPlacedEvent() {
        orders.placeOrder(UUID.randomUUID());

        assertThat(applicationEvents.stream(OrderPlaced.class))
            .hasSize(1);
    }
}
```

This example illustrates observing application events inside a test context. Ensure the event is published within the recording scope and the transaction has reached the intended phase. For async events, use `Scenario` or an appropriate conditional wait; do not read the collection immediately and conclude the event was never published.

## 13. Testing module boundaries of event contracts

Event contracts should reside in packages exposed by the module. Consumers should import only public APIs without accessing internal packages or entities of the producer.

Spring Modulith can verify module structure:

```java
class ModularityTests {

    @Test
    void moduleStructureIsValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

This test checks module dependency rules per the structure recognized by Spring Modulith. It does not automatically validate event schemas or semantics. Combine it with contract tests to catch both boundary violations and incompatible payload changes.

When using named interfaces to expose contract packages, verify consumers access only permitted packages. Do not move event DTOs into implementation packages merely for the convenience of reusing internal classes.

## 14. Testing the Event Publication Registry

The Event Publication Registry tracks publications of application events to managed listeners. With an appropriate persistence implementation, the registry stores publications and completion states so incomplete publications can be identified.

Contract tests and registry tests have different objectives:

| Test | What to prove |
|---|---|
| Event contract | Name, fields, types, semantics, and version are right |
| Serialization | Payload can be written/read in the published format |
| Publication lifecycle | Publications are recorded and completed per listener lifecycle |
| Recovery | Incomplete publications can be recovered using supported APIs |
| Consumer idempotency | Redelivering an event does not repeat business effects |

Integration tests should confirm that a succeeding listener completes the publication, a failing listener is not mistakenly marked complete, and publications can recover after a restart per configuration. Exact APIs and persistence behavior depend on your Spring Modulith version; use public APIs rather than modifying registry tables directly.

The registry is not a schema registry and does not automatically manage compatibility across event versions. It tracks publications; contract versioning remains the responsibility of the application or an integrated schema system.

## 15. Testing externalization and broker contracts

If events are sent to Kafka or RabbitMQ, verify the wire contract at the adapter:

- Destination/topic/exchange and routing key are right.
- Message type, content type, and schema version are right.
- Key/partition key preserves chosen ordering semantics.
- Headers contain event ID, correlation ID, and metadata per contract.
- Payload bytes decode properly in compatible consumers.
- Publisher confirms/returns or send results follow policy.
- Consumers receive the event and apply the right mapping.

Unit tests can capture messages to verify mapping; integration tests with a test broker or Testcontainers verify real serializer, routing, and consumer behavior. Mocking `KafkaTemplate` or `RabbitTemplate` does not prove the broker actually received and routed the message properly.

Do not use a single broker test to replace all contract tests. Broker integration verifies transport semantics; schema fixtures verify compatibility; module tests verify boundaries and internal event dispatch.

## 16. Testing security and sensitive data in contracts

Events often persist in registries, brokers, logs, or DLQs longer than the original request. Therefore, contract tests should prevent unauthorized data from appearing:

- No passwords, access tokens, refresh tokens, or session cookies.
- Do not serialize `SecurityContext` or authentication objects.
- Do not emit entire entities/customer profiles if consumers only need an ID.
- Tenant IDs must come from authenticated sources with clear semantics.
- Sensitive fields are masked/tokenized or stripped per policy.
- Arbitrary unknown type metadata must not be permitted during deserialization.

You can serialize events to JSON in tests and assert the absence of forbidden fields or known sensitive values. Still, field-blacklist tests do not replace allowlist DTO design: keeping contracts small and containing only necessary fields is the primary defense.

## 17. Contract tests for enums, time, and monetary amounts

Several data types carry high compatibility risk:

| Data type | Risk | Rules to test |
|---|---|---|
| Enum | Renaming/removing values breaks old payloads | Keep released values or support legacy mapping |
| `Instant` | Losing time zone/precision during text conversion | Use UTC/ISO-8601 and round-trip tests |
| `LocalDate` | Misinterpreted as a timestamp | Preserve calendar-date semantics without attaching time zones |
| `BigDecimal` | Precision loss if converted via `double` | Use decimal string/number per agreed contract |
| UUID | Format mismatch between producer/consumer | Verify canonical representation |
| Null/optional | Consumer confuses missing field with empty value | Clearly define missing, null, and default |
| Collection | Oversized payload or unspecified order | Enforce size limits and ordering when meaningful |

Do not rely on JSON field order or collection order unless the contract guarantees it. If order is business-significant, the producer must publish and test that guarantee.

## 18. Event contract test matrix

A comprehensive matrix helps avoid testing only the happy path:

| Category | Scenario | Expected outcome |
|---|---|---|
| Semantics | Producer publishes event after successful action | Event accurately describes the occurred fact |
| Required fields | Missing event ID/order ID | Validation/test fails clearly |
| Optional fields | Optional field absent | Consumer applies contract default |
| Round-trip | Serialize then deserialize same version | Meaningful data is preserved |
| Backward compatibility | New consumer reads old fixture | Mapping succeeds or translates cleanly |
| Forward compatibility | Old consumer receives new payload | Extension fields ignored or rejected per policy |
| Breaking change | Field type/meaning changes | Compatibility test catches it |
| Enum evolution | Payload holds old/unknown enum | Controlled mapping or rejection |
| Transaction | Source rolls back | No event describing a committed success is emitted |
| Async dispatch | Listener runs asynchronously | Test awaits event via proper synchronization |
| Registry | Listener fails | Publication is not mistakenly marked complete |
| Module boundary | Consumer imports implementation package | Architecture verification catches it |
| Externalization | Broker message is produced | Destination, headers, and payload are right |
| Security | Event contains forbidden field/secret | Contract test catches the leak |

## 19. Organizing the test suite by layer

You do not need one massive integration test for every assertion. Tests can be split into:

1. **Unit tests:** event factories, mappings, validation, enums/reason codes, and semantics.
2. **Serialization tests:** round-trips and old/new schema fixtures.
3. **Module integration tests:** event publication, listener interactions, and module boundaries.
4. **Persistence/recovery tests:** Event Publication Registry, outbox, and listener failures.
5. **Broker integration tests:** externalization, serializers, routing, confirms, and consumers.
6. **Architecture tests:** dependencies flow only through exposed API packages.

Low-level tests run fast and pinpoint specific bugs. Integration tests verify wiring, transactions, and real persistence. Choose layers by risk; do not replace database concurrency or broker routing tests with mocks when those semantics are what must be proved.

## 20. Avoiding flaky tests

Asynchronous events easily create flaky tests when tests assume listeners finish immediately after publishing. Avoid `Thread.sleep()` with fixed delays. Use `Scenario`, Awaitility, or a conditional waiting mechanism with a clear timeout.

Other principles:

- Use deterministic event IDs and test data to reproduce failures.
- Isolate transaction tests when verifying real commit/rollback behavior.
- Clean databases/inboxes/outboxes between tests or use isolated namespaces.
- Do not share mutable event fixtures across parallel tests.
- Wait for listeners to complete before asserting asynchronous state.
- Test timeouts so tests do not hang indefinitely.
- Never depend on test execution order.

## 21. Pre-release checklist for event contracts

- [ ] Event has a name and semantics describing an already-occurred event.
- [ ] Contract is an immutable DTO/record, not an entity or runtime object.
- [ ] Required/optional/null/default behavior is clearly defined.
- [ ] Event ID, aggregate ID, timestamp, and correlation metadata have stable semantics.
- [ ] Decimals, dates/times, enums, and collections follow clear conventions.
- [ ] Serialization round-trip is verified with the real mapper/serializer.
- [ ] Fixtures from older schema versions remain readable.
- [ ] Breaking changes have a versioning/migration plan.
- [ ] Consumers depend only on public packages/APIs of the publishing module.
- [ ] Events are published in the right transaction phase.
- [ ] Async listeners are tested using waiting mechanisms with timeouts.
- [ ] Publication Registry/recovery is tested separately from contract schemas.
- [ ] Externalization adapters verify destination, headers, and payload.
- [ ] No secrets or unnecessary sensitive data appear in events.
- [ ] Module boundaries, duplicate delivery, and consumer expectations are tested.

Testing event contracts protects the meaning and shape of the data modules use to communicate. In Spring Modulith, combine producer, consumer, serialization fixture, module integration, publication lifecycle, and externalization tests at their appropriate boundaries. Keeping event contracts small, immutable, versioned, and compatible with lingering payloads allows modules to evolve independently without breaking application event flows during deployments or incident recovery.
