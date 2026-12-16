# Declaring Destination, Headers, and Payload

## 1. Objective and Context

A Spring system does not exchange data solely over HTTP. Services also send and receive messages over Kafka, RabbitMQ, or a JMS-compatible broker. For example, `checkout-service` emits an `OrderCreated` event, `inventory-service` receives `ReservationRequested`, and `notification-service` receives details to send emails. These services may be deployed and released independently; therefore, a change in destination, header, or payload can break integration even when no HTTP request fails.

In contract testing for messaging, three components must be clearly specified:

- **Destination:** which logical channel/topic/queue the message is sent to.
- **Headers:** metadata accompanying the message, such as content type, event type, schema version, correlation ID, or partition key.
- **Payload:** business content that the producer sends and the consumer must be able to read.

If you verify only the payload and ignore the destination, the producer may emit valid JSON to the wrong topic. If you verify only the destination without headers, the consumer may fail to distinguish event types or deserialize with the right content type. If you verify only headers while the payload has the wrong structure, the consumer can still fail during processing.

This lesson belongs to the **Spring Messaging** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. The module practices automating contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, contract versioning, and CI/CD integration.

The focus of this lesson is how to declare message contracts using the **Spring Cloud Contract (SCC) messaging DSL**, how to map destinations with Spring Cloud Stream/Kafka/Rabbit, and how to specify headers and payloads for producer/consumer testing. The lesson contrasts Pact message testing to distinguish the two models.

After this lesson, you will be able to:

1. Distinguish destination, binding name, broker address, and consumer group.
2. Declare destinations along with headers/payloads in the SCC messaging DSL.
3. Distinguish producer contracts using `outputMessage`/`sentTo` from consumer contracts using `input`/`messageFrom`.
4. Design meaningful headers and avoid putting unnecessary transport metadata into contracts.
5. Describe JSON payloads with objects, arrays, required fields, and optional data.
6. Map destinations with Spring Cloud Stream functional bindings.
7. Verify that producers emit the right messages and consumers handle them properly.
8. Organize test data, versioning, and CI to avoid message contract drift across services.

## 2. Structure of a Message Contract

A message on a broker can typically be pictured as:

~~~text
Message
  |
  +-- Destination / topic / queue
  |
  +-- Headers / metadata
  |      +-- content type
  |      +-- event type
  |      +-- schema version
  |      +-- correlation id
  |      +-- transport-specific metadata
  |
  +-- Payload / body
         +-- event id
         +-- aggregate id
         +-- occurred at
         +-- business data
~~~

Example producer emitting an event:

~~~text
Destination: orders.v1
Headers:
  contentType: application/json
  eventType: OrderCreated
  schemaVersion: 1
  correlationId: corr-1001
Payload:
  eventId: evt-1001
  orderId: ORD-1001
  status: CREATED
~~~

Contracts should focus on the parts consumers actually rely on. Broker-specific delivery tags, offsets, redelivery counts, or connection metadata are generally not part of the business contract unless consumer code directly uses them and the team intentionally commits to that behavior.

## 3. Destination, Binding Name, and Broker Address Are Three Different Concepts

These terms are frequently mixed up:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Destination** | Logical message destination in contract/messaging integration | `orders.v1` |
| **Spring Cloud Stream binding name** | Binding name used by the function/consumer bean | `orderCreated-out-0` |
| **Broker resource** | Actual topic/queue/exchange managed by the broker | Kafka topic `orders.v1` |
| **Broker address** | Server/cluster network address | `kafka.internal:9092` |
| **Consumer group** | Group of consumers sharing partition/message consumption | `checkout-projection` |

Example Spring Cloud Stream configuration:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.v1
        orderCreated-in-0:
          destination: orders.v1
          group: checkout-projection
~~~

In the example:

- `orderCreated-out-0` and `orderCreated-in-0` are binding names.
- `orders.v1` is the destination mapped to a topic/queue by the binder.
- `checkout-projection` is the consumer group.
- The Kafka broker address is configured elsewhere, typically per environment.

If the contract specifies destination `orders.v1`, do not replace it with `kafka.internal:9092`. The broker address is connection infrastructure, not the logical message destination name.

### Why Is a Consumer Group Usually Not a Destination?

One Kafka topic can have multiple independent consumer groups. `checkout-projection` and `reporting-projection` can both read `orders.v1` with separate offsets and lifecycles. Folding the group into the destination name couples the contract to a deployment topology and fails to reflect the topic the producer actually sends to.

However, if a consumer group or routing key is part of committed behavior, test it at the proper adapter/configuration layer. Do not automatically put every piece of broker metadata into the message contract.

## 4. Producer Contracts in Spring Cloud Contract: outputMessage and sentTo

For producers, the SCC messaging DSL typically describes emitted messages using the `outputMessage` block. The destination is declared via `sentTo`, while `headers` and `body` describe the sent message.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created"
    input {
        triggeredBy("publishOrderCreated()")
    }
    outputMessage {
        sentTo("orders.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        body(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED"
        )
    }
}
~~~

Meaning:

