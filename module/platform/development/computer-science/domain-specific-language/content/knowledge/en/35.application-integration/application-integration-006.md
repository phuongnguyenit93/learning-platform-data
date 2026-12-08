# Integration Events

In a Domain-Specific Language (DSL) used for application integration, an **integration event** is a message describing something that has happened in one system and is published so other systems can react. For example, when an order is confirmed, the Order service can emit an `OrderConfirmed` event; the Inventory service receives the event to reserve stock, the Notification service sends a notice, and the Analytics system updates reporting data.

Integration events allow applications to coordinate without knowing each other's implementation details. The producer simply publishes an event according to an agreed contract; consumers subscribe to and process that event. A message broker, event bus, webhook gateway, or streaming platform can transport messages between parties.

In a DSL, integration events can be declared as part of contracts, routing rules, subscriptions, transformations, or workflows. The DSL must clearly define the event name and schema, source, destination, serialization, delivery guarantees, ordering, retries, idempotency, security, and error handling. Describing only an event name without transport and processing semantics makes the integration system unpredictable during disconnects, duplicate deliveries, or schema changes.

General example:

~~~text
event OrderConfirmed {
    version = 1
    data {
        orderId: UUID
        customerId: UUID
        total: Money<VND>
        confirmedAt: Instant
    }
}

publish OrderConfirmed to topic("orders.confirmed")

subscribe InventoryService to OrderConfirmed {
    handle reserveItems
}
~~~

This illustrative example shows a producer publishing a schema-backed event and a consumer subscribing to handle it. Actual syntax depends on the DSL, but the event contract and transport behavior must be consistently defined.

## 1. What Is an Integration Event?

An integration event is a message aimed at other systems, expressing a business or technical occurrence that has already taken place. It is typically emitted after a change has been accepted in the source system.

### 1.1. Events Describe What Has Happened

Event names usually use the past tense, such as `OrderPlaced`, `PaymentAuthorized`, or `CustomerAddressChanged`. The name represents a fact that occurred, not a request for another system to do something.

### 1.2. Events Carry Necessary Data

The payload may include entity IDs, status, timestamps, monetary amounts, or data needed for consumers to react. Only include fields required for the integration contract; avoid dumping entire database records arbitrarily.

### 1.3. Events Have Producers and Consumers

Producers create and emit events. Consumers receive events and process them. An event may have multiple independent consumers, and the producer generally does not need to know the exact list of consumers.

### 1.4. Events Have Contracts

The contract defines the event name, version, schema, semantics, compatibility policy, and metadata. The contract is an agreement between producers and consumers; changing it can impact multiple systems.

### 1.5. Events Have Lifecycles

An event can be created, serialized, published, stored in a broker, delivered, processed, retried, moved to a dead-letter queue, or expired per retention policy. The DSL and operational platform must clarify each stage.

## 2. Distinguishing Event, Command, Query, and Notification

Several message kinds are common in integration, each carrying distinct meaning.

| Message kind | Meaning | Example |
|---|---|---|
| Event | Something that happened | OrderConfirmed |
| Command | Request for an action | ReserveInventory |
| Query | Request for data | GetOrderStatus |
| Notification | Notice for a recipient | SendDeliveryEmail |
| Reply | Response to a request | InventoryReserved |

### 2.1. Event

An event is a published fact. The producer does not instruct a specific consumer to take an action. Multiple consumers can react according to their own needs.

### 2.2. Command

A command expresses an intent or request to perform an action. It usually has one responsible handler and can be rejected. For instance, `ReserveInventory` is a request to hold stock, while `InventoryReserved` is an event indicating the operation succeeded.

### 2.3. Query

A query requests information and usually does not change business state. Queries typically require a direct response, whereas events can be emitted asynchronously.

### 2.4. Notification

A notification focuses on informing a recipient of something. In some systems, a notification is itself an event; in others, a notification is a message generated from an event for a specific channel.

### 2.5. Do Not Disguise Commands as Events

Names like `PleaseShipOrder` or `DoPayment` sound like action requests. If the producer wants a consumer to perform an operation, a command usually expresses that better. Events should reflect confirmed states or occurrences.

### 2.6. Request/Reply vs. Event-Driven

Request/reply fits when a caller needs an answer within one interaction. Event-driven fits when a producer wants to announce changes for one or more consumers to process independently. Both styles can coexist in one architecture.

## 3. Role of Events in Application Integration

Events provide a way to connect applications via contracts and reactions to change.

### 3.1. Reducing Coupling Between Applications

The producer only needs to know the event contract and where to publish. It does not have to call each consumer directly or depend on their internal APIs.

### 3.2. Supporting Multiple Consumers

A single `OrderConfirmed` event can be consumed by Inventory, Billing, Notification, and Analytics. Adding a new consumer does not necessarily require changing the producer if the existing contract satisfies its needs.

### 3.3. Asynchronous Processing

The producer can proceed once the broker acknowledges receipt of the message, while consumers process it later. This absorbs load spikes and decouples application uptime.

### 3.4. Scaling on Demand

Consumers can scale workers or partitions to process higher event volumes. Scaling must respect ordering, partition keys, and target system limits.

### 3.5. Synchronizing Data Across Systems

Events can update read models, search indexes, data warehouses, or caches. Consumers must handle duplicate events, out-of-order arrivals, and replays.

### 3.6. Creating Audit Trails

Events stored with timestamps and sources can help trace changes. However, retention, personal data, and access permissions must be controlled.

### 3.7. Coordinating Long-Running Processes

A sequence of events and commands can coordinate multi-step processes such as ordering, payment, shipping, and refunds. Sagas or workflow engines can manage progress and compensation.

