# Missing Fields, Type Mismatches, and Data Rejection Policies

**Chapter:** Message Structure  
**Scope:** RabbitMQ, AMQP 0-9-1 messages, Java client, and Spring AMQP; related to publisher confirms, consumer acknowledgements, retries, dead-lettering, load limits, security, and operations.

In a RabbitMQ system, the broker accepting a message **does not mean** its contents are valid for the business domain. A publisher might emit an event missing `orderId`, pass `quantity` as a string instead of a number, send an unsupported schema version, or send a truncated payload. If a consumer processes without validating, bad data can enter the database, corrupt inventory counts, trigger wrong charges, or trap a message in infinite retries.

This lesson focuses on three decisions: **what to validate and where**, **how to distinguish data errors from transient errors**, and **how to pick ack/reject/dead-letter policies to preserve system correctness**.

> **Principle:** a message that is structurally invalid or violates the data contract is typically an error **that will not heal by retrying the same payload**. Record enough trace details for investigation, reject business processing, and avoid infinite requeue loops.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish AMQP metadata/properties from payload content and business rules.
- Design a **message contract** explicitly specifying required fields, data types, value ranges, versions, and optional-field handling.
- Identify messages with **missing fields**, `null`, **wrong types**, malformed formats, unsupported versions, oversized bodies, and cross-field constraint violations.
- Explain why RabbitMQ normally routes and stores messages as opaque data while consumers must validate contracts themselves.
- Design policies for **ack**, **reject/nack without requeue**, **bounded retry**, and **dead-letter queue (DLQ)** per error category.
- Implement strict validation in Java/Jackson and appropriate error handling in Spring AMQP with manual acknowledgement.
- Observe, test, and handle invalid messages in a lab environment without losing business data.

## 2. Which Layers Does a Message Pass Through?

An AMQP 0-9-1 message carries message data and properties; the publisher includes **exchange/routing key** in the publish call. The broker routes via topology, while the consumer interprets the payload.

```mermaid
flowchart LR
    P["Publisher"] -->|"exchange, routing key, properties, body"| X{"RabbitMQ exchange"}
    X -->|"binding"| Q[("Queue")]
    Q --> C["Consumer"]
    C --> V{"Validate message contract"}
    V -->|"Valid"| B["Business processing"]
    B -->|"Commit succeeded"| A["ACK"]
    V -->|"Invalid structure/type"| R["Reject: requeue=false"]
    R -.->|"Configured DLX"| D[("DLQ / quarantine")]
    B -->|"Transient error"| T["Bounded retry"]
```

Clearly distinguish:

| Layer | Example | Who Is Responsible? |
|---|---|---|
| **Routing** | Exchange `orders.events`, routing key `order.created` | Broker applies exchange/bindings; publisher must choose accurate routing |
| **Message properties** | `contentType`, `contentEncoding`, `messageId`, `type`, `correlationId`, `deliveryMode` | Set by publisher; consumer checks semantics and consistency when needed |
| **Headers** | `schema-version`, `tenant-id`, `traceparent` | Agreed and checked by applications/middleware |
| **Payload/body** | JSON event holding `eventId`, `orderId`, `items` | Consumer parses, validates structure and types |
| **Business constraints** | Quantity > 0, SKU exists, order can transition state | Consumer and domain service |
| **Delivery state** | Ready, Unacked, ACK, redelivery | Broker and consumer per acknowledgement semantics |

RabbitMQ **does not automatically verify** whether JSON matches the `OrderCreated` schema, whether `quantity` is an integer, or whether `orderId` exists in a database. The broker will happily accept and store a non-JSON string as long as topology, permissions, and size/protocol constraints pass. Hence, **publisher pre-publish validation** helps, yet **consumers must still validate before triggering business effects**.

### 2.1. Valid Payload Does Not Equal Successful Delivery

Even completely valid JSON can still encounter:

- No matching binding, so it never routes to a queue.
- Broker rejecting the publish due to resource limits or protocol errors.
- Stopped consumers leaving messages waiting.
- Consumer finishing work but dropping connection before ACK, causing redelivery.

Those are **transport and reliability** issues solved via publisher confirms, mandatory returns, acknowledgements, topology, retries, and idempotency. **Schema validation** answers only: "Does this message match the expected format and contract to be processed?"

## 3. Building an Explicit Message Contract

Suppose the order service emits an `OrderCreated` event. The warehouse consumer needs the order ID, timestamp, product SKUs, and quantities.

A **valid message under the example contract**:

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-10025",
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [
    { "sku": "BOOK-101", "quantity": 2 },
    { "sku": "PEN-005", "quantity": 1 }
  ]
}
```

Publish-time message properties might be:

```text
exchange        = orders.events
routingKey      = order.created
contentType     = application/json
contentEncoding = UTF-8
type            = OrderCreated
messageId       = 3a55bf60-fad5-4acc-a827-4b956067e011
correlationId   = req-7f89
deliveryMode    = 2 (persistent)
```

Version 1 contract table:

| JSON Field | Required Type | Required? | Illustrative Constraints |
|---|---|---|---|
| `eventId` | String | Yes | Valid UUID, used to identify the event and prevent duplicate processing |
| `eventType` | String | Yes | Equals `OrderCreated` |
| `schemaVersion` | Integer | Yes | Equals `1` in the example consumer |
| `orderId` | String | Yes | Non-empty, max 64 characters |
| `occurredAt` | String | Yes | Parseable ISO-8601 UTC timestamp, e.g., `Z` suffix |
| `items` | Array | Yes | At least one element, max 100 elements in this example |
| `items[].sku` | String | Yes | Non-empty, max 40 characters |
| `items[].quantity` | Integer | Yes | Greater than 0 |
| `correlationId` | String (optional) | No | May be set in message properties; if present, must follow tracing conventions |

**Note:** length limits, item counts, UUID format, and naming are **conventions for this lesson**, not rules imposed by RabbitMQ on every message. Development teams must define and publish their own contracts.

### 3.1. Distinguishing Missing Fields, `null`, and Blank Values

All three payloads below violate the required `orderId` field, yet in different ways:

**Missing key:**

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [{ "sku": "BOOK-101", "quantity": 2 }]
}
```