- **label** identifies the message scenario in the contract.
- **triggeredBy** points to the action the test must call to trigger the producer.
- **sentTo** describes the destination the producer must send to.
- **headers** describes the expected metadata.
- **body** describes the payload.

The generated producer test requires a base class or test configuration to execute `publishOrderCreated()` and observe the emitted message. A contract does not generate business events in the application on its own; it specifies the behavior to verify.

Label naming and message contract syntax must follow the Spring Cloud Contract version used by your project. The syntax above illustrates the common Groovy messaging DSL; align plugin, test framework, and messaging integration with your Spring Cloud release train.

## 5. The Destination in a Producer Contract Must Match Where the Producer Sends

Suppose the producer code is:

~~~java
public class OrderEventPublisher {
    private final StreamBridge streamBridge;

    public OrderEventPublisher(StreamBridge streamBridge) {
        this.streamBridge = streamBridge;
    }

    public void publish(OrderCreated event) {
        streamBridge.send("orderCreated-out-0", event);
    }
}
~~~

Binding configuration:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreated-out-0:
          destination: orders.v1
~~~

In the contract, `sentTo("orders.v1")` describes the message destination. Producer code sends via binding name `orderCreated-out-0`, and the binding maps to `orders.v1`.

This is why you should not change `sentTo("orders.v1")` to `sentTo("orderCreated-out-0")` just because that name appears in Java code. Destination and binding name may match in simple setups, but they are not the same concept.

With other adapters or binders, how the destination is observed may differ. Configure the message verifier to monitor the exact logical destination used by the integration layer.

## 6. Consumer Contracts in Spring Cloud Contract: input and messageFrom

On the consumer side, the contract describes the message the consumer receives from a destination and the shape it needs to process. The SCC DSL can use the `input` block with `messageFrom`, `messageHeaders`, and `messageBody`.

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created_received"
    input {
        messageFrom("orders.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED"
        )
    }
}
~~~

Reading the contract from the consumer perspective:

- The consumer receives the message from logical destination `orders.v1`.
- Headers specify content type, event type, and schema version.
- The payload contains `eventId`, `orderId`, and `status`.

A consumer contract should not declare fields that the consumer does not read or has no reason to depend on. If the consumer only needs `orderId` and `status`, do not lock every internal telemetry field of the producer.

## 7. Producer and Consumer DSLs Are Not Interchangeable Ways to Write the Same Thing

| Purpose | Producer contract | Consumer contract |
| --- | --- | --- |
| Behavior | Producer emits message | Consumer receives and processes message |
| Common DSL block | `outputMessage` | `input` |
| Destination | `sentTo(...)` | `messageFrom(...)` |
| Headers | `headers { ... }` | `messageHeaders { ... }` |
| Payload | `body(...)` | `messageBody(...)` |
| Test trigger | `triggeredBy(...)` or base test setup | Message fed into consumer adapter/test |
| What to verify | Producer emits the right message | Consumer handles the received message properly |

Do not write `sentTo` in a consumer contract merely because a message is sent to a listener function. Consumers receive messages from a destination; producers send messages to a destination.

An application can be both producer and consumer. For example, `order-service` emits `OrderCreated` and receives `PaymentAuthorized`. In that case, create separate contract scenarios for each direction, with destination/headers/payload tailored to each message type.

## 8. Declaring Headers in the DSL

Headers are metadata attached to a message. A JSON event might have:

~~~text
contentType: application/json
eventType: OrderCreated
schemaVersion: 1
correlationId: corr-1001
~~~

SCC example:

~~~groovy
headers {
    header("contentType", applicationJson())
    header("eventType", "OrderCreated")
    header("schemaVersion", "1")
    header("correlationId", "corr-1001")
}
~~~

Header names and types must match how the message verifier/binder converts metadata. On some transports, header values may be encoded as byte arrays or strings; do not assume every header is stored by the broker as a Java `String`.

### Headers That Often Have Contract Significance

| Header | When consumers need it | Example |
| --- | --- | --- |
| `contentType` | Select serializer/deserializer or converter | `application/json` |
| `eventType` | Dispatch to the matching handler | `OrderCreated` |
| `schemaVersion` | Select schema/compatibility logic | `1` |
| `correlationId` | Track a flow across multiple services | `corr-1001` |
| `tenantId` | Identify tenant scope if part of routing/security contract | `tenant-a` |
| `partitionKey` | Require ordering by aggregate on Kafka | `order-1001` |
| `traceparent` | Tracing context if consumer propagates/inspects it | W3C trace context |

Not all of these headers belong in every contract. Lock only those headers that have observable semantics or affect consumer behavior.

## 9. contentType and Payload Deserialization

For JSON payloads, the content type is typically `application/json`. If the header is wrong or missing, the consumer may fail to pick the JSON converter, receive `byte[]` instead of a DTO, try parsing with another serializer, ignore the message, or route it to an error handler / dead-letter flow depending on configuration.

~~~groovy
headers {
    header("contentType", applicationJson())
}
~~~

A Spring Cloud Stream consumer can declare a function accepting the deserialized object:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return event -> projection.apply(event);
}
~~~

The injected Java type depends on content type, binder/converter, and configuration. Contracts should protect the message format at the boundary; consumer tests should verify the message converts into the right data type inside the application.

