# Changing Event Payloads While Old Consumers Are Still Active

In event-driven systems, producers and consumers are typically deployed independently. Inventory Service may emit `ReservationCreated`, while Order Service, Shipping Service, and Billing Service consume it on different schedules. When the producer wants to change payload structure, not every consumer upgrades simultaneously. Some pods still run old versions, another consumer may be mid-rollout, and old messages remain in the broker for replay.

Therefore, **changing an event payload is a contract transition across multiple application versions**, not just editing a Java DTO. The new producer must continue satisfying supported old consumers; new consumers must handle existing in-flight messages and messages emitted by old producers; and the test suite must catch breaking changes before rollout disrupts integration.

This lesson focuses on safely evolving event payloads in Java/Spring using Pact message contracts, Pact Broker, and tests suited to Spring Cloud Contract where applicable. It walks through identifying active consumers, choosing a change strategy, phased rollout, compatibility testing, rollback, and replay. Service, event, and version names in examples are illustrative.

## 1. Scenario: Producer Wants to Change ReservationCreated

Inventory Service currently emits v1 payloads:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "sku": "SKU-801",
  "quantity": 2
}
```

Order Service v1 reads `reservationId`, `orderId`, and `quantity`. Shipping Service v1 reads `reservationId` and `sku` to prepare fulfillment. Both are running in production.

The Inventory team wants to structure data into a nested object and rename fields:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 2,
  "occurredAt": "2026-12-12T10:30:00Z",
  "reservation": {
    "id": "res-801",
    "orderId": "ord-801",
    "productCode": "SKU-801",
    "reservedUnits": 2
  }
}
```

The new payload has a different structure. Old consumers look for `reservationId`, `sku`, and `quantity` at the root level; if the producer immediately replaces v1 with v2, those consumers may fail parsing or read null values.

A simultaneous deployment of the producer and all consumers would simplify this, yet in real microservices, **you cannot assume all consumers upgrade together**. Consumers may be owned by different teams, follow separate release trains, or be delayed by production change controls.

## 2. Identifying Exactly Who Still Uses the Old Contract

Before changing payloads, you must know which consumers still need v1. Looking only at Git branches or asking nearby teams is not enough.

An inventory table might include:

| Consumer | Deployed version | Fields used | v2 readiness |
|---|---|---|---|
| `OrderService` | `O-41` | `reservationId`, `orderId`, `quantity` | Not yet |
| `ShippingService` | `S-18` | `reservationId`, `sku` | Not yet |
| `BillingService` | `B-27` | `reservationId`, `quantity` | Experimental adapter ready |
| `AnalyticsService` | `A-12` | Entire raw payload | Needs schema review |

Cross-check this against deployment inventory, consumer ownership, Pact Broker, and actual logs/telemetry. A consumer might show little recent traffic yet still be deployed, or still need to read old messages from retention/DLQ.

Questions to answer:

- Which consumers are running in production, staging, and related environments?
- Are multiple versions/pods of the same consumer running during a rolling deployment?
- Which consumers are released to customers or external teams who deploy on their own?
- Do consumers replay old messages from topics, outboxes, or DLQs?
- Are there unregistered consumers subscribing to the topic outside the contract workflow?
- Who is the owner confirming a consumer can drop v1 support?

**Without a complete consumer inventory, you cannot declare a v2 payload safe to replace v1.**

## 3. Compatibility Has Two Time Directions

When changing event schemas, consider both directions:

1. **New producer → old consumer:** can running consumers read messages emitted by the new producer?
2. **Old producer or old messages → new consumer:** can newly upgraded consumers read v1 messages still sitting in the broker or replayed?

```mermaid
flowchart TD
    A[Producer v1] --> C[Broker retention / replay]
    B[Producer v2] --> C
    C --> D[Consumer v1]
    C --> E[Consumer v2]
    D --> F{Reads v1 and v2?}
    E --> G{Reads v1 and v2?}
```

A new consumer may deploy ahead of the producer to prepare its schema, yet after deployment it still receives v1 messages. Conversely, a new producer may emit expanded payloads before some consumers upgrade.

Thus, "backward compatible" or "forward compatible" must always specify **the target party and direction**. JSON Schema, Avro, or Protobuf compatibility rules also depend on format, compatibility mode, and how consumer code parses data; never infer safety simply because a new field is optional.

