# Data Contract Versioning and Sender–Receiver Compatibility

## Learning Objectives

After this lesson, you will be able to:

- Explain what constitutes a **message contract** in asynchronous systems, and why valid JSON does not guarantee a business-valid message.
- Distinguish **backward compatibility**, **forward compatibility**, and **full compatibility** along the **publisher → consumer** direction.
- Identify which changes are usually compatible and which break contracts, especially involving required fields, field names, data types, measurement units, and business meaning.
- Design **schema versioning**, routing rules, and multi-version parallel reading for RabbitMQ Java Client or Spring AMQP.
- Plan ordered producer/consumer rollouts, test compatibility matrices, and handle unsupported messages without creating retry loops.

## 1. Why Must Message Versions Be Managed?

Suppose an e-commerce platform uses RabbitMQ to integrate three services:

1. **Order Service** emits `order.created` after creating an order.
2. **Billing Service** consumes the event to issue invoices.
3. **Notification Service** consumes the event to send emails or notifications.

Initially, the publisher sends a UTF-8 JSON body:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

The first version of Billing Service reads `totalVnd` as an integer amount in Vietnamese dong. Six months later, the platform begins accepting orders in foreign currencies. Order Service wants to change it to:

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 2,
  "amountMinor": 125000,
  "currency": "VND"
}
```

Both JSON payloads are syntactically valid. RabbitMQ routes both through exchanges and queues as usual. Yet an older consumer expecting `totalVnd` sees missing data or misinterprets it. If the consumer silently defaults missing numbers to 0, an invoice could even be issued **with the wrong amount and zero errors reported**.

This problem does not belong to AMQP or the broker: **publisher and consumer no longer share the same data contract**.

In asynchronous integration, the risk is even higher because:

- Services rarely deploy **at the exact same time**.
- Queues may still hold **older-version** messages after the producer upgrades.
- One event can be routed to **multiple queues** read by independent consumer groups.
- Messages can be **retried, redelivered, or replayed** after consumer code has changed.
- A service rolling back to an older version (*rollback*) may have to read messages produced by a newer producer.

Hence, each message type needs a **versioned contract and compatibility rules**.

## 2. What Does a Data Contract Consist Of?

A message contract is more than a list of JSON fields. It defines how both sides understand the message's **structure**, **meaning**, and **lifecycle**.

| Component | Example | Questions to Align On |
|---|---|---|
| Event/command name | `order.created` | Is this an event that occurred or a command requesting action? |
| Payload format | UTF-8 JSON | How are body bytes encoded and decoded? |
| Schema version | `schemaVersion: 1` | Which versions are emitted by producers and accepted by consumers? |
| Required fields | `eventId`, `orderId`, `totalVnd` | Which fields must never be absent or `null`? |
| Data types | `totalVnd` is an integer | Are strings like `"125000"` disallowed instead of numbers? |
| Meaning and units | `totalVnd` in VND | Is it pre-tax or post-tax? Minor units? |
| Constraints | `totalVnd >= 0` | What is the valid value range? |
| Optional fields | `note` may be absent | How should missing optional fields be interpreted? |
| IDs and timestamps | `eventId`, `occurredAt` | How do they support idempotency, audit, and ordering? |
| Routing | Exchange `orders.events`, key `order.created` | Which queue does each consumer read, and where is each event routed? |
| Change rules | Allow adding optional fields | What must happen when changing types or meaning? |
| Error handling | Unsupported version → DLQ/investigation branch | How long to retry, and when to stop retrying? |

RabbitMQ stores and delivers **body bytes**, message properties/headers, and delivery metadata per protocol. It **does not automatically validate JSON schemas, the meaning of `totalVnd`, or consumer compatibility**. Those belong to the applications and schema-testing/management tooling deployed by teams.

### Body, Properties, and Routing Are Separate Concerns

```mermaid
flowchart LR
    P["Publisher\nDTO → UTF-8 JSON byte[]"] --> E{"Exchange\norders.events"}
    E -->|"routing key: order.created"| Q1[("Queue billing")]
    E -->|"routing key: order.created"| Q2[("Queue notification")]
    Q1 --> C1["Billing consumer\nschema V1/V2"]
    Q2 --> C2["Notification consumer\nschema V1/V2"]
