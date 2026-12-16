# AsyncAPI for Channels, Operations, and Message Structures

## 1. Why Do Asynchronous APIs Need Specifications?

Services do not communicate exclusively over HTTP. In event-driven systems, one application may publish messages to Kafka, RabbitMQ, or another broker, while another subscribes and processes them later. The two sides are typically deployed independently and may use different languages, frameworks, and release schedules.

Example inventory reservation flow:

~~~text
order-service
    |
    | InventoryReservationRequested
    v
inventory-commands
    |
    v
inventory-service
    |
    | InventoryReserved
    v
inventory-events
    |
    v
fulfillment-service
~~~

If the producer renames a topic, alters payload fields, or drops a correlation header that the consumer depends on, the system can break even when no HTTP endpoint changed. Documentation saying only "the service sends events to Kafka" is insufficient for consumers to know the exact channel, message schema, headers, content type, and routing rules.

**AsyncAPI** is an open specification for describing asynchronous APIs in a structured, machine-readable, language-agnostic way. An AsyncAPI document describes servers, channels, operations, and messages so teams can share how an application sends or receives messages.

This lesson belongs to the **Specs and Schemas** chapter in the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The module covers practical contract testing automation in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, version management, and CI/CD. AsyncAPI adds an API-level description of message structures and interfaces; an AsyncAPI document itself does not execute verification in place of Pact or Spring Cloud Contract.

After this lesson, you will be able to:

1. Explain the role of AsyncAPI in message-driven systems.
2. Distinguish server, channel, operation, and message.
3. Describe payloads, headers, content types, and correlation IDs.
4. Read AsyncAPI 2.x and 3.x structures well enough to interpret documents.
5. Connect specifications to Kafka/RabbitMQ and Spring Cloud Stream.
6. Use schemas to align event structures between producers and consumers.
7. Identify changes capable of breaking compatibility.
8. Combine AsyncAPI with contract tests and CI/CD.

## 2. What Is AsyncAPI and What Problem Does It Solve?

AsyncAPI is a specification describing interfaces of asynchronously communicating applications. It provides a standard model to express:

- **Servers:** messaging systems an application can connect to.
- **Channels:** logical addresses or channels where messages are sent or received.
- **Operations:** actions the application performs on a channel, such as `send` or `receive`.
- **Messages:** message structure, including headers, payload, and metadata.
- **Schemas:** data rules for payloads or headers.
- **Bindings:** protocol- or broker-specific details when needed.

An AsyncAPI document can act as a shared reference among producer teams, consumer teams, architects, and operations. Tooling can parse the document to support validation, documentation, code generation, or diagramming depending on tool support.

AsyncAPI does not require applications to use Java, Spring, or Kafka. A Java/Spring producer and a Go consumer can reference the same AsyncAPI document to align on a message contract. Languages and frameworks are implementation details; the specification focuses on the exchange interface.

### Problems AsyncAPI Helps Clarify

| Question | Information to describe |
|---|---|
| Where does the producer send? | Server and channel/address |
| Does the app send or receive? | Operation and action |
| What shape is the message? | Message name, headers, payload |
| What types are the data? | Schema, required fields, formats |
| How do consumers correlate request/reply? | Correlation ID and reply semantics when used |
| What broker setup is required? | Protocol-specific bindings |
| Who is impacted by a change? | Producer/consumer ownership and versioning policy |

## 3. Mental Model: Server, Channel, Operation, Message

Four core concepts relate to one another without replacing one another:

| Component | Question answered | Example |
|---|---|---|
| Server | Which messaging system does the app connect to? | Kafka cluster `kafka.internal:9092` |
| Channel | Over which logical address are messages sent/received? | `inventory.events` |
| Operation | What action does the app perform on the channel? | Send `InventoryReserved` |
| Message | What structure does the exchanged content have? | Event with `sku`, `quantity`, `reservationId` |

Conceptually:

~~~text
AsyncAPI document
  ├── servers
  │    └── Kafka cluster
  ├── channels
  │    └── inventory.events
  │         └── messages
  │              └── InventoryReserved
  │                   ├── headers
  │                   └── payload
  └── operations
       └── publishInventoryReserved
            ├── action: send
            └── channel: inventory.events
~~~

A single channel can carry multiple message types. One message schema can be reused across multiple channels if semantics are truly identical. One application can perform multiple operations on the same channel.

Do not merge channel and message into a single concept. `inventory.events` is where exchanges happen; `InventoryReserved` is one message type sent through that location.

## 4. Channel: The Exchange Channel or Address

A channel represents the logical address an application uses to send or receive messages. Depending on protocol, a channel may correspond to:

- A Kafka topic.
- A RabbitMQ exchange/routing key or queue as described by bindings.
- An MQTT topic.
- A WebSocket channel/route.
- Another logical address in an AsyncAPI-supported messaging system.

