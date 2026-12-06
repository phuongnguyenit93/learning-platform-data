# Message Converters, JSON, and Deserialization Protection

Kafka stores keys, values, and headers as bytes. When building Spring Kafka applications, data can pass through multiple conversion layers: Kafka `Serializer`/`Deserializer` operates at the Kafka client's byte boundary, while Spring `RecordMessageConverter` converts between `ProducerRecord`/`ConsumerRecord` and Spring `Message<?>` or `@KafkaListener` parameters.

With JSON, clearly choose where parsing happens: use `JsonSerializer`/`JsonDeserializer` to convert directly between POJOs and bytes, or use `StringDeserializer`/`ByteArrayDeserializer` combined with a JSON message converter. Inconsistent configuration easily causes type errors, lost headers, or deserialization failures right inside `poll()`. Because Kafka data may arrive from multiple producers and is not always trustworthy, consumers also need to restrict type resolution, validate payloads, handle failing records, and preserve original data when forwarding to a DLT.

## 1. Two Conversion Layers in Spring Kafka

The Kafka protocol does not transmit Java objects. Producers must serialize keys/values into bytes before sending; consumers must deserialize bytes after fetching. Spring Kafka adds message conversion to integrate with Spring Messaging and `@KafkaListener`.

| Component | When It Runs | Input | Output |
|---|---|---|---|
| Kafka `Serializer` | Before producer sends record | Key/value Java object | `byte[]` |
| Kafka `Deserializer` | When consumer reads record | `byte[]` | Key/value Java object |
| Spring `RecordMessageConverter` | Between Kafka record and Spring `Message<?>` | `ProducerRecord`/`ConsumerRecord` or Spring message | Mapped Spring message/record |
| JSON message converter | Inside Spring message conversion layer | JSON as `String`, `byte[]`, or `Bytes` | POJO/JSON payload and vice versa |

Producer flow when sending objects via KafkaTemplate:

1. The application creates a POJO or Spring `Message<?>`.
2. If sending a Spring `Message<?>`, `RecordMessageConverter` can extract topic, key, partition, timestamp, and headers to build a `ProducerRecord`.
3. `ProducerFactory`'s Kafka `Serializer` converts key/value into bytes.
4. The Kafka producer sends the record to the broker.

Consumer flow:

1. The Kafka consumer fetches record bytes from the broker.
2. The Kafka `Deserializer` converts key/value bytes into configured Java types.
3. The listener container uses `RecordMessageConverter` to map `ConsumerRecord` into a Spring message/listener argument.
4. `@KafkaListener` receives the payload and headers according to its method signature.

```mermaid
flowchart TD
    A[Producer POJO / Spring Message] --> B[RecordMessageConverter]
    B --> C[Kafka Serializer]
    C --> D[Kafka broker: bytes]
    D --> E[Kafka Deserializer]
    E --> F[RecordMessageConverter]
    F --> G[@KafkaListener payload / headers]
```

Key point: `RecordMessageConverter` does not replace Kafka serializers/deserializers. If using `JsonDeserializer`, the payload is already converted to a POJO before the listener container handles the message. If using `ByteArrayDeserializer` or `StringDeserializer`, a JSON converter can perform the JSON parsing step at the Spring layer.

## 2. Distinguishing `JsonDeserializer` and JSON Message Converters

Both approaches can turn JSON into POJOs, but place the responsibility at different layers.

| Criterion | `JsonSerializer`/`JsonDeserializer` | JSON `RecordMessageConverter` |
|---|---|---|
| Conversion layer | Kafka client serialization | Spring Messaging conversion |
| Producer | POJO is serialized to JSON bytes by the serializer | Converter transforms Spring message/payload into record; serializer still writes bytes |
| Consumer | Deserializer parses bytes into POJO before the listener | Consumer typically returns `String`/`byte[]`, and converter parses into POJO for the listener |
| Kafka client data type | Can use `JsonDeserializer<OrderCreated>` | Typically uses `StringDeserializer` or `ByteArrayDeserializer` |
| Type metadata | Can use Spring JSON serializer/deserializer type headers | Can infer types from listener method parameters or converter configuration |
| Best suited for | Applications with uniform Java DTOs wanting client-level deserialization | Applications needing Spring Message conversion or separating bytes from DTOs |