## 4. Event-Driven Integration Model

In an event-driven model, systems exchange events through an intermediary channel or direct protocol.

~~~mermaid
flowchart LR
    A[Order Service] -->|OrderConfirmed| B[Event Broker]
    B --> C[Inventory Service]
    B --> D[Notification Service]
    B --> E[Analytics Service]
    C --> F[Inventory Store]
    D --> G[Email or SMS Provider]
    E --> H[Analytics Store]
~~~

### 4.1. Producer

The producer is the application or component emitting events. It determines when the business event occurred and builds the payload according to the schema.

### 4.2. Event Channel

A channel may be a topic, queue, stream, exchange, or webhook endpoint. Each kind has different routing, retention, and delivery semantics.

### 4.3. Broker or Event Bus

The broker receives, temporarily stores, routes, and distributes messages. An event bus may route by topic, type, or attributes.

### 4.4. Consumer

The consumer subscribes to one or more event types, validates the envelope, processes the payload, and records the result. A consumer can be a service, worker, function, or integration adapter.

### 4.5. Schema Registry

A schema registry stores schemas and version metadata. Producers and consumers can check compatibility before publishing or deploying.

### 4.6. Observability

Tracing, metrics, and logs connect events with the originating request, producer, broker, and consumer. Correlation IDs allow following a process across multiple applications.

## 5. Structure of an Event Message

An event message typically has an envelope containing metadata and a payload containing business data.

### 5.1. Event Envelope

The envelope may include:

- Unique Event ID.
- Event type or subject.
- Schema version.
- Source or producer identity.
- Timestamp.
- Content type and encoding.
- Correlation ID and causation ID.
- Partition key or aggregate ID.
- Tenant or routing metadata when needed.
- Payload data.

### 5.2. Payload

The payload holds data describing the event. For instance, `OrderConfirmed` carries `orderId`, `customerId`, `total`, and `confirmedAt`. Payloads should have clear types and explicit units.

### 5.3. Separating Metadata from Payload

Event ID, source, type, and timestamp belong in the envelope. Business data belongs in the payload. Separating the two lets brokers and middleware route messages without understanding the entire domain model.

### 5.4. Event ID

The event ID enables consumers to identify a specific emission and supports deduplication. The ID must remain stable when the same event is retried or redelivered.

### 5.5. Timestamp

The timestamp may represent when the business event occurred or when the message was created. Distinguish `occurredAt` and `publishedAt` when both carry meaning.

### 5.6. Source

Source identifies the system or instance generating the event. Use stable URIs, service identities, or namespaces per contract.

### 5.7. Correlation and Causation

The correlation ID links messages belonging to the same process or request. The causation ID points to the message or event that directly caused the current message. Both fields are valuable when an event triggers a command that produces further events.

### 5.8. Content Type

Content type specifies whether the payload uses JSON, Avro, Protobuf, or another format. Consumers must verify the expected format before deserializing.

## 6. Declaring Events in a DSL

A DSL can define an event as a versioned type with a schema and metadata.

~~~text
event CustomerRegistered {
    version = 1
    description = "A new customer has been registered"

    data {
        customerId: UUID
        email: EmailAddress
        registeredAt: Instant
        sourceChannel: RegistrationChannel
    }
}
~~~

### 6.1. Event Name

Names should clearly describe business events, be stable, and usually use past tense. Avoid leaking implementation details such as class names or database table names into event contracts.

### 6.2. Event Namespaces

Events can be grouped by bounded context or domain, such as `sales.order.OrderConfirmed`. Namespaces prevent name collisions and help manage publish/subscribe permissions.

### 6.3. Event Version

Version identifies the schema and semantics. Increment the version on incompatible changes or when system policy requires explicit versioning.

### 6.4. Data Schema

The schema describes fields, types, required status, nullability, defaults, and constraints. It must be clear enough for producers and consumers to interpret the exact same payload.

### 6.5. Field Semantics

Beyond type, fields should specify meaning and units. `total` can be `Money<VND>`; `occurredAt` can be a UTC `Instant`. Do not use an unannotated decimal number for monetary values.

### 6.6. Sensitive Fields

Mark fields containing personal or secret data so encryption, masking, access policies, and retention can be applied appropriately. Never put credentials into event payloads.

### 6.7. Ownership

Every event contract should have an owner responsible for semantics, versioning, and change notifications. Ownership tells consumers whom to coordinate with when contracts evolve.

## 7. Naming and Designing Event Contracts

Event contracts should express business facts and stay stable as implementations change.

### 7.1. Use Business-Meaningful Names

`OrderConfirmed` describes a business event. `OrderRowUpdated` or `SaveOrderResult` reflects technical details rather than domain facts.

### 7.2. Avoid Overly Generic Names

Events like `Updated` or `Changed` fail to clarify the entity and action. Names should carry domain context or namespaces.

### 7.3. Immutable Events

Once published, an event should be treated as immutable. Never edit an old message in the broker to reflect new state; emit a new event or a correction event per contract.

### 7.4. Publish Only Facts That Have Occurred

Never emit `OrderConfirmed` before the order confirmation transaction succeeds. If emitted beforehand and the database rolls back, consumers receive a fact that never happened.

### 7.5. Right-Sized Payloads

A payload can be an event notification carrying only an ID or event-carried state transfer containing a necessary snapshot. Choose based on consumer needs, coupling, and security requirements.

### 7.6. Do Not Copy Entire Database Entities

Database schemas can change for internal reasons. Event contracts should be public integration models designed independently of persistence models.