### JSON Payloads Are Not Java Objects on the Broker

In many transports, the actual message body is bytes. The DSL body describes the logical payload (such as a JSON object); the converter handles serialization/deserialization. A test that calls `Consumer.accept(new OrderCreated(...))` directly bypasses the `contentType` header and serialization boundary. When the goal is a message contract, test through the messaging adapter/converter or a suitable message verification mechanism.

## 10. Business Headers vs. Transport Headers

Distinguish between:

**Business headers or integration metadata**

- `eventType`;
- `schemaVersion`;
- `correlationId`;
- `tenantId` if part of routing/authorization semantics;
- partition key if ordering per aggregate is committed.

**Transport-managed headers/metadata**

- Kafka offset;
- partition assignment;
- broker delivery tag;
- redelivery counter;
- consumer group generation;
- connection/session metadata.

Consumers should generally not depend on specific offset values or delivery tags. These vary by environment and broker operations. If a consumer requires retry counts or dead-letter metadata, treat that explicitly as transport adapter behavior and test at the appropriate layer.

Do not turn every header observed in a local run into a mandatory contract. Doing so locks consumers to a specific broker implementation.

## 11. Optional Headers and Required Headers

Suppose `correlationId` may be absent when a message originates from a batch import, whereas `eventType` and `contentType` are always required.

| Header | Required? | Reason |
| --- | --- | --- |
| `contentType` | Yes | Consumer needs it to deserialize payload. |
| `eventType` | Yes | Consumer dispatches to the right handler. |
| `schemaVersion` | Yes | Consumer determines schema. |
| `correlationId` | Flow-dependent | Present only when the message belongs to a request/trace flow. |

Do not create a single example containing every header and conclude `correlationId` is always mandatory. Specify consumer behavior when the header is absent.

With SCC, you can describe matchers or create separate scenarios depending on DSL/version and message verifier capabilities. If an optional header triggers different behavior (for instance, the consumer generates a new correlation context), write a dedicated interaction/test to protect that branch.

### Never Send Credentials in Contract Example Headers

Never place tokens, API keys, session cookies, or personal data in fixtures or contract artifacts. If a transport requires auth metadata, use simulated test credentials and an appropriate secrets mechanism. Contracts only need to describe safe headers that consumers actually read.

## 12. Declaring Object Payloads and Nested Fields

An `OrderCreated` event:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ORD-1001",
  "occurredAt": "2026-12-12T10:30:00Z",
  "status": "CREATED",
  "customer": {
    "customerId": "CUS-10"
  },
  "items": [
    {
      "sku": "SKU-123",
      "quantity": 2
    }
  ]
}
~~~

SCC message body:

~~~groovy
body(
    eventId: "evt-1001",
    orderId: "ORD-1001",
    occurredAt: "2026-12-12T10:30:00Z",
    status: "CREATED",
    customer: [
        customerId: "CUS-10"
    ],
    items: [
        [
            sku: "SKU-123",
            quantity: 2
        ]
    ]
)
~~~

In the Groovy DSL:

- A Map represents a JSON object.
- A List represents a JSON array.
- A Map nested inside a Map represents a nested object.
- A Map inside a List represents an object element in an array.

Do not confuse `items: [sku: "SKU-123"]` (an object) with `items: [[sku: "SKU-123"]]` (an array containing an object). A type shift like this will break the consumer deserializer even though the message still reaches the right destination.

## 13. Event Payloads Should Contain Necessary Business Data

| Field | Purpose | Always required? |
| --- | --- | --- |
| `eventId` | Deduplication/idempotency | Often needed if consumer handles duplicates |
| `orderId` | Aggregate identity | Yes if event belongs to an order |
| `occurredAt` | Business timestamp | Depends on event semantics |
| `eventType` | Event kind | Can live in header or payload per convention |
| `schemaVersion` | Schema version | Can live in header or payload; choose one clear convention |
| `status` | Business status | Present only if event defines a status |
| `items` | Line item details | Present if event needs line-level data |

Do not duplicate the same metadata in both header and payload without a clear synchronization rule. For example, having `eventType` as `OrderCreated` in the header while `payload.type` says `PaymentAuthorized` leaves consumers unsure which source is authoritative.

### Event Envelopes and Business Payloads

Some organizations use an envelope:

~~~json
{
  "id": "evt-1001",
  "type": "OrderCreated",
  "specversion": "1.0",
  "source": "/orders",
  "time": "2026-12-12T10:30:00Z",
  "data": {
    "orderId": "ORD-1001",
    "status": "CREATED"
  }
}
~~~

This is a CloudEvents-style envelope. If using CloudEvents, decide which attributes live in message headers and which live in the payload according to your chosen binding/format. Do not mix two encoding modes arbitrarily.

## 14. Schema Version in Headers and Payloads

Suppose a producer emits:

~~~text
eventType: OrderCreated
schemaVersion: 1
~~~

v1 payload:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED"
}
~~~

v2 payload adds `customerSegment`:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "customerSegment": "BUSINESS"
}
~~~