## 4. Classifying Payload Changes

Not all changes carry equal risk.

| Change | Example | Risk to old consumers |
|---|---|---|
| Add optional field | Add `occurredAt` | Usually low if consumers ignore unknown fields |
| Add business-required field | Consumers must use `warehouseId` | Old consumers lack needed data |
| Remove field | Drop `sku` | High if consumers still read the field |
| Rename field | `sku` to `productCode` | High without keeping alias/old field |
| Change type | Integer `quantity` to string | High, can fail deserialization |
| Restructure | Move root fields into `reservation` | High for consumers using old paths |
| Change unit | `quantity` becomes cases instead of units | May still parse yet break business logic |
| Change meaning | `ReservationCreated` means request received instead of stock reserved | Very high, schemas may miss it |
| Change event type | `ReservationCreated` to `ReservationAccepted` | Consumer routing may skip the event |
| Change encoding | JSON to Avro/Protobuf | Old consumers cannot decode |

In particular, **semantic breaking changes** can be more dangerous than type changes. `amount` stays a number yet switches from VND to USD; payloads parse cleanly while business outcomes break. Contract tests must protect values/semantics consumers rely on, not just JSON structure.

## 5. Strategy 1: Additive Field Additions

If old consumers ignore unknown fields, the producer can add new fields while keeping old fields intact:

```json
{
  "eventId": "evt-801",
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "sku": "SKU-801",
  "quantity": 2,
  "occurredAt": "2026-12-12T10:30:00Z",
  "reservation": {
    "id": "res-801",
    "orderId": "ord-801",
    "productCode": "SKU-801",
    "reservedUnits": 2
  }
}
```

Old consumers keep reading old fields; new consumers can switch to the `reservation` object. However, this strategy is safe only if:

- Old consumers allow unknown fields.
- Deserializers are not strictly configured to reject new fields.
- Payload sizes and schema limits remain satisfied.
- The producer preserves exact meanings of old fields.
- Old and new fields derive from the same data source so values never drift.

If old consumers use a strict JSON parser, adding a field can fail them too. Verify real deserialization behavior rather than assuming every Jackson setup ignores unknown properties.

### 5.1. Avoid Diverging Dual Fields

For example, producer emits:

```json
{
  "sku": "SKU-801",
  "reservation": {
    "productCode": "SKU-999"
  }
}
```

The payload may be syntactically valid yet business-contradictory. When maintaining old and new fields side by side, map both from a single domain value and add tests confirming equivalence during transition.

## 6. Strategy 2: Keep Old Fields, Add New Fields, and Deprecate

This is a safe transition approach when both names can coexist temporarily.

**Phase A — Expand:** producer adds new fields while still emitting old fields.

```json
{
  "reservationId": "res-801",
  "id": "res-801",
  "sku": "SKU-801",
  "productCode": "SKU-801",
  "quantity": 2,
  "reservedUnits": 2
}
```

**Phase B — Migrate consumers:** each consumer upgrades to read new fields while optionally falling back to old fields during transition.

**Phase C — Observe:** measure how many consumers/versions still read old fields using telemetry or reliable runtime signals. Pact Broker identifies consumers with old Pacts; telemetry adds runtime behavior evidence.

**Phase D — Deprecate old fields:** only after all supported consumers have migrated, old messages no longer need old fields (or an upcaster handles them), and API owners approve deprecation.

**Phase E — Remove:** introduce a new contract/version change removing old fields, verify all relevant consumers, and deploy through compatibility gates.

Never drop old fields just because the new consumer's `main` branch migrated. An already-deployed consumer or external consumer may still depend on them.

## 7. Strategy 3: Emit a New Event Type/Version

If changes are large or semantics shift, emit a new event type instead of modifying v1 payloads in place.

For example:

```text
ReservationCreatedV1
ReservationCreatedV2
```

Or keep a stable event type with an explicit schema version:

```json
{
  "eventType": "ReservationCreated",
  "schemaVersion": 2
}
```

Both versioning styles have trade-offs. Versioning in the event name makes routing explicit yet multiplies event types; versioning in the envelope keeps domain event names clean yet requires every consumer to inspect the version. Crucially, contracts must define whether **version belongs to event type, envelope, or schema registry subject**.

### 7.1. Publishing Two Events in Parallel

The producer can publish both v1 and v2 during transition:

```text
Inventory Service
   |-- ReservationCreated v1 --> topic reservation.created.v1
   |-- ReservationCreated v2 --> topic reservation.created.v2
```

This isolates schemas per consumer group, yet carries costs:

- Both publication streams must stay consistent on event identity and timing.
- Consumers might receive both and trigger duplicate side effects.
- Outboxes must store two representations or translate one domain event into two contracts.
- Ordering across two topics is not guaranteed by the broker.
- Monitoring, retention, DLQs, and replay must manage both streams.
- A sunset plan and owner confirmation of zero remaining subscribers are needed for v1.

If sharing the same event ID across both versions, consumers still need to know both messages represent one event to avoid double-processing business actions.

## 8. Strategy 4: Adapter/Upcaster for Old Messages

A new consumer can accept both v1 and v2 payloads and convert them into a unified internal model.

Java example:

```java
record ReservationEventV1(
    String eventId,
    String reservationId,
    String orderId,
    String sku,
    int quantity
) {}

record ReservationData(
    String id,
    String orderId,
    String productCode,
    int reservedUnits
) {}

final class ReservationEventMapper {

    ReservationData fromV1(ReservationEventV1 event) {
        return new ReservationData(
            event.reservationId(),
            event.orderId(),
            event.sku(),
            event.quantity()
        );
    }
}
```

The consumer can use an envelope decoder reading `eventVersion` and dispatching to the right mapper:

```java
ReservationData decode(JsonNode payload) {
    int version = payload.path("eventVersion").asInt();

    return switch (version) {
        case 1 -> mapV1(payload);
        case 2 -> mapV2(payload);
        default -> throw new UnsupportedEventVersion(version);
    };
}
```

This is illustrative; `mapV1`/`mapV2` require full deserialization and validation. Do not call `asInt()` without distinguishing missing or mistyped version fields when version is required. Consumers must have a policy for unsupported versions: retry, DLQ, alert, or halt processing depending on domain requirements.

**Upcasters** transform old data into the new internal form without altering messages stored in the broker. This lets new consumers replay historical v1 streams through current logic. However, upcasting cannot invent data that never existed in v1; new required fields need valid defaults or a reliable enrichment source.

## 9. Do Not Confuse Event Version with Application Version

A payload carrying `eventVersion=2` does not mean Inventory Service is application version 2. These are two separate versioning layers:

| Version | Example | Managed by |
|---|---|---|
| Event/schema version | `eventVersion: 2` | Producer/consumer contract and schema policy |
| Producer application version | `I-302` or commit SHA | Build/deployment pipeline |
| Consumer application version | `O-110` | Build/deployment pipeline |
| Pact content/version identity | Contract interactions and matching rules | Pact Broker |
| SCC stub artifact version | `inventory-service:4.2.0:stubs` | Artifact repository |
| API/domain version | `v2` if published separately | API governance |

A newer producer build may still emit event v1; an older producer build may already support v2 behind a feature flag. Never infer schema versions from container image tags.

## 10. Build a Compatibility Matrix Before Rollout

Before choosing a strategy, construct a matrix across the producer and active consumer versions:

| Producer payload | Consumer `O-41` | Consumer `S-18` | Consumer `B-27` |
|---|---|---|---|
| Current V1 | PASS | PASS | PASS |
| V2 direct replacement | FAIL | FAIL | May PASS |
| Expanded V1 adding fields | Must verify unknown fields | Must verify | PASS under assumption |
| V1 + V2 in parallel | PASS if still receiving v1 | PASS if v1 topic kept intact | Needs deduplication |
| V2 via adapter | Not applicable | Not applicable | PASS if decoder supports it |

The matrix must rest on real tests, not visual inspection. Old consumers may have Jackson settings, Avro deserializers, or event-type switch logic that behaves differently from expectations.

Furthermore, test both **new producer → old consumer** and **old message → new consumer**. The two directions can produce different outcomes.

## 11. Consumer-Driven Pact Message Contracts

Pact allows each consumer to describe the message types and contents it needs to process. For example, Order Service requires v1 messages:

```json
{
  "eventType": "ReservationCreated",
  "eventVersion": 1,
  "reservationId": "res-801",
  "orderId": "ord-801",
  "quantity": 2
}
```