**Key with `null` value:**

```json
{ "orderId": null }
```

**Key with empty or whitespace-only string:**

```json
{ "orderId": "   " }
```

If `orderId` is required and must be non-blank, all three must be **rejected during validation**. Never substitute a default order code such as `UNKNOWN`: such a value can corrupt records or collide with other orders.

### 3.2. Type Mismatches

The following payloads can be **syntactically valid JSON** yet **invalid under the contract**:

```json
{ "quantity": "2" }
```

```json
{ "quantity": 2.5 }
```

```json
{ "items": { "sku": "BOOK-101", "quantity": 2 } }
```

Per the contract:

- `"2"` is a **String**, not an Integer.
- `2.5` is a **decimal Number**, not an integer.
- `items` is an **Object**, not an Array.

Some JSON binding libraries automatically coerce `"2"` into `2`. If the contract requires **strict JSON type checking**, disable unwanted coercion or validate node types prior to DTO mapping.

### 3.3. Valid Type, Invalid Value

```json
{
  "items": [
    { "sku": "BOOK-101", "quantity": 0 }
  ]
}
```

`quantity=0` has the right integer type yet violates **must be positive**. Likewise, a timestamp field can be a valid String yet fail to parse as a timestamp, or `eventId` can be a String yet not a UUID. Validation must cover **type**, **format**, and **value constraints**.

### 3.4. Malformed JSON Syntax and Encoding Errors

```text
{ "orderId": "ORD-10025", "items": [
```

The snippet above is incomplete JSON. The consumer must catch parse errors cleanly. When the contract mandates UTF-8, invalid byte sequences must also be rejected; avoid character-replacement fallbacks that could silently alter SKUs or order IDs.

### 3.5. Do Not Treat `content-type` as Proof of Valid Data

A publisher may set `contentType=application/json` while sending non-JSON bytes. Conversely, data may be valid JSON while omitting content type. Consumers should define an **explicit policy**: require `application/json`, allow a vetted set of media types, or apply a monitored fallback for legacy-producer compatibility.

**Never blindly trust producer-supplied headers** without verification. Fields such as tenant ID, event type, or processing permissions must be checked against trusted auth sources and business rules, especially when multiple applications share a vhost.

## 4. Separating Validation into Layers

Validation should execute sequentially to fail fast, emit clear error codes, and avoid wasting resources on unprocessable messages:

```mermaid
flowchart TD
    A["Receive delivery"] --> S{"Valid size/body?"}
    S -->|"No"| Q["INVALID_SIZE"]
    S -->|"Yes"| P{"Valid content type / UTF-8 / JSON?"}
    P -->|"No"| J["INVALID_FORMAT"]
    P -->|"Yes"| V{"Supported version and structure?"}
    V -->|"No"| X["INVALID_SCHEMA"]
    V -->|"Yes"| C{"Valid types and value ranges?"}
    C -->|"No"| Y["INVALID_VALUE"]
    C -->|"Yes"| D{"Business constraints?"}
    D -->|"Expected business rejection"| B["Business outcome"]
    D -->|"Valid"| H["Idempotent processing"]
    Q --> DL["Reject / DLQ"]
    J --> DL
    X --> DL
    Y --> DL
    H --> ACK["Commit then ACK"]
    B --> ACK
```

| Layer | Purpose | Example |
|---|---|---|
| **Envelope** | Size limits, media type, encoding, version in properties/headers | Body exceeds 64 KiB, `contentType=text/plain` |
| **Syntax** | Decode UTF-8 and parse JSON | Missing JSON brace, bad escape |
| **Shape/schema** | Object/Array/String/Integer and required fields | Missing `items`, `orderId` is Number |
| **Semantic** | Value constraints and internal consistency | `quantity <= 0`, wrong `eventType` |
| **Business** | Current domain state checks | Insufficient stock, order already cancelled |
| **Processing** | Write DB, call external services, emit downstream events | Database timeout, network error |

Never mix **contract errors** with **normal business rejections**. For example:

- `quantity=-1` in `OrderCreated`: payload violates contract → invalid message.
- `quantity=2`, yet stock on hand is only 1: payload may be **completely valid**; the business outcome is "insufficient stock," requiring status update or a reservation-rejected event.
- Valid payload, yet database temporarily unreachable: **transient** operational error, suited for bounded retries.

Proper classification prevents a normal "out of stock" outcome from being retried 100 times when the payload has not changed.

## 5. Rejection Policies by Error Category

AMQP 0-9-1 consumers control delivery lifecycle via ack/reject/nack:

| Situation | Error Class | Usually Appropriate Handling |
|---|---|---|
| Unparseable JSON | Non-self-healing data error | Log safe error code; `basicReject(tag, false)` → DLQ if configured |
| Missing required `orderId` | Schema error | Reject without requeue; retain copy in DLQ/quarantine |
| `quantity` is String instead of Integer | Type error | Reject without requeue; notify producer to fix contract |
| Unsupported `schemaVersion` | Contract version mismatch | Route to compatible consumer or quarantine; do not hot-retry |
| Message exceeds contract body limit | Oversized payload | Reject/quarantine; investigate publisher and safety thresholds |
| Insufficient inventory | Expected business outcome | Persist rejection state, emit appropriate outcome event, then ACK |
| Database/network timeout | Transient processing error | Bounded retry with backoff; DLQ once threshold exceeded |
| Foreign-key error because message arrived ahead of related data | Classify per business flow | If related data arrives shortly: bounded retry; if impossible: quarantine |
| Already-processed message (duplicate `eventId`) | Repeat delivery | Skip already-executed side effects, ACK new delivery |
| Unclassified unknown error | Uncategorized | Record context and follow error policy; never requeue infinitely |

