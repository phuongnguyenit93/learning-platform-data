# Schema Versioning, Optional Fields, and Evolving Event Structures

In the **Data Conversion** chapter of **SPRING_AMQP**, producers use **RabbitTemplate** to publish events through exchanges, queues, and bindings to **@RabbitListener**. These applications are rarely deployed simultaneously. A newly deployed consumer may have to read older messages sitting in the queue from an older producer; a newly deployed producer may already be emitting messages while some consumers have not yet upgraded.

Consequently, changing JSON structures, adding fields, or altering data types must be managed as **an event contract change**. RabbitMQ transports messages and preserves metadata per the AMQP protocol, yet **it never transforms body schemas** to match application code versions.

This lesson helps you evaluate compatibility, distinguish required vs. optional fields, decide where to store the schema version, build consumers supporting v1/v2 simultaneously, and plan deployments without dropping messages. It also forms the foundation for handling retries, dead-lettering, delivery confirmations, transactions, and observability in reliable asynchronous systems.

## 1. Why Is Schema Evolution a Messaging Problem?

Suppose Order Service emits the **OrderPlaced** event. Billing Service generates invoices, and Analytics Service computes metrics. Each service has its own independent release cycle.

~~~mermaid
flowchart LR
    O["Order Service<br/>Producer v1/v2"] --> X{"orders.events<br/>Topic exchange"}
    X --> BQ[("billing.order-placed.q<br/>Backlog v1 + v2")]
    X --> AQ[("analytics.order-placed.q")]
    BQ --> B["Billing consumer<br/>v1 or v2"]
    AQ --> A["Analytics consumer"]
~~~

During a rollout window, the following may coexist:

- Old producers still publishing **v1**.
- New producers already publishing **v2**.
- Queues holding v1 messages awaiting processing or returned via retries.
- Old consumers unable to understand v2 payloads.
- New consumers required to process payloads across multiple versions.

**Key takeaway:** Messages stored in queues reflect already-published data and do not mutate when you deploy new code. When upgrading a consumer, always account for **older schemas that may remain in the backlog**.

| Term | Example | Role |
|---|---|---|
| **Event type** | `order.placed` | Name of a business fact |
| **Schema version** | 1, 2 | Structure and semantics of the payload |
| **Routing key** | `order.placed.v1` | Used by exchanges to select destination queues |
| **Service version** | `billing 3.8.0` | Deployed application version |
| **Protocol version** | AMQP 0-9-1 | Message transport protocol |

Never bump a schema version solely because you refactored Java code while payload structure and semantics stayed identical. Conversely, a breaking change may require a new schema version even when only one field changes.

## 2. Running Example: OrderPlaced v1 and v2

### 2.1. Initial v1 Event

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-1001",
  "orderId": "ord-5001",
  "totalCents": 125000,
  "shippingAddress": "12 Nguyen Hue, Ho Chi Minh City"
}
~~~

Contract definition:

| Field | Type | Required | Rule |
|---|---|---|---|
| **schemaVersion** | integer | Yes | Value 1 |
| **eventId** | string | Yes | Non-empty, used for tracing/idempotency |
| **orderId** | string | Yes | Non-empty |
| **totalCents** | integer | Yes | Non-negative integer; currency unit specified by contract |
| **shippingAddress** | string | Yes | Non-empty text address |

This example assumes a single currency defined in the contract. When multiple currencies exist, add **currency** and explicitly define the smallest unit rather than inferring it from field names.

### 2.2. Adding an Optional couponCode

A newer producer version wants to supply a promotional code:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-1002",
  "orderId": "ord-5002",
  "totalCents": 89000,
  "shippingAddress": "85 Le Loi, Ho Chi Minh City",
  "couponCode": "WELCOME10"
}
~~~

If old consumers **ignore unknown fields**, they still read the existing v1 fields. New consumers must still handle old messages **omitting `couponCode`**.

With a suitable compatibility policy, adding an optional field may not require incrementing the schema version. However, if old consumers configure JSON parsing/validation in **strict reject-unknown-fields** mode, this change can still break them. Always verify with real payloads.

### 2.3. Replacing shippingAddress with an Object: v2

Later, the delivery team needs street and city separated:

~~~json
{
  "schemaVersion": 2,
  "eventId": "evt-1003",
  "orderId": "ord-5003",
  "totalCents": 129000,
  "shipping": {
    "line1": "12 Nguyen Hue",
    "city": "Ho Chi Minh City"
  },
  "couponCode": "WELCOME10"
}
~~~