### 7.7. Avoid Ambiguous Fields

Names like `value`, `status`, or `date` need concrete semantics. Use explicit currencies, units, timezones, and enums.

### 7.8. Keep Meaning Stable

A field should not change its meaning while keeping the same name and type. If semantics change, introduce a new version or new event type so consumers do not misinterpret it.

## 8. Publishing Events from Producers

Producers publish events after confirming a business event occurred and constructing the message per contract.

### 8.1. Choosing When to Publish

Events should be emitted at the proper business boundary, such as after an order transitions to confirmed. Timing must align with transactions and state transitions.

### 8.2. Serialization

The producer serializes the event object into bytes per the agreed content type. Serialization must validate the schema and prevent invalid fields from entering messages.

### 8.3. Selecting Channels

Topics or routing keys are chosen by event type, domain, or partitioning strategy. Avoid hardcoding broker addresses inside business logic when the DSL has separate endpoint configuration.

### 8.4. Publish Acknowledgements

Producers can wait for the broker to acknowledge receipt. Broker acknowledgement does not necessarily mean consumers have finished processing.

### 8.5. Retrying Publishes

When a publish times out, the producer may not know whether the broker received the message. Retries can create duplicates; event IDs and consumer idempotency address this case.

### 8.6. Transactional Outbox

If database updates and event publishing must remain consistent, the producer can write business state and an outbox record in the same transaction. A relay reads the outbox and publishes messages. This eliminates the risk of committing the database while losing the event.

### 8.7. Never Publish Before Commit

If publishing succeeds while the business transaction rolls back, consumers may process nonexistent data. An outbox or appropriate transaction integration keeps the two actions aligned.

### 8.8. Producer Responsibilities

The producer is responsible for emitting events conforming to the contract, attaching metadata, not leaking secrets, and ensuring events reflect confirmed facts.

## 9. Subscribing and Processing Events on Consumers

Consumers receive events, validate contracts, and perform appropriate processing.

### 9.1. Subscriptions

A subscription specifies the event type, channel, filter, consumer group, and delivery options. One consumer can subscribe to multiple event types.

### 9.2. Deserialization and Validation

Consumers verify content type, schema version, and required fields before processing. Never blindly trust a message simply because it came from an internal broker.

### 9.3. Handlers

Handlers execute the corresponding business logic. Separate message ingestion from domain logic so handlers can be tested independently.

### 9.4. Acknowledgements

Consumers confirm message processing according to broker semantics. With some brokers, an ack removes the message from the queue; with streaming platforms, an offset is committed.

### 9.5. Consumer Groups

Consumer groups let multiple workers share partition or message processing. Distribution and ordering semantics depend on the platform.

### 9.6. Consumer Lifecycle

Consumers must handle startup, reconnects, graceful shutdown, rebalances, and draining in-flight messages. Abruptly killing the process can cause messages to be redelivered.

### 9.7. Handler Failures

If a handler fails, the consumer needs policies for retry, nack, requeue, or dead-lettering. Never ack before critical side effects are durably recorded.

### 9.8. Consumer Ownership

Each subscription should have a clear owner and purpose. This aids managing permissions, capacity, and schema changes.

## 10. Synchronous and Asynchronous Delivery

Integration events are usually processed asynchronously, though a DSL can support multiple delivery styles.

| Style | How it works | Suitable when |
|---|---|---|
| Synchronous call | Caller waits for response | Result needed immediately |
| Asynchronous event | Producer emits, consumer processes later | No need to wait for each consumer |
| Webhook | System sends HTTP callback | Partner integrations |
| Streaming | Consumer reads continuously from log/stream | Continuous data or high throughput |
| Queue-based work | Workers pull and process messages | Background jobs and task distribution |

### 10.1. Synchronous Integration

The producer calls an API directly and waits for a response. Simple when immediate results are required, though it couples availability and latency.

### 10.2. Asynchronous Integration

The producer sends a message to the broker and continues. Consumers can process later and retry on transient failures. The producer depends less on consumer uptime.

### 10.3. Webhooks

Webhooks are HTTP requests sent to a registered endpoint when an event occurs. Signature verification, retries, timeouts, replay protection, and endpoint management are required.

### 10.4. Streaming

Streams store events in log or partition order, allowing consumers to replay within a retention window. Suits continuous data and offset-based processing.

### 10.5. Queues

Queues distribute work among workers. Messages are typically handled by one worker in a group, depending on acknowledgement and redelivery configuration.

### 10.6. Choose by Semantics

Do not pick asynchronous merely because it sounds scalable. If the caller must know immediately whether an operation succeeded, command/reply or a synchronous API may be more appropriate.

## 11. Routing, Filtering, and Subscription Rules

The event bus must know which channels or consumers receive an event.

### 11.1. Topic Routing

Topics typically group events by domain or event type. Consumers subscribe to relevant topics and receive messages per broker policy.

### 11.2. Routing Keys

Routing keys can be based on event type, tenant, region, or entity key. Never place sensitive data inside routing keys if broker metadata is broadly observable.

### 11.3. Content-Based Filtering

Consumers can opt into events matching a condition, such as `region == "VN"` or `eventType == "OrderConfirmed"`. Filters should be type-checked and bounded in complexity.

### 11.4. Subscription Filters vs. Business Rules

Filters decide which messages are delivered to a consumer. Business rules decide how to process a message once received. Keep the two separate for explainability and auditing.

### 11.5. Wildcard Subscriptions

Wildcards can subscribe to a group of events, such as `sales.order.*`. Restrict namespaces so consumers do not accidentally receive out-of-scope events.

### 11.6. Fan-Out