Examples:

| Channel address | Business meaning |
|---|---|
| `inventory.commands` | Commands requesting inventory changes |
| `inventory.events` | Events reporting inventory state |
| `orders.accepted` | Orders that have been accepted |
| `payments.failed` | Failed payments |

Channel names should reflect domain and exchange intent. Avoid vague names like `topic1`, `events-new`, or `data`.

### A Channel Is Not Necessarily a Kafka Topic

AsyncAPI uses a generic channel concept across protocols. With Kafka, addresses typically map to topics. With RabbitMQ, exchanges, queues, and routing keys are more nuanced; corresponding bindings describe those specifics. Never apply Kafka naming conventions mechanically across all protocols.

### Channels and Ownership

Every channel should have clear ownership:

- Which team is responsible for publishing?
- Which consumers are permitted to subscribe?
- Who governs schema changes?
- Where are retention, partitioning, and access policies managed?
- Who communicates channel deprecations?

AsyncAPI can describe the interface; ACLs, retention, and operational settings may require separate documentation or configuration depending on tooling and brokers.

## 5. Operation: What Does the Application Do on a Channel?

An operation describes the application's action. In AsyncAPI 3.x, an operation specifies `action` as `send` or `receive` and references the channel and relevant messages.

- `send`: the documented application emits messages to the channel.
- `receive`: the documented application consumes messages from the channel.

The viewpoint is **the application being described**, not the broker's perspective. If the document describes `inventory-service`, a `send` operation on `inventory.events` means `inventory-service` publishes the message.

Example:

~~~yaml
operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
    summary: Publish an inventory reservation event
~~~

A consumer can have its own document with a `receive` operation on the same channel and message.

Do not call every operation "publish". An application may receive messages from a command channel, process them, and send events to another channel.

## 6. Message: Envelope and Content

A message is the unit of exchanged data. Depending on protocol, a message can include:

- Headers or metadata.
- Payload.
- Content type/serialization format.
- Correlation ID.
- Message name or event type.
- Protocol-specific attributes described via bindings.

Conceptual message example:

~~~json
{
  "headers": {
    "contentType": "application/json",
    "correlationId": "corr-1009",
    "eventVersion": "1"
  },
  "payload": {
    "eventType": "InventoryReserved",
    "reservationId": "R-42",
    "sku": "SKU-42",
    "quantity": 2
  }
}
~~~

This is a conceptual illustration. Inside an AsyncAPI document, `headers` and `payload` are declared with separate schemas; they are not necessarily wrapped in a JSON object literally named `headers`/`payload` on the wire over the broker.

### Message Name and Event Type

A message name in AsyncAPI identifies the message within the document. A payload may carry an `eventType` field, though it is optional if message identity is established via channel, serialization, or envelope. Pick a consistent convention and avoid conflicting identification sources.

## 7. A Minimal AsyncAPI 3.x Document

The example below describes `inventory-service` sending the `InventoryReserved` message to channel `inventory.events` on Kafka:

~~~yaml
asyncapi: 3.0.0
info:
  title: Inventory Events API
  version: 1.0.0
  description: Events published by inventory-service.

defaultContentType: application/json

servers:
  production:
    host: kafka.internal:9092
    protocol: kafka
    description: Production Kafka cluster

channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'

operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
    summary: Publish an inventory reservation event

components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      title: Inventory reserved
      contentType: application/json
      headers:
        type: object
        properties:
          correlationId:
            type: string
          eventVersion:
            type: string
        required:
          - correlationId
      payload:
        type: object
        required:
          - reservationId
          - sku
          - quantity
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
            minimum: 1
~~~

This is an AsyncAPI 3.0.0 example following the `channels`/`operations`/`components` structure. Production projects should add server security, protocol bindings, message examples, correlation definitions, and schema references as needed.

### Reading the Example in Order

1. `asyncapi` specifies the specification version used to parse the document.
2. `info` describes the API document and the version published by the team.
3. `servers` describes the Kafka endpoint and protocol.
4. `channels.inventoryEvents.address` is the logical address `inventory.events`.
5. `channels.inventoryEvents.messages` associates the channel with the message.
6. `operations.publishInventoryReserved.action` indicates the application sends messages.
7. `components.messages.InventoryReserved` describes headers and payload.

## 8. AsyncAPI 2.x vs. 3.x: Changes in How Operations Are Described

Many existing projects use AsyncAPI 2.x documents while newer projects adopt 3.x. Recognize both structures to read and migrate intentionally.

### In AsyncAPI 2.x

`publish` or `subscribe` operations live directly inside the channel:

~~~yaml
asyncapi: 2.6.0
info:
  title: Inventory Events API
  version: 1.0.0
servers:
  production:
    url: kafka.internal:9092
    protocol: kafka