### 5.1. ACK: Work Completed Safely

`basicAck(tag, false)` tells the broker it can remove the delivery from the queue. For valid messages, ACK **after** business changes commit and required steps finish.

**Never ACK before validating** or committing if the system requires zero lost work. If a crash happens after ACK but before commit, the broker will not redeliver the message for you to finish the transaction.

In idempotent systems, a previously processed message that redelivers can be ACKed without repeating business side effects.

### 5.2. Reject/Nack Without Requeue: Rejecting Invalid Messages

`basicReject(tag, false)` or `basicNack(tag, false, false)` instructs the broker **not to return the delivery to the source queue**. On a queue with a suitable DLX, the message can be dead-lettered to an error queue; without a valid dead-letter path, the message may be discarded.

**Never assume reject automatically means "saved to DLQ."** Verify DLX, routing key/bindings, permissions, and destination queue health.

### 5.3. Nack with `requeue=true`: Beware Hot Loops

`basicNack(tag, false, true)` returns the message to the queue for redelivery. If the payload always fails type validation, every subsequent attempt fails identically:

```text
deliver → parse error → nack(requeue=true)
        → deliver → parse error → nack(requeue=true)
        → ... forever
```

This loop spikes CPU, network, delivery rate, and logs while starving valid messages.

**Pragmatic policy:** deterministic data errors → **do not requeue**; transient errors → bounded retry with backoff; expected business rejections → record business outcome and ACK.

### 5.4. DLQs Preserve Evidence, Not Fixes

A DLQ is a queue configured to hold dead-lettered messages for inspection or controlled replay. When RabbitMQ dead-letters a message, the broker may update metadata such as `x-death` to reflect dead-letter history.

However:

- `x-death` states a **broker-level reason** (e.g., `rejected`), not details like "`quantity` had wrong type."
- To retain validation error codes, log/metric with `messageId` or `eventId` and correlation ID; if detailed validation reasons must stay in a quarantine store, build a dedicated safe workflow.
- If DLX is unconfigured, lacks a target binding, or fails along the dead-letter path, messages may not appear in the DLQ as expected.
- An unmonitored DLQ without triage can grow unbounded; configure alerts and storage limits.

### 5.5. Do Not Confuse Broker Reject with HTTP 400

In synchronous HTTP, a server can immediately return `400 Bad Request` or `422 Unprocessable Content` to the caller. In asynchronous messaging, the moment the consumer detects an invalid payload may occur **after** the publisher already received its publisher confirm and moved on.

A consumer cannot "return an HTTP 400 back in time" via `basicReject`. If the producer or business workflow needs to know a message was rejected, design a separate **error feedback channel** (outcome events, status store, producer notification) with correlation IDs and appropriate security controls.

## 6. Strict JSON Contract Example

A simple contract can be expressed in JSON Schema (illustrated using JSON Schema draft 2020-12). Schemas give publishers and consumers shared expectations, though the broker does not enforce this schema automatically.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderCreatedV1",
  "type": "object",
  "required": [
    "eventId", "eventType", "schemaVersion",
    "orderId", "occurredAt", "items"
  ],
  "properties": {
    "eventId": { "type": "string", "format": "uuid" },
    "eventType": { "const": "OrderCreated" },
    "schemaVersion": { "const": 1 },
    "orderId": { "type": "string", "minLength": 1, "maxLength": 64 },
    "occurredAt": { "type": "string", "format": "date-time" },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {
        "type": "object",
        "required": ["sku", "quantity"],
        "properties": {
          "sku": { "type": "string", "minLength": 1, "maxLength": 40 },
          "quantity": { "type": "integer", "minimum": 1 }
        },
        "additionalProperties": false
      }
    }
  },
  "additionalProperties": false
}
```

**Notes when using JSON Schema:**

1. `required` only asserts **key presence**; `type` and `minLength` constraints enforce non-null, type, and length rules.
2. `format` keywords (like `uuid`, `date-time`) may act purely as **annotations** if the validator does not enable/support format assertion. Do not assume strict checking solely from their presence in the schema.
3. `additionalProperties=false` catches undeclared fields when strictness is desired, yet can break compatibility when producers add new fields. This choice must align with your **schema evolution policy**.
4. `minLength` in JSON Schema counts characters per spec, yet does not automatically reject whitespace-only strings. If `orderId="   "` is forbidden, add a `pattern` or custom validation.
5. Schema validates only **JSON content**. Properties such as user/vhost, access permissions, routing, idempotency, and order existence still require separate checks.

Schema checks can be automated in CI pipelines or consumers, without forcing every system onto JSON: Avro, Protobuf, AMQP 1.0, or binary payloads require their own corresponding contracts.

## 7. Java Example: Validating Data Before Processing

Below is a Java parser using Jackson to enforce **exact JSON types**, avoiding accepting `"2"` as `2`. Requirements:

- Java compatible with your project's Jackson version.
- Jackson `jackson-databind`.
- Body is UTF-8, content type is `application/json` per the lab contract.
- Body limit **64 KiB**, max 100 items.
- Observable error codes without logging full payloads.

To avoid relying on DTO binding's implicit coercion, the example reads a `JsonNode` and inspects each field explicitly.

### 7.1. Validated Data Models

```java
import java.time.Instant;
import java.util.List;

public record OrderLine(String sku, int quantity) { }

