# Limiting Message Content, Headers, and Untrusted Input

## 1. Why Must Messages in RabbitMQ Be Treated as Untrusted Input?

In the **SPRING_AMQP** module, producers use `RabbitTemplate` to send messages to exchanges and queues, while consumers use `@RabbitListener` to receive and process them. RabbitMQ provides routing, delivery confirmations, retries, and dead-lettering; however, **the broker delivering a message does not mean the message content is safe or business-valid**.

Consider a payment system receiving commands:

```json
{
  "commandId": "cmd-1001",
  "accountId": "acct-20",
  "amount": 125000.00,
  "currency": "VND"
}
```

Another message could intentionally or accidentally contain:

- A multi-megabyte payload, deeply nested JSON, or an unusually long string consuming excessive memory/CPU.
- Huge headers, too many entries, or complex value types making parser/converter processing expensive.
- A spoofed `__TypeId__` header naming a disallowed Java class.
- A `contentType` declaring JSON while the body is binary bytes or invalid UTF-8.
- A forged `accountId` or `tenantId`: syntactically valid data that violates business authorization.
- A `replyTo`, `routingKey`, `x-delay`, `priority`, or embedded URL used to drive unintended behavior.
- A permanently invalid message retried infinitely, tying up consumer threads and flooding the DLQ.

**Content limits and input validation are part of reliability design, not just JSON syntax checks.** If a consumer only begins checking after a converter has already decoded the payload into an object, part of the cost and risk has already occurred before validation code ever runs.

This lesson belongs to the **Security** chapter of the **SPRING_AMQP** module, connecting input validation with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, consumer ACKs, retries, DLQs, transactions, and observability.

### Objectives

After this lesson, you will be able to:

1. Identify **trust boundaries** across publishers, brokers, listener containers, message converters, and business logic.
2. Enforce message size limits at the **broker**, in the **consumer before parsing**, and inside the **JSON parser**.
3. Control the count, names, types, and sizes of **application headers**; never trust headers just because they sit in the AMQP envelope.
4. Use fixed JSON DTOs, Bean Validation, and parser constraints; avoid Java serialization and untrusted-input-driven dynamic class resolution.
5. Prevent inbound data from controlling unauthorized routes, reply destinations, URLs, file paths, SQL, or dynamic expressions.
6. Separate permanent data errors from infrastructure errors so ACK/NACK/retry/DLQ never create loops or lose audit trails.
7. Design logging, error stores, idempotency, and security tests for asynchronous pipelines.

## 2. Threat Model and Defense Layers

Even when RabbitMQ is not directly exposed to the Internet, messages can still originate from external systems, partners, other deployment environments, or misconfigured producers. Authentication and TLS provide protection for **transport and identity**, yet **do not prove payloads conform to the business contract**.

```mermaid
flowchart LR
    P["Producer / partner"]
    B["RabbitMQ<br/>ACLs, quotas, message limits"]
    C["Spring listener receiving raw Message"]
    G["Envelope guard<br/>body, headers, content type"]
    J["Bounded JSON parser"]
    V["DTO + Bean Validation + authorization"]
    D["Business service<br/>transaction, idempotency"]
    Q["Quarantine / DLQ"]
    P --> B --> C --> G --> J --> V --> D
    G --> Q
    J --> Q
    V --> Q
```

Each layer addresses a distinct risk:

| Layer | Responsibility | Cannot replace |
|---|---|---|
| Producer/gateway | Validate before publish; bound body/headers; enforce valid schemas | Consumer still must validate in case sources change or are compromised |
| RabbitMQ | Authentication, vhost/exchange/queue authorization, TLS, message and resource limits | Field-level business checks inside JSON |
| Listener raw message | Early rejection of oversized bodies/headers, media type and encoding checks | Detecting all deep JSON nesting before the parser |
| JSON parser | Bound nesting depth, string length, number length; detect malformed JSON | Account ownership or amount validity |
| DTO/Bean Validation | Contract, field length, enum/range/precision | Ownership of business resources |
| Business service | Tenant-scoped authorization, idempotency, transactions | Pre-parse memory safety |
| Error pipeline | Controlled error persistence, preventing infinite retries, protecting sensitive data | Automatically fixing messages or turning bad data into valid input |

**Core rule: "never trust before verifying."** `contentType`, `messageId`, `correlationId`, and custom headers all belong to the message envelope; many properties are set directly by the publisher.

## 3. Size Limits: Where Is Enough?

### 3.1. Distinguishing Frames, Messages, Queue Backlogs, and Decompressed Payloads

In RabbitMQ AMQP 0-9-1, several concepts are easily confused:

| Concept | What it protects | What it does not protect |
|---|---|---|
| `frame_max` | Bounds the size of **a single protocol frame** | Not a total message body cap: large bodies can span multiple frames |
| `max_message_size` in RabbitMQ | Bounds the message size the broker accepts per config/version | Does not replace per-consumer JSON contracts |
| Queue `max-length`, `max-length-bytes` | Caps queue backlog and resource consumption | Not a per-message content validator |
| `prefetch` | Caps unacknowledged deliveries per consumer via QoS | Does not block a single huge payload or deeply nested JSON |
| `body.length` check in listener | Avoids parsing/allocating objects for an already-received body | Does not stop client/broker from buffering bytes prior to listener |
| JSON stream constraints | Bounds token nesting, string, and number sizes inside parser | Does not verify tenant authorization or business invariants |
| **Post-decompression** limit | Prevents zip/gzip bombs in compressed pipelines | Not achieved if checking only compressed body size |

