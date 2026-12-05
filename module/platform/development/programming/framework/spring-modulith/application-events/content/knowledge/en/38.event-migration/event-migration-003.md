# Converting Events Between Versions

When application events are consumed by multiple modules or external systems, their structure and meaning become a contract that must be maintained across multiple deployments. Changing business requirements can leave a V1 payload lacking fields, change a field's type, or require a more accurate expression of prior semantics. Converting events between versions is the process of moving publishers and consumers from an old contract to a new one without losing events, processing duplicates, or causing running versions to misinterpret data.

In Spring Modulith, application events can be used internally within the application and externalized to a broker. During migration, consider internal listeners, the Event Publication Registry, serializers, integration adapters, external consumers, and old messages still sitting in the broker.

## 1. Why must events be converted?

An event contract typically outlives any single deployment. Consumers may deploy later than publishers; messages may sit in brokers or retry topics for hours; incomplete publications may be recovered after an application restart. Therefore, changing an event requires a transition period.

For example, V1 only publishes the order ID and confirmation timestamp:

~~~java
public record OrderConfirmedV1(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt) {
}
~~~

Later, consumers need the sales channel and aggregate version to update read models in the right order. V2 can add those two fields:

~~~java
public record OrderConfirmedV2(
        UUID eventId,
        UUID orderId,
        Instant confirmedAt,
        String salesChannel,
        long aggregateVersion) {
}
~~~

A consumer that only understands V1 will not automatically know how to handle V2. Migration must give consumers time to upgrade and define how existing V1 messages are handled.

## 2. Defining version boundaries

Before converting, distinguish the different kinds of versions:

| Type | Meaning |
| --- | --- |
| Event contract version | The business contract version received by consumers, e.g., `OrderConfirmedV2` |
| Schema version | The data structure used to serialize/deserialize the payload |
| Aggregate version | The change sequence of an order, e.g., `aggregateVersion=42` |
| Application version | The deployed software release version |

Migrating an event contract is not synonymous with bumping the application version. A new application release may continue emitting V1; a new consumer may support both V1 and V2. Nor should aggregate version stand in for event contract version: V2 does not mean the second business mutation of an entity.

Identify clearly what is changing: event name, fields, data types, measurement units, nullability, business rules, or interpretation. Semantic changes can break compatibility even when JSON still parses.

## 3. Assessing compatibility

Not every change requires creating a new event type. Assess impact across all supported consumers:

| Change | Typical impact | Migration direction |
| --- | --- | --- |
| Add optional field with clear default | Old consumers can usually ignore it | May keep version if schema policy allows |
| Add required field unknown to old consumers | Old consumers may fail to process properly | Create new version or transition phase with valid defaults |
| Change field type or nested structure | May fail deserialization | Create new version with explicit conversion |
| Change field unit or meaning | Payload still reads, but business results are wrong | Create new version or new field with distinct semantics |
| Remove a field still in use | Old consumers may fail or lose data | Remove only after consumers have migrated |
| Change business rules | Consumers may misinterpret even if schema is unchanged | Publish new contract/event type if semantics differ |

Backward compatibility means new consumers can still read old data. Forward compatibility means old consumers can safely ignore or handle new data. Both properties depend on serializers, schema policies, and how consumers are implemented; they cannot be assumed merely from adding a field.

## 4. Using adapters to isolate versions

A maintainable way to organize code is converting each wire version into a canonical internal model. Business logic works solely with the internal model; adapters are responsible for reading V1 and V2 and mapping them.

~~~java
record ConfirmedOrder(
        UUID businessEventId,
        UUID orderId,
        Instant confirmedAt,
        String salesChannel,
        long aggregateVersion) {
}

final class OrderEventMapper {

    ConfirmedOrder toCanonical(OrderConfirmedV1 event) {
        return new ConfirmedOrder(
                event.eventId(),
                event.orderId(),
                event.confirmedAt(),
                "UNKNOWN",
                0);
    }

    ConfirmedOrder toCanonical(OrderConfirmedV2 event) {
        return new ConfirmedOrder(
                event.eventId(),
                event.orderId(),
                event.confirmedAt(),
                event.salesChannel(),
                event.aggregateVersion());
    }
}
~~~