Do not configure both `JsonDeserializer` and a JSON converter assuming both should parse the same JSON payload. If the deserializer already returns `OrderCreated`, the converter should not attempt to parse that object as JSON bytes again. Pick one clear path and test with real records.

## 3. When to Use `MessagingMessageConverter`?

Spring Kafka provides `MessagingMessageConverter` as the basic converter between Kafka records and Spring `Message<?>`. It maps payloads and metadata such as:

- Topic, partition, key, and timestamp.
- Kafka headers and Spring message headers.
- Consumer metadata such as topic, partition, offset, timestamp, and consumer group via corresponding headers.

The basic converter does not automatically turn every JSON string into a POJO. If the consumer uses `StringDeserializer`, the listener receives `String`; to receive a DTO, use a JSON converter or convert manually in the application.

With `@KafkaListener`, you can accept `ConsumerRecord<K,V>` directly when full metadata access is needed, or accept the payload along with `@Header` parameters when only specific headers are required.

```java
@KafkaListener(topics = "orders.events", groupId = "order-handler")
public void listen(
        @Payload OrderCreated event,
        @Header(KafkaHeaders.RECEIVED_KEY) String key,
        @Header(KafkaHeaders.RECEIVED_PARTITION) int partition,
        @Header(KafkaHeaders.OFFSET) long offset) {

    orderService.handle(event);
}
```

This example assumes the consumer/deserializer or message converter has already produced `OrderCreated`. Header names and injection patterns may vary by Spring Kafka version; use `KafkaHeaders` constants rather than typing header strings manually to avoid typos.

## 4. Sending JSON with `JsonSerializer` and `JsonDeserializer`

This is a common approach when both producer and consumer are Java/Spring applications sharing an agreed DTO.

### Producer configuration

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        "[spring.json.add.type.headers]": false
```

Producer sending an object:

```java
public record OrderCreated(
        String eventId,
        String orderId,
        long amount,
        String currency) {}

@Service
public class OrderPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send("orders.events", event.orderId(), event);
    }
}
```

`JsonSerializer` converts the object into JSON bytes. `spring.json.add.type.headers=false` disables Spring JSON serializer's addition of Java type headers. This is helpful when you do not want to couple the event contract to the Java producer's fully qualified class name.

### Consumer configuration for a fixed event type

```yaml
spring:
  kafka:
    consumer:
      group-id: order-handler
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        "[spring.json.value.default.type]": com.example.events.OrderCreated
        "[spring.json.trusted.packages]": com.example.events
        "[spring.json.use.type.headers]": false
```

The consumer uses `OrderCreated` as the known target type and ignores type headers sent by the producer. `trusted.packages` restricts packages allowed when the JSON deserializer resolves types. Even when disabling type headers and using a fixed default type, keep the package allowlist restricted rather than using a wildcard.

This path fits when a topic holds a single event type or each consumer knows the exact payload type. If a topic carries multiple event types, establish a clear type-resolution strategy instead of letting incoming data select arbitrary Java classes.

## 5. Type Headers and Type Mapping

The Spring JSON serializer can attach type metadata to Kafka headers, typically `__TypeId__`, `__KeyTypeId__`, or `__ContentTypeId__` depending on the payload. The deserializer can use this metadata to determine which Java class to instantiate.

Type headers are convenient in a Java ecosystem, but introduce risks and coupling:

- Producers and consumers become coupled to Java class/package names.
- Refactoring packages or renaming classes can break older consumers.
- Consumers can be directed toward unintended types if trusting metadata from untrusted producers.
- Systems written in other languages do not know how to interpret Java class names.

When multiple event types share a topic, Spring JSON supports type mapping to use aliases instead of full class names. Conceptual configuration example:

```yaml
spring:
  kafka:
    producer:
      properties:
        "[spring.json.type.mapping]": orderCreated:com.example.events.OrderCreated,orderCancelled:com.example.events.OrderCancelled
    consumer:
      properties:
        "[spring.json.type.mapping]": orderCreated:com.example.events.OrderCreated,orderCancelled:com.example.events.OrderCancelled
        "[spring.json.trusted.packages]": com.example.events
        "[spring.json.use.type.headers]": true