Shipping Service can have its own Pact requiring only `reservationId` and `sku`. There is no need to force every consumer onto a single contract when their needs differ.

On the consumer side, Pact message tests must pass sample messages through the application's real decoder/handler. If a test only parses manually written JSON outside Pact, the contract may fail to reflect real consumer needs.

On the provider side, provider verification must invoke real mapping/serialization code to produce messages and compare them against published consumer Pacts. Never return hardcoded JSON just to make the verifier pass.

### 11.1. Consumer Handler Test Example

```java
@Test
void handlesReservationCreatedV1() throws Exception {
    String pactMessage = """
        {
          "eventType": "ReservationCreated",
          "eventVersion": 1,
          "reservationId": "res-801",
          "orderId": "ord-801",
          "sku": "SKU-801",
          "quantity": 2
        }
        """;

    ReservationEventHandler handler =
        new ReservationEventHandler(objectMapper, projection);

    handler.handle(pactMessage);

    assertEquals("res-801",
        projection.reservationFor("ord-801"));
}
```

This illustrates handler logic; in a Pact consumer test, `pactMessage` should come from the Pact message interaction fixture using your chosen Pact JVM API. Tests must assert meaningful consumer side effects, not merely that the parser threw no exception.

### 11.2. Provider Verification for Multiple Consumers

Inventory Service must verify all supported Pacts:

- `OrderService O-41` may require v1.
- `ShippingService S-18` may require v1.
- `BillingService B-27` may require v2 or an expanded field set.

Provider CI should fetch Pacts using selectors covering `main` branch and deployed/released consumer versions per policy. When the producer alters payloads, a failing old consumer Pact is a signal to maintain compatibility or coordinate consumer upgrades before dropping the old contract.

## 12. How Pact Broker Helps Detect Old Consumers

Pact Broker links pacticipants, application versions, Pact contents, and provider verification results. To leverage this during event changes:

1. Every consumer has a stable pacticipant name.
2. Consumer CI publishes Pacts from immutable versions with branch metadata.
3. Provider CI selects Pacts of consumer `main` branches and deployed/released versions per policy.
4. Provider verification executes against real producer code.
5. Results are published under the provider application version.
6. Before deploying a new consumer or producer, run `can-i-deploy` with the exact version and environment.

Illustrative command:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production"
```

This command evaluates compatibility evidence known to the Broker for that version and environment. It does not check Kafka topics, partitions, retention, delivery, or schema registries unless those are tested separately.

**Never delete old Pacts just to make provider verification green.** If an old consumer version is still recorded as deployed/released and remains supported, its contract is still evidence that must be protected.

### 12.1. Missing Deployment Records Can Hide Old Consumers

If consumer `O-41` is still running in production yet pipelines failed to record its deployment, provider selectors relying on deployed versions may miss it. Maintain accurate deployment inventories. Pact Broker knows only what is published/recorded; it does not automatically discover every pod subscribing to a broker.

Therefore, combine the Broker with runtime inventory, consumer group observability, and owner confirmations when deprecating consumers.

## 13. Spring Cloud Contract and Event Payloads

Spring Cloud Contract can describe HTTP and messaging contracts using DSLs and corresponding integrations. For events, the provider team can manage contract sources, generate provider verification tests, and produce stub/message fixtures per configured workflow.

SCC fits when an organization prefers provider-owned contracts or generated tests/stubs from a contract DSL. When payloads change:

- Update contract sources per versioning strategy.
- Retain old contracts while old consumers still require support if needed.
- Generate and run provider tests for each message version.
- Test consumers using corresponding stubs/message fixtures.
- Manage artifact versions and provenance of contract revisions.

Pact and SCC do not share a single compatibility matrix automatically. If both are used, clearly establish where each contract lives, who owns it, and which pipeline supplies deploy-gate evidence. Never assume Pact Broker reads SCC contract sources or aggregates SCC results without dedicated integration.

## 14. Schema Registry and Compatibility Modes

If using Avro, Protobuf, or JSON Schema with a Schema Registry, check the actual subject/schema compatibility mode. Common modes mean roughly:

- **Backward:** new consumer/schema can read data written under the old schema, per registry/format rules.
- **Forward:** old consumer/schema can read data written under the new schema, per corresponding rules.
- **Full:** checks both directions as defined by the registry.
- **Transitive variants:** checks compatibility against multiple historical versions, not just the immediately preceding version.

Exact names and semantics depend on the registry, serializer, and schema format. For example, adding a field with a default may pass under one mode while renaming a field requires aliases/defaults or a different migration.

Schema Registry validates schema-level compatibility. It does not prove consumer code properly handles business meaning, side effects, ordering, or retries. Combine schema checks with Pact/SCC and integration tests.

### 14.1. Unregistered JSON Still Needs Version Policy

If sending free-form JSON over Kafka/RabbitMQ without a Schema Registry, producers and consumers still need schema governance:

- Event type and version are identified in the envelope.
- Required/optional fields are documented clearly.
- Null, absent, and default have agreed semantics.
- Consumers have policies for handling unknown fields/versions.
- Breaking changes have owners, reviews, and rollout plans.
- Contract tests are published and verified in CI.

Lacking a registry does not mean no schema exists; it merely means teams must govern the schema through other mechanisms.

## 15. Safe Rollout Using Expand-Contract

A common strategy when old consumers remain active:

```mermaid
flowchart TD
    A[Current: Producer v1, Consumers v1] --> B[Producer emits expanded payload, keeps v1 fields]
    B --> C[Deploy Consumers understanding both v1 and v2]
    C --> D[Observe adoption and old versions]
    D --> E{Any v1 consumer left?}
    E -->|Yes| D
    E -->|No, confirmed| F[Retire v1 fields/event as planned]
    F --> G[Verify v2 contracts and stabilize rollout]