`UNKNOWN` and version `0` merely illustrate conversion. In real business logic, use defaults only when meaningful and safe for decisions. If new fields cannot be inferred from V1, consumers must explicitly represent missing information, look up an authoritative source, or reject processing under an observable workflow.

Adapters prevent handlers from scattering `if (version == 1)` conditionals throughout business logic. When V1 reaches end of life, the V1 adapter can be removed without changing the canonical handler logic.

## 5. Expand-and-contract strategy

Expand-and-contract is a multi-phase rollout approach so publishers and consumers do not need to upgrade simultaneously.

~~~mermaid
flowchart TD
    A[1. Publish V2 contract] --> B[2. Upgrade consumers for V1 and V2]
    B --> C[3. Emit V2 or dual-publish]
    C --> D[4. Monitor consumers and backlog]
    D --> E[5. Migrate all consumers to V2]
    E --> F[6. Stop emitting V1]
    F --> G[7. Wait for replay/retention window]
    G --> H[8. Remove V1 handlers and schema]
~~~

**Expand phase:** introduce V2 and update consumers to accept both V1 and V2. Publishers retain the ability to emit V1. Deploy new consumers first so no V2 message reaches a consumer that does not understand it.

**Transition phase:** publishers start emitting V2. Depending on requirements, publishers can emit only V2 once all consumers are ready, or dual-publish briefly. Monitor deserialization errors, message counts by version, and consumer status.

**Contract phase:** stop emitting V1 once required consumers have migrated and existing V1 backlogs have been processed. Only after retention, retry, and replay windows expire should you remove V1 handlers, old schemas, and obsolete conversion code.

Do not delete V1 immediately after V2 succeeds in a test environment. Old messages may still reside in brokers, DLTs, backups, or the Event Publication Registry.

## 6. Dual-publishing when a compatibility period is needed

Dual-publishing means a publisher emits both V1 and V2 for the same business change. This helps when some consumers cannot migrate at the same time, though it produces two messages representing the same fact.

For example, a use case can emit two representations from the same business data:

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findRequired(orderId);
    order.confirm();

    UUID businessEventId = UUID.randomUUID();
    Instant confirmedAt = clock.instant();

    events.publishEvent(new OrderConfirmedV1(
            businessEventId, order.id(), confirmedAt));

    events.publishEvent(new OrderConfirmedV2(
            businessEventId, order.id(), confirmedAt,
            order.salesChannel(), order.version()));
}
~~~

This example assumes both events are published in the same transaction with publication persistence properly configured. If V1 and V2 are externalized independently, ensure both publications are recorded within the same transaction/outbox boundary to avoid sending only one version.

When dual-publishing:

- Use a stable `businessEventId` to link the two representations of the same business event.
- If distinct message identifiers are needed, use an additional `messageId`; do not confuse message ID with business event ID.
- Define which consumers receive V1 and which receive V2.
- Prevent consumers from treating both versions as two independent business changes.
- Set an end date for dual-publishing and measure V1 adoption decline.

Dual-publishing is not the default choice. It increases traffic, tracked publications, and the risk of duplicate side effects. If all consumers can upgrade before the publisher switches, emitting only V2 after the expand phase is usually simpler.

## 7. Consumers supporting multiple versions concurrently

In Spring Modulith, a listener can accept different event types and map them to the same service:

~~~java
@Component
class OrderProjectionListener {

    private final OrderEventMapper mapper;
    private final OrderProjectionService projection;

    OrderProjectionListener(
            OrderEventMapper mapper,
            OrderProjectionService projection) {
        this.mapper = mapper;
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderConfirmedV1 event) {
        projection.apply(mapper.toCanonical(event));
    }

    @ApplicationModuleListener
    void on(OrderConfirmedV2 event) {
        projection.apply(mapper.toCanonical(event));
    }
}
~~~

This is an internal listener example; import `ApplicationModuleListener`, `Component`, and the corresponding event/service types in your application. For external consumers, the same idea is implemented in the message deserializer/router: read the type identifier, select the matching DTO, and convert it to the internal model.

Consumers must reject unsupported versions observably, such as logging a schema error and routing the message to quarantine/DLT per policy. Do not deserialize an unknown payload to `Object` and guess its type via string matching or unsafe casting.