```

Aliases must be agreed upon between producer and consumer. Mapping reduces wire-level coupling to class names, though it remains a Spring JSON serializer/deserializer mechanism; it is not a schema registry or full cross-language self-describing contract.

If producers are outside your control or records come from multiple sources, a safer option is usually an envelope with an explicit `eventType`, an appropriate schema/registry, and consumer dispatching through an allowlisted type map. Never use arbitrary class names from payloads or headers to invoke `Class.forName()`.

## 6. Using a JSON Message Converter with `StringDeserializer` or `ByteArrayDeserializer`

Another option is having the Kafka client only convert bytes into `String`/`byte[]`, and then letting a Spring converter parse JSON into a DTO. Spring Kafka provides JSON converters for input types such as byte arrays, `Bytes`, or strings; exact class names depend on the Spring Kafka version.

Example configuring a consumer with `ByteArrayDeserializer` and `ByteArrayJsonMessageConverter`:

```java
@Bean
RecordMessageConverter orderJsonMessageConverter() {
    return new ByteArrayJsonMessageConverter();
}

@Bean
ConcurrentKafkaListenerContainerFactory<String, byte[]> orderKafkaListenerContainerFactory(
        ConsumerFactory<String, byte[]> consumerFactory,
        RecordMessageConverter orderJsonMessageConverter) {

    var factory = new ConcurrentKafkaListenerContainerFactory<String, byte[]>();
    factory.setConsumerFactory(consumerFactory);
    factory.setRecordMessageConverter(orderJsonMessageConverter);
    return factory;
}
```

The consumer factory should use `StringDeserializer` for keys and `ByteArrayDeserializer` for values. The listener can receive a DTO:

```java
@KafkaListener(
        topics = "orders.events",
        groupId = "order-handler",
        containerFactory = "orderKafkaListenerContainerFactory")
public void listen(OrderCreated event) {
    orderService.handle(event);
}
```

The converter uses the listener parameter type to convert JSON bytes into `OrderCreated`. If you need a custom `ObjectMapper`, custom modules, or specific property rules, use the converter constructor/API matching your running Spring Kafka version.

### When to Choose `String` vs. `byte[]`?

- `StringDeserializer` fits when the application needs to inspect JSON text directly, perform controlled logging, or use `StringJsonMessageConverter`.
- `ByteArrayDeserializer` preserves exact original bytes, useful when verifying encoding, handling non-UTF-8 payloads, or forwarding raw bytes to a DLT.
- `JsonDeserializer` fits when you want client-side deserialization straight into DTOs and have an explicit type-resolution strategy.

If payloads might not be UTF-8 or raw data must be preserved for investigation, `byte[]` is usually more flexible than `String`.

## 7. Using JSON Converters with `KafkaTemplate` and Spring `Message<?>`

When sending `Message<?>`, `KafkaTemplate` uses `RecordMessageConverter` to extract payload and Kafka metadata from Spring headers. Example:

```java
Message<OrderCreated> message = MessageBuilder
        .withPayload(event)
        .setHeader(KafkaHeaders.TOPIC, "orders.events")
        .setHeader(KafkaHeaders.KEY, event.orderId())
        .setHeader("event-source", "order-service")
        .build();