Fan-out delivers one event to multiple independent subscriptions. Each consumer can have its own retries and processing state.

### 11.7. Competing Consumers

Multiple workers in the same consumer group share load. This raises throughput, but requires per-key ordering handling and preventing two workers from unexpectedly processing the same message concurrently.

### 11.8. Dynamic Subscriptions

If subscriptions are created from user configuration, check subscribe permissions and restrict allowed channels. Never let tenants freely subscribe to all internal topics.

## 12. Ordering and Partitioning

Event order can matter for state transitions of the same entity.

### 12.1. Global Ordering

Global ordering guarantees a single total order across all events in a stream. It usually limits parallelism and is not offered by every broker.

### 12.2. Per-Key Ordering

A common option is guaranteeing order within the same partition or key. For instance, all events for an `orderId` go to the same partition.

### 12.3. Partition Keys

Partition keys determine how messages are distributed. Pick an aggregate ID or entity ID when preserving order per entity is required.

### 12.4. Out-of-Order Events

Consumers may receive newer versions before older ones due to retries, multiple producers, or multiple channels. Payloads can carry aggregate versions or sequence numbers for detection.

### 12.5. Event Time vs. Processing Time

Event time is when the occurrence happened; processing time is when the consumer processes it. The two can diverge widely when queues back up or messages are replayed.

### 12.6. Late Arrivals

Late-arriving events can temporarily leave read models out of order. Consumers need policies for stale events, watermarks, or reconciliation depending on the workload.

### 12.7. Do Not Assume Cross-Topic Ordering

Two independent topics usually have no global ordering between them. If a consumer requires ordering across event types, define explicit sequence numbers or workflow contracts.

## 13. Delivery Guarantees

Delivery guarantees describe how messages reach consumers and how many times processing may occur.

| Guarantee | Meaning | Consequence |
|---|---|---|
| At-most-once | Messages may be lost, never redelivered | Must tolerate loss or have a recovery source |
| At-least-once | Messages are redelivered until acknowledged per policy | Duplicate processing is possible |
| Effectively-once | Combines delivery and idempotent processing for single business effect | Requires deduplication and proper transactions |
| Exactly-once | Once semantics within a platform-defined scope | Does not automatically cover all external side effects |

### 13.1. At-Most-Once

Messages can be lost if a consumer crashes before finishing or acknowledges too early. Suitable when occasional event loss is acceptable or data can be reconstructed.

### 13.2. At-Least-Once

The broker or producer retries until acknowledgement conditions are met. Consumers must tolerate duplicates since messages may be delivered multiple times.

### 13.3. Exactly-Once Semantics

A platform may provide exactly-once within a specific transaction boundary or pipeline. This does not mean emails, payment APIs, or external databases automatically execute only once.

### 13.4. Effectively-Once Processing

Consumers can combine event IDs, inbox tables, unique constraints, and transactions to ensure business side effects are recorded once even when messages are redelivered.

### 13.5. Acknowledgement Timing

Acking before side effects risks losing work if the process dies afterward. Acking after side effects risks duplicates if the process dies before acking. Idempotency is essential to the design.

## 14. Idempotency and Duplicate Message Handling

An idempotent handler produces the same final state whether the same event is processed once or multiple times.

### 14.1. Why Do Duplicates Occur?

Duplicates can result from producer retries, broker redeliveries, consumer crashes, acknowledgement timeouts, replays, or subscription misconfiguration.

### 14.2. Event IDs and Deduplication

Consumers store processed event IDs. If an already-seen ID arrives again, completed side effects can be skipped.

### 14.3. Inbox Pattern

An inbox table records the message ID and processing status in the same transaction as business updates. A unique constraint on the message ID prevents duplicate processing within the database transaction scope.

### 14.4. Idempotent Updates

Instead of adding an amount every time an event arrives, a consumer can record a unique transaction ID or perform a version-guarded state update. Design around actual side effects.

### 14.5. External APIs

If a handler calls a payment or email provider, pass an idempotency key if supported by the provider. Otherwise, reconciliation or uncertainty-handling procedures are required.

### 14.6. Retention of Deduplication Records

If inbox records are deleted too early, a later replayed event could trigger side effects again. Retention must align with broker retention and replay capabilities.

### 14.7. Idempotency Scope

One event may be processed by multiple independent consumers. Deduplication keys must include consumer identity or handler scope so one consumer does not block another.

## 15. Retries, Backoff, and Dead-Letter Queues

Not all errors are equal. Retry policies must distinguish temporary errors from errors that retrying cannot fix.

### 15.1. Transient Failures

Examples include network timeouts, broker unavailability, or temporary database connection rejections. Retrying after a pause may succeed.

### 15.2. Permanent Failures

Invalid schemas, missing required fields, or domain rule violations rarely fix themselves. Continuous retries only add load.

### 15.3. Exponential Backoff

Wait intervals can grow exponentially, capped at a maximum and combined with jitter so consumers do not retry in lockstep.

### 15.4. Retry Limits

Cap retry count or total retry duration. Once exceeded, move the message to a dead-letter queue or an error state requiring intervention.

### 15.5. Dead-Letter Queues

A DLQ stores messages that cannot be processed under the primary policy. Record the reason, attempt count, timestamps, and metadata needed for investigation.

### 15.6. Poison Messages

A poison message repeatedly crashes or fails handlers due to bad data or bugs. DLQs and retry limits prevent a single message from blocking an entire queue.

### 15.7. Re-Drive

After fixing the root cause, operators can replay messages from the DLQ. Re-driving must check schemas, idempotency, and ordering before running.

### 15.8. Retries Can Reorder Messages