## 8. Upcasting and converting old messages

Upcasting converts old events into the structure understood by current code, typically during replay or when reading stored event data. An upcaster should be deterministic: the same V1 payload always produces the same canonical output, calls no external dependencies, and produces no side effects.

The flow can look like:

~~~mermaid
flowchart LR
    A[Stored V1 payload] --> B[Deserialize V1]
    B --> C[Upcaster / mapper]
    C --> D[Canonical event]
    D --> E[Current projection handler]
~~~

Upcasting is appropriate when:

- Historical events must be replayed with new code.
- Legacy compatibility logic should be centralized at a single boundary.
- All fields required by the current model can be converted from V1 data.

If V1 lacks fields that cannot be inferred, the upcaster must not fabricate values. It can keep the field in an unknown state, look up an authoritative source, or flag it for manual resolution according to business rules.

Retain original historical payloads if required for audit. Upcasters produce a new representation for processing without necessarily overwriting old events. With the Event Publication Registry, distinguish incomplete publications requiring deserialization for retry from long-term event history; the registry is not a general event store by default.

## 9. Handling old publications in Spring Modulith

The Event Publication Registry tracks publications to listeners. If the application persists publications durably, incomplete events may need to be deserialized after the code moves to a new version.

During migration:

- Keep V1 classes and necessary serializers while incomplete V1 publications may still exist.
- Do not rename or delete V1 types while the registry might still need to read old payloads.
- Define how consumers/listeners process V1 publications once internal logic has changed.
- Monitor incomplete publications by listener and publication age.
- Clean up completed publications only per retention policy; do not treat the registry as full history storage for long-term replay.

If stored publication data must be converted, execute a controlled migration with backups and a rollback path. Do not directly alter internal registry persistence tables unless a migration mechanism supported by your adapter exists.

## 10. Externalization and brokers during migration

When events are externalized, migration introduces additional factors:

- Wire types/headers must tell consumers whether a message is V1 or V2.
- Serializers and schema registries must support the corresponding schemas.
- Topics, routing keys, and partition keys must preserve compatibility rules.
- Retry topics and DLTs may still contain V1 messages after publishers start emitting V2.
- Consumers must retain V1 readability at least as long as old messages can be replayed.

`@Externalized` in Spring Modulith marks an event for externalization and provides a logical target to the adapter. It does not define a versioning strategy, schema registry integration, or separate topics for V1/V2. Check your adapter and integration configuration to ensure type information travels with messages according to your chosen contract.

Do not switch topics solely for an event version change unless routing or operational needs require it. One topic can carry multiple event types/versions if consumers distinguish types; if splitting topics, plan subscription migration and old backlog draining.

## 11. Ordering, idempotency, and duplicate side effects

Migration can cause an aggregate to emit both V1 and V2, or old and new messages to coexist in a broker. Consumers must distinguish:

- `businessEventId`: identifies the business fact, used to recognize V1/V2 representations of the same event.
- `messageId`: identifies a specific transport message if needed.
- `aggregateVersion`: change ordering of the aggregate.
- `eventType/version`: payload contract to deserialize.

Projections can store `lastAppliedAggregateVersion` and apply only events matching the next expected version. For delta events, wait or refetch data if a gap appears; for full snapshot events, apply the newest snapshot by version.

Idempotency must live where side effects occur. Recording event IDs in a consumer database prevents duplicate database updates, but does not automatically stop an external API from creating two shipping labels if the server processed a request whose response was lost. For remote side effects, use an idempotency key understood by the target system or check current state before resending.

## 12. Rollback and handling migration failures

Rolling back an event contract is not as simple as redeploying the old binary. Once the publisher has emitted V2, V2 messages may already sit in the broker or have been processed by consumers.

Before migrating, determine:

- Whether old consumers can read V2.
- Whether the publisher can revert to V1 without losing new data.
- Whether V1 can express information that exists only in V2.
- Whether already-emitted V2 messages can still be processed by new consumers or must be held.
- Which V1/V2 publications are pending in the registry.

If V2 carries data that V1 cannot represent, rolling the publisher back to V1 may lose information. In that case, a safer option may be keeping the V2 publisher, shipping a forward fix for consumers, or pausing message processing in a controlled manner. Do not convert backward by dropping fields without assessing business impact.