```

Detailed sequence:

**Step 1 — Expand producer.** Add new fields or publish both representations while keeping enough of v1 for old consumers to work.

**Step 2 — Verify producer.** Provider contract tests must verify both still-supported old contracts and new contracts. If additive payloads break strict consumers, switch strategy to separate event types/topics or adapters.

**Step 3 — Upgrade consumers.** New consumers read both v1 and v2 during transition. They can deploy by group, tenant, or consumer group.

**Step 4 — Observe.** Use metrics, PII-scrubbed logs, consumer version inventories, broker subscriptions, and deployment records to confirm old consumers have stopped.

**Step 5 — Deprecate.** Announce the v1 retirement date, notify owners, and address consumers unable to upgrade.

**Step 6 — Remove.** Drop old fields/topics/schemas only after no supported consumers need them, old messages are drained or handled by upcasters, and rollback windows have closed.

Never shortcut observation just because the new consumer's `main` branch is green. Production runtime and message retention dictate when v1 can be retired.

## 16. Deploy Order: Consumer First or Producer First?

There is no single fixed order for every change. Choose based on intermediate compatibility during transition.

| Condition | Typically appropriate order |
|---|---|
| New consumer reads both v1 and v2; v1 producer does not emit v2 yet | Deploy consumer first, then producer |
| New producer keeps v1 fields and adds v2 fields; old consumer ignores unknown fields | Can deploy producer first, then consumer |
| Old consumer strictly rejects unknown fields | Do not emit expanded payloads on the same stream; use separate event type/topic version or upgrade consumer first |
| V2 needs a new field producer lacks | Deploy consumer with valid fallback/default first, then producer adds field |
| V2 changes semantics with no fallback | Requires new event type/version and explicit coordinated rollout |
| External consumers cannot upgrade on schedule | Keep v1 longer or provide a compatibility adapter |

The prerequisite is that **every intermediate state must be safe**. If the new producer emits v2 before new consumers finish deploying, old consumers must read it. If new consumers deploy ahead of the producer, they must handle remaining v1 messages.

## 17. Dual Publishing Must Protect Consistency

When publishing v1 and v2 in parallel, avoid constructing two independent events from two separate code paths:

```java
ReservationCreatedV1 v1 = mapper.toV1(domainEvent);
ReservationCreatedV2 v2 = mapper.toV2(domainEvent);

outbox.save(OutboxMessage.of(
    domainEvent.eventId(),
    "ReservationCreatedV1",
    serialize(v1)
));