channels:
  inventory.events:
    publish:
      operationId: publishInventoryReserved
      message:
        $ref: '#/components/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required:
          - sku
          - quantity
        properties:
          sku:
            type: string
          quantity:
            type: integer
~~~

In this model, `publish`/`subscribe` are attached to the channel object.

### In AsyncAPI 3.x

Channels and operations are separated:

~~~yaml
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'

operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
~~~

Operations explicitly state `action: send` or `receive` and reference channels and messages.

| Aspect | AsyncAPI 2.x | AsyncAPI 3.x |
|---|---|---|
| Operation | `publish`/`subscribe` nested inside channel | `operations` is a top-level object |
| Application direction | Expressed via `publish`/`subscribe` | `action: send`/`receive` |
| Channel | Contains operations and messages | Defines `address` and `messages` |
| Message | Typically referenced from operation | Both channel and operation reference messages |
| Migration | Cannot merely edit version field | Must restructure objects and revalidate references |

Do not change `asyncapi: 2.6.0` to `3.0.0` while leaving the body unchanged. That is not a valid migration; operation structures and references changed.

## 9. Servers and Protocols

Servers describe where the application connects. An API can list multiple servers:

- Local development.
- Integration/test.
- Staging.
- Production.

Example:

~~~yaml
servers:
  local:
    host: localhost:9092
    protocol: kafka
  staging:
    host: kafka-staging.internal:9092
    protocol: kafka
  production:
    host: kafka.internal:9092
    protocol: kafka
~~~

Never commit real usernames or passwords into AsyncAPI files. Use security schemes or reference external credential-provisioning workflows.

`protocol` identifies the transport type, such as `kafka`, `amqp`, `mqtt`, `ws`, or another protocol supported by the specification and tooling. How host, port, security, and protocol-specific settings are expressed depends on protocol and AsyncAPI version.

### Server Is Not Channel

- A server is the cluster or endpoint clients connect to.
- A channel is the logical address where messages are sent/received on that server.

One Kafka server can host many topics; many channels can share the same server.

## 10. Protocol Bindings

AsyncAPI defines **bindings** to express protocol- or broker-specific details. The generic part of the document describes channels, operations, and messages; bindings supply specifics such as:

- Kafka topic configuration or key semantics where supported.
- RabbitMQ exchange/queue/routing details.
- MQTT QoS or subscription details.
- WebSocket-specific operation settings.

Bindings bring documentation closer to actual configuration, but do not abuse them by dumping entire infrastructure configurations into the API contract.

### When Are Bindings Needed?

| Scenario | Might a binding be needed? |
|---|---|
| Consumers only need JSON payload and logical channel | Probably not yet |
| Routing depends on Kafka key/partition strategy | Kafka binding may be needed |
| RabbitMQ exchange type/routing key is part of integration | AMQP binding may be needed |
| MQTT consumer requires explicit QoS | MQTT binding may be needed |
| Broker-specific behavior changes could break consumers | Should document or reference controlled config |

Binding syntax and supported fields vary by protocol binding version. Check the corresponding binding docs before adding custom fields; never assume every broker shares identical attributes.

## 11. Payload Schema: Message Data Structure

The payload is the primary content consumers receive and process. For JSON events, schemas can describe:

- Field names.
- Data types.
- Required/optional properties.
- Constraints such as `minimum`, `maximum`, `pattern`.
- Nested objects and arrays.
- Enum values.
- Meaningful formats.

Example payload:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2,
  "reservedAt": "2026-12-12T10:15:30Z",
  "warehouse": {
    "id": "WH-01",
    "region": "south"
  }
}
~~~

Illustrative schema:

~~~yaml
type: object
required:
  - reservationId
  - sku
  - quantity
properties:
  reservationId:
    type: string
  sku:
    type: string
    pattern: '^SKU-[0-9]+$'
  quantity:
    type: integer
    minimum: 1
  reservedAt:
    type: string
    format: date-time
  warehouse:
    type: object
    required:
      - id
    properties:
      id:
        type: string
      region:
        type: string
~~~

Schemas define shape and constraints. They do not fully describe every business rule—such as `quantity` not exceeding available stock—which must be enforced by application logic and appropriate tests.

## 12. Headers: Message Metadata

Message headers can carry:

- Correlation ID.
- Event version.
- Tenant identifier.
- Content type.
- Partition/routing key if the contract actually depends on it.
- Trace context per published convention.

Example AsyncAPI message headers:

~~~yaml
headers:
  type: object
  required:
    - correlationId
  properties:
    correlationId:
      type: string
    eventVersion:
      type: string
    tenantId:
      type: string
~~~

Headers in AsyncAPI are schemas describing message metadata. How they travel over Kafka record headers, RabbitMQ properties, or MQTT metadata varies by protocol and binding.