**One limit does not substitute for the others.** For example, a 10 KiB message can contain JSON nested thousands of levels deep; or 5 KiB of gzip can expand into many megabytes. Conversely, `prefetch=1` can still pull a massive body into memory before the application checks it.

### 3.2. Choosing Budgets per Application Contract

Example for a small JSON payment command:

| Sample limit | Illustrative value | Meaning |
|---|---:|---|
| JSON body (pre-parse) | 64 KiB | Sufficient for small payloads; reject if exceeded |
| Application headers | Max 8 headers | Accept only defined fields |
| Single custom header | 256 UTF-8 bytes | Prevents huge ID/correlation strings |
| Total allowed custom headers | 1 KiB | Prevents many small values adding up excessively |
| JSON nesting depth | 24 | Blocks overly deep structures |
| JSON string token | 8 KiB | Blocks abnormally long strings |
| JSON numeric token | 64 characters | Blocks overly long numeric literals |
| `commandId` length | 1–64 characters | Business contract |
| `accountId` length | 1–64 characters | Business contract |

These numbers **are illustrative assumptions for this lesson**, not RabbitMQ/Spring AMQP defaults or universal recommendations. Messages carrying documents or batches may need different budgets, yet must still have explicit, testable bounds.

Example RabbitMQ broker configuration (verify applicability for your version and scale before use):

```ini
# rabbitmq.conf — example broker-wide body/message limit, in bytes
max_message_size = 131072
```

This is a **broker-wide global limit**; it can affect every application sharing the broker, so never change it in production without evaluating workloads. Proper quotas, permissions, and policies are needed so no publisher can monopolize resources.

## 4. Why Inspect the Raw `Message` Before Converting?

Common pipeline:

```text
RabbitMQ delivery
  -> Spring listener container
  -> MessageConverter / argument resolver
  -> @RabbitListener method receiving DTO
  -> @Valid / business handler
```

If the method directly accepts a DTO:

```java
@RabbitListener(queues = "payment.commands")
public void handle(PaymentCommand command) {
    // By the time execution reaches here, the converter may have already parsed the body.
}
```

then decoding and object instantiation happen **before the method runs**. `@Valid` on the DTO checks data after conversion, yet **does not replace** pre-parser input bounds.

A clear choice for untrusted ingress is receiving:

```java
@RabbitListener(queues = "payment.commands")
public void handle(org.springframework.amqp.core.Message raw) {
    // 1. Check body bytes and application headers.
    // 2. Check JSON encoding and parse with a bounded mapper.
    // 3. Bean Validation and business authorization.
}
```

In Spring AMQP, a raw `Message` parameter lets you inspect the body and properties. That **does not mean** the RabbitMQ client has avoided allocating the body/headers: those bytes have already arrived at the application. To protect memory before bytes reach the JVM, add limits at the publisher/gateway and broker. With adapters auto-binding `String`/DTO parameters, ensure guards run **before** conversion—for example via an appropriate listener container `afterReceivePostProcessor`—before reaching the adapter.

The examples below intentionally choose **raw `Message`** and explicit parsing to show exact validation order without depending on converter timing.

## 5. Topology to Isolate Failure Flows