Differences:

- V1 has **shippingAddress** as a string.
- V2 drops the old field and replaces it with a **shipping** object containing **line1** and **city**.
- A v1-only consumer cannot read v2—or worse, receives a missing address without failing loudly.
- The upgraded consumer must understand both structures and normalize them into its internal domain model.

**This is a breaking change.** You cannot simply redeclare queues, rename routing keys, or upgrade RabbitMQ expecting old JSON to transform into new JSON automatically.

## 3. Backward Compatibility vs. Forward Compatibility

Data-centric definitions:

- **Backward compatibility:** **New** consumers can read **old** messages.
- **Forward compatibility:** **Old** consumers can read **new** messages.
- **Full compatibility:** Both directions hold within the contract rules.

| Change | New consumer reads old? | Old consumer reads new? | Condition |
|---|---|---|---|
| Add optional field | Usually yes | Usually yes | Fallback for missing field; ignore unknown fields |
| Add required field | May fail | Depends on parser | Old messages lack field required by new code |
| Remove required field | Usually yes | Usually fails | Old code still expects the field |
| Change string to object | Not automatically | Not automatically | Needs an adapter or new schema version |
| Rename a field | Not automatically | Not automatically | Needs alias/mapping |
| Change number type to string | Risky | Risky | May trigger unintended type coercion |
| Add enum value | Usually yes | May fail | Depends on how old consumer handles unknown enums |
| Keep type, change semantics | Very dangerous | Very dangerous | Parser succeeds while business logic breaks |

**JSON does not guarantee compatibility on its own.** Outcomes depend on JSON schemas, deserializers, validation rules, and each consumer's business logic.

### 3.1. Why Must You Test Both Directions?

A team may deploy new consumers before new producers to guarantee it can drain the v1 backlog. Yet if a v2 producer starts emitting while old consumers remain active, old consumers must tolerate v2—or the two versions must be routed to separate streams to prevent misreads.

~~~mermaid
flowchart TD
    A["Propose event change"] --> B{"Only adding optional field?"}
    B -->|"Yes"| C["Test old consumer with new payload<br/>and new consumer with old payload"]
    B -->|"No, breaking change"| D["Create schema v2"]
    D --> E["Upgrade consumer to support v1 + v2"]
    E --> F["Switch producer to v2"]
    F --> G["Monitor backlog, schema errors, DLQ"]
    G --> H["Drop v1 only after no v1 data needs reading/replay"]
~~~

## 4. Optional Fields: Missing, Null, and Empty Values

A field can appear in several distinct states:

~~~json
{"orderId":"ord-1"}
{"orderId":"ord-1","couponCode":null}
{"orderId":"ord-1","couponCode":""}
{"orderId":"ord-1","couponCode":"WELCOME10"}
~~~

| State | Meaning to Specify | Example Handling |
|---|---|---|
| **Key absent** | Producer did not supply the attribute | Do not apply a promo code |
| **`null`** | Unknown or intentionally unset value | Treat as no code if allowed by contract |
| **Empty string** | Key present yet lacks content | May reject as invalid |
| **Valid value** | Carries business data | Validate format and apply |

These are **event contract conventions**, not universal JSON rules. In a partial-update event, **missing** may mean "leave unchanged," whereas **`null`** means "clear the value"; in such designs, the two states must never be conflated.

### 4.1. Default Values Only Make Sense When Semantically Valid

Examples:

- **Missing `couponCode`** → no promotional code, if the contract defines it that way.
- **Missing `totalCents`** → never default to 0, as that could generate an incorrect invoice.
- **Missing `currency`** → never assume USD/VND if the system supports multiple currencies.
- **Missing `shippingAddress`** → enforce validation or a migration strategy; never silently substitute an empty string.

### 4.2. Pitfalls When Deserializing into a Java Record

~~~java
public record OrderPlacedV1(
        String eventId,
        String orderId,
        long totalCents,
        String shippingAddress,
        String couponCode
) {}
~~~

Under certain Jackson settings, if JSON omits **`totalCents`**, the primitive **`long`** silently defaults to **0**. If **`couponCode`** is omitted, the `String` field becomes **`null`**.

Therefore, **validate field presence and types before constructing DTOs**, especially for monetary values, IDs, and required fields that lack safe business defaults.