public record OrderCreated(
        String eventId,
        String orderId,
        Instant occurredAt,
        List<OrderLine> items
) { }
```

Instantiate records only after the payload passes validation. Having a Java `int` field does not automatically force Jackson to reject string `"2"` on input; explicit type-conversion policy is still needed.

### 7.2. Validation with Error Classification

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class OrderCreatedValidator {
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    private static final int MAX_BODY_BYTES = 64 * 1024;

    public OrderCreated parse(byte[] body, String contentType) {
        if (body == null || body.length == 0 ||
                body.length > MAX_BODY_BYTES) {
            throw new InvalidPayloadException("INVALID_SIZE",
                    "Body empty or exceeds 64 KiB");
        }

        // Lab checks exact media type; production may parse media type
        // with charset parameters and normalize before comparing.
        if (!"application/json".equalsIgnoreCase(contentType)) {
            throw new InvalidPayloadException("UNSUPPORTED_CONTENT_TYPE",
                    "Contract requires application/json");
        }

        final JsonNode root;
        try {
            String json = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(body)).toString();

            root = MAPPER.readTree(json);
        } catch (IOException exception) {
            throw new InvalidPayloadException("INVALID_JSON",
                    "Invalid UTF-8 or JSON syntax", exception);
        }

        if (root == null || !root.isObject()) {
            throw new InvalidPayloadException("INVALID_SCHEMA",
                    "Message root must be an object");
        }

        int schemaVersion = positiveInt(root, "schemaVersion");
        if (schemaVersion != 1) {
            throw new InvalidPayloadException("UNSUPPORTED_VERSION",
                    "Only schemaVersion=1 is supported");
        }

        String eventType = requiredText(root, "eventType", 50);
        if (!"OrderCreated".equals(eventType)) {
            throw new InvalidPayloadException("INVALID_EVENT_TYPE",
                    "Unexpected eventType");
        }

        String eventId = requiredText(root, "eventId", 64);
        try {
            UUID.fromString(eventId);
        } catch (IllegalArgumentException exception) {
            throw new InvalidPayloadException("INVALID_EVENT_ID",
                    "eventId must be a UUID", exception);
        }

        String orderId = requiredText(root, "orderId", 64);

        final Instant occurredAt;
        try {
            occurredAt = Instant.parse(
                    requiredText(root, "occurredAt", 40));
        } catch (DateTimeParseException exception) {
            throw new InvalidPayloadException("INVALID_TIMESTAMP",
                    "occurredAt is not an ISO-8601 instant",
                    exception);
        }

        JsonNode itemsNode = root.path("items");
        if (!itemsNode.isArray() ||
                itemsNode.size() == 0 || itemsNode.size() > 100) {
            throw new InvalidPayloadException("INVALID_ITEMS",
                    "items must be an array with 1-100 elements");
        }

        List<OrderLine> lines = new ArrayList<>();
        for (JsonNode item : itemsNode) {
            if (!item.isObject()) {
                throw new InvalidPayloadException("INVALID_ITEMS",
                        "Each item must be an object");
            }

            String sku = requiredText(item, "sku", 40);
            int quantity = positiveInt(item, "quantity");
            lines.add(new OrderLine(sku, quantity));
        }

        return new OrderCreated(
                eventId, orderId, occurredAt, List.copyOf(lines));
    }

    private static String requiredText(
            JsonNode object, String field, int maxLength) {

        JsonNode value = object.get(field);
        if (value == null || !value.isTextual()) {
            throw new InvalidPayloadException("INVALID_FIELD_TYPE",
                    "Missing or wrong String type on " + field);
        }

        String text = value.textValue();
        if (text.isBlank() || text.length() > maxLength) {
            throw new InvalidPayloadException("INVALID_FIELD_VALUE",
                    field + " is blank or too long");
        }
        return text;
    }

    private static int positiveInt(JsonNode object, String field) {
        JsonNode value = object.get(field);
        if (value == null ||
                !value.isIntegralNumber() ||
                !value.canConvertToInt()) {
            throw new InvalidPayloadException("INVALID_FIELD_TYPE",
                    "Missing or wrong Integer type on " + field);
        }

        int result = value.intValue();
        if (result <= 0) {
            throw new InvalidPayloadException("INVALID_FIELD_VALUE",
                    field + " must be greater than 0");
        }
        return result;
    }
}

final class InvalidPayloadException extends RuntimeException {
    private final String code;

    InvalidPayloadException(String code, String message) {
        super(message);
        this.code = code;
    }

    InvalidPayloadException(
            String code, String message, Throwable cause) {
        super(message, cause);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Structurally, the code above rejects **missing keys**, **`null`**, **wrong JSON types**, **wrong versions**, **non-positive quantities**, and **oversized bodies**. By checking `JsonNode.isIntegralNumber()`, values like `"2"` and `2.5` are not silently converted into integers.

**Intentional limitations of the example:** it does not yet reject **every undeclared field**, does not check ordering or duplicate `sku` entries, does not check tenant authorization, and does not cap JSON nesting depth at the parser level. If the contract in Section 6 must be **fully strict**, production code should integrate a JSON Schema validator with appropriate `format` handling or add checks for unknown fields, nesting depth, and application constraints.

The example uses the **Jackson 2.x** API (`com.fasterxml.jackson.*`). If your project uses Jackson 3.x with updated namespaces/APIs, use the corresponding variant and let your platform BOM manage dependencies. In all cases, verify via tests that the parser rejects trailing content after valid JSON, excessively nested JSON, and duplicate keys per contract policy.

For large domain models or many versions, use tested schema-generation/validation tools and centralized contract governance instead of having each consumer write inconsistent custom checks.

### 7.3. Avoid Logging Invalid Payloads Publicly

When validation fails, log in this style:

```text
consumer=inventory-reservation
messageId=3a55bf60-fad5-4acc-a827-4b956067e011
correlationId=req-7f89
errorCode=INVALID_FIELD_TYPE
field=items[0].quantity
action=REJECT_TO_DLQ
```

The log above illustrates the format; the parser must track the concrete field path if you want to emit `items[0].quantity`. Never log the entire body because messages may hold emails, phone numbers, tokens, or sensitive data. DLQs also need ACLs, retention policies, and dedicated data-handling rules.

## 8. Declaring DLX and DLQ for Invalid Messages

To illustrate concretely, create an input queue and a queue for rejected messages:

```mermaid
flowchart LR
    P["Publisher"] -->|"default exchange: routing key orders.validation.incoming"| IN[("orders.validation.incoming")]
    IN --> C["Validation consumer"]
    C -->|"ACK on success"| OK["Done"]
    C -->|"Reject(requeue=false)"| DLX{"orders.invalid.dlx"}
    DLX -->|"orders.invalid"| DLQ[("orders.invalid")]