kafkaTemplate.send(message);
```

With this send style, the converter maps `Message<?>` into a `ProducerRecord`. The producer factory's serializer remains responsible for serializing key/value into bytes. If the converter produces JSON bytes, the serializer must match that byte type; if the serializer is `JsonSerializer`, do not serialize JSON bytes a second time as an ordinary JSON object.

Special headers like topic, key, partition, and timestamp should use the exact `KafkaHeaders` constants for your Spring Kafka version. Custom business headers should have stable names, simple types, and no secrets.

## 8. Choosing Clear Payload Types and Contracts

For a topic with a single event type, a specific DTO like `OrderCreated` works well. For a topic carrying multiple event types, an envelope can be used:

```java
public record EventEnvelope<T>(
        String eventId,
        String eventType,
        int eventVersion,
        Instant occurredAt,
        T data) {}
```

Example JSON:

```json
{
  "eventId": "evt-9012",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "occurredAt": "2026-11-20T09:15:00Z",
  "data": {
    "orderId": "ORD-2048",
    "amount": 1250000,
    "currency": "VND"
  }
}
```

The consumer reads the envelope, validates `eventType` against an allowlist, and dispatches to the matching DTO handler. Do not treat `eventType` as an arbitrary class name; map registered aliases to fixed Java types.

An envelope decouples the contract from class names, though the application must still check versions, required fields, nullability, units, and business rules. If multiple languages exchange events or centralized compatibility checks are needed, consider Avro/Protobuf/JSON Schema with Schema Registry.

## 9. Deserialization Protection: Never Trust Type Metadata from Producers

Consumers may read records produced by multiple producers, replayed historical records, or data sent to the wrong topic. Therefore, treat type headers and JSON payloads as untrusted input until validated.

Key principles:

- Prefer a fixed target type or an explicit type allowlist.
- Restrict `spring.json.trusted.packages` to required DTO packages; avoid `*` in production.
- If a topic has one event type, consider `spring.json.use.type.headers=false` and configure `spring.json.value.default.type`.
- If multiple event types exist, use alias mapping/allowlists rather than permitting arbitrary class names.
- Never enable broad Jackson default typing for untrusted Kafka payloads.
- Never call `Class.forName()` on `eventType`, type headers, or producer-controlled fields.
- Use dedicated DTOs; never deserialize directly into entities containing methods or sensitive behavior.
- Enforce limits on message size, JSON nesting depth, collection sizes, and string lengths according to application needs.
- Even after parsing succeeds, validate data and business invariants.

`trusted.packages` is a class-resolution restriction in Spring Kafka's JSON deserializer; it does not replace authentication, ACLs, schema validation, payload checks, or keeping Jackson libraries patched. Do not treat a broad package like `com.example` as a tight allowlist if it contains many unrelated classes.

## 10. Type Headers Are Not a Cross-Language Data Contract

If a Java producer writes `__TypeId__=com.example.events.OrderCreated`, a Python or Go consumer lacking that Java classpath cannot use that name to deserialize automatically. It needs an independently published JSON/Avro/Protobuf contract.

In multi-language systems:

- Define event schemas in a shared repository/registry.
- Use `eventType`/version fields or schema IDs per an agreed contract.
- Do not let Java package names become public event names.
- Run backward/forward compatibility checks in CI.
- Maintain sample payloads and contract tests for consumers in each language.

Type headers can be convenient inside a controlled Java-only ecosystem, but should not serve as the sole event contract documentation.

## 11. Handling Deserialization Errors with `ErrorHandlingDeserializer`

An error occurring before the listener is invoked can fail the poll. Examples include malformed JSON, unrecognized enums, wrong field types, or truncated payloads. With a standard deserializer, exceptions can escape out of `poll()`, leaving the container without enough context to process the record through the normal error handler flow.

Spring Kafka provides `ErrorHandlingDeserializer` to wrap the actual deserializer. When the delegate fails to deserialize, the wrapper captures the exception details and original data in special headers so the container/error handler can process them.

Example configuration:

```yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        "[spring.deserializer.key.delegate.class]": org.apache.kafka.common.serialization.StringDeserializer
        "[spring.deserializer.value.delegate.class]": org.springframework.kafka.support.serializer.JsonDeserializer
        "[spring.json.value.default.type]": com.example.events.OrderCreated
        "[spring.json.trusted.packages]": com.example.events
        "[spring.json.use.type.headers]": false