We use source queue `payment.commands.secure` and quarantine queue `payment.commands.quarantine`. RabbitMQ dead-letters messages only when the right conditions occur—such as rejecting without requeue—and the target exchange/binding exist.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SafeTopology {
    public static final String IN = "payment.commands.secure";
    public static final String DLX = "payment.security.dlx";
    public static final String BAD = "payment.commands.quarantine";
    public static final String DEAD_ROUTING_KEY = "invalid";

    @Bean("securePaymentQueue")
    Queue securePaymentQueue() {
        return QueueBuilder.durable(IN)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_ROUTING_KEY)
                .build();
    }

    @Bean("paymentSecurityDlx")
    DirectExchange paymentSecurityDlx() {
        return new DirectExchange(DLX);
    }

    @Bean("paymentQuarantineQueue")
    Queue paymentQuarantineQueue() {
        return QueueBuilder.durable(BAD).build();
    }

    @Bean
    Binding quarantineBinding(
            @Qualifier("paymentQuarantineQueue") Queue errorQueue,
            @Qualifier("paymentSecurityDlx") DirectExchange dlx) {
        return BindingBuilder.bind(errorQueue)
                .to(dlx)
                .with(DEAD_ROUTING_KEY);
    }
}
```

This is a learning topology. In production, manage topology changes via IaC/policies, separate quarantine queue ACLs, and cap retention and backlog size. **The DLQ also contains untrusted content**; never assume messages in a DLQ are safe merely because the broker moved them there.

## 6. Building a Pre-Parse Envelope Guard

### 6.1. Checking Body and Media Type

A utility can verify body size, content type, content encoding, and custom headers. It **never decodes data** based on untrusted publisher metadata.

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.stereotype.Component;

@Component
public class UntrustedEnvelopeGuard {
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private static final int MAX_HEADERS = 64;
    private static final int MAX_APP_HEADERS = 8;
    private static final int MAX_APP_HEADER_BYTES = 1024;
    private static final int MAX_SINGLE_HEADER_BYTES = 256;

    private static final Set<String> ALLOWED_APP_HEADERS = Set.of(
            "x-app-event-id",
            "x-app-schema-version",
            "x-app-tenant-id"
    );

    public void check(Message message) {
        byte[] body = message.getBody();
        if (body == null || body.length == 0
                || body.length > MAX_BODY_BYTES) {
            throw new InvalidInboundMessage("Body is empty or too large");
        }

        MessageProperties props = message.getMessageProperties();

        // The application contract picks one fixed media type.
        // Content type by itself does NOT validate that the body is valid JSON.
        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                props.getContentType())) {
            throw new InvalidInboundMessage("Unsupported content type");
        }

        String encoding = props.getContentEncoding();
        if (encoding != null && !encoding.equalsIgnoreCase("UTF-8")) {
            throw new InvalidInboundMessage("Only UTF-8 is accepted");
        }

        checkApplicationHeaders(props.getHeaders());
    }

    private void checkApplicationHeaders(Map<String, Object> headers) {
        if (headers.size() > MAX_HEADERS) {
            throw new InvalidInboundMessage("Too many headers");
        }

        int appCount = 0;
        int appBytes = 0;

        for (Map.Entry<String, Object> entry : headers.entrySet()) {
            String name = entry.getKey();

            // Broker/framework headers like x-death may carry complex
            // metadata; do not rely on them for trust decisions.
            if (!name.startsWith("x-app-")) {
                continue;
            }

            if (!ALLOWED_APP_HEADERS.contains(name)) {
                throw new InvalidInboundMessage(
                        "Application header is not allowed");
            }

            appCount++;
            if (appCount > MAX_APP_HEADERS) {
                throw new InvalidInboundMessage(
                        "Too many application headers");
            }

            Object value = entry.getValue();
            if (!(value instanceof String text)) {
                // Do not call toString() on untrusted Map/List/LongString values.
                throw new InvalidInboundMessage(
                        "Invalid custom header type");
            }

            int bytes = name.getBytes(StandardCharsets.UTF_8).length
                    + text.getBytes(StandardCharsets.UTF_8).length;

            if (bytes > MAX_SINGLE_HEADER_BYTES) {
                throw new InvalidInboundMessage(
                        "Custom header too long");
            }

            appBytes += bytes;
            if (appBytes > MAX_APP_HEADER_BYTES) {
                throw new InvalidInboundMessage(
                        "Total custom headers too large");
            }
        }

        Object eventId = headers.get("x-app-event-id");
        if (!(eventId instanceof String id)
                || !id.matches("[A-Za-z0-9:_-]{1,64}")) {
            throw new InvalidInboundMessage(
                    "Missing or invalid x-app-event-id");
        }

        Object version = headers.get("x-app-schema-version");
        if (!"1".equals(version)) {
            throw new InvalidInboundMessage(
                    "Unsupported schema version");
        }
    }
}

class InvalidInboundMessage extends RuntimeException {
    InvalidInboundMessage(String message) {
        super(message);
    }
}
```

**These limits are an example contract** and must be tuned to legitimate senders. Certain broker/framework headers—such as `x-death` after dead-lettering—use nested list/map structures. This code deeply inspects **only the custom `x-app-*` namespace** rather than calling `toString()` on all headers. If your app must bound **total header table size**, add broker/client limits per version and use a safe size/depth estimator per type; `headers.size()` **only bounds entry count**, not total bytes of headers outside the custom namespace.

### 6.2. Limits This Guard Does Not Yet Solve

- The broker and RabbitMQ Java Client have already parsed frames and allocated header objects before `check` runs.
- A header without the `x-app-` prefix can still be huge; broker limits and gateway policies remain essential.
- `contentType=application/json` is only a publisher claim, not proof of valid payload structure.
- `messageId`, `correlationId`, `replyTo`, `expiration`, `priority`, and `__TypeId__` carry no authority to drive business services.
- A 64 KiB JSON body can still contain unauthorized fields, an expensive regex input, or an internal URL; size checks do not catch everything.

**When strict memory guarantees are required**, apply multiple layers: broker message caps, publisher/ingress limits, pre-parser guards, and parser token limits. Never claim a listener guard stops every form of DoS.

## 7. Bounded JSON Parser and Predefined DTOs

### 7.1. Avoiding Message-Driven Class Resolution

A message might carry headers like:

```text
__TypeId__: com.example.internal.AdminJob
__ContentTypeId__: java.lang.Object
__KeyTypeId__: java.lang.String
```

These headers relate to type mapping in certain usages of the Spring AMQP JSON converter. Trusting class names supplied by the publisher by default can instantiate unexpected objects or follow unpermitted execution paths. You should:

- Never enable Jackson **polymorphic default typing** on untrusted JSON; avoid `@JsonTypeInfo(use = Id.CLASS)` letting messages pick classes.
- Never fall back to **Java native serialization** on untrusted bodies.
- Use a **fixed DTO chosen per endpoint/queue**, never picking classes solely from external `__TypeId__` headers.
- When Spring AMQP's type mapper is required, enforce an **allowlist of trusted packages/type mappings** and test spoofed headers on your exact version. Never use `*` or overly broad trusted packages.
- When multiple schemas exist, use an **allowlisted schema version** to pick a parser/DTO from an internal lookup table. Never pass message input to `Class.forName(...)`.