```

> **Lab model:** uses direct queue declaration with explicit DLX arguments. In production, RabbitMQ recommends configuring DLX via **policies** so routing can be altered without deleting/redeclaring queues; the `x-arguments` below clarify topology directly in the code example.

AMQP 0-9-1 Java client example:

```java
import com.rabbitmq.client.Channel;
import java.util.HashMap;
import java.util.Map;

public final class InvalidMessageTopology {
    public static void declare(Channel channel) throws Exception {
        channel.exchangeDeclare("orders.invalid.dlx", "direct", true);

        channel.queueDeclare(
                "orders.invalid", true, false, false, null);
        channel.queueBind(
                "orders.invalid", "orders.invalid.dlx", "orders.invalid");

        Map<String, Object> args = new HashMap<>();
        args.put("x-dead-letter-exchange", "orders.invalid.dlx");
        args.put("x-dead-letter-routing-key", "orders.invalid");

        channel.queueDeclare(
                "orders.validation.incoming",
                true, false, false, args);
    }
}
```

Explanation:

1. Publisher sends to `orders.validation.incoming` via the default exchange or another properly bound exchange.
2. Consumer receives the message and runs parser/schema validation.
3. If the payload is invalid and the consumer sends `basicReject(tag, false)`, the broker applies the input queue's DLX.
4. Direct exchange `orders.invalid.dlx` uses routing key `orders.invalid` to forward the message to `orders.invalid`.
5. Operations monitors the DLQ, investigates the contract error, coordinates with the producer, and replays safely once the root cause is fixed.

**Topology warning:** if `orders.validation.incoming` already exists with different arguments, `queueDeclare` may fail with `406 PRECONDITION_FAILED`. In labs, use a new vhost or queue name; never delete a queue holding real data just to change its DLX. In production, use policies appropriate to your queue type and change-control workflows.

**Note:** DLX is a RabbitMQ routing mechanism; dead-letter delivery also depends on destination and persistence rules. Quorum queues offer at-least-once dead-lettering when properly configured and conditions are met; never assume **every** DLX configuration guarantees messages are transferred and stored durably across every failure mode.

## 9. Java Consumer: Validate First, Ack/Reject After

AMQP 0-9-1 processing pattern:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

public final class ValidatingConsumer {
    private final OrderCreatedValidator validator =
            new OrderCreatedValidator();
    private final OrderService orderService;

    public ValidatingConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    public void start(Channel channel) throws Exception {
        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                String contentType =
                        delivery.getProperties().getContentType();

                OrderCreated event = validator.parse(
                        delivery.getBody(), contentType);

                // Must commit business effects and idempotency marker
                // before ACK. Implemented by application.
                orderService.applyOnce(event);
                channel.basicAck(tag, false);

            } catch (InvalidPayloadException invalid) {
                System.err.println(
                        "Rejected invalid message: " + invalid.code());
                channel.basicReject(tag, false);

            } catch (TransientProcessingException transientFailure) {
                // Lab strategy: send transient error to error path;
                // production should use bounded retry/backoff.
                channel.basicNack(tag, false, false);
            }
        };

        channel.basicConsume(
                "orders.validation.incoming",
                false, callback, consumerTag -> { });
    }
}
```

In this example, `OrderService` and `TransientProcessingException` are **application-defined** types purely demonstrating the flow. Learners must implement idempotency and exception classification matching their actual domain.

**Why use `autoAck=false`?** Because the consumer needs control: valid data that succeeds gets ACKed, invalid data gets rejected without requeue, and transient errors follow the retry policy. With broker `autoAck=true`, deliveries are marked complete the moment they leave for the consumer, before validation or persistence occurs.

**Never catch-all and ACK** every error. If an unclassified `NullPointerException` happens and your code ACKs it, valid business work can be lost permanently. Conversely, catching all errors and calling `nack(requeue=true)` turns programming bugs into hot loops. Maintain an **unclassified-error policy**, alert on it, and bound retry counts.

**Channel lifecycle note:** delivery tags belong to the channel that received the message. Never call `basicAck` on another channel; a tag mismatch can close the channel. When handing work off to a thread pool, preserve channel boundaries, ordering, and `multiple=false` properly; sharing one `Channel` across threads carries thread-safety risks.

## 10. Spring AMQP: Listener with Manual Acknowledgement

With Spring AMQP for RabbitMQ AMQP 0-9-1, a listener can accept `Message` and `Channel`, validate the payload, and choose the right action.

### 10.1. Listener Classifying Data

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderCreatedValidator validator;
    private final OrderService orderService;

    public OrderCreatedListener(
            OrderCreatedValidator validator,
            OrderService orderService) {
        this.validator = validator;
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = "orders.validation.incoming",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            OrderCreated event = validator.parse(
                    message.getBody(),
                    message.getMessageProperties().getContentType());

            orderService.applyOnce(event); // Commit + idempotency.
            channel.basicAck(tag, false);

        } catch (InvalidPayloadException invalid) {
            System.err.println(
                    "Invalid event, code=" + invalid.code());
            channel.basicReject(tag, false);

        } catch (TransientProcessingException transientFailure) {
            // Route to lab error/DLQ path.
            // Production can use bounded retry + backoff.
            channel.basicNack(tag, false, false);
        }
    }
}
```

`@RabbitListener(ackMode="MANUAL")` lets the listener explicitly acknowledge on the channel. In such configurations, never enable broker `autoAck=true`, as messages would no longer await manual acknowledgement.

When using **Spring container's AUTO acknowledge mode** (distinct from broker auto-ack), the framework typically ACKs after the listener method returns normally and handles exceptions per its error handler/requeue policy. If you choose that mode, configure the error handler **not to retry fatal errors infinitely** and ensure invalid messages reach the DLQ properly. Never mix manual ack calls with an error interceptor that also ACKs the same delivery.

To let Spring inject `OrderCreatedValidator`, register a bean (if not registered elsewhere):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ValidationBeans {
    @Bean
    OrderCreatedValidator orderCreatedValidator() {
        return new OrderCreatedValidator();
    }
}
```