```

Here both key and value are wrapped. If only values can fail deserialization, you can wrap just the value; however, clearly decide how to handle malformed keys because keys can also be corrupted or mis-encoded.

When the delegate fails, the application must not treat a `null` payload as a valid event. The error handler should inspect deserialization exception headers and route the record to recovery/DLT. Headers containing exceptions and raw data must be protected because they may hold sensitive payloads.

## 12. Sending Failed Records to DLT While Preserving Raw Bytes

When deserialization fails, the consumer has not materialized a POJO. The DLT needs enough information for investigation and replay, including raw key/value if possible, source topic/partition/offset, exception details, and event ID if safely extractable.

An important detail is that the DLT producer may need to serialize two kinds of values:

- Original `byte[]` from records that failed deserialization.
- Deserialized POJOs from records that failed inside listener/business logic.

If the DLT template only uses `JsonSerializer`, raw `byte[]` may be serialized as JSON/base64 or an unintended format. Configure an appropriate serializer—such as a delegating serializer dispatching by runtime type, or separate templates for raw bytes and deserialized objects. Verify the actual behavior of `DeadLetterPublishingRecoverer` for your Spring Kafka version.

Conceptual error handler configuration:

```java
@Bean
DefaultErrorHandler kafkaErrorHandler(KafkaTemplate<Object, Object> dltTemplate) {
    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(dltTemplate);

    // DeserializationException is typically treated as fatal by default
    // in several versions; verify the actual exception list and retry policy.
    return new DefaultErrorHandler(recoverer, new FixedBackOff(1_000L, 2L));
}
```

This is a skeleton example; the DLT topic must exist or be provisioned per policy, the template must be able to serialize the corresponding keys/values, and the error handler must be attached to the listener container factory. Some deserialization errors are classified as non-retryable/fatal by default to go straight to the recoverer; do not assume every error retries twice. Check the fatal exception list in your Spring Kafka version.

If publishing to the DLT fails, do not mark the source record as recovered. Monitor DLT publish failures and ensure retries/recovery do not lose raw payloads.

## 13. Distinguishing Deserialization, Message Conversion, and Validation Errors

Errors can happen at different stages:

| Stage | Example | Handling Approach |
|---|---|---|
| Kafka deserialization | Invalid JSON bytes, disallowed type header | `ErrorHandlingDeserializer`, error handler, DLT |
| Spring message conversion | Payload type incompatible with listener parameter or converter fails | Fix converter/target type; classify error and recover appropriately |
| Bean validation | Negative `amount`, blank `orderId`, missing required field | Validate after parsing; normally do not retry permanently invalid data |
| Business validation | Order already canceled, disallowed state transition | Apply business policy; skip, reject, or emit business failure event |
| Downstream processing | Database timeout, HTTP 503 | Bounded retries if transient and side effects are idempotent |

Do not use network retries to fix syntactically invalid JSON. A malformed payload will still be malformed after 10 attempts; route it to a DLT/data remediation workflow.

## 14. Validating DTOs After Deserialization

Successful deserialization only proves the bytes conform to parser rules. It does not prove the event is valid for business processing.

Bean Validation can be used:

```java
public record OrderCreated(
        @NotBlank String eventId,
        @NotBlank String orderId,
        @Positive long amount,
        @NotBlank String currency) {}