The example below ignores type headers and parses into a **fixed `PaymentCommand.class`**.

### 7.2. Dedicated `ObjectMapper` for Untrusted Data

Example for **Spring Boot 3.x, Jackson 2.15+**. `StreamReadConstraints` caps parser tokens *before* Jackson constructs the DTO:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SecureJsonConfig {

    @Bean("untrustedJsonMapper")
    ObjectMapper untrustedJsonMapper() {
        JsonFactory jsonFactory = JsonFactory.builder()
                .streamReadConstraints(
                    StreamReadConstraints.builder()
                        .maxNestingDepth(24)
                        .maxStringLength(8_192)
                        .maxNumberLength(64)
                        .build())
                .build();

        return new ObjectMapper(jsonFactory)
                .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
                .disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
    }
}
```

Use this mapper **strictly for untrusted ingress** to avoid accidentally altering REST converters or other parts of the app. Do not register modules that enable dangerous type deserialization unless necessary. API names and default limits can change across Jackson versions; this example specifically targets Jackson 2.15+.

**Do not rely solely on `@Size(max=8192)` on the DTO** to bound memory: Bean Validation runs after the parser has already buffered the string token. Combine parser limits with validation.

### 7.3. DTO and Bean Validation

```java
import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record PaymentCommand(
    @NotBlank
    @Pattern(regexp = "[A-Za-z0-9:_-]{1,64}")
    String commandId,

    @NotBlank
    @Size(max = 64)
    String accountId,

    @NotNull
    @DecimalMin("0.01")
    @Digits(integer = 12, fraction = 2)
    BigDecimal amount,

    @NotBlank
    @Pattern(regexp = "VND|USD|EUR")
    String currency
) {}
```

To use Bean Validation in Spring Boot 3.x, add `spring-boot-starter-validation` if not already present:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Choosing `BigDecimal` avoids floating-point issues with `double` for monetary values. `@Digits` and `@DecimalMin` limits are illustrative; production requires explicit currency contracts, rounding, formatting, and business limits. A DTO with a valid amount **still does not authorize debiting any arbitrary `accountId`**; that is the service's authorization responsibility.

## 8. Safe Listener: Raw Bytes → Parse → Validate → Authorize → Commit

### 8.1. Container Configuration

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SecureConsumerFactoryConfig {

    @Bean("secureListenerFactory")
    SimpleRabbitListenerContainerFactory secureListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Demo: all remaining exceptions eventually do not requeue.
        // Production should classify and apply bounded retries for transient errors.
        factory.setDefaultRequeueRejected(false);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(5);
        return factory;
    }
}
```

`AcknowledgeMode.AUTO` means **the Spring container sends the consumer ACK after the listener returns normally**; it is not RabbitMQ broker auto-ack. For invalid messages, the listener throws `AmqpRejectAndDontRequeueException`. The broker will dead-letter the original message **if** the queue has a valid DLX/binding as in Section 5.

**Note:** `defaultRequeueRejected(false)` in the demo causes other exceptions not to requeue either. If a transient DB error occurs, a single failure could push a message straight to the DLQ. In production, attach bounded retries with backoff and exception classification for transient errors, while routing permanent data errors straight to quarantine.