```

An AMQP 0-9-1 message may carry:

```text
Exchange       : orders.events
Routing key    : order.created
Properties     : contentType=application/json
                 contentEncoding=utf-8
                 type=order.created
                 messageId=evt-1001
Headers        : schemaVersion=1
Body (UTF-8)   : {"eventId":"evt-1001", ...}
```

The routing key determines path selection via exchange/bindings; `schemaVersion` tells the consumer how to read the body. **Putting a version in a header does not cause RabbitMQ to translate payloads automatically**, nor does it make old consumers understand new versions.

## 3. Three Compatibility Modes: Clarify Who Reads Whom

Compatibility terminology is sometimes used inconsistently across tools or teams. This lesson defines it explicitly:

| Compatibility Mode | Condition | Illustrative Question |
|---|---|---|
| **Backward compatible (new reader reads old data)** | **New consumer** understands messages emitted by **old publisher** | Can Consumer V2 read V1 payloads sitting in the queue? |
| **Forward compatible (old reader reads new data)** | **Old consumer** understands messages emitted by **new publisher** | Does Consumer V1 handle V2 payloads correctly? |
| **Full compatible** | Both directions above hold | Can both Consumer V1 and V2 read both V1 and V2 messages? |

This matches the **reader/writer** perspective common in schema management ecosystems. When communicating across teams, state explicitly "Consumer V1 reads V2 payload" rather than merely saying "it is backward compatible" without specifying the viewpoint.

### 3.1. Compatibility Matrix

| Publisher → Consumer | Consumer V1 | Consumer V2 |
|---|---|---|
| **Publisher V1** | Baseline case; must work | Tests **backward** compatibility |
| **Publisher V2** | Tests **forward** compatibility | New baseline case; must work |

**The two off-diagonal cells are where failures happen during staggered upgrades.** A test passing Publisher V2 + Consumer V2 does not prove the deployment sequence is safe for production.

### 3.2. Structural Compatibility Differs from Semantic Compatibility

For instance, an old consumer ignores the unfamiliar `currency` field and successfully parses V2 JSON. That is **not enough** if it still assumes every order uses VND. Once the publisher starts sending `currency=USD`, the old consumer calculates wrong totals even though its parser threw no errors.

Compatibility must be evaluated across all three layers simultaneously:

1. **Wire/codec:** Can bytes be decoded with the right charset/JSON/Protobuf?
2. **Schema:** Can field names, types, required/optional rules, and versions be read?
3. **Semantics:** Does the consumer **understand and apply the right business meaning**?

A contract is safe only when all three layers align.

## 4. Which Changes Can Be Compatible?

The assessments below assume JSON with consumers **intentionally** configured to ignore unknown fields and handle optional fields. If a consumer parses strictly or asserts exact version equality, behavior will differ.

| Payload Change | Compatibility Outlook | Conditions / Risks |
|---|---|---|
| Add an **optional** field with clear default meaning | Usually two-way compatible | Old consumer ignores new field; new consumer handles missing field |
| Add a **required** field | Usually breaks new reader reading old data | Old payloads lack the required value unless a defined default applies |
| Remove a field currently used by consumers | Usually breaks old consumers | Old consumers still expect that field |
| Rename `orderId` → `id` | Usually breaking | Requires planned alias/transition or a new version |
| Change type `long` → `String` | Risk of breaking | Old parser may reject or coerce unpredictably |
| Replace `totalVnd` with `amountMinor` + `currency` | Breaks old contract unless compatibility is preserved | Changes both structure and units/semantics |
| Change unit VND → dong/cents per currency under old field name | **Semantic breaking change** | Can silently corrupt financial numbers |
| Add new value to `status` enum | Depends on consumer | Old consumer may reject unknown enum values |
| Change meaning of `order.created` event | Severely breaking | Even when JSON structure is untouched |
| Add a new header | Usually compatible if processing semantics unchanged | Old consumers may ignore it, though verify first |
| Change routing key or exchange name | Can break routing | Messages stop reaching queues bound to old key |

### 4.1. Adding an Optional Field: When Is It Truly Safe?

Suppose we only add an order `note`:

**Original schema:**

```json
{
  "eventId": "evt-1001",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

**New payload under the same V1 contract, with optional field:**

```json
{
  "eventId": "evt-1002",
  "orderId": "ord-9002",
  "schemaVersion": 1,
  "totalVnd": 99000,
  "note": "Deliver during business hours"
}
```

If the V1 contract **permits optional extensions** and old consumers ignore unknown properties, old consumers keep working. New consumers must tolerate `note` being absent.

However, a Java consumer using default Jackson settings may **throw on unknown properties**, depending on `ObjectMapper` and framework configuration. Some systems also reject any message whose `schemaVersion` does not strictly match a declared value, so even seemingly small changes require contract alignment and verification tests.

### 4.2. Default Values Must Be Business-Valid

Adding `currency` with a default of `"VND"` is safe only if **every old message truly was VND**, and the publisher is not yet emitting other currencies that old consumers fail to understand. Silently defaulting `"VND"` on a new message whose `"USD"` field an old consumer ignored is a business bug.

Never use a default merely to silence parser errors when the default falsifies data. When meaning changes, use a new contract and an explicit migration plan.

## 5. Versioning Strategies

No single version placement is always best. What matters is defining **one source of truth, scope of change, and validation rules**.

### 5.1. Where to Put the Version?

| Approach | Example | Pros | Trade-offs |
|---|---|---|---|
| In body | `"schemaVersion": 2` | Observable independently of transport; handy when storing/replaying bodies | Consumer must read/parse part of body to choose schema |
| In AMQP header | `headers["schemaVersion"]=2` | Readable before parsing body | Header is still publisher-supplied; does not prove body matches |
| In event type/routing key | `order.created.v2` | Bindings can route versions separately | Expands topology; consumers must bind the right route |
| In schema identifier | `schemaId=...` | Points to centrally managed schema | Requires registry and compatibility policy |

A design may combine **body + header**, provided you verify they match. For instance, if the header says V1 while the body has V2 structure, never silently pick one over the other.

**Lab recommendation:** include `eventId` and `schemaVersion` in the body; `contentType=application/json`, `messageId`, and header `schemaVersion` in properties, with consistent validation. For breaking changes, bump the major version clearly (V2) and route `order.created.v2` if needed.

### 5.2. Distinguish Schema Version from Application Version

- **Schema version:** version of format/semantics that consumers must understand.
- **Application version:** deployed software version of the service, e.g., `order-service 2.6.1`.
- **Event revision:** compatible extension within a contract; trackable in a registry without requiring a major bump.
- **Broker/RabbitMQ version:** broker software version, independent of business schemas.

Order Service 2.6 can still emit schema V1 to stay compatible with un-upgraded consumers. Never set `schemaVersion=2` just because your application release bumped to 2.x.

### 5.3. Naming Conventions

Example:

```text
Exchange       : orders.events
Routing key V1 : order.created.v1
Routing key V2 : order.created.v2
Content-Type   : application/json
Body           : {"schemaVersion": 1 or 2, ...}
Message ID     : stable eventId for the same business event
```

You can keep routing key `order.created` across compatible changes; for breaking changes, split out `order.created.v2` so legacy systems do not accidentally receive payloads they cannot understand. When taking this approach, synchronize exchanges/bindings across producers and consumers: new routing keys **do not automatically** land in old queues.

## 6. Example Upgrade from V1 to V2

### 6.1. Schema V1: All Monetary Amounts Are VND

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created.v1",
  "schemaVersion": 1,
  "orderId": "ord-9001",
  "totalVnd": 125000,
  "occurredAt": "2026-11-28T03:00:00Z"
}
```

Conventions:

- `eventId` identifies a single emitted business event, used for idempotency.
- `orderId` identifies the order, distinct from `eventId`.
- `totalVnd` is an integer in VND.
- `occurredAt` is the occurrence timestamp in ISO 8601 UTC.

### 6.2. Schema V2: Multi-Currency Support

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created.v2",
  "schemaVersion": 2,
  "orderId": "ord-9001",
  "amountMinor": 125000,
  "currency": "VND",
  "occurredAt": "2026-11-28T03:00:00Z"
}
```