`OrderService` and `TransientProcessingException` are business components for the application to implement; the listener snippet illustrates acknowledgement and error-policy choices only.

### 10.2. When the Converter Fails Before Invoking the Listener

Suppose a listener has the signature:

```java
@RabbitListener(queues = "orders.validation.incoming")
public void handle(OrderCreatedDto dto) {
    // ...
}
```

Spring's message converter may deserialize the payload before calling the method. If conversion fails (corrupted JSON, wrong type...), **the listener method may never run**. Therefore, a `try/catch` inside `handle(...)` is **insufficient** to handle all data errors.

Two options:

- **Receive raw `Message`**, parse/validate manually, and manual ack/reject as shown above; ideal when granular error classification is required.
- **Use a converter + listener container error handler**: mark conversion exceptions as non-retryable/fatal, configure requeue/dead-letter behavior properly, and test with malformed payloads. Mechanisms like `ConditionalRejectingErrorHandler` and `AmqpRejectAndDontRequeueException` in Spring Rabbit help reject bad messages, though exact behavior depends on version and setup; consult the reference docs for your project's version.

A Java DTO with Bean Validation annotations (`@NotBlank`, `@NotNull`, `@Positive`...) also helps, provided Bean Validation is **actually wired and invoked** on the message listener path; merely adding annotations to a class does not make RabbitMQ or every converter validate automatically.

### 10.3. Which Approach Should You Choose?

| Approach | Pros | What Must Be Verified |
|---|---|---|
| Raw `Message` + validator + manual ack | Full control over error classification and error codes; easy policy-driven reject | Ensure every branch confirms exactly once; handle unexpected exceptions |
| DTO converter + container error handler | Less boilerplate, Spring-idiomatic | Errors occur before listener; configure non-requeue/retry/DLQ and verify validator runs |
| Schema validator inside adapter | Explicit contract, shareable across services | Schema version compatibility, performance, payload limits, error reporting |
| Dedicated quarantine service | Full audit history, repair/replay workflows | Extra infrastructure, data protection, avoiding duplicate republishes |

In all cases, **validation outcomes must produce an explicit delivery decision**. Leaving messages stuck Unacked indefinitely is not a valid error policy.

## 11. Publishers Must Validate Before Sending Too

The consumer is the last line of defense, yet the producer remains responsible for:

- Constructing messages matching the published contract, checking required/type/value rules prior to publish.
- Populating `contentType`/`contentEncoding` and version accurately; when using JSON converters, verifying the emitted properties.
- Keeping `eventId` constant when republishing the same event instead of minting new IDs on every retry.
- Using publisher confirms and handling mandatory returns when confirmation of broker acceptance and valid routing is required.
- Avoiding oversized messages; offloading large blobs/files to object storage and sending safe references when appropriate.
- Keeping secrets out of bodies, headers, and logs; ensuring publisher user/vhost/ACLs obey least privilege.