### 8.2. Listener Code

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class SecurePaymentListener {
    private final UntrustedEnvelopeGuard guard;
    private final ObjectMapper jsonMapper;
    private final Validator validator;
    private final PaymentService paymentService;

    public SecurePaymentListener(
            UntrustedEnvelopeGuard guard,
            @Qualifier("untrustedJsonMapper") ObjectMapper jsonMapper,
            Validator validator,
            PaymentService paymentService) {
        this.guard = guard;
        this.jsonMapper = jsonMapper;
        this.validator = validator;
        this.paymentService = paymentService;
    }

    @RabbitListener(
            queues = SafeTopology.IN,
            containerFactory = "secureListenerFactory")
    public void onPayment(Message raw) {
        PaymentCommand command;
        try {
            guard.check(raw);

            // Strict UTF-8 decoding: reject invalid bytes instead of replacing with .
            String json = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(raw.getBody()))
                    .toString();

            // Parse into a class chosen at compile time.
            command = jsonMapper.readValue(json, PaymentCommand.class);

            Set<ConstraintViolation<PaymentCommand>> violations =
                    validator.validate(command);
            if (!violations.isEmpty()) {
                throw new InvalidInboundMessage(
                        "Payload failed Bean Validation");
            }

            // Do not blindly trust envelope IDs either.
            String headerId = (String) raw
                    .getMessageProperties()
                    .getHeaders()
                    .get("x-app-event-id");

            if (!command.commandId().equals(headerId)) {
                throw new InvalidInboundMessage(
                        "commandId does not match event id");
            }
        } catch (InvalidInboundMessage
                | JsonProcessingException
                | CharacterCodingException invalid) {
            // Do not log full body/headers containing untrusted data.
            throw new AmqpRejectAndDontRequeueException(
                    "INVALID_PAYMENT_MESSAGE", invalid);
        }

        // Invoke after parsing/validation. Authorization and commit must occur
        // inside the service; throw an exception on failure.
        paymentService.applyOnceAndCommit(command);
    }
}
```

`PaymentService` is an application-defined business service; the following section illustrates its responsibilities. Because the listener takes a **raw `Message`**, it validates body/headers before invoking Jackson. `readValue(json, PaymentCommand.class)` never picks a class from `__TypeId__`.

In the snippet above, several dependencies must be provided by Spring (`Validator` from the validation starter, `PaymentService` from your application). To minimize sensitive exposure, exceptions sent to the error pipeline should use **controlled error codes**; internal stack traces in logs must comply with data-protection policies.

### 8.3. Why Not Simply Catch Every Exception and ACK?

Anti-pattern:

```java
@RabbitListener(queues = "payment.commands.secure")
public void unsafe(String json) {
    try {
        handlePayment(json);
    } catch (Exception ex) {
        log.warn("Bad message: {}", ex.getMessage());
    }
    // Method returns normally -> Spring AUTO may ACK.
}
```

If error handling only logs, the message gets ACKed and vanishes from the queue even though business processing never happened. Another dangerous extreme is infinitely NACK-requeuing permanently invalid JSON, creating a hot loop. Choose explicit outcomes: **processed**, **permanent error persisted/quarantined for recovery**, or **transient error subject to bounded retries**.

## 9. Headers: Structured Data That Remains Untrusted

AMQP headers are a **key-value table** added by publishers, brokers, or frameworks. Any header driving application logic needs a clear source and contract.

| Header/property | Risk if trusted unconditionally | How to handle |
|---|---|---|
| `contentType`, `contentEncoding` | Misstating format to route data into an unintended converter | Allowlist MIME/encoding and parse strictly |
| `__TypeId__`, `__ContentTypeId__`, `__KeyTypeId__` | Attempting to hijack Java type mapping | Parse fixed DTO or allowlist type mapper |
| `messageId` / `correlationId` | Spoofing identity/tracing or colliding IDs | Validate format/length; never treat as authorization |
| `replyTo` | Service accidentally sends sensitive responses to an unauthorized destination | Never take arbitrarily from untrusted headers; allowlist targets |
| `tenantId`, `accountId` | Cross-tenant/account unauthorized access | Derive from authenticated source and authorize against DB |
| `priority` / `expiration` | Starvation or abnormal TTLs if sender is allowed | Enforce/cap at producer and broker; never use as business privilege |
| `x-delay` | Delaying or triggering abnormal behavior | Permit only on authorized flows |
| `x-death` | Misused as a retry counter or source of truth | Understand broker semantics; do not trust blindly if clients can forge headers |
| `traceId`, `baggage` | Log/trace injection, sensitive leaks, telemetry overload | Bound length, allowlist, and sanitize |

### 9.1. Header Count Does Not Equal Header Bytes

A message with 3 headers of 2 MiB each still has only **3 entries** in the `Map`. Conversely, a header containing nested lists/maps can have few top-level keys yet consume huge memory when parsed. Therefore:

- Limit both **custom header count** and **total header bytes** per contract.
- Accept only required data types (short strings, in-range numbers/booleans). Never blindly coerce arbitrary objects to `String`.
- Never call `toString()` on an arbitrary header structure and assume it is small or safe.
- If headers carry nested lists/maps, enforce depth, element count, and total byte limits before deep processing.
- Enforce **message/frame** caps at the broker to reduce exposure before reaching the JVM; test AMQP table types converted into Java objects by the RabbitMQ Java Client.
- Broker/framework headers are not implicitly authoritative for security decisions. Avoid using `x-death` or `replyTo` as authorization evidence.

### 9.2. Avoid Using Headers to Drive Dynamic Execution Paths

Never write:

```java
String className = (String) message.getMessageProperties()
        .getHeaders().get("__TypeId__");