outbox.save(OutboxMessage.of(
    domainEvent.eventId(),
    "ReservationCreatedV2",
    serialize(v2)
));
```

This is pseudocode; outbox implementation depends on the application. The idea is that both representations originate from the **same domain event and same transaction boundary**, avoiding cases where v1 publishes while v2 is lost or carries different data.

Consumers must handle duplicates if the same business event is emitted in both versions. Use the original event ID, idempotency key, or a processed-events table with appropriate uniqueness constraints.

Never rely on timestamps to infer two messages represent the same event; timestamps can collide or differ due to serialization. Identity must be designed explicitly.

## 18. Transactional Outbox, Retries, and Replay During Schema Transitions

In systems using a transactional outbox, payload changes can affect:

- Schema stored in the outbox table.
- Publishers reading old records and serializing at publish time.
- Retries of events that failed before rollout.
- Outbox records written by producer v1 yet published by publisher v2.
- Messages that entered the broker before consumers upgraded.
- DLQs holding old payloads replayed after v1 was dropped.

If the outbox stores serialized payload bytes, old records retain schema v1. If it stores domain data and serializes on publish, a new publisher might accidentally turn old events into v2. Decide the desired behavior and test it explicitly.

Replay must be treated as a first-class entry path. New consumers should handle schemas still within retention or have a replay conversion process. Never delete v1 support just because real-time traffic moved to v2 if DLQs/archives still hold v1 messages that may be replayed.

## 19. Testing Transition Phases

A reliable test suite spans multiple layers:

| Layer | Question | Tools/approach |
|---|---|---|
| Consumer message contract | Does the handler process v1/v2 messages the consumer declares? | Pact message tests, JUnit Jupiter |
| Producer verification | Does the producer emit valid payloads for each supported contract? | Pact provider verification or SCC generated tests |
| Schema compatibility | Does the registry accept the new schema under its mode? | Schema Registry compatibility check |
| Serialization integration | Do real serializers/deserializers exchange bytes/headers properly? | Kafka/RabbitMQ Testcontainers or broker tests |
| Stateful/idempotency | Do duplicates/replays/out-of-order messages avoid corrupt side effects? | Integration tests with isolated data |
| Deployment compatibility | Is the candidate version compatible with running versions? | Pact Broker `can-i-deploy` and deployment inventory |

A green Pact test does not prove topics, partitions, retries, retention, or DLQs. A green schema registry check does not prove consumer business logic. A green broker integration test does not replace verifying deployed consumer versions.

### 19.1. Test Matrix for v1/v2

With two payload versions and two consumer versions:

| Input message | Consumer v1 | Consumer v2 |
|---|---|---|
| Event v1 | PASS | PASS if decoder/upcaster exists |
| Event v2 | PASS only if compatible or adapter supports | PASS |
| Unsupported event version | Explicit reject/DLQ policy | Explicit reject/DLQ policy |
| Event v1 replayed from DLQ | PASS if v1 still in support window | PASS if upcaster supports |

Run tests on the application's real handler/decoder rather than building a simplified parser differing from production configuration.

## 20. Provider States and Test Data Must Be Isolated

Provider verification may require states such as "reservation has been created" or "SKU has sufficient stock." Data must be prepared per test and be reproducible.

Example fixture:

```java
@BeforeEach
void resetFixture() {
    reservationRepository.deleteAllForContractTests();
    inventoryRepository.replaceStock("SKU-801", 5);
}