## 5. Where Should the Schema Version Live?

| Location | Example | Pros | Cons |
|---|---|---|---|
| **Body/envelope** | `schemaVersion = 2` | Broker-agnostic, easy to archive/replay | Must parse envelope |
| **AMQP header** | `schema-version = 2` | Inspectable before parsing body | May be stripped across systems not forwarding headers |
| **Routing key** | `order.placed.v2` | Queues can filter by version | Bindings must be reviewed on each version bump |

This example treats **`schemaVersion` in the body as the primary source of truth**. The **`schema-version`** header and **`order.placed.v1` / `order.placed.v2`** routing keys assist validation and queue selection. When represented in multiple places, enforce consistency across them.

Another system might keep routing key **`order.placed`** constant and encode the version strictly inside JSON. That is equally valid when consumers know how to decode multiple schemas.

**Event types and schema versions belong to the data contract.** Do not bump all events together with application release versions if their schemas evolve on different lifecycles.

## 6. Spring Boot + Spring AMQP Example: Consumer Reading v1 and v2

The example below targets **Spring Boot 3.x, Spring AMQP 3.x, and Jackson 2**. On versions using Jackson 3, choose the corresponding APIs and imports. To manage versioning independently of Java class type headers, the listener accepts a raw **`Message`** and parses JSON explicitly.

### 6.1. Dependencies and Connection

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
</dependency>
~~~

Sample configuration for local RabbitMQ with an existing **`app_dev`** vhost and authorized user:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: ${RABBITMQ_PASSWORD}
~~~

Supply the password via environment variables/secrets; never commit real deployment credentials.

### 6.2. Declaring Exchange, Queue, Bindings, and DLQ

The same Billing service handles both v1 and v2 events, so we declare **one queue** with **two bindings**.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class SchemaTopology {
    public static final String EVENTS = "orders.events";
    public static final String V1_KEY = "order.placed.v1";
    public static final String V2_KEY = "order.placed.v2";
    public static final String QUEUE = "billing.order-placed.q";
    public static final String DLX = "billing.dlx";
    public static final String DLQ = "billing.order-placed.dlq";
    public static final String DEAD_KEY = "billing.order-placed.failed";

    @Bean
    public Declarables schemaResources() {
        TopicExchange events = new TopicExchange(EVENTS, true, false);
        DirectExchange dlx = new DirectExchange(DLX, true, false);

        Queue work = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue failed = QueueBuilder.durable(DLQ).build();

        return new Declarables(
                events,
                dlx,
                work,
                failed,
                BindingBuilder.bind(work).to(events).with(V1_KEY),
                BindingBuilder.bind(work).to(events).with(V2_KEY),
                BindingBuilder.bind(failed).to(dlx).with(DEAD_KEY)
        );
    }
}
~~~

With this setup, messages rejected with **`requeue=false`** dead-letter into **`billing.order-placed.dlq`**. Durable exchanges/queues alone do not guarantee full message persistence; the application also needs persistent message delivery mode, publisher confirms, and matching reliability policies.

### 6.3. Defining DTOs per Schema

Place these package-private records in **`OrderEvents.java`** within the same Java package as the demo producer and consumer:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
record OrderPlacedV1(
        int schemaVersion,
        String eventId,
        String orderId,
        long totalCents,
        String shippingAddress,
        String couponCode
) {}

record ShippingAddress(String line1, String city) {}

@JsonIgnoreProperties(ignoreUnknown = true)
@JsonInclude(JsonInclude.Include.NON_NULL)
record OrderPlacedV2(
        int schemaVersion,
        String eventId,
        String orderId,
        long totalCents,
        ShippingAddress shipping,
        String couponCode
) {}

record NormalizedOrder(
        String eventId,
        String orderId,
        long totalCents,
        String shippingText,
        String couponCode
) {}
~~~

Meaning:

- **OrderPlacedV1 and OrderPlacedV2** model two independent data contracts.
- **JsonIgnoreProperties(ignoreUnknown=true)** allows ignoring newly added JSON fields beyond the known ones; it does not replace version checks.
- **JsonInclude(NON_NULL)** tells the producer to omit **`couponCode`** when null; consumers must handle missing keys.
- **NormalizedOrder** serves as an internal model so Billing business logic stays decoupled from version-specific DTOs.