Class<?> type = Class.forName(className); // Never use input to select classes.
```

Similarly, never evaluate a header with `SpEL`, template expressions, shell commands, or SQL fragments. If business logic must dispatch handlers by `eventType`, use an internal mapping table:

```java
switch (eventType) {
    case "PAYMENT_CREATED" -> handlePaymentCreated(command);
    case "PAYMENT_CANCELLED" -> handlePaymentCancelled(command);
    default -> throw new InvalidInboundMessage("Unsupported eventType");
}
```

Handler names and message types must be allowlisted **in code**, never loaded via `Class.forName` or publisher-supplied scripts.

## 10. Syntactically Valid Data Can Still Violate Authorization

This is frequently missed when focusing solely on JSON schemas.

Example:

```json
{
  "commandId": "cmd-1002",
  "accountId": "acct-of-another-tenant",
  "amount": 100,
  "currency": "USD"
}
```

The body may pass JSON and Bean Validation, yet the current producer or tenant is unauthorized to update that account. The consumer must:

1. Know the **trusted producer/tenant identity** via topology and designed authentication/authorization, or a verified event signature.
2. Look up which tenant owns the account via database/trusted service.
3. Verify the tenant is authorized for this command.
4. Perform the check and update within an appropriate transaction/consistency scope.
5. For duplicate messages, use a stable command ID and unique constraint to prevent duplicate writes.

**Do not rely solely on a publisher-supplied `x-app-tenant-id` header for authorization.** On a queue shared across multiple producers, a RabbitMQ consumer usually lacks strong proof binding an arbitrary header to the sender. Separate queues/vhosts/credentials per tenant, or sign messages at the producer and verify signatures at ingress, depending on architecture.

In the sample service, include logic such as:

```java
@Transactional
public void applyOnceAndCommit(PaymentCommand cmd) {
    // 1. Verify permission to update account based on trusted identity.
    // 2. Validate account schema/business invariants.
    // 3. Insert commandId into inbox/processed_messages (unique).
    // 4. Update business state in the SAME transaction.
    // 5. Return only after commit succeeds.
}
```

This is business pseudocode, not a full implementation. If caller identity cannot be reliably tied to the message, redesign the trust boundary before handling sensitive data.

## 11. Other Payload Attack Vectors

### 11.1. JSON Depth, Array Length, and Large Numbers

A small body can still exhaust resources via thousands of nested objects/arrays, huge numbers, or heavily escaped strings. `StreamReadConstraints` blocks several of these, yet you also need rules limiting **collection element counts** and logical DTO sizes. Never allow a `List<Item>` with hundreds of thousands of items just because each individual item is valid.

If a DTO contains a list:

```java
record PaymentBatch(
    @jakarta.validation.constraints.Size(max = 100)
    java.util.List<PaymentCommand> commands
) {}
```

This is a post-parse cap; combine it with byte and parser limits to stop resource abuse early.

### 11.2. Compressed Data and Zip Bombs

If a message carries `contentEncoding=gzip`, **do not decompress automatically just because the publisher claims it**. If the contract truly permits compression:

- Allowlist compression algorithms and content types.
- Cap both **compressed bytes** and **decompressed bytes**.
- Cap expansion ratios, CPU time, and archive entry counts.
- Close streams and abort decompression immediately if budgets are exceeded.
- Parse JSON **only after** confirming decompressed output stays within bounds.

Illustrative zip-bomb prevention algorithm:

```text
decompressedBytes = 0
while (read next chunk):
    decompressedBytes += chunk.length
    if decompressedBytes > MAX_DECOMPRESSED_BYTES:
        reject("decompression limit exceeded")
    forward chunk to bounded parser
```

Never buffer the entire decompressed stream into an unbounded `ByteArrayOutputStream` before checking; that is exactly where OOM risks strike.

### 11.3. URLs, Paths, SQL, and Expressions

If a payload carries a URL for callbacks or downloads:

- Allowlist permitted protocols, hostnames, and ports only.
- Block private/loopback/link-local/metadata IPs and guard against redirects and DNS rebinding when performing HTTP calls.
- Never feed headers into filesystem paths or shell commands.
- Always parameterize SQL—never concatenate `accountId`, `sortColumn`, or `filter`.
- Never execute producer-supplied scripts or SpEL expressions.

These risks are not mitigated by `contentType=application/json` or Spring Bean Validation alone. Perform **semantic** validation where the data is used.

### 11.4. Regex DoS and Unicode

Short input is not automatically safe if a regex suffers catastrophic backtracking. Prefer simple patterns, bound lengths before running regexes, and never accept user-supplied regex patterns. For business IDs, use a crisp character set such as `[A-Za-z0-9:_-]` instead of arbitrary Unicode compared without normalization.

If business requirements allow Unicode, define normalization (e.g., NFC), character/byte length rules, and comparison semantics. Never call `toLowerCase()` without an explicit locale on critical identifier keys.

## 12. How to ACK/NACK Untrusted Messages?

### 12.1. Classify Exceptions; Never Requeue Infinitely

| Scenario | Nature | Strategy |
|---|---|---|
| Body exceeds 64 KiB | Permanent contract error | Reject without requeue; store sanitized error record |
| Wrong content type / invalid UTF-8 | Permanent contract error | Reject without requeue |
| Malformed or overly deep JSON | Permanent parser/schema error | Reject without requeue; quarantine |
| Non-allowlisted header / spoofed TypeId | Security contract error | Reject/quarantine and alert as needed |
| Account belongs to another tenant | Authorization violation | Perform no side effects; write safe audit log, reject |
| Transient DB timeout | Infrastructure error | Bounded retry with backoff; do not drop prematurely |
| Partner API timeout after side effect | Uncertain outcome | Reconcile by idempotency key before retrying |
| Message already processed | Duplicate/redelivery | Skip side effects, ACK cleanly |

`AmqpRejectAndDontRequeueException` in Spring AMQP tells the container to reject without requeuing when handling an invalid message. Ensure proper DLX/bindings exist; without them, you cannot assume messages land in a DLQ.

**Never** send permanent contract errors through 1,000 retries. Equally, do not set `defaultRequeueRejected=false` and forget retries needed for transient network errors, which would send healthy messages to the DLQ prematurely.

### 12.2. Distinguishing Broker DLQs from Application Error Events

A broker DLX moves the **original message** to the dead-letter queue, usually adding dead-letter metadata. It **does not automatically generate a sanitized error report** matching an application schema.

If payloads contain payment info or personal data, the raw DLQ may retain sensitive data even when the listener avoided logging the body. Good design includes:

- Strict ACLs on DLQs/quarantines—do not grant read access to all developers.
- Appropriate TTL/retention and backlog limits to avoid unbounded storage growth.
- Transport encryption, encryption at rest, or tokenization per organizational policy.
- Separate error reports containing only `eventId`, queue, error code, timestamp, and safe trace context; **never copy full payloads** into logs.
- Approval/reconciliation workflows before editing and replaying sensitive messages.
- On replay, **re-run the exact same security checks**; a DLQ never turns bad input into safe input.

### 12.3. Crash Between DB Commit and Consumer ACK

A valid message may finish processing and commit its transaction, then the consumer crashes before RabbitMQ receives the ACK:

```mermaid
sequenceDiagram
    autonumber
    participant Q as RabbitMQ
    participant C as Secure consumer
    participant DB as Payment DB
    Q->>C: Deliver commandId=cmd-1001
    C->>C: Validate envelope, JSON, business rules
    C->>DB: Apply command and commit
    DB-->>C: Commit OK
    C--xQ: Consumer crashes before ACK
    Q->>C: Redeliver cmd-1001
    C->>DB: Check processed command ID
    DB-->>C: Already processed
    C-->>Q: ACK delivery
