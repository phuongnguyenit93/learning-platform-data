# Headers and metadata

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events help Spring Modulith modules communicate through business events, reducing direct coupling and protecting module boundaries. When an event is persisted, serialized, or sent through an integration adapter, the system needs to carry information to identify the event, interpret the payload, and link it to the workflow that originated it.

**Payload** contains the business data of the event. **Metadata** describes the event and its processing context. When transmitted over a message transport, part of the metadata may be represented as **headers**. Distinguishing these three concepts makes events easier to serialize, easier to keep compatible across versions, and easier to investigate when errors occur.

## 1. Payload, metadata, and headers

Suppose the Order module publishes an OrderConfirmed event when an order is confirmed. The payload might contain orderId, total amount, and confirmation time. Metadata might contain eventId, event type, schema version, correlationId, and causationId. When sending the message through a broker, the adapter can place those metadata values into message headers.

| Component | Question answered | Example |
| --- | --- | --- |
| Payload | What business data does the event carry? | orderId, amount, currency |
| Metadata | Which event is this, which version is it, and which workflow does it belong to? | eventId, eventType, schemaVersion, correlationId |
| Header | Where does the transport carry control or descriptive message information? | content-type, event-type, correlation-id |

Metadata is a semantic concept; a header is one way to represent metadata in a message transport. Metadata can also reside inside a JSON envelope alongside the payload. Not every Spring application event automatically carries a shared header map.

## 2. Internal application events do not automatically have a header map

Spring lets a publisher emit an object through ApplicationEventPublisher. If the event is a Java record, the record fields are the data listeners receive. Spring does not automatically turn every field into a message header.

Example:

~~~java
public record OrderConfirmed(
    UUID orderId,
    BigDecimal total,
    Instant confirmedAt
) {}
~~~

~~~java
@Service
@RequiredArgsConstructor
class OrderService {

    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId, BigDecimal total) {
        // Update the order within the current transaction.
        events.publishEvent(
            new OrderConfirmed(orderId, total, Instant.now())
        );
    }
}
~~~

The listener receives the exact event object:

~~~java
@Component
class OrderAuditListener {

    @EventListener
    void on(OrderConfirmed event) {
        // Read event.orderId(), event.total(), and event.confirmedAt().
    }
}
~~~

In this model, the record fields are the payload. If the listener needs eventId or correlationId, the application must include those values in an event/envelope structure or supply them through an explicitly designed context mechanism. Do not assume Spring automatically attaches Kafka or Spring Messaging headers to a plain record.

## 3. Commonly needed metadata

Metadata should be small, stable, and serve a clear purpose. Common fields include:

| Field | Purpose | Design rule |
| --- | --- | --- |
| eventId | Identifies a specific event occurrence. | Unique and unchanged across retries of the same event. |
| eventType | Indicates payload meaning and kind. | Use a stable logical name; avoid relying on Java class names. |
| schemaVersion | Identifies the payload structure in use. | Increment when contract changes need to be distinguished. |
| occurredAt | Time the event occurred in business terms. | Use Instant or UTC time with an explicit timezone. |
| publishedAt | Time the message was sent to the transport. | Distinguish from occurredAt; retries can change send time. |
| correlationId | Links multiple operations within one business flow. | Keep consistent across steps of the workflow. |
| causationId | Points to the command or event that directly caused the current event. | Used to construct cause-and-effect chains. |
| contentType | Describes payload format. | E.g. application/json; must align with the serializer. |
| trace context | Connects traces across components. | Propagate only per the chosen tracing standard and policy. |

Not every event needs all the fields above. Choose the minimal metadata set sufficient to support routing, compatibility, deduplication, and observability. If a value is not used for decisions, validation, correlation, or investigation, consider omitting it.

eventId and correlationId solve two distinct problems. eventId identifies one concrete event; correlationId links multiple events and commands within the same workflow. A saga can have many eventIds yet share one correlationId. causationId identifies the direct cause, enabling event-chain tracing without guessing from timestamps.

## 4. Designing an event envelope

When an event must cross multiple boundaries or be stored as JSON, an envelope separating metadata from payload makes the contract easier to read:

~~~java
public record EventMetadata(
    String eventId,
    String eventType,
    int schemaVersion,
    Instant occurredAt,
    String correlationId,
    String causationId,
    String contentType
) {}

public record EventEnvelope<T>(
    EventMetadata metadata,
    T payload
) {}
~~~

An illustrative message in JSON form:

~~~json
{
  "metadata": {
    "eventId": "9a2b1a5e-43a8-4d2e-9c51-0e8a12c1a100",
    "eventType": "sales.order-confirmed",
    "schemaVersion": 1,
    "occurredAt": "2026-11-25T12:30:00Z",
    "correlationId": "checkout-8d3c",
    "causationId": "confirm-order-91f2",
    "contentType": "application/json"
  },
  "payload": {
    "orderId": "ORD-2026-0042",
    "total": 1250000,
    "currency": "VND"
  }
}
~~~

An envelope does not have to be a specific framework type. The application can use a record, a DTO class, or a structure created by an integration adapter. What matters is that consumers know clearly where metadata lives, which schema governs the payload, and which fields are required.

Do not place entire domain objects or JPA entities inside an envelope. Entities can contain lazy relationships, internal state, sensitive data, or implementation-specific details. Create event DTOs with stable structures containing only the data consumers need.

## 5. Representing metadata as Spring Message headers

In flows using Spring Messaging, a message has a payload and MessageHeaders. MessageBuilder lets you construct a message and attach metadata as headers:

~~~java
Message<OrderConfirmedPayload> message = MessageBuilder
    .withPayload(payload)
    .setHeader("event-type", "sales.order-confirmed")
    .setHeader("schema-version", "1")
    .setHeader("event-id", eventId.toString())
    .setHeader("correlation-id", correlationId)
    .setHeader("causation-id", causationId)
    .setHeader("content-type", "application/json")
    .build();
~~~

This is an example of building a Spring Message; it does not mean ApplicationEventPublisher automatically turns an event object into a message with headers or sends it to a broker. The adapter or integration flow is responsible for sending the message, serializing the payload, and mapping headers to formats supported by the transport.

Message headers are designed to be read-only once constructed; build a new message when metadata needs changes. When passing through a broker, some transports only support primitive header types or byte arrays. For cross-language compatibility, standardize header names, casing rules, value types, and encoding. String values are usually easier to exchange than arbitrary Java objects.

Do not overwrite headers reserved for frameworks or adapters. Maintain a clear namespace for application-owned headers, such as event-type, schema-version, and correlation-id, and document naming rules.

## 6. How headers assist processing and observability

Headers help adapters and consumers recognize the event kind, select a serializer, link traces, or verify versions before decoding the payload. Metadata also enables consistent logging and message lookup during investigations.

For example, when a consumer receives a message, the processing sequence might be:

1. Read event-type and schema-version.
2. Check whether content-type is among supported formats.
3. Select the decoder matching the event type and schema version.
4. Decode the payload into an event DTO.
5. Use event-id for deduplication and correlation-id for log/trace tagging.
6. Pass the event to the business handler after verifying required data.

Do not use headers to replace payload validation. A message with a valid event-type can still contain a malformed orderId or a negative amount. Consumers must validate business data before performing side effects.

Timestamps help with sorting and investigation, yet do not always guarantee causal order. Clocks between machines can skew and messages can arrive late. If business logic requires strict ordering, use per-aggregate sequence/version numbers or an appropriate partitioning key; never infer order solely from occurredAt.

## 7. Distinguishing event metadata from Publication Registry metadata

The Spring Modulith Event Publication Registry tracks event delivery to each transactional listener. The registry stores publication status, publication/completion timestamps, and listener information needed by the application to find incomplete publications and recover them when appropriate.

This is operational metadata for the event delivery process. It differs from business metadata such as eventId, eventType, schemaVersion, correlationId, or causationId. Do not expose completed status, registry table names, or internal retry details inside the business payload for consumers to treat as a contract.

A single event can have multiple publication records, each corresponding to a tracked listener. Listener A's record completing does not mean Listener B has completed. Registry metadata serves delivery tracking; event metadata serves identification, interpretation, and event correlation. Both layers can coexist while keeping their responsibilities distinct.

## 8. Headers and metadata when externalizing events

When an internal event is forwarded to a broker or external system, the externalization adapter must decide which metadata goes into the payload envelope and which metadata maps to transport headers. Not every internal header is automatically carried across the integration boundary.

A mapping policy should specify:

- Whether event type and schema version are placed in headers so consumers can pick a decoder.
- Whether eventId, correlationId, and causationId are transmitted as headers, in the envelope, or both under a consistent rule.
- How content type and encoding are declared.
- Which headers are allowed across the boundary and which must be stripped.
- How values that might contain personal data or secrets are handled.

With Spring Modulith event externalization, annotations and adapters configure sending events outward; exact mapping details depend on the chosen integration and library version. Verify the actual contract of the adapter in use and write integration tests for emitted messages. Do not assume all metadata on an event object automatically becomes broker headers.