A message retried for a long time may be processed after a newer message. For ordered data, use partitioning strategies, sequence checks, or pause partitions per policy.

## 16. Transactional Outbox and Inbox

Outbox and inbox are two patterns for managing transaction boundaries between databases and message brokers.

### 16.1. The Dual-Write Problem

A service may need to update a database and publish an event. If the two operations are not in the same transaction, one can succeed while the other fails.

### 16.2. Outbox Pattern

Within a single transaction, the service updates business tables and writes an outbox record. A relay reads unpublished records, sends them to the broker, and marks them processed. If the relay crashes, records may be sent again, so consumers still need idempotency.

### 16.3. Outbox Schema

An outbox record may include event ID, aggregate ID, event type, schema version, payload, `occurredAt`, `createdAt`, and `publishedAt`.

### 16.4. Polling Relay

A relay periodically queries unsent outbox records. Batching, locking, or claim mechanisms are needed so multiple relays do not unintentionally publish the same record concurrently.

### 16.5. CDC Relay

Change Data Capture reads changes to the outbox table from the transaction log and publishes them. This avoids polling, at the cost of operating connectors and offsets.

### 16.6. Inbox Pattern

The consumer records the event ID in an inbox table within the same transaction as business state updates. When redelivered, the unique key detects duplicates.

### 16.7. Transaction Boundaries

Outbox/inbox synchronize database updates with messaging within a specific transaction boundary. They do not automatically create an atomic distributed transaction across all services.

## 17. Event Schemas and Serialization Formats

Producers and consumers must exchange payloads using compatible schemas and formats.

### 17.1. JSON

JSON is human-readable and widespread in HTTP, webhooks, and brokers. Types, nullability, numeric precision, and date/time representations must be defined.

### 17.2. Avro

Avro typically uses schemas and schema IDs for compact serialization and schema evolution. Compatibility depends on registry rules and how reader/writer schemas are applied.

### 17.3. Protocol Buffers

Protobuf provides binary encoding and field numbering. Never reuse deleted field numbers; follow compatibility rules when modifying fields.

### 17.4. XML

XML fits enterprise systems or partners using XML schemas. Parsers must be configured safely and namespaces/schemas managed.

### 17.5. Content Type

The envelope should explicitly specify format and encoding. Consumers should not guess formats from raw payload bytes.

### 17.6. Decimals and Currency

Do not arbitrarily use floating-point types for monetary amounts. Use decimal representations or structures containing amount and currency.

### 17.7. Date/Time

Use `Instant` or timestamps with explicit timezones. Distinguish local dates, local date-times, and instants; never assume all consumers share the same timezone.

### 17.8. Optional and Null

Schemas must distinguish absent fields, null fields, and fields with default values. These states can have different semantics when updating consumer state.

## 18. Schema Evolution and Compatibility

Event contracts are often used by many consumers over long periods. Schema evolution must be managed so producers and consumers can deploy independently.

### 18.1. Backward Compatibility

New consumers can read old events. For example, a new consumer adds an optional field while still accepting payloads from earlier versions.

### 18.2. Forward Compatibility

Old consumers can read new events if they ignore unknown fields and the schema permits it. Not every format or implementation automatically has this property.

### 18.3. Full Compatibility

Full compatibility requires supporting both newer and older reader/writer versions according to registry policy. Define the exact version range being compared.

### 18.4. Adding Optional Fields

Adding optional fields is usually more compatible than adding required fields. However, older consumers will not understand new semantics if the field alters business meaning.

### 18.5. Removing Fields

Removing fields can break consumers still reading them. Mark them deprecated, monitor usage, and remove them in a new major version or new event type.

### 18.6. Renaming Fields

Renaming is effectively removing an old field and adding a new one. If migration is needed, maintain aliases or emit a new event version during transition.

### 18.7. Changing Field Types

Changing `String` to `Integer` or altering numeric precision can be incompatible. Use a migration or a new field with clear semantics.

### 18.8. Changing Meaning

Changing a field's meaning while keeping its name and type is dangerous because schema checkers cannot catch it. Semantics must be treated as part of the contract.

### 18.9. Versioning Strategies

Versions can live in the event type, envelope metadata, or schema registry. What matters is that producers, consumers, and tooling can identify schemas accurately.

### 18.10. Consumer-Driven Contract Testing

Consumers can publish the fields and semantics they depend on. Producers verify whether changes break committed contracts.

## 19. Event Transformation and Integration Mapping

An integration flow may need to rename fields, convert types, filter, or combine data.

### 19.1. Field Mapping

For example, the source has `customer_id` while the target expects `customerId`. Mappings should be explicit and type-checked.

~~~text
transform CustomerRegistered to crm.CustomerCreated {
    map customerId = source.customerId
    map emailAddress = source.email
    map createdAt = source.registeredAt
}
~~~

### 19.2. Type Conversion

Converting timestamps, decimals, enums, or identifiers requires clear rules. If conversion fails, the flow must raise an error or route the message to an error channel.

### 19.3. Enrichment

A consumer or integration service may fetch extra data from another source. Enrichment increases coupling and latency; timeouts, caching, and provenance of enriched data are needed.

### 19.4. Filtering

Irrelevant events can be skipped before processing. Filters must define behavior for missing/null fields and avoid mistakenly dropping messages needed for consumer state.

### 19.5. Splitting

One event can be split into multiple messages or tasks. Attach correlation IDs and define ordering if the resulting messages are related.

### 19.6. Aggregation

Multiple events can be aggregated into a single result, such as counting items or computing order status. Time windows, late events, and duplicate handling must be defined.