```

Input limits, schema validation, and timely ACKs still do not produce **exactly-once delivery**. A reliable pipeline requires **transactional idempotent business processing**, such as a unique constraint on command ID or an inbox table. Never use `deliveryTag` as a command ID: tags are scoped to the current channel and change on redelivery.

## 13. RabbitMQ Permissions and Reducing Malicious Message Sources

Payload hardening should not stand apart from publish access control:

- **Separate vhosts, exchanges, queues, and read/write/configure permissions** per application role. An audit producer should never be permitted to publish to a payment command queue.
- Use dedicated service accounts, secret-manager credentials, TLS, and rotation policies. Never use `guest/guest` in production networks.
- Grant declare/admin rights only to topology-management principals. Consumers rarely need rights to create arbitrary exchanges or queues.
- For multi-tenant workloads, consider separate queues or routing boundaries per tenant so one publisher cannot impersonate another tenant via custom headers.
- Configure broker or gateway limits on message size, queue backlog, connections/channels, and publish rates per system policy.
- Test cases where a publisher has permission on an exchange yet routes incorrectly. `mandatory` and publisher returns help **producers** detect unroutable messages; they do not replace consumer-side security checks.

**Routing does not equal authorization.** A matching direct/topic routing key only shows the message matched a binding—it does not prove the sender owns the `accountId` inside the body.

## 14. Observability and Incident Handling

### 14.1. Recommended Metrics

| Area | Metrics |
|---|---|
| Size | p50/p95/max body bytes, size-rejection count, custom header bytes |
| Parser | JSON parse error count, nesting/number/string constraint violations |
| Contract | Bean Validation failures, bad schema versions, disallowed type headers |
| Authorization | Commands denied for tenant/account, by source and queue |
| Broker | `messages_ready`, `messages_unacknowledged`, publish/ack/reject rates, DLQ depth |
| Reliability | Retry attempts, redeliveries, idempotency hits, poison-message rate |
| Resources | JVM heap, GC, parser CPU, executor queue, DB pool, listener latency |

Never use full `accountId` or email addresses as metric labels, which creates high cardinality and leaks data. Group by error code, queue, normalized producer class, and violation category.

### 14.2. Safe Error Logging

Sensible log example:

```text
security_ingress_rejected
queue=payment.commands.secure
eventId=cmd-1001
reason=INVALID_SCHEMA
bodyBytes=483
headerCount=5
traceId=t-xxx
```

Do not log:

```text
Full body: {"accountId":"...", "paymentToken":"..."}
Headers: {Authorization: "...", secret: "..."}
Stacktrace with all raw payload fragments...
```

`eventId` can also be forged by a publisher; cap its length and escape/sanitize before logging. `traceId`/`baggage` from messages are likewise untrusted data. Minimizing logged input also prevents **log injection** via newlines and control characters.

### 14.3. Diagnostic Table

| Symptom | Possible cause | What to check |
|---|---|---|
| CPU spikes on a small message | Deeply nested JSON, regex backtracking, decompression bomb | Parser constraints and payload processing path |
| Listener method is never entered | `MessageConverter`/argument resolver fails pre-listener | Converter, content type, raw `Message`, or after-receive guard |
| OOM persists despite `body.length` check in listener | Bytes/headers allocated by client before method | Broker max message size, ingress, header table |
| Quarantine grows rapidly | Producer schema bug, broken client, or abuse | Error code, publisher version, allowlist |
| Same message keeps returning | Requeuing permanent errors, unbounded retries | Error policy, retry backoff, DLQ |
| Spoofed `__TypeId__` triggers wrong converter behavior | Type headers unrestricted | Fixed DTO, trusted packages/type mapper |
| Queue access succeeds yet wrong tenant affected | Missing business authorization | Identity source, tenant/account lookup |
| Bad messages vanish with no DLQ | Listener swallows exception or missing DLX | ACK mode, recoverer, binding |
| Retries double-charge an account | Transaction committed before ACK followed by redelivery | Unique command ID, idempotency |
| DLQ retains unexpected tokens | DLQ holds raw original message | ACL, retention, redaction, replay |
| Many messages routed to wrong queue | Invalid producer routing keys | Exchange/binding, `mandatory` returns |
| Header contains huge nested map | Checking header count without bytes/depth | Broker limits, strict app header schema |

## 15. Hands-On Exercises

### Exercise 1 — Bounding Body Before Jackson

Use `payment.commands.secure` and the raw listener from Section 8. Send valid 1 KiB JSON, then a 70 KiB body. Verify the large message is rejected **before** `ObjectMapper.readValue` and lands in quarantine when DLX/binding are valid.

### Exercise 2 — Header Allowlist

Send a message with valid `x-app-event-id` and `x-app-schema-version`. Then add `x-app-random-code` and an `x-app-tenant-id` longer than 256 bytes. Explain why a valid `contentType` does not make these headers valid.

### Exercise 3 — Type Spoofing

Create a message with `__TypeId__` pointing to an internal Java class different from `PaymentCommand`. Prove the raw listener always parses `PaymentCommand.class` and ignores the header for class selection. Compare against an auto-converter lacking trusted-type mapping.

### Exercise 4 — JSON Parser Constraints

Send JSON nested deeper than 24 levels, a number longer than 64 characters, and a string exceeding 8 KiB. Verify each case is blocked while measuring heap/CPU as payload size grows within lab bounds.

### Exercise 5 — Invalid UTF-8 and Content Type

Send non-UTF-8 bytes with `contentType=application/json`, then test `contentType=application/x-java-serialized-object`. Verify the listener rejects both and never invokes the native Java deserializer.

### Exercise 6 — Business Authorization

Send a schema-valid message whose `accountId` belongs to a different tenant. Design a trusted-identity check and block the update in `PaymentService`. Explain why checking `tenantId` inside the body alone is insufficient.

### Exercise 7 — Retries Without Hot Loops

Send a permanently malformed JSON message and observe the non-requeue rejection path. Send a message encountering a transient DB timeout and add bounded retries with backoff. Compare callback counts, queue depth, CPU, and DLQ against infinite requeue.

### Exercise 8 — Crash After DB Commit

Stop the consumer immediately after `PaymentService` commits but before Spring sends the ACK. Let the broker redeliver and verify the unique command ID blocks duplicate side effects.

### Exercise 9 — Data Leaks via DLQ/Logs

Send a payload containing a dummy `paymentToken` field in a test environment. Observe how the raw DLQ retains the original payload; produce a redacted error report and restrict read permissions and retention. Never use real tokens.

### Exercise 10 — Combining Broker and App Limits

Keep the 64 KiB body limit in the app and set a slightly higher broker limit in the lab. Test a message exceeding the broker limit and another within the broker limit but exceeding the app limit. Explain which layer throws each error and why `frame_max`/`prefetch` do not replace body limits.

### Exercise 11 — Testing Compressed Payloads

Simulate a producer sending a compressed body with a high expansion ratio. If the app permits gzip, cap total decompressed bytes before parsing. Observe the risk when checking only compressed size.

### Exercise 12 — Security Regression Suite

Build an automated test suite covering: oversized payload, wrong header type, bad schema version, spoofed type header, invalid UTF-8, deep nested JSON, unknown property, wrong tenant, duplicate command, DLX missing binding, and DLQ replay. Define the expected outcome (**ACCEPT**, **REJECT/quarantine**, **bounded retry**) for each case and assert zero unauthorized side effects.

## 16. Self-Check Questions

1. Why must a message delivered over RabbitMQ/TLS still be treated as untrusted input?
2. How does `frame_max` differ from `max_message_size` and `prefetch`?
3. Why can checking `body.length` inside the listener **not** prevent every kind of OOM?
4. Why is `@Valid` on a DTO insufficient to defend against deeply nested JSON?
5. Does `contentType=application/json` prove the body is valid JSON?
6. What risks arise from trusting `__TypeId__` to load Java classes by name?
7. Why should Java serialization not be used for payloads from untrusted publishers?
8. Is checking `headers.size() <= 10` enough to cap total header bytes?
9. Can `tenantId` in a header be treated as a verified sender identity?
10. How many times should permanently malformed JSON be retried? Why is infinite requeuing dangerous?
11. Is configuring a DLX on the source queue enough to conclude every failed message enters the DLQ?
12. Why is a raw DLQ still sensitive data requiring access control and retention limits?
13. Why does a consumer still need idempotency even after payload validation and post-DB-commit ACKs?
14. If an application accepts gzip, which quantities must be bounded?
15. If a sender has permission to publish to an exchange, does that prove they are allowed to modify any `accountId`?
16. Why must security checks run again when replaying messages from a DLQ?

## Key Takeaways

- **The message envelope is also untrusted**: body, content type, encoding, type headers, message IDs, reply-to, and custom headers must all be validated before influencing logic.
- Enforce **multi-layer limits**: broker/gateway, pre-parse body bytes, application header budgets, JSON token constraints, Bean Validation, and business authorization.
- Use **fixed DTOs**, bounded parsers, and trusted type allowlists if converters are needed; **never deserialize Java objects or execute classes/scripts from untrusted headers**.
- **ACK only after proper processing**; permanent errors go to reject/quarantine while transient errors use bounded retries. Having a DLQ does not mean error reports are safe or sanitized.
- **Transactions and idempotency** prevent duplicate side effects on redelivery; **ACLs, TLS, log redaction, retention, and observability** protect the entire message lifecycle.
- In Spring AMQP, hardening payloads and headers is the foundation that lets `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and retry/dead-letter mechanisms operate reliably.

## References

- [RabbitMQ — Security](https://www.rabbitmq.com/docs/security)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring AMQP — Exception Handling and Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Jackson — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html)
- [OWASP — Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