### 6.4. Producer Sending Both Versions via RabbitTemplate

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class VersionedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    public VersionedOrderPublisher(
            RabbitTemplate rabbitTemplate,
            ObjectMapper mapper
    ) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    public void publishV1(OrderPlacedV1 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException("Wrong v1 schemaVersion");
        }
        send(SchemaTopology.V1_KEY, event, event.eventId(), 1);
    }

    public void publishV2(OrderPlacedV2 event)
            throws JsonProcessingException {
        if (event.schemaVersion() != 2) {
            throw new IllegalArgumentException("Wrong v2 schemaVersion");
        }
        send(SchemaTopology.V2_KEY, event, event.eventId(), 2);
    }

    private void send(
            String key,
            Object event,
            String eventId,
            int schemaVersion
    ) throws JsonProcessingException {
        byte[] json = mapper.writeValueAsBytes(event);

        Message message = MessageBuilder.withBody(json)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setMessageId(eventId)
                .setHeader("schema-version", schemaVersion)
                .build();

        rabbitTemplate.send(SchemaTopology.EVENTS, key, message);
    }
}
~~~

**RabbitTemplate.send(...)** publishes a `Message` already carrying JSON bytes and AMQP properties. This makes **`contentType`**, **`contentEncoding`**, **`messageId`**, and `schema-version` explicit. If using **`convertAndSend(object)`** with a JSON `MessageConverter`, still verify both converters align on schema and target types.

**A successful producer publish does not prove the consumer processed the event.** For reliability, enable publisher confirms/mandatory returns and handle outcomes; the consumer ACKs separately after completing business work.

### 6.5. Consumer: Parse, Validate, and Normalize

~~~mermaid
flowchart LR
    M["AMQP Message"] --> V{"schemaVersion"}
    V -->|"v1"| D1["Validate v1<br/>shippingAddress"]
    V -->|"v2"| D2["Validate v2<br/>shipping object"]
    V -->|"other"| ERR["Reject / DLQ"]
    D1 --> N["NormalizedOrder"]
    D2 --> N
    N --> B["Billing service<br/>idempotent"]
~~~

Listener processing the raw `Message` to determine version before instantiating DTOs:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class VersionedOrderConsumer {
    private final ObjectMapper mapper;

    public VersionedOrderConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = SchemaTopology.QUEUE)
    public void handle(Message message) {
        final NormalizedOrder order;

        try {
            order = decode(message);
        } catch (JsonProcessingException | IllegalArgumentException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid or unsupported OrderPlaced schema", ex
            );
        }

        // Replace this demo log with idempotent processing keyed by eventId.
        System.out.println(
                "Billing order " + order.orderId()
                        + ", total=" + order.totalCents()
                        + ", shipTo=" + order.shippingText()
        );
    }

    private NormalizedOrder decode(Message message)
            throws JsonProcessingException {
        MessageProperties props = message.getMessageProperties();

        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                props.getContentType())) {
            throw new IllegalArgumentException("Not application/json");
        }

        String encoding = props.getContentEncoding();
        if (encoding != null && !encoding.equalsIgnoreCase("UTF-8")) {
            throw new IllegalArgumentException("Not UTF-8");
        }

        JsonNode root = mapper.readTree(message.getBody());
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }

        JsonNode versionNode = root.get("schemaVersion");
        if (versionNode == null || !versionNode.isIntegralNumber()
                || !versionNode.canConvertToInt()) {
            throw new IllegalArgumentException("Missing schemaVersion");
        }
        int version = versionNode.intValue();

        Object header = props.getHeaders().get("schema-version");
        if (header != null && (!(header instanceof Number)
                || ((Number) header).intValue() != version)) {
            throw new IllegalArgumentException("Version header mismatch");
        }

        requireText(root, "eventId");
        requireText(root, "orderId");

        JsonNode amount = root.get("totalCents");
        if (amount == null || !amount.isIntegralNumber()
                || !amount.canConvertToLong()
                || amount.longValue() < 0) {
            throw new IllegalArgumentException("Invalid totalCents");
        }

        if (version == 1) {
            requireText(root, "shippingAddress");
            OrderPlacedV1 v1 = mapper.treeToValue(
                    root, OrderPlacedV1.class
            );
            return new NormalizedOrder(
                    v1.eventId(),
                    v1.orderId(),
                    v1.totalCents(),
                    v1.shippingAddress(),
                    v1.couponCode()
            );
        }

        if (version == 2) {
            JsonNode shipping = root.get("shipping");
            if (shipping == null || !shipping.isObject()) {
                throw new IllegalArgumentException("Missing shipping");
            }
            requireText(shipping, "line1");
            requireText(shipping, "city");

            OrderPlacedV2 v2 = mapper.treeToValue(
                    root, OrderPlacedV2.class
            );
            return new NormalizedOrder(
                    v2.eventId(),
                    v2.orderId(),
                    v2.totalCents(),
                    v2.shipping().line1() + ", " + v2.shipping().city(),
                    v2.couponCode()
            );
        }

        throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version
        );
    }

    private static void requireText(JsonNode root, String name) {
        JsonNode field = root.get(name);
        if (field == null || !field.isTextual()
                || field.textValue().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing or invalid field: " + name
            );
        }
    }
}
~~~