In V2, `amountMinor` represents the **smallest unit** of the currency (e.g., VND has no commonly used fractional unit; USD typically uses cents). Rules must follow ISO 4217 and business contracts; never assume every currency has the same decimal scale.

**This is a breaking change:** V1 consumers expect `totalVnd` and cannot natively interpret `amountMinor` + `currency`. For foreign currencies, you cannot meaningfully convert without exchange rates and conversion timestamps. The safe path is deploying V2-capable consumers before emitting V2 to their queues, or separating routes by version.

### 6.3. Transition Flow Diagram

```mermaid
flowchart LR
    P["Order Service"] --> E{"orders.events"}
    E -->|"order.created.v1"| Q1[("Queue: billing.v1")]
    E -->|"order.created.v2"| Q2[("Queue: billing.v2")]
    Q1 --> C1["Old consumer: understands V1 only"]
    Q2 --> C2["New consumer: understands V1/V2 or V2 only"]
```

The diagram shows a **two-stream** approach during migration. Not every system needs two concurrent queues. If a single consumer group already supports both V1 and V2, one queue with two bindings works, provided the consumer truly handles both versions and duplicate processing is controlled.

**Do not simultaneously emit V1 and V2 into the same queue for a non-idempotent task** hoping the consumer will process only once. If dual-publishing for one business event is unavoidable, both versions must carry a consistent correlation identifier and target consumers/groups need clear deduplication, version selection, or separation of duties.