Do not confuse message headers with HTTP headers. Consumers read metadata at the message envelope layer, not from a separate HTTP call's request headers.

### Publish Only Meaningful Headers

Do not put every broker-generated metadata attribute into schemas:

- Offsets.
- Delivery tags.
- Internal trace/debug fields.
- Internal retry counters.

When consumers rely on a header field, give it a clear name, type, semantics, and compatibility policy.

## 13. Correlation ID and Request/Reply

Correlation IDs link a message to the originating request or workflow. This is especially valuable in asynchronous systems because producers and consumers do not share a single call stack.

Example:

~~~text
Request:
  commandId = CMD-42
  correlationId = corr-1009

Reply/event:
  reservationId = R-42
  correlationId = corr-1009
~~~

AsyncAPI messages can specify a correlation ID using a runtime expression pointing to a header or payload location:

~~~yaml
correlationId:
  location: $message.header#/correlationId
~~~

This identifies where the correlation value resides in the message header. Consumers and producers must agree on:

- Who generates the correlation ID?
- Is it preserved or regenerated across hops?
- Is it mandatory?
- Is it used to match request/reply or only for tracing?
- How are missing or malformed values handled?

Do not treat a correlation ID as an authorization token. Never put secret credentials in a header simply because it propagates across multiple services.

## 14. Event Name, Message Name, and Schema Version

Three concepts are easy to confuse:

| Concept | Example | Meaning |
|---|---|---|
| Message/event name | `InventoryReserved` | Type of message |
| AsyncAPI document version | `info.version: 1.0.0` | Version of the published API document |
| Event/schema version | `eventVersion: "2"` or schema artifact version | Version of message structure/semantics per policy |

Meanwhile, `asyncapi: 3.0.0` is the **specification format** version of AsyncAPI, not the event version.

Never change `asyncapi: 3.0.0` to `3.1.0` to indicate an event schema version bump. Keep format version, document version, and event/schema version separate.

### Versioning Policy

An organization may choose:

- Stable event types adding optional fields under backward-compatible rules.
- New event types/versions when semantics change significantly.
- Schema registry versioning if the system uses a registry.
- Document version increments tracking API description updates.

Policies must align across serializers, registries, consumers, and release processes. AsyncAPI describes the document; it does not impose semantic versioning rules on event payloads by itself.

## 15. Reusing Schemas and Components

When multiple messages share the same structure, place schemas under `components/schemas` and reference them.

Example:

~~~yaml
components:
  schemas:
    InventoryReservedPayload:
      type: object
      required:
        - reservationId
        - sku
        - quantity
      properties:
        reservationId:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        $ref: '#/components/schemas/InventoryReservedPayload'
~~~

Reuse cuts duplication, yet shared schemas must genuinely share semantics. Do not merge two payloads just because three field names overlap if a field means different things across domains.

`components` can contain schemas, messages, security schemes, parameters, and other reusable objects depending on the AsyncAPI version. Use references for maintainable documents while avoiding circular references or broken paths.

## 16. Message Examples

Schemas specify structurally valid data; examples help readers visualize realistic payloads.

Example:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

A helpful example should:

- Conform to the schema.
- Use synthetic identifiers.
- Reflect a representative business scenario.
- Contain no production data or secrets.
- Show optional fields when meaningful.

A schema requiring `quantity` as an integer paired with an example using `"2"` is inconsistent. Examples do not replace schema validation; validate both automatically where tooling supports it.

## 17. Separating Commands, Events, and Replies

Message-driven designs typically distinguish three roles:

| Message kind | Meaning | Example |
|---|---|---|
| Command | Requests a service to perform an action | `ReserveInventory` |
| Event | Announces something that happened | `InventoryReserved` |
| Reply/result | Returns the outcome for a request/command | `InventoryReservationResult` |

Names and semantics should make the role obvious:

- Commands usually use imperative verbs.
- Events usually describe past facts.
- Replies describe outcomes or processing status.

Channel examples:

~~~text
inventory.commands
inventory.events
inventory.replies
~~~

This is a naming convention, not an AsyncAPI requirement. Some systems multiplex multiple event types onto one topic; in that case, schema/message discriminators and routing policies must be explicit.

Do not name `ReserveInventory` an event if it is actually a consumer-to-provider request. Clear semantics tell consumers whether a message can be retried, replayed, or treated as an immutable fact.

## 18. Asynchronous Request/Reply

A request/reply flow can span two channels:

~~~text
client
  |
  | InventoryReservationRequested
  v
inventory.commands
  |
  v
inventory-service
  |
  | InventoryReservationResult
  v
inventory.replies
  |
  v
client
~~~

Correlation IDs match replies to requests. Documentation should cover:

- Request message schema.
- Request channel.
- Reply channel or reply address convention.
- Correlation ID location.
- Timeout/expiry policy if part of published behavior.
- Error/rejection message semantics.