Technical highlights:

- **Validate required fields before `treeToValue`** so missing fields do not silently become primitive defaults.
- **Body version** is the primary source; if the header is present, it must match the body version.
- Both v1 and v2 normalize into **NormalizedOrder**, keeping business logic unaware of older formats.
- **AmqpRejectAndDontRequeueException** requests non-requeueing rejection on contract errors. With an `AUTO` listener container and valid DLX, rejected messages route to the DLQ.
- The demo simply logs. Production apps must invoke business services with **transactions, idempotency**, and separate transient-error handling.
- If needed, inspect **`getReceivedRoutingKey()`** to verify v1/v2 routing keys match body versions and catch mislabeled keys from producers.

**Do not funnel every business exception into non-requeueing rejection.** For instance, transient database errors need bounded retries with backoff, whereas permanent schema errors typically belong in a DLQ/quarantine with alerts.

### 6.6. Sending Two Sample Events

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SchemaDemoRunner {
    @Bean
    ApplicationRunner sendSamples(VersionedOrderPublisher publisher) {
        return args -> {
            publisher.publishV1(new OrderPlacedV1(
                    1, "evt-1001", "ord-5001", 125000,
                    "12 Nguyen Hue, Ho Chi Minh City", null
            ));

            publisher.publishV2(new OrderPlacedV2(
                    2, "evt-1003", "ord-5003", 129000,
                    new ShippingAddress("12 Nguyen Hue", "Ho Chi Minh City"),
                    "WELCOME10"
            ));
        };
    }
}
~~~

Once connected to RabbitMQ with the topology declared, both v1 and v2 land in **`billing.order-placed.q`**, where the consumer handles them through two deserialization branches into one normalized model.

With multiple consumers, retries, or redeliveries, **completion order is not guaranteed** merely because the producer published v1 before v2.

## 7. JSON MessageConverter and Type Headers

Spring AMQP provides **`MessageConverter`** to turn objects into AMQP `Message`s and back. For example, in Spring AMQP 3.x, **`Jackson2JsonMessageConverter`** converts DTOs to JSON; versions using Jackson 3 have corresponding APIs and imports.

When using a converter, verify:

- Whether **`RabbitTemplate`** and listeners use consistent converters.
- Whether **`contentType`** is `application/json`.
- Whether the **target type** comes from the `@RabbitListener` parameter, a mapping, or a Java type header.
- Whether policies exist for ignoring unknown fields, nulls, unknown enums, and new versions.
- Payloads from **Go/Python/Node.js** do not necessarily include Java Jackson type headers.

Some converters use headers like **__TypeId__** to describe Java types. **Never treat Java package/class names as a schema contract across polyglot microservices.** Prefer technology-agnostic event types and `schemaVersion`, mapping them to consumer-controlled DTOs.

Also never deserialize arbitrary classes from type headers supplied by untrusted sources. Use allowlists, explicit type mappings, or fixed target DTOs.

## 8. v1 → v2 Rollout Strategy

### 8.1. Consumer-First for Breaking Changes

| Phase | Producer | Consumer | Data in Queue |
|---|---|---|---|
| A | v1 only | Reads v1 | V1 |
| B | v1 only | **Reads v1 + v2** | V1 |
| C | v1/v2 during rollout | Reads v1 + v2 | Mixed v1 and v2 |
| D | v2 only | Reads v1 + v2 | Lingering v1 from backlog/retries/replays |
| E | v2 only | Can drop v1 after verification | No v1 left to process |