### 19.7. Transformation Versioning

Mapping logic is also part of the integration contract. Versioning transformations helps reproduce how historical events were converted.

## 20. Orchestration and Choreography

Event-driven integration can coordinate processes in two common styles.

### 20.1. Choreography

Each service emits events upon completing its work; other services react to those events. No central coordinator holds the entire sequence.

~~~mermaid
flowchart LR
    A[Order Service] -->|OrderPlaced| B[Inventory Service]
    B -->|InventoryReserved| C[Payment Service]
    C -->|PaymentAuthorized| D[Shipping Service]
    D -->|ShipmentCreated| E[Notification Service]
~~~

Choreography reduces dependence on an orchestrator, but can make business flows harder to observe as service count grows.

### 20.2. Orchestration

A workflow or orchestrator manages progress, sends commands, and awaits events/replies from each service. It offers a centralized view of process state.

~~~mermaid
flowchart TD
    A[Order Workflow] --> B[Reserve inventory command]
    B --> C[Inventory result event]
    C --> D[Authorize payment command]
    D --> E[Payment result event]
    E --> F[Create shipment command]
~~~

### 20.3. Choosing a Model

Choreography fits independent reactions and relatively simple flows. Orchestration fits multi-step processes with timeouts, compensation, and end-to-end state tracking. Both models can be combined.

### 20.4. Avoiding Event Loops

If service A emits an event causing B to emit an event that causes A to reprocess and emit again, a loop can occur. Clear event types, causation metadata, idempotency, and rules preventing reactions to self-emitted events are needed when appropriate.

### 20.5. Process Managers

A process manager retains state for long-running processes and decides next steps when events arrive. It requires correlation keys, timeouts, persistence, and recovery.

## 21. Sagas and Distributed Processes

A Saga is a pattern coordinating multiple local transactions into a long-running business process, with compensation when later steps fail.

### 21.1. Local Transactions

Each service executes transactions on data it owns. No single database transaction needs to span all services.

### 21.2. Compensation

If a step fails after earlier steps committed, the system can run compensating actions, such as cancelling a reservation or issuing a refund. Compensation is a new business action, not a physical rollback of all history.

### 21.3. Event-Triggered Sagas

An event can trigger a saga instance. A correlation ID or business key identifies which instance to update.

### 21.4. Timeouts

Sagas need timeouts for waiting steps. Upon expiration, the process manager can retry, escalate, or run compensation.

### 21.5. Duplicates and Out-of-Order Events

Saga handlers must be idempotent and validate state transitions. Late events must not move a saga backward into an older state.

### 21.6. Persisted State

Persist saga state so processes recover after restarts. Never hold state solely in worker memory.

### 21.7. Compensation Failures

Compensation itself can fail. Retries, escalation, and manual-intervention states are required.

## 22. Event Sourcing and Integration Events

Event sourcing and integration events are related, not synonymous.

### 22.1. Event Sourcing

Event sourcing stores domain events as the source of truth for aggregate state. Current state is rebuilt by applying events in order.

### 22.2. Integration Events

Integration events are published to external systems or other bounded contexts. They are typically public contracts and may differ from internal domain events.

### 22.3. Domain Events

Domain events express significant occurrences within a domain model. They may be consumed internally within the same transaction or translated into integration events.

### 22.4. Do Not Expose Every Domain Event Externally

Domain events may contain internal details or change frequently. Only events with meaningful stability and proper contracts should be published externally.

### 22.5. Event Stores vs. Message Brokers

Event stores persist history for rebuilding state; message brokers distribute messages to consumers. A system may use both, with distinct purposes and retention.

### 22.6. Snapshots

Event-sourced aggregates can use snapshots to speed up replay. Snapshots do not replace event history and require their own schema versioning.

## 23. Security of Integration Events

Events pass through brokers, logs, consumers, and external partners. Security must cover both messages and transport channels.

### 23.1. Authentication

Producers and consumers must authenticate to brokers or webhook endpoints using appropriate identities. Never rely solely on topic names or network location.

### 23.2. Authorization

Producers may publish only to granted event types/channels; consumers may subscribe only to required channels. Tenants must never read another tenant's events.

### 23.3. Transport Encryption

Use TLS for broker and webhook connections. Manage certificates and trust policies appropriately.

### 23.4. Payload Encryption

If messages contain sensitive data requiring protection even inside brokers or storage, payloads can be encrypted at the application layer. Key management and rotation must be defined.

### 23.5. Data Minimization

Send only fields consumers genuinely require. Avoid putting passwords, access tokens, or unnecessary personal data into events.

### 23.6. Tenant Isolation

Partitions, topics, ACLs, and encryption contexts must respect tenant boundaries. Never treat a tenant ID inside a payload as proof of authorization.

### 23.7. Replay Protection

Valid events may be replayed. Use event IDs, timestamps, nonces, or sequences according to the threat model; consumers still require idempotency.

### 23.8. Webhook Signatures

Webhooks can use HMAC or digital signatures over the body and key metadata. Consumers verify signatures, timestamps, and replay windows before processing.

### 23.9. Secret Rotation

Broker credentials and webhook signing keys require rotation. Support bounded overlap periods accepting both old and new keys.

### 23.10. Auditing and Retention

Control who reads events, retention durations, and export permissions. Logs must not duplicate entire sensitive payloads.

## 24. Observing and Operating Event Integration

Event-driven systems require tooling to understand message flows and detect backlogs or failures.

### 24.1. Correlation IDs

Use correlation IDs across requests, events, commands, and workflows to trace a single business operation.

### 24.2. Distributed Tracing