@State("reservation res-801 exists")
void reservationExists() {
    reservationRepository.save(
        Reservation.reserved("res-801", "ord-801", "SKU-801", 2)
    );
}
```

This is illustrative; repository names and state bindings belong to your project. Never run provider contract tests against a production database or use real tenants. Parallel tests need separate data namespaces so one test does not overwrite another test's state.

When verifying v1 and v2, fixtures may need the same domain state with two different serializers/mappings. Avoid writing separate fixtures that fabricate different business data, because then tests no longer compare two representations of the same commitment.

## 21. Observing Consumer Adoption Before Dropping v1

Pact Broker provides versioned contract evidence and deployment metadata when pipelines publish/record consistently. Yet the Broker does not discover every Kafka consumer group automatically. Combine multiple sources:

- Pact Broker: consumer versions, Pact contents, verification, and deployment records.
- Kubernetes/runtime inventory: running pod/build versions.
- Kafka/RabbitMQ metrics: consumer groups, subscriptions, lag, and routing.
- Application telemetry: processed event types/versions, aggregated without sensitive data.
- DLQ/archive inventory: schema versions still present and eligible for replay.
- Owner confirmation: external applications or separately deployed consumers.

A consumer showing zero traffic for a few days may not have stopped using the event; it might run on a batch schedule or receive rare events. Understand the business cadence before declaring v1 unused.

### 21.1. Do Not Substitute Telemetry for Contracts

Telemetry shows observed behavior; contracts describe commitments to uphold. A consumer might not read a field in sampled traffic while code still depends on that field in a rare branch. Before removing a field, confirm both contracts/tests and owners, not just log searches.

## 22. Rollback After Producer Emits New Payloads

Rolling back producer code does not recall already-published messages. If `I-302` published v2 events and then rolled back to `I-298` emitting v1, consumers may receive interleaved v2 and v1 events.

Before rolling back, check:

- Do current consumer versions handle both payloads?
- Are v2 messages still sitting in topics/queues, outboxes, or DLQs?
- Can the old producer read/write the current database schema?
- Do event IDs/sequences preserve ordering/idempotency?
- Should the consumer v2 adapter be retained even after producer rollback?
- Would rolling forward a hotfix be safer than rolling back?

Do not remove the v2 decoder from consumers immediately when the producer reverts to v1; already-emitted v2 messages may still be delivered or replayed. Drop v2 support only after retention/replay windows and operational metrics are reviewed.

## 23. CI/CD Gate for Event Evolution

A pipeline can be organized as follows:

```mermaid
flowchart TD
    A[Consumer updates handler/contract] --> B[Run Pact message consumer tests]
    B --> C[Publish Pact with consumer version]
    C --> D[Provider CI selects relevant old + new Pacts]
    D --> E[Verify producer serializer/message]
    E --> F[Schema compatibility checks]
    F --> G[Broker integration and replay tests]
    G --> H[Publish verification results]
    H --> I[can-i-deploy for target version]
    I --> J[Deploy per rollout plan]
    J --> K[Record deployment and monitor adoption]
    K --> L[Deprecate old payload when eligible]
```

Gates play distinct roles:

- Consumer tests protect how consumers process messages.
- Provider verification protects payloads producers generate.
- Schema checks protect format/registry rules.
- Integration tests protect broker mappings and delivery paths.
- `can-i-deploy` evaluates compatibility evidence between known application versions.
- Runtime monitoring confirms adoption after rollout.

Never drop old Pacts from provider selectors just to turn builds green while old consumers stay deployed. Never publish PASS verification using hardcoded JSON or stubs instead of real producer implementations.

## 24. When to Keep v1, Create v2, or Use Adapters?

| Condition | Typically appropriate option |
|---|---|
| Only adding optional fields, old consumers tolerant | Additive change, keep v1-compatible payload |
| Renaming a few fields, old consumers still active | Dual fields during deprecation period |
| Major restructuring, many fields relocated | New event/schema version or adapter |
| Event semantics changed | New event type; do not reuse old name with new meaning |
| Old consumers cannot upgrade soon | Keep v1 or publish in parallel |
| Years of historical messages need replay | Consumer upcaster or versioned decoder |
| Need to isolate consumers by rollout capability | Separate topic/event version with routing policy |
| Cannot safely maintain two representations | Coordinated release train roll-forward, not abrupt swap |

The chosen option should minimize intermediate states and make clear when v1 support can end. Never maintain dual payloads indefinitely without an owner, deadline, and deprecation criteria.

## 25. Common Payload Evolution Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Renaming a field and dropping the old one immediately | Old consumers fail parsing | Dual fields or new event version |
| Checking only the consumer `main` branch | Misses old consumers in production | Consider deployed/released versions |
| Assuming unknown fields are always ignored | Strict deserializers may fail | Test real consumer configurations |
| Adding fields while changing old field semantics | Parses successfully yet breaks business logic | Contracts describe values/units/semantics |
| Versioning only the Java DTO | Envelope/message lacks needed version info | Agree on event/schema version conventions |
| Deploying producer v2 before consumers support it | Old consumers receive unreadable payloads | Roll out via compatible intermediate states |
| Removing v1 after real-time traffic drops | DLQ/replay still contains v1 messages | Consider retention and replay windows |
| Dual publishing without idempotency | Consumers process the same business event twice | Use event IDs and deduplication |
| Testing only self-crafted JSON fixtures | Does not protect real Pact/producer | Consumer Pacts and provider verification |
| Treating schema registry as end-to-end proof | Misses business logic and delivery | Add handler/broker integration tests |
| Rolling back producer and deleting v2 decoder | Already-emitted v2 messages fail on replay | Keep decoders per retention/support policy |
| Deleting old Pacts to clear mismatches | Hides still-supported consumers | Retire contracts only after deployment/owner confirmation |
| Failing to record deployments | Broker selectors miss running versions | Update deployment inventories accurately |

## 26. Hands-On Exercise: Migrating ReservationCreated from v1 to v2

Suppose producer Inventory Service wants to change:

```text
v1:
  reservationId
  orderId
  sku
  quantity