If a producer starts emitting v2 before old consumers understand it, messages can be rejected, looped, or sent to a DLQ. Therefore, with **one shared queue across versions**, expanding consumer support **first** is the safer strategy.

Do not drop v1 support the moment producers stop emitting v1. Check queues, DLQs, retry pipelines, replay archives, and any straggling old producer instances.

### 8.2. When to Separate Queues by Version?

You can route by version as follows:

~~~text
orders.events topic exchange
  order.placed.v1 -> billing.order-placed.v1.q
  order.placed.v2 -> billing.order-placed.v2.q
~~~

This helps when v1 consumers cannot upgrade in sync or when isolating backlogs. The trade-off is managing two queues, separate DLQs/retries, worker pools, and data migrations.

**Never dual-publish both v1 and v2 for the same event so Billing processes it twice** without deduplication. If dual publishing is unavoidable, define `eventId`/idempotency keys, a retirement timeline for the old version, and consumer cutover procedures.

### 8.3. DLQs and Replaying Older Messages

A message with an unsupported schema is not necessarily "worthless." It may need to be replayed after upgrading consumers:

1. Preserve the message along with its original exchange/routing key, `eventId`, `schemaVersion`, and failure cause.
2. Classify malformed payloads, unsupported versions, and downstream errors separately.
3. Upgrade the consumer/contract before replaying.
4. Replay with rate limiting while monitoring idempotency.
5. Purge the DLQ only after confirming processing completed cleanly.

DLQs **do not automatically replay** when a new consumer deploys; you need an intentional redrive/replay mechanism.

## 9. Separating Schema Errors from Business Processing Errors

~~~mermaid
flowchart TD
    A["Message from queue"] --> B{"Schema recognized?"}
    B -->|"No"| C["Reject without requeue<br/>DLQ + alert"]
    B -->|"Yes"| D{"Required fields valid?"}
    D -->|"No"| C
    D -->|"Yes"| E["Normalize v1/v2"]
    E --> F["Business processing"]
    F --> G{"Succeeded?"}
    G -->|"Yes"| H["ACK"]
    G -->|"Transient error"| I["Bounded retry / backoff<br/>DLQ after threshold"]
~~~

- **Malformed JSON, missing required fields, unsupported versions:** usually cannot be fixed by immediately retrying the same message; reject/quarantine with clear root-cause logs.
- **Transient DB/HTTP outage:** suitable for bounded retries with delay/backoff.
- **Connection lost before ACK:** message may redeliver; idempotency prevents duplicate side effects.
- **Processing succeeded yet ACK failed to reach broker:** the same `eventId` may be redelivered even when the schema is completely valid.

`messageId` is producer-supplied metadata; RabbitMQ does not automatically deduplicate matching IDs. Use unique constraints/transactions or an idempotency store suited to the domain.

## 10. Other Structural Changes Easily Overlooked

| Change | Risk |
|---|---|
| Adding an enum value | Old Java consumers may fail to parse it |
| String ID → number | Drops leading zeros; exceeds client numeric precision |
| Epoch milliseconds → seconds | Wrong timestamps despite remaining numeric |
| `BigDecimal` → `double` | Precision loss in monetary calculations |
| `null` → missing | Alters update vs. clear semantics |
| Changing currency unit | Parser succeeds while calculations break |
| Object → array | Old consumers fail to recognize structure |
| Changing `contentType` JSON → Protobuf | Requires decoder, contract, and migration changes |
| Renaming event/routing key | Old bindings stop matching; messages go unroutable |

For monetary amounts, standardize on **`minorUnits` + `currency`** or decimals with explicit precision/rounding. For timestamps, standardize on **UTC ISO 8601** or epoch with an explicit unit.

**Semantic changes are schema changes**, even when the JSON parser throws no error.

## 11. Observability and Compatibility Testing

### 11.1. Tracking the Right Metadata

| Metric/Metadata | Purpose |
|---|---|
| `eventType`, `schemaVersion` | Identify message type and version |
| `exchange`, routing key, queue | Diagnose routing |
| `eventId`, `correlationId` | Correlate logs and detect duplicates |
| Parse/validation errors by version | Spot incompatible consumers |
| `Ready`, `Unacked`, consumer count | Spot backlogs or stalled listeners |
| DLQ count, dead-letter reason | Monitor unrecoverable failures |
| Redeliveries/replays | Verify retry and idempotency behavior |