AsyncAPI can describe operations and message relationships; exact request/reply mechanics and bindings must follow the model of the version used. Do not assume a single `replyTo` field works identically across all brokers.

## 19. Kafka-Specific Considerations

With Kafka, a channel usually maps to a topic. However, message behavior can also depend on:

- Record keys.
- Partitioning.
- Ordering within a partition.
- Consumer groups.
- Retention/compaction.
- Headers.
- Serialization.
- Retry and dead-letter policies.

AsyncAPI Kafka bindings can document some protocol specifics. Not every operational setting belongs in an API contract; retention, ACLs, and cluster policies may live in platform configuration.

### Record Keys with Contract Significance

If consumers depend on keys to guarantee events for the same SKU land in the same partition, the key strategy can be an important integration point. If the key is merely an internal implementation detail no consumer depends on, avoid locking the contract to it.

Having `sku` inside the payload schema does not automatically mean the Kafka record key is `sku`. Document it explicitly and test that producers set keys properly if consumers rely on it.

## 20. RabbitMQ-Specific Considerations

RabbitMQ uses exchanges, queues, routing keys, and bindings. AsyncAPI's channel abstraction needs appropriate bindings to capture these details when they affect consumer/provider contracts.

Conceptual example:

~~~text
Producer
  -> exchange: inventory.events
  -> routing key: inventory.reserved
  -> queue: fulfillment.inventory
  -> Consumer
~~~

Do not conflate:

- Exchange: where publishers send messages.
- Routing key: routing metadata.
- Queue: where consumers pull messages.

An AsyncAPI document should specify the logical interface and essential protocol bindings; queue/exchange provisioning and access permissions may be managed separately by platform tooling.

## 21. Connecting AsyncAPI with Spring Cloud Stream

Spring Cloud Stream lets Spring applications declare functions and bindings, while AsyncAPI describes the messaging interface independent of implementation.

Example producer:

~~~java
@Component
public class InventoryEventPublisher {

    private final StreamBridge streamBridge;

    public InventoryEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(InventoryReserved event) {
        streamBridge.send("inventoryEvents-out-0", event);
    }
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        inventoryEvents-out-0:
          destination: inventory.events
          content-type: application/json
~~~

AsyncAPI can describe:

- Kafka server protocol.
- Channel address `inventory.events`.
- `inventory-service`'s `send` operation.
- Message `InventoryReserved`.
- Payload and header schemas.

Mapping:

| Spring Cloud Stream | AsyncAPI |
|---|---|
| Binder/server connection | Server/protocol |
| Binding destination | Channel address |
| Producer function/`StreamBridge` send | Operation `send` |
| Consumer function | Operation `receive` |
| Event DTO/message | Message payload schema |
| Message headers | Message headers schema |

This is a conceptual mapping. Spring binding names like `inventoryEvents-out-0` are not necessarily channel addresses in AsyncAPI. Document binding names too if developers/operators need them, without substituting them for `destination`.

## 22. Example Spring Consumer Receiving Messages

~~~java
@Configuration
public class InventoryEventFunctions {