v2:
  reservation.id
  reservation.orderId
  reservation.productCode
  reservation.reservedUnits
  occurredAt
```

Production currently runs `OrderService O-41` and `ShippingService S-18` reading only v1; `BillingService B-27` supports both.

**Step 1 — Inventory contracts.** Collect Pact/message contracts and deployment versions of all three consumers. Check whether any consumers exist outside the Broker.

**Step 2 — Pick a strategy.** Because `O-41` and `S-18` still use v1, do not swap payloads directly. Choose additive/dual-field if consumers are tolerant; otherwise emit a separate v2 event or use adapters.

**Step 3 — Consumer readiness.** Update consumers to read v1/v2, testing both new and old messages using appropriate Pact or integration fixtures.

**Step 4 — Producer compatibility.** Update producer mappings to emit the proper representations. Provider verification must continue PASSing for supported v1 Pacts and accepted v2 Pacts.

**Step 5 — Rollout.** Deploy consumer adapters first or follow a sequence proving all intermediate states are safe. Then enable producer v2 via configuration/feature flag or controlled rollout.

**Step 6 — Observe.** Monitor processed event versions, consumer versions, DLQs, lag, and parse errors. Confirm `O-41`/`S-18` upgraded or stopped running.

**Step 7 — Deprecate.** Announce the v1 sunset date, check retention/replay, and obtain owner confirmation.

**Step 8 — Remove.** Once eligible, stop emitting v1 fields/events, update contract versions, and retain historical decoders if old messages may still replay.

The expected outcome is not merely all tests passing on a new branch, but that **every running version and every supported message has a deterministic processing path**.

## 27. Checklist Before Changing Event Payloads

- [ ] Identified producer, event type, schema version, and owner.
- [ ] Listed all deployed/released consumer versions.
- [ ] Checked consumer groups, batch consumers, and external subscribers.
- [ ] Identified old messages still in retention, outboxes, archives, or DLQs.
- [ ] Classified changes as additive, structurally breaking, or semantically breaking.
- [ ] Evaluated new producer → old consumer compatibility.
- [ ] Evaluated old message → new consumer compatibility.
- [ ] Chose keeping old fields, dual payload, new event version, or adapter/upcaster.
- [ ] Consumer Pact message tests run through the real handler/decoder.
- [ ] Provider verification uses real producer/serializer code.
- [ ] Pact Broker selectors cover still-supported consumer versions.
- [ ] Deployment records accurately reflect running versions.
- [ ] Schema Registry compatibility mode checked if used.
- [ ] Serialization/deserialization and broker headers verified at the integration layer.
- [ ] Dual publishing has clear event identity and idempotency.
- [ ] Ordering, retries, DLQs, and replay have appropriate tests.
- [ ] Provider states and test data are isolated and reproducible.
- [ ] CI attaches contract results to immutable application versions.
- [ ] `can-i-deploy` executed for target version and environment.
- [ ] Rollback/roll-forward plan and database/outbox compatibility prepared.
- [ ] Telemetry/owner confirmation collected before deprecating v1.
- [ ] Old contracts or decoders are not deleted while old consumers/messages remain supported.
- [ ] Clear deadline and criteria exist to conclude the transition phase.

**Conclusion:** When old consumer versions remain active, producers cannot change event payloads simply by editing a DTO and deploying immediately. Inventory consumers and historical messages, choose an additive/dual-field/event-version/upcaster strategy, roll out through compatible intermediate states, and verify each consumer/provider version with contract tests. Pact Broker helps track contracts and evidence across application versions; Schema Registry guards schema-level compatibility; broker integration and telemetry verify real-world delivery and adoption. Retire old payloads only after old consumers leave support, old messages no longer require handling (or have a conversion path), and that decision is verified within the rollout process.