With dual-publishing, you can stop emitting V2 if V1 consumers remain active and V1 still carries sufficient data. However, handle V2 messages already sent or received; never delete existing messages just to return to a pre-migration state.

## 13. Practical migration plan

An ordered rollout checklist:

1. **Inventory:** list publishers, consumers, event types, destinations, schemas, retry/DLT, and retention.
2. **Contract design:** define V2, new fields, semantics, defaults, type identifiers, and compatibility rules.
3. **Consumer expand:** deploy V1/V2 handlers or adapters/upcasters before the publisher emits V2.
4. **Test fixtures:** prepare sanitized V1/V2 sample payloads and contract tests for each consumer.
5. **Publisher rollout:** emit V2; dual-publish only if needed, with a shared business event ID and proper transaction boundaries.
6. **Observe:** track message counts, parse errors, consumer lag, pending publications, retries, and DLT by version.
7. **Drain old messages:** process backlogs, V1 retry topics, and DLTs; confirm no consumer still depends on V1.
8. **Stop V1:** stop dual-publishing or stop emitting V1 once migration criteria are satisfied.
9. **Retention window:** keep V1 code/schemas long enough for pending publications, broker retention, replay, and backups.
10. **Contract:** remove V1 handlers/upcasters and obsolete schemas when no data or consumer requires them.

Migrations need owners for the publisher and each consumer, a cutover window, success criteria, and a fallback plan if any consumer is not ready.

## 14. Testing conversion between versions

Tests must prove publisher and consumer compatibility across every phase:

- New consumers deserialize and process old V1 payloads.
- New consumers deserialize and process V2 payloads accurately.
- Publishers do not emit V2 before required consumers support it.
- Dual-publishing produces two representations but only one business side effect.
- Upcasters convert V1 to the canonical model deterministically.
- Old events in retry topics/DLTs can be processed after the new deployment.
- Pending V1 publications in the registry still deserialize and resubmit.
- Aggregate ordering is preserved when V1 and V2 coexist.
- Publisher rollback does not drop data exclusive to V2.
- Unsupported versions are logged and routed through an explicit error workflow.

Prioritize contract tests using realistic sample payloads for each version and integration tests across the actual serializers/adapters in use. Mapper unit tests alone do not prove wire types, headers, or broker converters are configured properly.

## 15. Observing the migration

Dashboards and logs must distinguish versions throughout the transition period:

| Metric | Purpose |
| --- | --- |
| Published count by event type/version | Know whether publishers emit V1 or V2 |
| Consumer success/failure by version | Identify consumers not yet supporting the new version |
| Deserialization/schema errors | Detect contract or serializer failures |
| Pending publications by event type | Spot incomplete old publications |
| Retry/DLT count by version | Monitor lingering legacy messages |
| Consumer lag by destination | Determine whether consumers are keeping up with backlogs |

Event type/version are bounded-cardinality tags. Do not use event IDs, order IDs, or correlation IDs as metric labels; use structured logs and traces to locate individual messages. End V1 only when metrics and consumer inventories both confirm no remaining usage.

## 16. Mistakes to avoid

- Renaming classes without checking wire types and serializers.
- Confusing event contract version with aggregate version or application version.
- Deploying a V2 publisher before consumers are ready.
- Dual-publishing without a shared business event ID and idempotency.
- Deleting V1 handlers while brokers, DLTs, or the registry still hold old messages.
- Assuming a schema registry automatically resolves semantic business changes.
- Using fabricated defaults when V1 lacks data required by V2.
- Treating the Event Publication Registry as an infinite-history event store.
- Rolling a publisher back to V1 even after V2 emitted data V1 cannot represent.
- Ignoring ordering and duplicate side effects during replay.

## Conclusion

Converting events between versions requires coordinated planning across publishers, consumers, serializers, brokers, and stored data. Use expand-and-contract so consumers understand V2 before publishers switch; use adapters/upcasters to isolate V1; dual-publish only with clear justification and guaranteed idempotency. With Spring Modulith, preserve the ability to deserialize old publications during retry/recovery while monitoring externalization and consumers separately. Remove V1 only after backlogs, retention, and replay windows are resolved so migration neither loses events nor triggers duplicate side effects.