    @Bean
    Consumer<InventoryReserved> onInventoryReserved(
            FulfillmentService fulfillmentService
    ) {
        return event -> fulfillmentService.prepareShipment(
            event.reservationId(),
            event.sku(),
            event.quantity()
        );
    }
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    function:
      definition: onInventoryReserved
    stream:
      bindings:
        onInventoryReserved-in-0:
          destination: inventory.events
          group: fulfillment-service
          content-type: application/json
~~~

AsyncAPI for consumer `fulfillment-service` defines a `receive` operation on channel `inventory.events` with message `InventoryReserved`.

Producers and consumers can share a message schema while defining opposite operations. If a consumer only reads a subset of fields, contract tests should still capture which fields are actually required for consumer behavior; the provider's schema should not force every consumer to depend on every field.

## 23. AsyncAPI and Spring Cloud Contract

Spring Cloud Contract (SCC) provides a DSL and generated tests/stubs for HTTP and messaging interactions in supported workflows. AsyncAPI is a specification document for asynchronous APIs.

The two tools complement each other:

| Goal | AsyncAPI | Spring Cloud Contract |
|---|---|---|
| Publish channels and operations | Yes | Not primary purpose |
| Describe message payload/header schemas | Yes | Can express expected messages in contract DSL |
| Generate provider-side verification tests | Not executable from docs alone | Yes |
| Generate stubs in SCC workflow | Does not do this directly | Yes |
| Describe protocols/servers/bindings | Yes | Depends on test setup, not an equivalent API model |
| Verify implementation behavior | Requires other tools/tests | Generated tests verify the provider |

One practical workflow:

1. Use AsyncAPI to publish event interfaces.
2. Use SCC message contracts to verify the provider actually emits conforming messages.
3. Use consumer tests to verify consumers deserialize and process messages.
4. Use broker integration tests for partitions, groups, security, retries, and delivery semantics.

Never claim a valid AsyncAPI file means the runtime provider satisfies the contract. Document validation and implementation verification are separate activities.

## 24. AsyncAPI and Pact Message Contracts

Pact message testing is consumer-driven: consumers describe the messages they need, and providers verify corresponding message production. AsyncAPI typically describes a broader API/message surface for multiple parties.

| Aspect | AsyncAPI | Pact message |
|---|---|---|
| Focus | Asynchronous APIs, channels, operations, messages | Specific consumer expectations |
| Schemas | Message headers/payload schemas | Message contents and Pact matching rules |
| Consumer/provider relationship | Can describe operations across apps | Explicit consumer/provider pacticipants |
| Verification | Requires integrated tooling/test strategy | Pact SDK provider message verification |
| Registry | Documents stored in repo/portal/registry | Pact Broker stores Pact artifacts and verification results |

An organization can use both:

- AsyncAPI as the published interface specification.
- Pact to verify specific consumer expectations.

Do not automatically convert an AsyncAPI document into a Pact contract and assume consumer verification exists. The two artifacts have different models, semantics, and workflows.

## 25. Schema Formats and JSON Schema

AsyncAPI supports different schema formats depending on message and tooling, such as JSON Schema, Avro, or other supported formats. `payload` describes the content schema; `headers` describes the metadata schema.

For JSON, JSON Schema is typically the most accessible option:

~~~yaml
payload:
  type: object
  required:
    - sku
    - quantity
  properties:
    sku:
      type: string
    quantity:
      type: integer
      minimum: 1
~~~

With Avro or other formats, declaration syntax and tooling support differ. Identify the system's schema registry, serializers/deserializers, and compatibility rules.

Do not assume every AsyncAPI tool validates every schema format identically. A document may parse cleanly while a validator or code generator lacks support for a specific dialect or format.

## 26. Schema Changes and Consumer Compatibility

A payload change may be compatible or breaking depending on how consumers read messages.

| Change | Common risk |
|---|---|
| Add optional field | Usually low risk if consumers ignore unknown fields |
| Add required field | Can break older producers or strict consumer schemas |
| Remove a field consumers use | Breaking change |
| Rename a field | Breaking change |
| Change type from `string` to `integer` | Can break deserialization and logic |
| Narrow enum values | Can break consumers encountering older/newer values |
| Expand enum values | Strict consumers may fail without unknown-case handling |
| Change nullable to non-null | Can break consumers relying on `null` |
| Change semantics while keeping same type | Can break logic undetected by schema validators |
| Change channel address | Can stop consumers from receiving messages |

These are general assessment guidelines, not guaranteed rules for every serializer or schema registry. Compatibility depends on backward/forward policies, consumer deserialization, unknown fields, enum handling, and business semantics.

### Producer and Consumer Compatibility

- **Backward compatibility:** newer consumers still read messages produced by older producers.
- **Forward compatibility:** older consumers still handle messages produced by newer producers.

The organization must define which direction(s) of compatibility must hold. A change can be backward-compatible without being forward-compatible.

## 27. Required, Optional, and Nullable

Distinguish three states:

1. **Required:** field must appear per the schema.
2. **Optional:** field may be omitted.
3. **Nullable:** field may appear with value `null` if the schema permits.

Example:

~~~yaml
type: object
required:
  - sku
properties:
  sku:
    type: string
  description:
    type: string
  discontinuedAt:
    type:
      - string
      - 'null'
    format: date-time
~~~

In this example, `sku` is required; `description` may be omitted; `discontinuedAt` may be omitted and, when present, may be a `string` or `null` under the active schema dialect.

Nullable syntax depends on the JSON Schema dialect or schema format chosen by the AsyncAPI document. Re-verify when switching dialects or validators. Never treat optional and nullable as synonymous.

## 28. Correlation, Ordering, and Delivery Semantics

Schemas describe data, yet message-driven systems also exhibit runtime behaviors:

- Ordering.
- At-least-once / at-most-once / exactly-once semantics.
- Duplicate delivery.
- Retry and dead-letter handling.
- Partitioning.
- Message expiry/retention.

AsyncAPI and protocol bindings can capture part of this depending on protocol, but do not replace operational configuration and runtime testing.

Consumers should be designed to be idempotent if the broker can redeliver. Contract tests can check event identifiers or correlation fields, while integration tests are needed to check duplicate/retry behavior.

Never promise "every event is delivered strictly once" based solely on an AsyncAPI schema. Delivery guarantees belong to transport, configuration, and application processing semantics.

## 29. Error Messages and Dead-Letter Flows

An event system should document failure-handling behavior:

- Does the producer emit rejection events?
- Does the consumer emit error messages or replies?
- Are failed messages retried?
- After retries are exhausted, are they routed to a dead-letter channel?

If those behaviors form part of cross-team integration, describe the corresponding channels and messages:

~~~text
inventory.commands
inventory.events
inventory.errors
inventory.dead-letter
~~~

Not every application needs dedicated public error channels. If retries/DLQs are purely internal operational concerns, manage them in platform configuration. If consumers or operations read error events, they are an interface requiring explicit specification.

Error message schemas should expose stable fields like `errorCode`, `message`, `correlationId`, and `originalMessageId` when consumers need them. Avoid exposing stack traces or sensitive data in error payloads.

## 30. Organizing AsyncAPI Files in a Repository

Example layout:

~~~text
inventory-service/
├── src/main/java/
├── src/test/java/
├── src/test/resources/contracts/
└── docs/
    └── asyncapi/
        ├── inventory-events-asyncapi.yml
        └── schemas/
            ├── inventory-reserved.yml
            └── inventory-rejected.yml
~~~

This is a project organization convention, not a mandatory AsyncAPI directory layout. Documents can live in `api/`, `spec/`, or a dedicated repository per team conventions.

Principles:

- Maintain one clear source of truth.
- References to schemas must not break.
- Filenames should reflect service/API boundaries.
- Versions and ownership have clear accountable owners.
- Generated files stay separate from source documents.
- Do not copy schemas into multiple places and edit them independently.

When using a shared schema repository, pin versions/revisions so builds remain reproducible and avoid unexpectedly pulling newer schemas.

## 31. Validating AsyncAPI Documents in CI

A pipeline can execute:

1. Parse YAML/JSON and verify syntax.
2. Validate the document against the declared AsyncAPI version.
3. Resolve `$ref` references and catch missing targets.
4. Validate schemas/examples where tooling supports it.
5. Check naming/ownership conventions.
6. Analyze breaking changes relative to released versions.
7. Run provider message contract tests.
8. Run consumer tests and appropriate broker integration tests.

Diagram:

~~~mermaid
flowchart TD
    A["AsyncAPI source + schemas"] --> B["Parse and validate specification"]
    B --> C{"Document valid?"}
    C -->|No| D["Fail CI, fix document"]
    C -->|Yes| E["Schema/examples and compatibility checks"]
    E --> F["SCC/Pact provider verification"]
    F --> G["Consumer tests"]
    G --> H["Broker integration tests when needed"]
    H --> I["Publish document/artifacts"]
~~~

A valid document does not prove the provider emits conforming messages. Conversely, a passing provider test on one sample does not prove the AsyncAPI document covers every operation. CI should check both descriptions and implementations.

## 32. AsyncAPI Examples for Producer and Consumer

Suppose `inventory-service` emits `InventoryReserved` and `fulfillment-service` consumes it.

### Producer View

~~~yaml
asyncapi: 3.0.0
info:
  title: Inventory Producer API
  version: 1.0.0
servers:
  kafka:
    host: kafka.internal:9092
    protocol: kafka
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'
operations:
  publishInventoryReserved:
    action: send
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required: [reservationId, sku, quantity]
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
~~~

### Consumer View

~~~yaml
asyncapi: 3.0.0
info:
  title: Fulfillment Consumer API
  version: 1.0.0
servers:
  kafka:
    host: kafka.internal:9092
    protocol: kafka
channels:
  inventoryEvents:
    address: inventory.events
    messages:
      InventoryReserved:
        $ref: '#/components/messages/InventoryReserved'
operations:
  receiveInventoryReserved:
    action: receive
    channel:
      $ref: '#/channels/inventoryEvents'
    messages:
      - $ref: '#/channels/inventoryEvents/messages/InventoryReserved'
components:
  messages:
    InventoryReserved:
      name: InventoryReserved
      contentType: application/json
      payload:
        type: object
        required: [reservationId, sku, quantity]
        properties:
          reservationId:
            type: string
          sku:
            type: string
          quantity:
            type: integer
~~~

These two documents describe opposite sides of the same boundary. In practice, you may maintain one shared API document with both `send` and `receive` operations or one document per application. Choose based on ownership and documentation publishing workflows.

If producer and consumer reference a shared message schema, schema changes must be reviewed with both sides.

## 33. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Confusing channel with message | Blurs exchange address and payload structure | Separate channel address and message objects |
| Confusing binding name with channel address | Docs diverge from Spring config | Document binding-to-destination mapping explicitly |
| Confusing `asyncapi` format version with event version | Misguided versioning | Separate specification, document, and schema versions |
| Upgrading 2.x to 3.x by editing only version | Invalid document or lost operations | Migrate structure and revalidate |
| Omitting `required` fields | Consumers do not know which fields are mandatory | Use schema `required` and tests |
| Examples mismatching schema | Misleading documentation | Validate examples |
| Storing secrets in server/security config | Credential leakage | Use external secret management |
| Publishing all broker headers | Couples contract to implementation | Describe only consumer-needed metadata |
| Assuming AsyncAPI auto-verifies providers | False confidence | Use SCC/Pact/provider tests |
| Assuming Test Binder proves production broker | Misses protocol semantics | Maintain broker integration coverage |
| Changing channel address without consumer migration | Consumers stop receiving messages | Compatibility review and migration plan |
| Reusing schemas with different semantics | Consumers misinterpret fields | Reuse only when meanings match |

## 34. Hands-On Exercise: Specifying `InventoryReserved`

**Context:** `inventory-service` is a Spring Boot producer; `fulfillment-service` is a consumer. The producer emits an event after successfully reserving inventory.

Sample payload:

~~~json
{
  "reservationId": "R-42",
  "sku": "SKU-42",
  "quantity": 2,
  "reservedAt": "2026-12-12T10:15:30Z"
}
~~~

### Requirements

1. Create an AsyncAPI 3.x document for the producer.
2. Declare the Kafka server and channel `inventory.events`.
3. Declare a `send` operation named `publishInventoryReserved`.
4. Declare message `InventoryReserved` with a payload schema.
5. Add headers `correlationId` and `eventVersion`.
6. Define the correlation ID location.
7. Create consumer operation `receiveInventoryReserved`.
8. Explain the mapping between Spring binding `inventoryEvents-out-0` and channel address `inventory.events`.
9. Assess the impact of changing `quantity` from `integer` to `string`.
10. Propose CI stages to validate AsyncAPI and verify producer/consumer behavior.

### Suggested Design Table

| Component | Suggested value |
|---|---|
| Server | `kafka.internal:9092` |
| Protocol | `kafka` |
| Channel | `inventory.events` |
| Producer operation | `publishInventoryReserved`, action `send` |
| Consumer operation | `receiveInventoryReserved`, action `receive` |
| Message | `InventoryReserved` |
| Payload fields | `reservationId`, `sku`, `quantity`, `reservedAt` |
| Headers | `correlationId`, `eventVersion` |

### Discussion Questions

- Why does a valid document not prove the provider actually publishes the message?
- Why does a passing schema check not prove the consumer handles business logic accurately?
- When is an SCC message contract needed versus a Pact message contract?
- When is Test Binder enough versus requiring a Kafka integration test?
- How do you roll out a new schema while keeping older consumers working?

## 35. Checklist Before Publishing AsyncAPI

- [ ] AsyncAPI 2.x or 3.x clearly chosen and structured for that version.
- [ ] `info` includes meaningful `title`, `version`, and `description`.
- [ ] `servers` declare protocol/host suited to each environment.
- [ ] Contains no real credentials or secrets.
- [ ] Channels have clear addresses and owners.
- [ ] Operations accurately reflect application `send` or `receive`.
- [ ] Operations reference valid channels and messages.
- [ ] Message names convey clear semantics.
- [ ] Payload schemas accurately declare required/optional/nullability.
- [ ] Header schemas include only metadata meaningful to consumers.
- [ ] Content type and schema format match serializers.
- [ ] Correlation ID location is documented when used.
- [ ] Examples conform to schemas and contain no real data.
- [ ] Bindings are included where protocol-specific behavior must be published.
- [ ] References resolve with no missing files or schemas.
- [ ] AsyncAPI format version is never confused with document/event versions.
- [ ] Compatibility reviews involve both producer and consumer owners.
- [ ] CI validates documents and schemas.
- [ ] Provider contract tests verify the real implementation.
- [ ] Consumer tests verify deserialization and required behavior.
- [ ] Broker integration tests cover risky transport semantics.
- [ ] A deprecation/migration process exists when channels or messages change.

## 36. Summary

**AsyncAPI for channels, operations, and message structures** offers a common model for describing asynchronous interfaces between producers and consumers. Servers identify messaging systems; channels identify exchange addresses; operations specify whether the app sends or receives; messages describe headers, payloads, content types, and metadata. Schemas align data structures across teams, while bindings add Kafka, RabbitMQ, or protocol-specific details when needed.

AsyncAPI 2.x nests `publish`/`subscribe` operations inside channels, whereas 3.x separates `operations` into a top-level structure with `send`/`receive` actions referencing channels and messages. When choosing or migrating versions, keep structures consistent and validate documents rather than merely editing the version field.

In Java/Spring, AsyncAPI can describe the interface that Spring Cloud Stream implements via bindings, functions, and message DTOs. To protect real behavior, combine document/schema validation with Spring Cloud Contract or Pact message verification, consumer tests, and broker integration tests. That ensures API documentation, message contracts, and implementations carry matching evidence, allowing channel or payload changes to be evaluated before affecting active consumers.