## 7. Java and Spring AMQP: Decoding by Version

Spring AMQP can convert objects using `MessageConverter`, yet cannot automatically detect and heal every schema change. To illustrate, the example below receives the body as `byte[]`, inspects header/body versions, and maps to the matching DTO.

**Environment assumptions:** Java 17+, Spring Boot with `spring-boot-starter-amqp` and Jackson Databind; an `ObjectMapper` bean available or configured; exchange/queue/binding declared. Classes/records below live in an appropriate Java application package.

### 7.1. Defining DTOs for Two Versions

```java
record OrderCreatedV1(
        String eventId,
        String eventType,
        String orderId,
        int schemaVersion,
        long totalVnd,
        String occurredAt
) {}

record OrderCreatedV2(
        String eventId,
        String eventType,
        String orderId,
        int schemaVersion,
        long amountMinor,
        String currency,
        String occurredAt
) {}
```

These are two separate DTOs so the code must handle versions **intentionally**. For breaking schemas, avoid cramming every variant into a single DTO with many nullable fields and assuming missing values are safe.

### 7.2. Publisher Putting Version in Both Body and Header

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class VersionedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    VersionedOrderPublisher(RabbitTemplate rabbitTemplate,
                            ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    void publishV1(OrderCreatedV1 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 1
                || !"order.created.v1".equals(event.eventType())) {
            throw new IllegalArgumentException("Expected schema V1");
        }
        send("order.created.v1", 1, event.eventId(), event);
    }

    void publishV2(OrderCreatedV2 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 2
                || !"order.created.v2".equals(event.eventType())) {
            throw new IllegalArgumentException("Expected schema V2");
        }
        send("order.created.v2", 2, event.eventId(), event);
    }

    private void send(String routingKey, int version, String eventId,
                      Object event) throws JsonProcessingException {
        byte[] body = mapper.writeValueAsBytes(event);

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setType(routingKey);
        props.setHeader("schemaVersion", version);

        rabbitTemplate.send(
                "orders.events", routingKey, new Message(body, props));
    }
}
```

With `RabbitTemplate.send(...)`, the application serializes JSON to bytes and builds `MessageProperties` itself. If using `convertAndSend(...)` with objects, configure an appropriate converter and type mapping; switching APIs does not eliminate the need for schema version management.

The example **does not configure publisher confirms or unroutable handling**. In production, enable confirms, handle mandatory returns, set timeouts, and handle indeterminate publish results. `messageId` assists tracing and deduplication if implemented by the application, whereas RabbitMQ does not automatically deduplicate messages solely by matching ID.

### 7.3. New Consumer Reading Both V1 and V2

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class VersionedOrderConsumer {
    private final ObjectMapper mapper;

    VersionedOrderConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void consume(Message message) throws Exception {
        MessageProperties props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())
                || !"utf-8".equalsIgnoreCase(props.getContentEncoding())) {
            throw new IllegalArgumentException("Unsupported content format");
        }

        Object headerVersion = props.getHeaders().get("schemaVersion");
        if (!(headerVersion instanceof Number)) {
            throw new IllegalArgumentException("Missing schemaVersion header");
        }
        int version = ((Number) headerVersion).intValue();
        if (!("order.created.v" + version).equals(props.getType())) {
            throw new IllegalArgumentException("Unexpected event type");
        }

        JsonNode json = mapper.readTree(message.getBody());
        if (json == null || !json.isObject()
                || json.path("schemaVersion").asInt(-1) != version) {
            throw new IllegalArgumentException("Schema version mismatch");
        }

        switch (version) {
            case 1 -> {
                OrderCreatedV1 oldEvent =
                        mapper.treeToValue(json, OrderCreatedV1.class);
                requireId(oldEvent.eventId(), oldEvent.orderId());
                if (!"order.created.v1".equals(oldEvent.eventType())
                        || oldEvent.occurredAt() == null
                        || oldEvent.occurredAt().isBlank()
                        || oldEvent.totalVnd() < 0) {
                    throw new IllegalArgumentException("Invalid totalVnd");
                }
                // V1 contract guarantees unit is VND.
                process(oldEvent.eventId(), oldEvent.orderId(),
                        oldEvent.totalVnd(), "VND");
            }
            case 2 -> {
                OrderCreatedV2 newEvent =
                        mapper.treeToValue(json, OrderCreatedV2.class);
                requireId(newEvent.eventId(), newEvent.orderId());
                if (!"order.created.v2".equals(newEvent.eventType())
                        || newEvent.occurredAt() == null
                        || newEvent.occurredAt().isBlank()
                        || newEvent.amountMinor() < 0
                        || newEvent.currency() == null
                        || newEvent.currency().isBlank()) {
                    throw new IllegalArgumentException("Invalid amount/currency");
                }
                process(newEvent.eventId(), newEvent.orderId(),
                        newEvent.amountMinor(), newEvent.currency());
            }
            default ->
                throw new IllegalArgumentException(
                        "Unsupported schema version: " + version);
        }
    }

    private void requireId(String eventId, String orderId) {
        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing identifiers");
        }
    }

    private void process(String eventId, String orderId,
                         long amountMinor, String currency) {
        // Demo: unified processing without database/idempotency yet.
        System.out.printf("event=%s order=%s amount=%d %s%n",
                eventId, orderId, amountMinor, currency);
    }
}
```