Never log entire payloads if they contain personal data or secrets. Logging `eventId`, `schemaVersion`, and error codes is usually enough for diagnosis.

### 11.2. Recommended Test Matrix

| Input | Expected Outcome |
|---|---|
| V1 with all required fields | Normalizes to `NormalizedOrder` |
| V1 missing `couponCode` | Handled with agreed null/default |
| V1 `couponCode = null` | Follows contract convention |
| V1 with unknown JSON field | Tolerant consumer ignores it |
| V2 valid `shipping` object | Normalizes to the same internal model |
| Missing `totalCents` | Rejected; never silently defaults to 0 |
| `totalCents` as string | Rejected if schema requires integer |
| V1 missing `shippingAddress` | Rejected or handled per defined migration |
| V2 `shipping` missing `city` | Rejected |
| `schemaVersion = 99` | DLQ/quarantine; no infinite requeue |
| `schema-version` header mismatches body | Rejected |
| Malformed JSON | Rejected |
| Replay with identical `eventId` | Does not duplicate side effects |

Save **sample messages/fixtures** emitted by real producers and test them directly against consumer code, not just unit tests pairing two Java objects. Tools like JSON Schema/Avro/Protobuf and schema registries can automate structural checks, yet **they do not replace testing business semantics**.

## 12. Hands-On Exercises

### Exercise A — Identifying Breaking Changes

Given `OrderPlaced` v1, evaluate:

1. Adding optional `couponCode`.
2. Removing `orderId`.
3. Changing `totalCents` to `String`.
4. Adding required `paymentMethod`.
5. Changing `shippingAddress` from `String` to an object.

Determine whether new consumers can read old data, whether old consumers can read new data, and which parser assumptions must be verified.

### Exercise B — Missing, Null, and Empty Strings

~~~json
{"schemaVersion":1,"eventId":"evt-a","orderId":"ord-a","totalCents":100,"shippingAddress":"A"}
{"schemaVersion":1,"eventId":"evt-b","orderId":"ord-b","totalCents":100,"shippingAddress":"B","couponCode":null}
{"schemaVersion":1,"eventId":"evt-c","orderId":"ord-c","totalCents":100,"shippingAddress":"C","couponCode":""}
~~~

Write validation for `couponCode` per your team's contract: when is it treated as no promo code, and when is it rejected?

### Exercise C — Upgrading to v3

Suppose v3 turns amount into an object:

~~~json
{
  "schemaVersion": 3,
  "eventId": "evt-3001",
  "orderId": "ord-6001",
  "money": {
    "minorUnits": 120000,
    "currency": "VND"
  },
  "shipping": {
    "line1": "12 Nguyen Hue",
    "city": "Ho Chi Minh City"
  }
}
~~~

Add the v3 DTO, deserialization branch, currency validation, v3 binding, and tests confirming v1 and v2 still process cleanly.

### Exercise D — Rollout Plan

A queue holds 100,000 v1 messages while three old Billing instances are running. Order Service needs to switch to v2. Propose a deployment sequence, backlog/DLQ/retry monitoring, and criteria for retiring v1 support.

### Exercise E — Handling Unsupported Messages

Send `schemaVersion=99`. Verify the consumer classifies it as a schema error and rejects without requeuing. Describe the workflow for upgrading code and replaying from the DLQ with idempotency keys.

## 13. Key Takeaways

- **A schema is the data contract between producer and consumer**; RabbitMQ does not transform body structures automatically.
- **Backward compatibility** allows new consumers to read old messages; **forward compatibility** allows old consumers to read new messages.
- Adding optional fields is usually more compatible than renaming/changing types or dropping required fields, yet you must test **missing**, **null**, and **unknown fields**.
- **Breaking changes** require a new schema version or an explicit adapter; consumer-first rollouts handle both v1 backlogs and v2 traffic.
- **Version values in body, headers, and routing keys** must stay consistent if used simultaneously.
- **Normalizing v1/v2 into a shared internal model** isolates business logic from external wire formats.
- Schema errors generally belong in a DLQ/quarantine, whereas transient downstream failures merit bounded retries.
- **Publisher confirms, ACKs, dead-lettering, transactions, and idempotency** remain essential for reliable asynchronous processing as schemas evolve.

### Official References

- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): converting objects and AMQP `Message`s.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, and error handling.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery confirmations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter handling.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259): JSON structure and interoperability.