```

In the listener:

```java
@KafkaListener(topics = "orders.events", groupId = "order-handler")
public void listen(@Valid @Payload OrderCreated event) {
    orderService.handle(event);
}
```

Automatic Bean Validation on listener payloads depends on method-validation integration and the Spring version; if not triggered automatically, invoke `Validator` or a validation service explicitly in the listener/service. When validation fails, classify the error as non-retryable unless specific conditions indicate the data will later become valid.

## 15. Headers, Type Information, and Sensitive Data

Type headers are metadata, yet they are still stored with Kafka records. Do not put secrets, auth tokens, or personal data into headers. Avoid logging all headers verbatim because they may expose:

- `__TypeId__` or internal aliases revealing package/class structure.
- Correlation IDs, tenant IDs, or customer references.
- Routing and retry metadata.
- Exception headers containing raw bytes or stack traces.

When forwarding records to a DLT, verify which headers are copied, stripped, or added. Redact sensitive data per policy while preserving metadata needed to trace source topic/partition/offset and event ID. Restrict DLT read access at least as tightly as—or tighter than—the source topic if the DLT retains raw failed payloads.

## 16. Configuring `ObjectMapper` and Parser Limits

When an application needs a custom `ObjectMapper`, configure modules and naming strategies consistently across producers and consumers. Avoid enabling broad polymorphic default typing for JSON received from Kafka.

Controls to consider:

- Register only required modules (Java Time, datatype modules matching DTOs).
- Do not enable global default typing to instantiate arbitrary subtypes from payload metadata.
- Use a subtype allowlist if polymorphism is genuinely required.
- Configure limits on nesting depth, string length, element counts, and message sizes supported by the parser/runtime.
- Handle unknown fields according to the chosen compatibility strategy: ignore, retain, or reject deliberately.
- Do not allow the parser to access arbitrary URLs, files, or classes from payloads.
- Keep Jackson and related libraries updated for security patches.

Do not set `FAIL_ON_UNKNOWN_PROPERTIES=false` by default across every DTO without contract tests. Ignoring new fields can help forward compatibility in some cases, but can also mask producers sending the wrong schema. Choose the policy per event type and compatibility requirement.

## 17. Configuration by Spring Kafka Version

Converter class names, constructors, setters, default type headers, and property bindings can vary across Spring Kafka/Jackson generations. When implementing:

1. Identify actual Spring Boot, Spring Kafka, Kafka client, and Jackson versions.
2. Use serializers/deserializers and converters from the supported compatible set.
3. Check property metadata/auto-configuration for your exact Spring Boot version.
4. Do not mix Jackson 2 and Jackson 3 types within the same converter/serializer unless the artifact supports it.
5. Run contract tests using records created by both older and newer producer versions.
6. Test behavior when registry/type metadata is unavailable if the flow depends on it.

In particular, examples with `ByteArrayJsonMessageConverter`, `JsonDeserializer`, and `ErrorHandlingDeserializer` require matching `spring-kafka` dependencies. If the IDE cannot locate a class or setter, verify the version API instead of substituting a similarly named class.

## 18. Testing Deserialization and Message Conversion

A solid test suite should cover:

- Valid JSON with all fields populated.
- Valid JSON missing optional fields.
- JSON with new fields unknown to an older consumer.
- Malformed or truncated JSON.
- Wrong field types, such as `amount` as an object instead of a number.
- Disallowed type headers or nonexistent aliases.
- Event types not in the allowlist.
- Oversized payloads or excessive nesting depth.
- Key deserialization failures.
- Unreachable registry/schema dependencies if used.
- DLT preserving raw bytes, original topic/partition/offset, and exception metadata.
- Consumer not committing offsets when records are not safely recovered.

With Spring Kafka, you can use `spring-kafka-test` and `EmbeddedKafka` or Kafka containers suited to your project. Unit-testing `RecordMessageConverter` directly is useful, yet at least one integration test is needed to verify serializers, broker records, deserializers, listeners, and DLT working together.

## 19. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Listener receives `String` instead of POJO | Using `StringDeserializer` without configuring a JSON converter | Configure a JSON `RecordMessageConverter` or use `JsonDeserializer` |
| JSON parsed twice or type mismatch error | Combining `JsonDeserializer` with a byte-parsing converter | Pick one layer to perform JSON deserialization |
| `No type information in headers` or unable to resolve target type | Disabled type headers without setting default type or listener type | Configure a fixed default type or explicit type mapping |
| `ClassNotFoundException` when reading records | Producer sends Java class name missing from consumer classpath | Use alias mapping, shared DTO contract, or cross-language schema |
| `The class ... is not in the trusted packages` | Type header points to a non-allowlisted package | Verify producer/type header; add specific packages only if trusted |
| Consumer can deserialize unintended classes | `trusted.packages` too broad or unrestricted polymorphic typing | Narrow the allowlist, disable type headers if unneeded, and use a fixed target type |
| Deserialization exception stops the container | Using standard deserializer without error-handling wrapper or error handler | Configure `ErrorHandlingDeserializer` and a recoverer |
| DLT value becomes JSON/base64 instead of raw bytes | DLT serializer does not support both `byte[]` and objects | Use a type-dispatching serializer or separate templates, and test raw payloads |
| DLT publish fails | Wrong topic/ACL/serializer | Check DLT topology, write permissions, serializers, and do not mark recovery successful |
| JSON parses cleanly yet business data is invalid | Missing Bean Validation or semantic validation | Validate fields, units, versions, and business invariants after parsing |
| Older consumer fails to read new events | Schema/type/field evolution lacks a compatibility plan | Use expand-contract, contract tests, and deploy consumers before producers |

## 20. Production Checklist

**Choosing the conversion path:**

- Identify Kafka client serializers/deserializers.
- Determine whether `RecordMessageConverter` is involved.
- Avoid parsing JSON twice.
- Use concrete payload types per topic/listener whenever possible.
- When sending Spring `Message<?>`, map topic/key/partition/timestamp via proper `KafkaHeaders` constants.

**Protecting types and payloads:**

- Disable type headers if a topic has one fixed target type and Java metadata is unnecessary.
- When using type headers, use alias mapping and allowlists.
- Restrict `trusted.packages`; never use `*` in production.
- Never enable broad Jackson default typing for untrusted payloads.
- Validate DTOs and business rules after deserialization.
- Enforce payload size/depth limits and keep parser libraries updated.

**Error handling:**

- Use `ErrorHandlingDeserializer` when the error handler must process errors occurring during poll.
- Separate permanent deserialization/validation errors from transient downstream failures.
- Configure DLT serializers to preserve raw `byte[]` as well as deserialized objects.
- Ensure DLT publishing succeeds before treating a record as recovered.
- Preserve original topic, partition, offset, event ID, and necessary exception metadata.
- Never log sensitive payloads or headers.

**Testing and operations:**

- Test valid, malformed, unknown-type, missing-field, and oversized payloads.
- Test old/new records across schema/type evolution.
- Verify DLT raw bytes and offset commit behavior.
- Monitor deserialization errors, conversion errors, validation failures, and DLT rates.
- Verify configuration against your exact Spring Boot/Spring Kafka/Jackson versions.

## 21. Key Takeaways

Kafka `Serializer`/`Deserializer` converts keys/values between Java objects and bytes at the Kafka client boundary. Spring `RecordMessageConverter` converts between Kafka records and Spring `Message<?>`/listener payloads. Use `JsonDeserializer` when you want the client to parse JSON into DTOs; use a JSON message converter when the consumer receives `String`/`byte[]` and you want Spring conversion to handle parsing. Never configure two layers to parse the same payload.

Type headers and trusted packages must be restricted because producers are not always trusted metadata sources. For single-event topics, use a fixed target type and consider disabling type headers; for multi-event topics, use aliases/allowlists or explicit envelopes/schemas. `ErrorHandlingDeserializer` brings poll-time errors into Spring Kafka's error-handling pipeline; DLTs must preserve raw bytes and source metadata. Finally, successful deserialization does not mean an event is valid: always validate schemas, fields, and business invariants before executing side effects.