**Key highlights of the example:**

- The consumer reads `schemaVersion` from both header and body, rejecting the message if they disagree.
- V1 and V2 DTOs are parsed **strictly per version**, avoiding silent misinterpretation of missing fields as bogus defaults.
- On V1, the new consumer normalizes internally to currency `VND` because the V1 contract guarantees it.
- On V2, the consumer also validates `currency` and `amountMinor`.
- `process(...)` is illustrative only. Production code must validate supported currencies, unit rules, numeric bounds, and record deduplication state.
- Throwing an exception on unsupported versions must align with **the listener container's error-handling policy**. Infinite immediate requeueing of an unparseable message creates an endless loop.

**Jackson note:** default/configured unknown-property handling varies by how `ObjectMapper` and the framework are configured. For explicitly versioned messages, consumers should **check version first**, then parse into the matching DTO. If ignoring new fields is desired for compatibility, configure it intentionally (e.g., `@JsonIgnoreProperties(ignoreUnknown = true)` on extensible DTOs) alongside contract tests so critical fields are never silently ignored.

### 7.4. V2 Messages Will Not Automatically Work on V1 Consumers

Suppose legacy Billing Service only has:

```java
OrderCreatedV1 event =
        mapper.readValue(message.getBody(), OrderCreatedV1.class);
// Uses event.totalVnd() to issue invoice.
```

Sending a V2 payload straight to this consumer will either fail parsing on unfamiliar fields or silently give `totalVnd` a default of 0 if parsing succeeds without strict validation. **A message that "parses cleanly" yet computes wrong money is far worse than an explicit parse error.**

Therefore, for breaking changes, deploy new consumers, pick appropriate queues/bindings, or run a controlled transition period before producers start emitting V2.