Traces can include producer spans, publish spans, broker propagation, and consumer spans. Not all brokers propagate context identically; standardize propagation.

### 24.3. Metrics

Monitor publish rate, consume rate, processing latency, queue depth, consumer lag, retry count, DLQ count, and error rate.

### 24.4. Structured Logs

Log event ID, type, version, source, consumer, and processing outcome. Redact or omit payloads per policy.

### 24.5. Consumer Lag

Lag is the gap between the latest message and the position a consumer has processed. Rising lag can indicate low throughput, repeated errors, or stopped consumers.

### 24.6. Backlogs and Capacity

Track queue depth and backlog growth rate. Adding workers may help, but partitions, downstream capacity, and ordering must be checked.

### 24.7. DLQ Monitoring

A DLQ must not be where messages go to be forgotten. Maintain dashboards, alerts, owners, and re-drive procedures.

### 24.8. Schema Error Metrics

Monitor deserialization errors, unsupported versions, and compatibility failures to detect unsynchronized producer rollouts.

### 24.9. Event Catalog

A catalog lists event types, owners, schemas, producers, consumers, channels, and retention. It helps integration teams locate contracts and assess impact.

### 24.10. Operational Runbooks

Every critical event flow should have runbooks for broker outages, backlogs, poison messages, replays, and consumer deployments.

## 25. Testing Integration Events

Testing must verify contracts, routing, delivery, and consumer behavior.

### 25.1. Schema Tests

Verify event payloads match schemas, required fields, types, formats, and versions.

### 25.2. Producer Contract Tests

Verify producers emit the right event types, metadata, and payloads when business transitions occur.

### 25.3. Consumer Contract Tests

Verify consumers accept supported event versions and handle optional/unknown fields per policy.

### 25.4. Routing Tests

Verify topics, routing keys, filters, and subscriptions so events reach the intended consumers.

### 25.5. Duplicate Delivery Tests

Send the same event ID multiple times and verify side effects are recorded once per the idempotency design.

### 25.6. Ordering Tests

Send events for the same aggregate in order and intentionally out of order to verify sequence handling.

### 25.7. Retry and DLQ Tests

Simulate transient and permanent failures. Verify backoff, retry limits, DLQ metadata, and re-drive.

### 25.8. Outbox/Inbox Tests

Test database rollbacks, broker outages, relay crashes, and consumer crashes around commit/ack points.

### 25.9. End-to-End Tests

Use a broker or equivalent test environment to verify producer, broker, consumer, and side effects across the entire flow.

### 25.10. Load Tests

Measure throughput, latency, backlogs, consumer lag, and recovery when downstream systems slow down.

### 25.11. Security Tests

Verify ACLs, tenant isolation, TLS, webhook signatures, replays, payload redaction, and secret leakage.

### 25.12. Replay Tests

Replay a range of historical events into a test environment and verify read models or consumer outputs can be reconstructed per policy.

## 26. Declaring Event Flows in a DSL

An integration DSL can describe events, channels, producers, and consumers within a single model.

~~~text
event OrderConfirmed {
    version = 1
    data {
        orderId: UUID
        customerId: UUID
        total: Money<VND>
        confirmedAt: Instant
    }
}

channel orders {
    kind = topic
    delivery = AT_LEAST_ONCE
    retention = 7 days
}

producer OrderService {
    publish OrderConfirmed to orders
    key = event.orderId
}

consumer InventoryService {
    subscribe OrderConfirmed from orders
    group = "inventory-reservation"

    handler reserveInventory {
        idempotencyKey = event.id
        timeout = 10 seconds
        retry {
            attempts = 5
            backoff = exponential
        }
        deadLetter = "orders.dlq"
    }
}
~~~

### 26.1. Event Declarations

Declare events and schemas independently of brokers. This keeps contracts reusable when switching transports.

### 26.2. Channel Declarations

Channels define transport-specific properties such as topic, queue, retention, partitions, or acknowledgements. The DSL should separate general attributes from broker-specific ones.

### 26.3. Producer Bindings

Producer bindings connect event types to channels and can define partition keys, serializers, and transaction/outbox policies.

### 26.4. Consumer Bindings

Consumer bindings specify event types, groups, filters, handlers, timeouts, and retry policies.

### 26.5. Handler Mapping

Handlers receive schema-typed events and pass them into business logic. Define behavior when handlers fail or time out.

### 26.6. Policy Validation

Validators can check that event schemas exist, producers have publish permission, consumers have subscribe permission, and retry/DLQ settings are properly configured.

## 27. Common Mistakes

### 27.1. Confusing Events with Commands

Events describe what happened; commands request actions. Confusing them makes ownership of decisions unclear between producers and consumers.

### 27.2. Publishing Events Before Transaction Commit

Consumers may act on an event whose underlying business change later rolls back. Use an outbox or proper transaction coordination.

### 27.3. Assuming Messages Are Delivered Only Once

At-least-once delivery can produce duplicates. Consumers need idempotency and deduplication.

### 27.4. Acking Too Early

Acking before side effects are recorded risks losing work on a consumer crash. Define explicit acknowledgement boundaries.

### 27.5. Not Handling Poison Messages

Infinite retries can block partitions or generate heavy load. Set retry limits and DLQs.

### 27.6. Arbitrarily Changing Schemas

Changing field types or meanings can break running consumers. Use compatibility checks, versions, and planned rollouts.

### 27.7. Relying on Global Ordering

Brokers usually guarantee ordering only within specific scopes. Use partition keys, sequences, and state validation when per-entity order matters.

### 27.8. Oversized Payloads