Consumers might accept the new field if their JSON deserializer ignores unknown properties, select a handler/DTO based on `schemaVersion`, reject unsupported versions, or route invalid messages to an error/DLQ path.

Contracts should describe the committed policy rather than simply putting `schemaVersion=1` in an example. If consumers must support both v1 and v2, create matching contract cases or appropriate matchers. Changing `schemaVersion` without changing payload semantics also requires reviewing consumer routing logic.

## 15. Complete Example: Producer Emits OrderCreated

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order_created_v1"
    input {
        triggeredBy("publishOrderCreated()")
    }
    outputMessage {
        sentTo("orders.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
            header("correlationId", "corr-1001")
        }
        body(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

The base class can provide the trigger:

~~~java
public class OrderMessagingBase {
    @Autowired
    OrderEventPublisher publisher;

    public void publishOrderCreated() {
        publisher.publish(new OrderCreated(
            "evt-1001",
            "ORD-1001",
            "CREATED",
            List.of(new OrderItem("SKU-123", 2))
        ));
    }
}
~~~

The base class above is just an example. How the message verifier, output channel, and binder test support are configured depends on your project's messaging adapter. What must hold is that the generated test triggers the real producer code and observes the message on the declared destination.

### What Producer Tests Must Verify

1. The producer is triggered once per scenario.
2. The message goes to destination `orders.v1`.
3. `contentType`/`eventType`/`schemaVersion` headers match.
4. The payload has `eventId`, `orderId`, `status`, and `items` with the right shape.
5. Dynamic values use format/semantic matchers rather than hardcoded values unless equality is required.
6. The test does not accidentally send to a real broker or a different destination.

## 16. Example: Consumer Receives OrderCreated

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "checkout_receives_order_created"
    input {
        messageFrom("orders.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "OrderCreated")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-1001",
            orderId: "ORD-1001",
            status: "CREATED",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Consumer handler:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return event -> projection.apply(event);
}
~~~

Consumer verification should check not only that the listener was invoked, but also that the projection/application state updated properly. For example, `OrderCreated` should create a projection record with `orderId` `ORD-1001` and `status` `CREATED`.

### Consumer Tests Must Pass Through the Message Adapter When Testing the Contract Boundary

If a test simply invokes `orderCreatedConsumer.accept(event)` directly, it tests handler logic while bypassing header mapping, content type conversion, serialization/deserialization, binding/destination, and messaging adapter error handling.

That can be a useful unit test, but it is not complete evidence that the message contract is integrated properly. Use SCC messaging test support or an appropriate test binder to verify the message boundary.

## 17. Destination Mapping in the Spring Cloud Stream Functional Model

With Spring Cloud Stream, a function bean can be attached to an auto-generated binding:

~~~java
@Bean
Supplier<OrderCreated> orderCreatedSupplier(OrderService service) {
    return service::nextOrderCreatedEvent;
}
~~~

The binding name follows convention:

~~~text
orderCreatedSupplier-out-0
~~~

Destination mapping:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreatedSupplier-out-0:
          destination: orders.v1
~~~

Consumer function:

~~~java
@Bean
Consumer<OrderCreated> orderCreatedConsumer(OrderProjection projection) {
    return projection::apply;
}
~~~

Binding:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderCreatedConsumer-in-0:
          destination: orders.v1
          group: checkout-projection
~~~

In this example, the function bean name combined with the input/output index forms the binding name; the `destination` property maps the binding to the logical topic/queue; and the contract destination must align with the message channel under test.

If you rename the function bean, the binding name can change even if the destination stays the same. If you rename the destination, producer and consumer may no longer meet. Treat these two as separate configuration changes.

## 18. StreamBridge: Sending via a Named Binding

With `StreamBridge`:

~~~java
streamBridge.send("orderEvents-out-0", message);
~~~

`orderEvents-out-0` is the binding name. Configuration:

~~~yaml
spring:
  cloud:
    stream:
      bindings:
        orderEvents-out-0:
          destination: orders.v1
          content-type: application/json
~~~

The contract may describe destination `orders.v1`. If the test message verifier observes the output channel by binding name, the adapter/test configuration must map that binding to the destination expected by the contract.

Do not change the destination name in the contract just to make a different binding name show up in test logs. Identify the exact layer under test: which binding the producer application sends to, which destination the binder forwards to, and where the verifier observes messages.

## 19. Kafka: Destination, Key, Partition, and Headers

With Kafka:

- Destination usually maps to a topic.
- Message key can determine the partition.
- Partitions can preserve ordering within a partition.
- Consumer groups coordinate partition sharing across instances.
- Headers are record metadata.

Example:

~~~text
Topic: orders.v1
Key: order-1001
Headers:
  eventType=OrderCreated
  schemaVersion=1
Payload:
  orderId=ORD-1001
~~~

If the consumer needs all events for the same order processed in order, key/partitioning may be a critical part of the integration contract. Merely declaring destination `orders.v1` is not enough to protect ordering policy.

### Partition Key Is Not an Arbitrary Header in Every Binder

The Spring Cloud Stream Kafka binder has its own partitioning configuration, which can use a partition key expression or partition key extractor. Some setups pass keys via a message header before the binder sends the record. Contracts must describe key semantics per the actual adapter mechanism rather than assuming a header named `partitionKey` will automatically be used by the broker as the record key.

Example where the consumer requires `orderId` as the key:

~~~text
business key: orderId
expected partition affinity: same orderId -> same partition
~~~

To verify this, test the binder/producer configuration or run an appropriate Kafka integration test. An SCC body assertion alone does not prove the record key is computed properly.

## 20. RabbitMQ: Exchange, Routing Key, and Queue

With RabbitMQ, topology may include:

~~~text
Producer
   |
   v
Exchange: orders.events
   |
   | routing key: order.created
   v
Queue: checkout.order-created
   |
   v
Consumer
~~~

Here exchange, routing key, and queue are not strictly equivalent to destination. A Spring Cloud Stream abstraction may configure `destination` and binder-specific properties to map to the exchange/queue topology.

Contracts should focus on the destination/route committed at the integration boundary. If consumers depend on a specific routing key or dead-letter behavior, declare and test it explicitly at the Rabbit binder layer. Do not replace the destination with a broker hostname or connection URL.

## 21. Headers vs. Payload: Where to Put Information?

A guideline:

- **Headers** are for metadata needed to route, classify, trace, or interpret the message before reading the business body.
- **Payload** is for the business data carried by the event.

| Information | Typical location | Reason |
| --- | --- | --- |
| `eventType` | Header or envelope per convention | Dispatch event handler |
| `schemaVersion` | Header or envelope | Select schema |
| `correlationId` | Header | Trace flow |
| `orderId` | Payload | Business data |
| `items` | Payload | Order contents |
| `occurredAt` | Payload or envelope | Business timestamp |
| Kafka offset | Transport metadata | Managed by broker |

If `eventType` appears in both header and payload, define the authoritative source. For example, the consumer dispatches by header while `payload.type` is only a copy for logging; in that case the two values must stay consistent and be tested if consistency matters.

## 22. Optional Headers and Backward Compatibility

An older producer emits:

~~~text
eventType: OrderCreated
schemaVersion: 1
~~~

A newer producer adds `correlationId`:

~~~text
correlationId: corr-1001
~~~

If the old consumer ignores unknown headers and does not require `correlationId`, adding the header may be compatible. However, if a new consumer requires `correlationId` while an older producer does not emit it, the consumer may fail to process the message.

| Change | Typical assessment |
| --- | --- |
| Adding an optional header ignored by consumers | Usually compatible |
| Removing a header consumers use to dispatch | Breaking |
| Changing `eventType` | Can prevent handlers from receiving messages |
| Changing `schemaVersion` unsupported by consumers | Breaking |
| Changing `contentType` | Can break converters |
| Renaming destination | Producer/consumer may disconnect |
| Adding payload field when consumers ignore unknown fields | Usually compatible |
| Removing payload field needed by consumers | Breaking |

Compatibility assessment depends on serializer, binder, consumer configuration, and policy. There is no universal rule that adding a header is always safe or adding a JSON field is always safe.

## 23. Changing Destinations and Versioning Strategies

Suppose the current topic is `orders.v1`. When the schema undergoes a major breaking change, you can create `orders.v2` and run both in parallel during migration:

~~~text
Producer
  +--> orders.v1 --> Consumer v1
  |
  +--> orders.v2 --> Consumer v2
~~~

During the transition phase:

1. The producer dual-publishes both versions if policy allows.
2. New consumers deploy and subscribe to `orders.v2`.
3. Monitor consumer group lag and processing status.
4. Confirm no supported consumers still depend on `orders.v1`.
5. Stop publishing / retire `orders.v1` per the migration schedule.

Changing a destination is not just changing a string in an SCC contract. You must update Spring Cloud Stream bindings, broker topology, ACLs, monitoring, and deployment configuration.

### Do Not Version Destinations Mechanically

If you only add a compatible optional field, you can keep `orders.v1`. Creating a `v2` topic for every minor change complicates topology and operations. Pick version boundaries when semantics/schemas break compatibility or when the organization needs separate lifecycles.

## 24. Payloads with Optional, Null, and Missing Fields

Example payload:

~~~json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "note": null,
  "items": []
}
~~~

Distinguish:

- `note: null` — key is present with JSON null.
- Key `note` absent — producer did not send the field.
- `note: ""` — empty string.
- `items: []` — collection is present with zero elements.
- Key `items` absent — payload does not include the collection.

These states can deserialize differently depending on DTO/Jackson configuration. If the consumer only reads `orderId` and `status`, you do not necessarily need to lock `note`. If the consumer distinguishes missing from null to apply defaults, contracts/tests must state that clearly.

Example DTO:

~~~java
public record OrderCreated(
    String eventId,
    String orderId,
    String status,
    String note,
    List<OrderItem> items
) {}
~~~

A consumer test should deserialize the message payload through the real converter and then verify behavior with optional fields. Do not just call the handler with a pre-constructed Java object, because that bypasses JSON representation.

## 25. Message Payloads with Arrays and Nested Objects

An SCC body can express:

~~~groovy
body(
    eventId: "evt-1001",
    orderId: "ORD-1001",
    items: [
        [
            sku: "SKU-123",
            quantity: 2,
            price: [
                amount: 125000,
                currency: "VND"
            ]
        ],
        [
            sku: "SKU-456",
            quantity: 1,
            price: [
                amount: 89000,
                currency: "VND"
            ]
        ]
    ]
)
~~~

The contract must decide:

- Must `items` be an array, or can it be missing?
- Can the array be empty?
- Does each item require `sku`, `quantity`, and `price`?
- Is `price.amount` an integer or decimal?
- Is `currency` a fixed enum?
- Does the consumer depend on item order?

If the consumer only processes items independently, avoid locking the example's item order and count. If order carries business meaning, express the rule and test it separately.

## 26. Testing Invalid Event Types and Unsupported Messages

A consumer may accept only `OrderCreated`. If it receives `eventType=PaymentAuthorized`, it might ignore the message, route to a generic handler, send to an error channel/DLQ, or log and continue.

Which behaviors belong to the contract depends on consumer policy. You do not need to write an SCC message contract for every extraneous message on a broker; however, when producer and consumer commit to a routing/error behavior, cover it with appropriate tests.

Do not treat the `eventType` header as the sole guarantee of payload type. If `eventType` is `OrderCreated` but the body lacks `orderId`, the consumer can still fail. Contracts must combine headers and payloads.

## 27. Message Idempotency and Correlation

Brokers can redeliver messages. Consumers should handle them according to designed semantics:

- `eventId` can be used for deduplication.
- `orderId` identifies the aggregate.
- `correlationId` links the message to the originating flow.
- `occurredAt` supports auditing, but should not replace broker ordering guarantees.

Example:

~~~text
Headers:
  correlationId = corr-1001
Payload:
  eventId = evt-1001
  orderId = ORD-1001
~~~

Do not merge `correlationId` with `eventId`. One correlation can trace multiple events; an event ID must identify a specific message/event.

Contracts can protect the presence and format of `eventId`/`correlationId` if consumers depend on them. True idempotency tests, however, must emit the same event multiple times and verify side effects are not duplicated; a single message contract alone does not prove that behavior.

## 28. Generated Producer Tests and Message Verifiers

With an SCC producer contract, generated tests usually need a base class to initialize the test application context/binder, invoke the action specified in `triggeredBy`, observe the output message, and verify destination, headers, and payload.

~~~java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class MessagingBase {

    @Autowired
    OrderEventPublisher publisher;

    public void publishOrderCreated() {
        publisher.publish(OrderCreatedFixtures.confirmedOrder());
    }
}
~~~

Specific annotations/imports and test support depend on the SCC version and binder. The project must provide a matching test message verifier; simply declaring `outputMessage` in the DSL without configuring how to trigger and observe output will not produce complete verification.

### Why Not Mock the Publisher?

If the base class mocks `OrderEventPublisher` and merely verifies `publish()` was called, the generated contract test does not observe the actual message. It skips serialization, header mapping, and destination. Mocks can be used in separate unit tests, but producer contract tests must go through the message-producing adapter the contract intends to protect.

## 29. Consumer Verification with Test Binder

Spring Cloud Stream provides a test binder to verify message flows in tests without a real broker. Depending on the version, tests can send messages to an input destination/binding and read from the corresponding output channel.

~~~text
Test input message
  |
  v
Consumer binding / test binder
  |
  v
Spring function/listener
  |
  v
Application service / projection
  |
  v
Assert side effect or output message
~~~

The test binder is suited for checking wiring and message conversion at the application layer. It does not prove a production Kafka cluster has proper ACLs, partition assignments, replication, or network topology. Those properties require separate integration/operational checks.

| Layer | What it tests |
| --- | --- |
| Handler unit test | Business logic on already-deserialized objects |
| Consumer message contract test | Headers/payload are delivered to the consumer and processed properly |
| Binder integration test | Bindings, converters, and test binder wiring |
| Broker integration test | Real Kafka/Rabbit, topology, and transport behavior |

Choose layers according to risk. Do not call a direct-method unit test an end-to-end message contract test.

## 30. Distinguishing Spring Cloud Contract Messaging from Pact Message Testing

Pact supports asynchronous message interactions under a consumer-driven model. The consumer describes the message content and metadata it needs; provider message verification proves the provider can produce a matching message. SCC has a messaging DSL and generates provider-side tests/stubs from the contract.

| Item | Spring Cloud Contract messaging | Pact message |
| --- | --- | --- |
| Producer message definition | `outputMessage`/`sentTo`/`body`/`headers` | Message interaction described by consumer |
| Consumer input definition | `input`/`messageFrom`/`messageBody`/`messageHeaders` | Expected message contents + metadata |
| Destination | Can be declared in messaging DSL | Usually metadata/transport concern per integration, not identical to Pacticipant |
| Identity | Provider/consumer per project and SCC workflow | Consumer/provider pacticipants |
| Verification | Generated tests and message verifier | Provider message verification |
| Artifact | Stub/contract artifact per SCC workflow | Pact document published to Pact Broker |
| Deployment compatibility | Pipeline and versioned artifacts | Broker selectors and `can-i-deploy` |

Do not assume `sentTo("orders.v1")` corresponds to a standard `destination` field in every Pact message. In Pact, message metadata may hold transport-specific details if consumer and provider agree, while Pacticipant identity and Broker versioning form a separate layer.

## 31. Common Destination/Header/Payload Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Producer test sees no message | `triggeredBy` does not invoke real producer or output channel unconfigured | Check base class and binder/test verifier. |
| Message arrives at wrong topic | Binding name confused with destination | Check `bindings.*.destination` and `sentTo`. |
| Consumer fails to deserialize | Wrong `contentType` or converter | Check headers, payload encoding, and converter. |
| Consumer fails to dispatch event | `eventType` missing/wrong | Verify header and handler mapping. |
| Unsupported schema version | Consumer lacks handler for new version | Create migration/version policy and contract cases. |
| Payload missing fields | Producer DTO/serializer changed or fixture incomplete | Inspect serialized body, not just Java object. |
| Header value wrong type | Binder encodes/decodes differently than assumed | Check header representation through adapter. |
| Test passes with mocks but fails in production | Test bypassed serialization/destination | Use appropriate message verifier/test binder. |
| Message reaches right topic but consumer group misses it | Wrong group/ACL/subscription/topology | Check broker integration config. |
| Partition ordering wrong | Key/partitioning policy unprotected | Check record key and binder configuration. |
| Duplicate event causes double side effect | Consumer lacks idempotency | Test duplicate delivery and deduplication policy. |
| Consumer misreads event type | Header and payload metadata conflict | Designate authoritative source and check consistency. |
| Message unexpectedly routed to DLQ | Deserialization or handler exception | Check error channel, retries, and DLQ policy. |

## 32. Versioning and Message Contract Compatibility

Messages can be stored, replayed, or consumed late. As a result, an older consumer can receive a message emitted by a newer producer after the consumer was deployed earlier.

When changing a schema:

1. Identify consumer versions still supported.
2. Determine whether new fields/headers are optional for older consumers.
3. Add fields compatibly when possible.
4. Preserve old semantics during the migration window.
5. If breaking, version the event/destination/schema and deploy supporting consumers first or run a parallel strategy.
6. Remove old headers/fields only when no consumer still needs them.

Example:

~~~text
OrderCreated v1:
  orderId, status

OrderCreated v2:
  orderId, status, customerSegment
~~~

If consumer v1 ignores unknown fields, the v2 payload may be JSON-compatible. Yet if `schemaVersion=2` causes consumer v1 to reject the message, adding a field is not automatically compatible. Test real behavior rather than merely counting fields.

## 33. CI/CD for Producer and Consumer Message Contracts

Producer pipeline:

~~~text
Compile producer
   |
   v
Generate SCC messaging tests
   |
   v
Trigger producer method
   |
   v
Capture destination + headers + payload
   |
   v
Verify message contract
   |
   v
Publish versioned artifact / reports
~~~

Consumer pipeline:

~~~text
Resolve contract/message fixture
   |
   v
Send message through test binder/adapter
   |
   v
Deserialize + route + handle
   |
   v
Assert business side effect
   |
   v
Publish test evidence
~~~

If using Pact Broker for asynchronous Pacts, add steps to publish consumer pacts, provider message verification, and `can-i-deploy` per participant version. Do not assume publishing an SCC stub JAR automatically creates a Pact Broker verification result.

### Information to Attach to CI Artifacts

- Producer/consumer application name.
- Build version/commit SHA.
- Branch.
- Destination/event type.
- Schema version.
- Contract artifact version.
- Test reports and generated stub version.

Never log credentials, payloads containing real personal data, or message secrets in public reports.

## 34. Practical Example: ReservationRequested

`checkout-service` emits a message when the user confirms an order:

~~~text
Destination: reservations.requested.v1
Headers:
  contentType: application/json
  eventType: ReservationRequested
  schemaVersion: 1
  correlationId: corr-2001
Payload:
  eventId: evt-2001
  orderId: ORD-2001
  items:
    - sku: SKU-123
      quantity: 2
~~~

SCC producer contract:

~~~groovy
Contract.make {
    label "reservation_requested_v1"
    input {
        triggeredBy("publishReservationRequested()")
    }
    outputMessage {
        sentTo("reservations.requested.v1")
        headers {
            header("contentType", applicationJson())
            header("eventType", "ReservationRequested")
            header("schemaVersion", "1")
            header("correlationId", "corr-2001")
        }
        body(
            eventId: "evt-2001",
            orderId: "ORD-2001",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Inventory consumer contract:

~~~groovy
Contract.make {
    label "inventory_receives_reservation_requested"
    input {
        messageFrom("reservations.requested.v1")
        messageHeaders {
            header("contentType", applicationJson())
            header("eventType", "ReservationRequested")
            header("schemaVersion", "1")
        }
        messageBody(
            eventId: "evt-2001",
            orderId: "ORD-2001",
            items: [
                [
                    sku: "SKU-123",
                    quantity: 2
                ]
            ]
        )
    }
}
~~~

Review questions:

1. Does the producer send to the right destination?
2. Does the inventory binding map to the same destination?
3. Are `eventType` and `schemaVersion` used by the consumer to dispatch?
4. Is `items` properly an array of objects?
5. Must quantity be > 0, and where is that rule checked?
6. Is `correlationId` mandatory for every event?

## 35. Failure Analysis Exercise

A producer sends:

~~~text
Binding name: reservation-out-0
Configured destination: reservations.requested.v1
Actual header eventType: OrderCreated
Actual contentType: text/plain
Actual payload: JSON bytes
~~~

Consumer contract expects:

~~~text
Destination: reservations.requested.v1
eventType: ReservationRequested
contentType: application/json
Payload: ReservationRequested schema
~~~

### Task A — Classify

- Binding name and destination have the right configuration relationship.
- `eventType` is wrong.
- `contentType` is wrong even though body bytes contain JSON.
- Payload must be checked against the `ReservationRequested` schema.

### Task B — Why Might Deserialization Fail?

The converter may choose how to read the payload based on content type. JSON bytes paired with `contentType` `text/plain` do not guarantee the consumer receives a `ReservationRequested` object.

### Task C — Fix

Set `eventType` to `ReservationRequested`, `contentType` to `application/json`, ensure the payload has the right shape, and verify the producer binding maps to the right destination.

### Task D — Test

Run producer message verification to verify the emitted message; run consumer tests through the adapter/test binder to verify the message is deserialized and handled. Direct-method unit tests are not enough to prove both boundaries.

### Self-Check Questions

1. How does a destination differ from a binding name?
2. Is a consumer group a topic?
3. Why is `contentType` an important header?
4. Which side do `sentTo` and `messageFrom` belong to?
5. Should a Kafka offset be placed inside a contract payload?
6. Why does mocking the publisher not substitute for producer message verification?
7. When is a partition key part of a contract?
8. Is adding a JSON field always backward compatible?

**Answers:** (1) Destination is the logical resource; binding name is the Spring Cloud Stream binding identifier. (2) No. (3) It affects converters/deserializers. (4) Producers send to a destination; consumers receive from a destination. (5) No, unless the consumer truly depends on that metadata and the contract explicitly commits to it. (6) Mocks bypass message serialization, headers, and destination. (7) When the consumer depends on ordering/partition affinity by key. (8) No; it depends on the deserializer, schema policy, and consumer behavior.

## 36. Message Contract Review Checklist

- [ ] Destination is a logical topic/queue/channel, not a broker hostname.
- [ ] Destination is distinguished from Spring Cloud Stream binding name.
- [ ] Consumer group is not confused with destination.
- [ ] Producer uses `outputMessage`/`sentTo` for emitted messages.
- [ ] Consumer uses `input`/`messageFrom` for received messages.
- [ ] Header `contentType` matches payload encoding.
- [ ] `eventType` and `schemaVersion` are consistent with payload.
- [ ] `correlationId`/`eventId` have clear semantics and are not used interchangeably.
- [ ] Only integration metadata actually needed by consumers is included in the contract.
- [ ] Volatile transport metadata such as offsets/delivery tags are not locked.
- [ ] Payload objects/lists are declared with the exact JSON shape.
- [ ] Required, optional, null, and missing fields have explicit policies.
- [ ] Example data is stable and contains no secrets or real PII.
- [ ] Producer tests trigger real application code and observe real messages.
- [ ] Consumer tests pass through converters/adapters when protecting the message boundary.
- [ ] Test binder is not mistaken for testing Kafka/Rabbit production topology.
- [ ] If using Kafka keys/partitions, partitioning policy is properly tested.
- [ ] If using Rabbit routing keys/exchanges, binder configuration is verified.
- [ ] Message versioning and destination migration have a plan.
- [ ] CI attaches the exact producer/consumer build version and artifact version.
- [ ] Pact Broker verification is not confused with SCC stub artifact publishing.
- [ ] Reports do not leak credentials or sensitive data.

## 37. Summary

**A message contract must accurately specify where a message goes, the metadata used to interpret it, and the payload consumers need to handle.** In the Spring Cloud Contract messaging DSL, producers typically use `outputMessage` with `sentTo`, while consumers describe `input` using `messageFrom`, `messageHeaders`, and `messageBody`.

~~~text
Producer application
  |
  +-- Spring binding name
  |
  +-- destination mapping
  |
  v
Message verifier / broker boundary
  |
  +-- destination
  +-- headers
  +-- payload
  |
  v
Consumer binding
  |
  +-- content conversion
  +-- event dispatch
  +-- business handling
~~~

Three principles to remember:

1. **Right destination:** do not confuse binding name, topic/queue, consumer group, and broker address.
2. **Right metadata:** headers meaningful for dispatch, conversion, versioning, or correlation must be described and verified; do not lock unnecessary transport metadata.
3. **Right payload:** shape, data types, optional fields, and semantics must reflect consumer needs and be verified across the serialization boundary.

When contracts protect destination, headers, and payload together, Java/Spring teams can catch routing, deserialization, and schema evolution bugs early before messages reach deployed environments, while keeping producer/consumer verification traceable in CI/CD.