## 8. Staggered Deployments: In What Order to Upgrade?

### 8.1. When the New Reader Is Compatible with Old Data

For a queue holding V1 messages that must transition smoothly to V2:

1. **Prepare the V2 contract:** define new fields/units, create the schema, and define the V1 → internal mapping.
2. **Upgrade consumers first:** deploy a version capable of processing both V1 and V2; verify against V1 messages already in the queue.
3. **Verify all affected consumers:** every queue and business team may have its own release schedule.
4. **Switch the producer to V2:** only once all target V2 consumers are ready; enable new routing bindings if using a new key.
5. **Monitor:** message rates by version, schema errors, consumer redeliveries, backlogs, and DLQs.
6. **Retire V1 systematically:** only after old producers are gone and V1 backlogs/retries/replays have drained or follow an explicit policy.

```mermaid
flowchart TD
    A["1. Define & test V2"] --> B["2. New consumer reads V1 + V2"]
    B --> C["3. Verify all consumer groups/queues"]
    C --> D["4. Producer begins emitting V2"]
    D --> E["5. Monitor versions, retries, DLQ"]
    E --> F["6. Retire V1 after compatibility window"]
```

This is the **consumer-first** strategy when new consumers can still read old messages. Never upgrade publishers first and expect consumers to catch up if V2 breaks old consumers.

### 8.2. Separating Routes When V1 and V2 Must Run in Parallel

If Billing V1 cannot upgrade yet while Analytics already uses V2, maintain **two independent contracts** routed to separate queues:

```text
Exchange: orders.events (topic or direct)
  routing: order.created.v1 → queue billing.v1
  routing: order.created.v2 → queue analytics.v2
```

Queues must be declared and bound properly; producers and consumers must agree on the flows. If a producer emits both V1 and V2 for **the same business event**, clearly define which group consumes which copy and how to prevent generating two invoices, two emails, or two charges.

Do not delete the V1 route simply because no V1 producer emitted for a few minutes: old messages may still sit in queues, DLQs, retry tools, or replay sources. Establish **retention windows and replay needs** before removing V1 code.

### 8.3. Rollback Is Also a Compatibility Direction to Test

If a producer has already emitted V2 and a newly upgraded consumer must roll back to V1 code, the queue may contain V2 messages. Immediately reverting to the V1 consumer can break processing.

Before deployment, establish:

- If the consumer rolls back, can the system safely handle the newest messages still in queues?
- Must the V2 producer be stopped or rolled back before reverting the consumer?
- Is there a controlled adapter/route for handling queued V2 messages?
- Should both consumer versions remain active during a transition window?

Rollback is **a problem of old code reading new data**, not merely swapping a container image tag.

## 9. Contract Testing Between Publisher and Consumer

A test saying "publisher sent it and broker received it" is insufficient to prove integration correctness. Test **sample payloads and business behavior** across versions.

### 9.1. Minimum Test Matrix

| Test | Publisher | Consumer | Expected Outcome |
|---|---|---|---|
| T1 | V1 | V1 | Processes baseline data properly |
| T2 | V1 | V2 | New consumer understands legacy data |
| T3 | V2 | V2 | Processes new fields and semantics properly |
| T4 | V2 | V1 | **Controlled rejection or proven compatibility**; never silently wrong results |
| T5 | V2 with `schemaVersion=99` | V2 | Not treated as known version; routed to error path |
| T6 | Header V1, body V2 | V2 | Detects conflicting metadata |
| T7 | JSON missing `orderId` | V1/V2 | Validation fails visibly |
| T8 | Non-JSON body with JSON content type | V1/V2 | Detects codec error; no infinite retry |
| T9 | Single `eventId` redelivered | V1/V2 | No duplicate side effects if already processed |
| T10 | Consumer rollback after producer switched version | V1 | Protected by migration/routing plan; no miscalculation |

Save these sample payloads as **golden messages** in your contract test suite. When a publisher changes a schema, rerun tests against every supported consumer; when a consumer changes logic, run against older retained messages too.

### 9.2. Testing with JSON Schema or a Schema Registry