Huge events increase network, broker storage, and consumer memory costs. Send references to object storage when permissions and lifecycles are managed.

### 27.9. Putting Secrets in Events

Messages may be stored, replayed, and read by many consumers. Never emit credentials or tokens in payloads.

### 27.10. No Contract Owner

Consumers do not know who manages the event or whom to coordinate with when schemas change. Every contract needs a clear owner.

### 27.11. Ignoring DLQs

Failed messages moved to a DLQ without alerts or owners become forgotten business errors.

### 27.12. Using Events to Replace Every API

Not every interaction calls for events. Queries need responses, commands need confirmations, and events broadcast facts. Pick message styles by semantics.

### 27.13. Assuming Exactly-Once Eliminates All Duplicates

Broker guarantees usually cover specific boundaries. Side effects in external systems still require idempotency or reconciliation.

### 27.14. Uncontrolled Consumer Fan-Out

One event can trigger many systems and create cascading load. Maintain a catalog, capacity planning, rate limits, and subscription permissions.

## 28. Design Principles for Integration Events in a DSL

A well-designed integration DSL should describe event contracts and message operations clearly, safely, and testably.

### 28.1. Events Reflect Business Facts

Use past-tense names and stable semantics. Separate events from commands, queries, and database details.

### 28.2. Typed and Versioned Contracts

Declare schemas, field semantics, units, nullability, required status, and compatibility policies. Assign an owner to each event.

### 28.3. Consistent Envelopes

Standardize event ID, type, source, timestamp, correlation, causation, content type, and schema version.

### 28.4. Producers Publish After Commit

Use an outbox or proper transaction mechanism to avoid events diverging from business state.

### 28.5. Idempotent Consumers

Design handlers to withstand duplicates, redeliveries, and replays. Use inbox/deduplication where needed.

### 28.6. Explicit Delivery Semantics

Declare at-most-once, at-least-once, or platform-specific semantics. Never claim exactly-once beyond guaranteed transaction boundaries.

### 28.7. Keyed Ordering

Choose partition keys and sequence strategies when order per aggregate matters. Never assume global ordering unless the transport supports it.

### 28.8. Bounded Retries

Classify transient/permanent failures, use backoff and DLQs. Have owners and re-drive processes.

### 28.9. Controlled Schema Evolution

Check compatibility in pipelines, deploy compatible consumers before producers emit new schemas, and maintain old contracts as long as necessary.

### 28.10. End-to-End Security

Authenticate producers/consumers, authorize channels, encrypt transports, minimize payloads, and protect tenant boundaries.

### 28.11. Observability

Use correlation IDs, tracing, metrics, structured logs, an event catalog, and operational runbooks.

### 28.12. Separate Contracts from Transports

Event models should be independent of Kafka, AMQP, HTTP webhooks, or specific brokers. Channel bindings hold transport-specific settings.

### 28.13. Test Failure Modes

Test duplicates, out-of-order arrivals, timeouts, retries, DLQs, schema mismatches, broker outages, and replays.

### 28.14. Manage Lifecycle

Establish retention, deprecation, ownership, access, replay, and deletion policies for event data.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Integration Event | Message announcing an occurrence so other systems can react |
| Producer | Component creating and emitting events |
| Consumer | Component receiving and processing events |
| Event Contract | Agreement on event name, schema, semantics, and version |
| Event Envelope | Metadata wrapper surrounding the payload |
| Payload | Business data of the message |
| Event Bus | Infrastructure receiving and routing events |
| Message Broker | Component transporting, storing, and distributing messages |
| Topic | Logical channel for publishing/subscribing messages |
| Queue | Queue distributing messages to workers |
| Subscription | Registration to receive a group of events |
| Routing Key | Value used to route messages |
| Fan-out | Distributing one event to multiple independent consumers |
| Consumer Group | Group of workers sharing message processing |
| Partition Key | Key determining partition and often preserving per-entity ordering |
| At-least-once | Delivery may repeat; consumers must tolerate duplicates |
| At-most-once | Delivery never redelivers, though messages may be lost |
| Exactly-once Semantics | Single-processing guarantee within a platform-defined scope |
| Idempotency | Repeated processing produces no extra business effect |
| Deduplication | Detecting and skipping duplicate messages |
| Dead-letter Queue | Storage for messages unprocessable under the retry policy |
| Retry Backoff | Increasing wait interval between retry attempts |
| Transactional Outbox | Writing events to an outbox in the business transaction, then relaying |
| Inbox Pattern | Recording received/processed messages to prevent duplicates |
| Schema Registry | Service managing schemas and compatibility |
| Schema Evolution | Process of evolving schemas over time |
| Correlation ID | Identifier linking messages belonging to the same process |
| Causation ID | Identifier pointing to the message that caused the current message |
| Choreography | Services react to events without a central coordinator |
| Orchestration | Central coordinator manages process progression |
| Saga | Distributed process composed of local transactions and compensation |
| Event Sourcing | Storing events as the source of truth to reconstruct state |
| Event Replay | Replaying historical events to reprocess or rebuild read models |
| Consumer Lag | Gap between the latest message and the consumer's processed position |
| DLQ Re-drive | Returning messages from the DLQ to processing after fixing errors |

Integration events enable applications to coordinate around facts that have occurred and published message contracts. In a DSL, events need clear schemas, versions, envelopes, producers, consumers, and channel bindings; the runtime must define delivery guarantees, ordering, acknowledgements, retries, idempotency, and error handling. When combined with outbox/inbox, schema compatibility, security, tracing, catalogs, and failure-mode testing, an event-driven system can scale across many consumers while preserving consistency, traceability, and operational reliability.