Destination, partition key, and routing key are transport routing details. They can be represented via headers or broker-specific properties, yet they are not synonymous with eventType or correlationId. Keep each field's meaning separate so consumers never mistake correlation metadata for a partition key or vice versa.

## 9. Schema compatibility and header changes

Events can outlive a single application deployment: incomplete publications may be recovered after a restart, brokers may hold messages in backlogs, and consumers may upgrade slower than publishers. Therefore, schema versions and header rules must be managed as contracts.

When adding an optional payload field, old consumers can ignore unknown fields if the serializer and configuration permit it. When changing data types, changing field semantics, or removing required fields, assess compatibility before deployment. Multiple schema versions can be supported during a transition period, or a new event type/version can be published.

Do not use full Java class names as public event types. Renaming a package or refactoring a class then alters the contract unintentionally. Use stable logical names like sales.order-confirmed and manage schemaVersion separately.

Headers also require evolution rules. Consumers should ignore unknown optional headers if permitted by contract; required headers like event-type or schema-version must be validated. Never reuse old header names with new meanings. Document data types, required flags, and default values in contract documentation.

## 10. Security and sensitive data

Headers frequently appear in logs, broker consoles, tracing, and observability tools. Never put access tokens, passwords, session cookies, secret keys, or full personal information into headers. Headers are not a place to store confidential data.

Transmit only truly necessary identifiers or classification details. If a consumer needs personal data, consider passing an identifier to fetch via an authenticated API rather than copying sensitive data into every message. When tenantId or userId is present, consumers must still verify access permissions and validity; never trust header values as authentication proof.

The list of headers permitted across the integration boundary should be an allowlist. Strip internal headers containing infrastructure details, credentials, or data not intended for external consumers. Audit header logging to avoid data leaks.

## 11. Testing serialization and metadata

Tests must verify not only that payloads deserialize, but also that metadata is preserved or mapped accurately per contract. Scenarios to cover:

| Scenario | What to verify |
| --- | --- |
| Serialize then deserialize | Payload preserves exact values and data types per schema. |
| Required metadata | eventId, eventType, and schemaVersion are generated and read accurately. |
| Correlation | correlationId and causationId remain intact across steps. |
| Header mapping | Adapter maps header names and types accurately to the transport. |
| Optional headers | Consumer handles messages when optional headers are absent. |
| Unknown headers | Consumer ignores or rejects per published policy. |
| Old schema | Current consumer reads old messages during the compatibility window. |
| Unsupported schema | Message is rejected cleanly with appropriate logs/metrics. |
| Retry | eventId stays unchanged when the same event is re-sent. |
| Security | Headers do not contain secrets or sensitive data outside policy. |

Maintain tests using sample JSON fixtures to guard the contract between publisher and consumer. Integration tests with real adapters or appropriate testcontainers catch differences that unit serializer tests cannot spot, such as header type constraints or how a broker encodes values.

## 12. Observing and handling failed messages

Logs across publisher, adapter, and consumer should include eventId, eventType, schemaVersion, correlationId, and causationId when present. This lets operators trace a single event across multiple modules and systems without logging full payloads.

Useful metrics include message counts by eventType/schemaVersion, deserialization error rates, messages rejected for missing or invalid headers, latency from occurredAt to receipt, retry counts, and messages requiring manual intervention. Distinguish decoding errors (contract/format) from listener or business errors to choose the right remediation.

When a message fails, store identifiers and diagnostic information sufficient for investigation; protect payloads per retention policies. Never edit headers or payloads directly on the broker just to push a message through without understanding the root cause. After fixing consumer or schema compatibility, replays must preserve eventId so idempotency mechanisms keep working.

## 13. Header and metadata design checklist

- Payloads contain only necessary business data; metadata describes the event and context.
- Conceptual metadata is distinguished from transport headers.
- Internal application events are not assumed to have an automatic header map.
- eventId is stable across retries; correlationId and causationId have distinct meanings.
- eventType uses a stable logical name; schemaVersion is managed explicitly.
- occurredAt and publishedAt are distinguished; timestamps do not replace ordering mechanisms.
- Headers have standardized names, data types, and propagation policies.
- Adapters handle metadata-to-header mapping; tests verify actual mappings.
- Business metadata is kept separate from operational Event Publication Registry metadata.
- No secrets or sensitive data are placed in headers; an allowlist is applied on externalization.
- Consumers validate payloads and handle unsupported schemas/headers cleanly.
- Integration tests cover round-trip, compatibility, retry, mapping, and security.

Headers and metadata let events carry the context needed for serialization, adapter routing, correlation, and investigation. When payloads stay focused on business data, metadata follows a stable contract, and transport headers are mapped intentionally, modules can exchange events reliably without depending on each other's internal details.