JSON Schema can express constraints such as:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["eventId", "orderId", "schemaVersion", "totalVnd"],
  "properties": {
    "eventId": {"type": "string", "minLength": 1},
    "orderId": {"type": "string", "minLength": 1},
    "schemaVersion": {"const": 1},
    "totalVnd": {"type": "integer", "minimum": 0},
    "note": {"type": "string"}
  },
  "additionalProperties": true
}
```

Here `additionalProperties: true` allows extending optional fields. It **does not guarantee** every real consumer ignores unknown fields. Using `additionalProperties: false` lets validators block undeclared fields, meaning adding fields may require updating the schema/consumers accordingly.

A schema registry or contract tool can version schemas and verify structural compatibility, especially with Avro/Protobuf. However, tools **do not inherently understand** whether `amountMinor` carries the right currency meaning or whether an old consumer will silently miscalculate an invoice. Semantic rules need dedicated business tests.

### 9.3. Test the Full RabbitMQ Flow, Not Only DTOs

Checks to run against a lab broker:

- Do exchanges/bindings deliver each version to the expected queue?
- Does the consumer read `contentType`, `contentEncoding`, `schemaVersion`, and `messageId` accurately?
- For invalid versions, how does the listener ack/reject/requeue? Are DLX/DLQ configured?
- When consumer V2 starts after hours of downtime, does it process queued V1 messages?
- When a message redelivers after connection loss, does the application prevent duplicate processing?
- Under load, do V1/V2 processing branches build different queue backlogs?

Use clear test names such as `shouldReadLegacyOrderCreatedV1AfterConsumerUpgrade` so maintainers immediately see **which compatibility behavior must remain intact**.

## 10. Is a Version Error Permanent or Transient?

RabbitMQ setups often include retries and dead-lettering for failures. Yet **not every error benefits from retrying**.

| Error | Retry Same Message Immediately? | Recommended Handling |
|---|---|---|
| Database temporarily disconnected | Possibly, with limits/backoff | Retry with backoff delay |
| Downstream API timeout | Possibly, if operation is idempotent | Bounded retry and monitoring |
| Schema version unsupported by consumer | **Usually no** | Send to DLQ/investigation path; upgrade consumer or convert contract |
| Syntactically invalid JSON | **Usually no** | Reject/dead-letter; trace publisher |
| Missing required field | **Usually no** | Reject/investigate or apply controlled compatibility logic |
| Header and body report different versions | **Usually no** | Reject/investigate inconsistent data |
| Consumer committed DB but lost ack | Redelivery may occur | Deduplicate by `eventId` |

**Dead-lettering does not happen automatically just because a listener throws.** RabbitMQ/Spring AMQP requires proper acknowledgement, reject/requeue, and dead-letter exchange/queue setup. `basicReject(requeue=false)` sends to a DLX only if the queue has a DLX configured; otherwise, the message may be dropped.

Avoid loops: a V99 message reaches a V1/V2 consumer, gets requeued immediately, arrives again, fails again… Without a code change, retrying 1,000 times still won't make V99 readable. Log diagnostic fields like `messageId`, `schemaVersion`, `eventType`, queue name, and reason; never dump sensitive bodies arbitrarily.

### 10.1. Redelivery Capability and Business Consistency

Publisher confirms, consumer acknowledgements, and schema versioning solve **different questions**:

- **Publisher confirm:** did the broker confirm the publish operation at the relevant boundary?
- **Consumer acknowledgement:** did the broker receive the consumer's delivery acknowledgement?
- **Schema version:** which contract should be used to decode and interpret the message?
- **Idempotency:** if the same event is processed again, will duplicate side effects occur?

For instance, a consumer records an invoice and loses connection before acking. The message may redeliver to another connection/consumer. Even though both deliveries read V2 accurately, the system still needs deduplication keyed by `eventId` or a business key.

If a publisher updates its database and emits a message in two non-atomic steps, events may be missed or out of sync with data. **Transactional outbox** is a useful pattern when event publication must align reliably with data commits.

## 11. Observing and Operating Version Transitions

Before and after introducing a new contract, monitor:

- Message counts by `eventType` and `schemaVersion` across publishers/queues/consumers.
- Deserialization/schema validation error rates, especially unsupported versions.
- DLQ message counts broken down by error category and version.
- Queue depth, ready/unacked counts, and consumer lag per queue/stream model.
- Redelivery, retry rates, and end-to-end latency from publish to successful completion.
- Active application versions emitting/consuming V1 and V2, including batch jobs and partner integrations.

**When to retire V1 support** should not depend solely on "the new producer finished deploying." Factor in message retention, retry delays, DLQ reprocessing, backups/replays if any, and rollback windows. A V1 message can surface days after the last V1 publish.

When using RabbitMQ clusters/quorum queues, queue durability and schema evolution remain two separate design layers. Quorum queues survive certain node failures, yet **do not transform V1 into V2** or teach old consumers new formats. Connection settings, heartbeats, load limits, and permissions must still be operated independently.

## 12. Practice Exercises

### Exercise 1 — Classify Compatibility Levels

Given a V1 contract with `eventId`, `orderId`, and `totalVnd`, classify each change:

1. Add optional `note`; when absent, assume no note.
2. Remove `orderId` because "we already have `eventId`."
3. Change `totalVnd` from integer to string.
4. Keep `totalVnd` name but switch its meaning to cents.
5. Add new status enum value `REFUNDED` when old consumers only recognize `NEW`, `PAID`.

**Hints:** (1) conditionally compatible; (2)–(4) usually breaking; (5) depends on unknown-enum policy—never assume safe by default.

### Exercise 2 — Build a Deployment Matrix

You have Order Service V1/V2 and Billing Service V1/V2. Tabulate the four pairs and mark which pairs are safe when V2 replaces `totalVnd` with `amountMinor + currency`. Propose a rollout order so Billing V2 processes V1 messages left in the queue.

**Hint:** Consumer V2 must read V1; Publisher V2 to Consumer V1 is unsafe without translation or route isolation.

### Exercise 3 — Test Unsupported Message Handling

Publish a body with `schemaVersion=99`, header `schemaVersion=99`, and `contentType=application/json`. Then test header V1 with body V2.

**Expected outcome:** consumer rejects cleanly, records the reason, and follows DLQ/reject policy instead of silently misprocessing or requeueing endlessly.

### Exercise 4 — Design Multi-Currency Support

V1 supports only VND, while V2 needs VND and USD. Write the contract for `amountMinor`, `currency`, and unit rules, then explain why old consumers cannot safely compute USD totals by defaulting to VND.

**Hint:** verify **semantic compatibility**, not just parseability; isolate V2 routes and upgrade consumers first.

## 13. Quick Review Questions

**Q1.** Consumer V2 reads every V1 message, yet Consumer V1 cannot read V2. Under this lesson's convention, which compatibility direction holds?

**Answer:** Backward compatible (*new reader reads old data*); not forward or full compatible.

**Q2.** Is adding an optional JSON field always a safe change?

**Answer:** No. Account for unknown-field handling, version checks, and the business meaning of the new field.

**Q3.** Does RabbitMQ automatically inspect `schemaVersion` and transform body formats?

**Answer:** No. The broker delivers messages and routes per configuration; applications or dedicated transformation components handle schemas.

**Q4.** Why deploy Consumer V2 before Producer V2 when Consumer V2 supports both V1 and V2?

**Answer:** So running consumers can immediately read new messages when the producer switches over while still draining the V1 backlog.

**Q5.** Why shouldn't a message with an unsupported schema version be immediately requeued forever?

**Answer:** Because the error won't disappear on retry; it causes a tight consumption loop, spikes load, and delays valid messages.

**Q6.** Does versioning replace publisher confirms, consumer acks, or idempotency?

**Answer:** No. Versioning governs payload interpretation; confirm/ack track message exchange state, while idempotency controls side effects under repeat delivery.

## 14. Summary

In RabbitMQ, **versioned data contracts** enable publishers and consumers to understand the same messages even when deployed at different times. Compatibility must be checked in terms of **who writes and who reads**, across **codec, schema, and business semantics**.

For compatible changes, optional fields may be added if older consumers tolerate them; for breaking changes like renaming or changing monetary units, design **explicit V2 contracts, upgrade ordering, proper routing, legacy message reading, and rollback plans**. Combine contract tests, version/DLQ monitoring, publisher confirms, consumer acknowledgements, bounded retries, idempotency, and RabbitMQ operations so asynchronous integrations evolve safely.