AMQP 0-9-1 Java publisher example:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class OrderPublisher {
    public static void publish(
            Channel channel, String eventId, String json)
            throws Exception {

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .type("OrderCreated")
                        .messageId(eventId)
                        .deliveryMode(2)
                        .build();

        channel.confirmSelect();
        channel.basicPublish(
                "", "orders.validation.incoming", true,
                properties, json.getBytes(StandardCharsets.UTF_8));

        // Confirm does not replace mandatory return handling if unroutable.
        channel.waitForConfirmsOrDie(5000);
    }
}
```

In a real application, register a **return listener/callback** to catch `mandatory=true` unroutable messages. Also handle confirm nacks, timeouts, and connection failures. Calling `waitForConfirmsOrDie` only verifies part of the publish path—**it does not prove the consumer validated or processed the business work**.

## 12. Schema Evolution: New Fields, New Types, and New Versions

Message contracts evolve over time; a queue may still contain messages emitted under older versions.

### 12.1. Adding an Optional Field

A new publisher version adds `salesChannel`:

```json
{
  "eventId": "3a55bf60-fad5-4acc-a827-4b956067e011",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-10025",
  "occurredAt": "2026-11-28T08:00:00Z",
  "items": [{ "sku": "BOOK-101", "quantity": 2 }],
  "salesChannel": "WEB"
}
```

If consumers enforce `additionalProperties=false`, new fields get rejected. If the contract permits unknown fields, old consumers keep using the fields they know. The choice of **strict vs. tolerant** must be documented and tested:

- **Strict:** quickly catches out-of-contract publishers; suits tightly governed schemas.
- **Tolerant of unknown fields:** allows non-breaking evolution for legacy apps; still stay strict on **types and values of fields the consumer actually uses**.

### 12.2. Changing the Type of an Existing Field

Changing `quantity` from Integer to String or `orderId` from String to Object is usually a **breaking change** for old consumers. Do not treat it as a backward-compatible "enhancement."

A safer option is introducing a new version:

```json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "order": {
    "id": "ORD-10025"
  },
  "items": [
    { "sku": "BOOK-101", "quantity": 2 }
  ]
}
```

This is an excerpt illustrating a breaking change, **not a complete v2 message**. When releasing version 2, publish the complete contract, upgrade consumers, consider running v1/v2 side by side, and route accordingly. V1 consumers should never try to synthesize missing v1 data from v2 using guesses.

### 12.3. Unsupported Message Versions

Policies can include:

1. If v2-capable consumers exist, route to the corresponding queue/consumer.
2. If only v1 consumers exist, **quarantine** v2 messages to prevent misprocessing.
3. Emit an `"UNSUPPORTED_VERSION"` alert to the producer/contract owners.
4. Once consumers are upgraded and verified, replay the messages through a controlled replay workflow.

Never send v2 messages into an infinite retry loop on v1 consumers; upgrading the software is what resolves the root cause.

## 13. Load Limits and Security When Receiving Messages

Invalid payloads are not always accidental bugs. Messages can intentionally target CPU/memory:

- Extremely large or deeply nested JSON.
- An `items` array with millions of entries.
- Huge strings bloating logs or DB columns.
- Payloads injecting secrets, SQL statements, or control characters into business fields.
- Self-declared headers claiming unauthorized tenants or roles.

Combine defenses:

| Risk | Mitigation |
|---|---|
| Oversized body | Enforce payload size limits at producer and consumer; use broker `max_message_size` as appropriate |
| Deeply nested JSON | Bound parser/nesting depth in JSON library; avoid uncontrolled parsing |
| Excessive array items | `maxItems`/matching bounds; validate early |
| Flood of invalid messages | Rate limiting, publish ACLs, invalid-rate monitoring, alert thresholds |
| Unbounded DLQ growth | Quotas/TTLs/storage limits, backlog alerts, triage workflow |
| Sensitive data leaks | Never log bodies; restrict DLQ read permissions, encrypt in transit, enforce retention |
| Duplicate data | Idempotency by `eventId` in the same transaction as side effects |
| Cross-tenant tampering | Authenticate user/vhost and verify tenant ownership against trusted sources, not self-declared headers |

Limiting consumer counts, prefetch, and processing resources is also part of this defense. A queue flooded with invalid messages still burns validation CPU, pressures the broker, and slows valid traffic. Controlled rejection stops hot retry loops, yet does not replace rate limiting and authorization.

## 14. Observing and Operating DLQs

For invalid messages, record enough observability data **to identify the producer and decide remediation**, without exposing sensitive content.

Recommended metrics:

| Metric | Meaning |
|---|---|
| `messages_validated_total` | Total messages validated |
| `messages_invalid_total{reason=...}` | Invalid messages failing contract, grouped by stable error code |
| `messages_rejected_total` | Messages rejected/nacked without requeue |
| `dlq_messages_ready` | Messages currently waiting in the DLQ |
| `dlq_oldest_age_seconds` | Age of the oldest message awaiting investigation |
| `consumer_redeliveries_total` | Message redelivery frequency |
| `publisher_unroutable_total` | Unroutable messages if returns are tracked |
| `schema_version_total{version=...}` | Volume breakdown by schema version sent/received |

**Metric label warning:** never put `eventId`, `orderId`, or message IDs into time-series metric labels; they have unbounded cardinality. Put them in access-controlled logs/traces instead.

Operate DLQs in a clear cycle:

1. **Detect:** alert on spikes in invalid rate or DLQ thresholds.
2. **Triage:** group by `errorCode`, producer, version, consumer, and onset timestamp.
3. **Root cause:** mapping bugs between producer/consumer, new deployments, schema changes, converters, or data migrations.
4. **Remediate:** fix producer, deploy consumer supporting the version, update contract or source data.
5. **Controlled replay:** select eligible messages, preserve `eventId` for deduplication, rate-limit replay, monitor confirms and outcomes.
6. **Close incident:** confirm invalid rate drops, DLQ drains, and errors do not recur.

Never use DLQ `purge` to "wipe out error traces" before investigating. Purging deletes ready messages in the queue without fixing the cause or backing them up elsewhere.

## 15. Lab Exercise: Sending Valid and Invalid Messages

**Requirements:** a dedicated RabbitMQ lab supporting AMQP 0-9-1 (e.g., `rabbitmq:4.4.1-management` image), Java client + Jackson or a Spring AMQP app. Use `orders.validation.incoming` and DLQ `orders.invalid` in a **dedicated lab vhost**; if those names are taken elsewhere, choose a distinct prefix to avoid collisions.

### 15.1. Topology Setup

1. Start the broker and verify AMQP connectivity.
2. Run `InvalidMessageTopology.declare(channel)` from Section 8, or create the same topology via Management UI.
3. Start the listener with `autoAck=false`. Confirm listener and broker share the same vhost.
4. Verify both `orders.validation.incoming` and `orders.invalid` exist.
5. Note initial `messages_ready`, `messages_unacknowledged`, and `consumers` on both queues.

### 15.2. Test Dataset

| Test | Variation from Valid Contract | Expected Validation | Policy |
|---|---|---|---|
| T1 | Complete `OrderCreated` message | **PASS** | Run business logic, then ACK |
| T2 | Omit `orderId` | `INVALID_FIELD_TYPE` | Reject, do not requeue |
| T3 | `orderId: null` | `INVALID_FIELD_TYPE` | Reject, do not requeue |
| T4 | `orderId: "   "` | `INVALID_FIELD_VALUE` | Reject, do not requeue |
| T5 | `items[0].quantity: "2"` | `INVALID_FIELD_TYPE` | Reject, do not requeue |
| T6 | `items[0].quantity: 2.5` | `INVALID_FIELD_TYPE` | Reject, do not requeue |
| T7 | `items[0].quantity: 0` | `INVALID_FIELD_VALUE` | Reject, do not requeue |
| T8 | `items: {}` | `INVALID_ITEMS` | Reject, do not requeue |
| T9 | `schemaVersion: 99` | `UNSUPPORTED_VERSION` | Reject/quarantine |
| T10 | Truncated JSON | `INVALID_JSON` | Reject, do not requeue |
| T11 | `contentType: text/plain` | `UNSUPPORTED_CONTENT_TYPE` | Reject, do not requeue |
| T12 | Valid payload but `OrderService` simulates transient DB error | Passes validation, fails processing | Bounded retry or error path |

**Note:** this table reflects the **specific parser in Section 7**, where `INVALID_FIELD_TYPE` covers both missing and null fields. When building an organization-wide error taxonomy, you can split into `MISSING_FIELD`, `NULL_FIELD`, and `WRONG_TYPE` if finer granularity adds value.

### 15.3. Test Publishing in Management UI

From Management UI:

1. Open **Exchanges → (AMQP default)** or another exchange bound to the queue.
2. Enter routing key `orders.validation.incoming` if using the default exchange.
3. Set property `content_type = application/json` (field label may vary slightly by UI version).
4. Paste each test JSON body and publish.
5. Watch consumer console/logs and queue depths at both source queue and DLQ.

If publishing from Java client, set `contentType("application/json")` and `UTF-8` as in Section 11. Never treat the UI's "publish succeeded" message as proof the message is valid: the consumer must still run validation.

### 15.4. Expected Observations

For T1:

```text
source queue: message delivered, processed, and ACKed
DLQ: no T1 message rejected by validation
database: exactly one business effect recorded per eventId
```

For T2–T11, with DLX/binding configured and active:

```text
consumer log: matching error code recorded
source queue: invalid message does not linger in infinite retries
DLQ: dead-lettered message present for investigation
business database: zero business side effects from invalid messages
```

For T12, verify your retry/backoff policy or transient-error DLQ behavior; never misclassify DB errors as `INVALID_JSON`. Without retry configuration, the demo consumer calls `nack(requeue=false)` and sends straight to the lab DLQ.

### 15.5. DLQ Failure and Security Checks

1. Configure a DLX with no destination binding in an **isolated lab** to observe why rejected messages cannot automatically be assumed preserved.
2. Verify logs do not print full bodies.
3. Confirm the user has only required permissions on the intended vhost.
4. Try publishing an extra undeclared field; compare with the strict JSON Schema in Section 6 and discuss when unknown-field rejection should be enabled.
5. Verify that if the producer fixes a payload and republishes with the **old `eventId`**, the consumer still preserves idempotency.

## 16. Self-Check Questions and Design Scenarios

1. The broker emitted a publisher confirm; does that prove `quantity` is a positive integer? Why or why not?
2. Why are `"quantity": "2"` and `"quantity": 2` not equivalent when the contract mandates strict JSON typing?
3. What is the difference between a missing field, a `null` field, and an empty field? When is using a default acceptable?
4. An invalid-schema payload repeatedly hits `basicNack(tag, false, true)`. What operational risks arise?
5. Why does `basicReject(tag, false)` not guarantee the message was saved to a DLQ?
6. Should insufficient stock be classified as an "invalid message"? Outline the workflow for recording the business outcome.
7. Can deserialization errors occurring before `@RabbitListener` runs be caught inside the listener body? What is the right way to handle them?
8. When a publisher adds an optional field, how does a strict `additionalProperties=false` contract affect old consumers?
9. What can happen if ACK is lost after database commit? How does idempotency prevent corruption?
10. When DLQ depth spikes rapidly, which metrics, logs, and producer versions will you inspect first?

Scenario: A warehouse consumer receives `OrderCreated` with `items[0].quantity="3"`. Dev A proposes parsing strings into Integers "so we don't lose orders"; Dev B proposes rejecting because the producer violated the contract. Answer according to the **published contract** and data governance: if the contract specifies an integer, silent coercion masks producer bugs and sets a bad precedent; if temporary compatibility is genuinely needed, define an explicit **versioned migration policy**, test it, and meter coerced messages rather than silently changing parsing across consumers.

## 17. Pre-Production Consumer Checklist

- [ ] Contract defines event name, version, required fields, types, bounds, and business meaning.
- [ ] Producer and consumer agree on unknown-field, null, and coercion policies.
- [ ] Consumer validates content type, encoding, JSON/schema, value bounds, and cross-field constraints.
- [ ] Parser enforces size/depth limits and defends against untrusted input.
- [ ] Validation errors are classified separately from expected business rejections and transient infrastructure errors.
- [ ] Invalid messages are never infinitely requeued.
- [ ] Reject/nack without requeue flows through a configured and tested DLX/DLQ.
- [ ] Monitoring alerts and DLQ triage/replay workflows exist; retention, quotas, and access permissions are set.
- [ ] ACK happens only after required processing succeeds; duplicate messages are handled idempotently.
- [ ] Publisher confirms/returns are monitored without being mistaken for validation.
- [ ] Error logs contain error codes and correlation IDs without leaking sensitive payloads.
- [ ] CI runs contract tests covering missing fields, nulls, wrong types, new versions, and oversized payloads.
- [ ] Spring listeners handle message-converter errors occurring before callback invocation.
- [ ] Failure drills cover retries, redeliveries, duplicates, and unreachable DLQ paths.

## 18. Summary and References

**Four key takeaways:**

1. **RabbitMQ transports messages; applications enforce data contracts.** Exchanges, queues, and bindings do not replace schema validation.
2. **Missing fields, nulls, type mismatches, unsupported versions, and out-of-range values can all be contract errors** requiring distinct error codes for monitoring and producer fixes.
3. **Invalid messages should normally be rejected without requeue** and routed safely to a configured DLQ/quarantine. Transient failures require bounded retry/backoff; normal business rejections need dedicated business outcomes.
4. **ACK and publisher confirm belong to separate stages.** Neither proves JSON validity nor guarantees idempotent execution unless the application implements those checks.

Technical documentation to consult for your exact versions:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, `basicReject`, `basicNack`, publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering triggers, DLX, routing, and policy notes.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): properties, consumer callbacks, acknowledgements, and channels.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycles, message limits, and queue types.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison-message handling and quorum queue dead-lettering.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): listener errors, `ConditionalRejectingErrorHandler`, and non-requeue exceptions.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `@RabbitListener`, converters, and acknowledge modes.
- [JSON Schema Specification](https://json-schema.org/specification): standard specification for defining and validating JSON contracts.

A reliable asynchronous messaging system requires both the **right delivery path** and the **right data**. Only when consumers validate strictly, classify errors accurately, and reject messages under observable policies does RabbitMQ help services scale without letting malformed payloads silently corrupt business state.
