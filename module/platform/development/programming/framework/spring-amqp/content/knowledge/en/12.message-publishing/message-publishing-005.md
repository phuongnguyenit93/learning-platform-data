# GzipPostProcessor and Decompressing by Content Encoding When Appropriate

In a **Spring AMQP application connected to RabbitMQ**, `RabbitTemplate` can send events as JSON, plain text, or raw bytes. For large payloads, compressing the body before publishing reduces bytes transferred over the network and data stored in the queue. However, the consumer must know **which messages are compressed, which compression algorithm was used, and when to decompress**. Reading GZIP bytes as ordinary UTF-8/JSON fails conversion; conversely, attempting to decompress an uncompressed message also causes consumer errors.

Spring AMQP provides `GZipPostProcessor` for pre-send compression and `GUnzipPostProcessor` or `DelegatingDecompressingPostProcessor` for receive-side decompression. The exact Java class name is **`GZipPostProcessor`** (with an uppercase `Z`), even though the topic title is often shortened to *GzipPostProcessor*.

This lesson belongs to the **Message Publishing** chapter. The goal is to design a publish → exchange/binding/queue → consume flow with consistent metadata, decompression in the right place, compatibility with `@RabbitListener`, and visibility into publisher confirms, consumer ACKs, retries, dead-lettering, and business transactions.

After this lesson, you will be able to:

- Distinguish `contentType` from `contentEncoding`, and understand how compression affects `byte[] body` and metadata.
- Configure `RabbitTemplate` to use `GZipPostProcessor` for a single send or for the entire template.
- Configure listeners to decompress **before payload conversion**, distinguishing GZIP messages from uncompressed ones.
- Understand the role of the `MessageProperties.SPRING_AUTO_DECOMPRESS` header and the differences between default `GUnzipPostProcessor`, `alwaysDecompress` mode, and `DelegatingDecompressingPostProcessor`.
- Evaluate compatibility, performance, decompressed size limits, data errors, and reliability boundaries.

## 1. Where compression sits in the message publishing pipeline

A RabbitMQ AMQP 0-9-1 message contains a **byte body** and **properties/headers**. Spring converts objects to bytes inside the publisher application; the broker routes the message via exchanges and bindings to queues without needing to parse JSON or decompress content.

```mermaid
flowchart LR
    A["Java object / JSON"] --> CV["MessageConverter<br/>byte[] + properties"]
    CV --> ZIP["GZipPostProcessor<br/>compress body"]
    ZIP --> E["RabbitMQ Exchange"]
    E -->|"binding + routing key"| Q["RabbitMQ Queue"]
    Q --> UNZIP["Receive PostProcessor<br/>select algorithm by encoding"]
    UNZIP --> CNV["Converter / listener<br/>@RabbitListener"]
```

**Correct order:**

1. The publisher converts the object to body bytes using a converter, e.g., UTF-8 JSON.
2. The compressor uses `GZIPOutputStream` to turn the body into GZIP bytes and updates `contentEncoding`.
3. `RabbitTemplate` publishes the compressed body; RabbitMQ stores and routes those bytes like any other message.
4. The consumer receives the message; an appropriate post-processor **checks the encoding and decompresses**.
5. Only then does the converter or listener parse the decompressed data into a String, JSON, or DTO.

Compression/decompression here is **application-level processing**, not a default feature of exchanges or queues. The broker does not automatically decompress a message merely because it carries `contentEncoding=gzip`.

### 1.1. Content type and content encoding are different

| Field | Example | Question answered |
| --- | --- | --- |
| `contentType` | `application/json`, `text/plain` | After reversing encoding steps, **what data format** do the bytes represent? |
| `contentEncoding` | `gzip`, or a string combining `gzip` with `UTF-8` | **What representation/compression** does the body currently use so the consumer can restore the content? |
| `SPRING_AUTO_DECOMPRESS` | Spring header that the compressor can add | Should Spring's default post-processor auto-decompress according to its rules? |
| Application `headers` | `schemaVersion`, `eventId` | Business metadata; does not replace encoding declarations |

Compressed JSON **still has `contentType` set to JSON**, yet the physical body on the wire **is no longer a directly readable JSON string**. To parse JSON, the consumer must decompress first.

### 1.2. Before and after compression example

Suppose the publisher creates a message:

```text
body            = {"eventId":"evt-1001","orderId":"ORD-1001", ...}
contentType     = application/json
contentEncoding = UTF-8
```

After `GZipPostProcessor`, you may observe:

```text
body            = <binary GZIP>
contentType     = application/json
contentEncoding = gzip, UTF-8    # common representation in newer Spring versions
header          = springAutoDecompress: true  # name/value handled by Spring
```

This is a **semantic illustration**, not a claim that every version writes the exact same metadata string. Spring AMQP changed the encoding string delimiter across versions; verify the actual value via `MessageProperties.getContentEncoding()` in your running version. Do not manually set `gzip, UTF-8` and then send an uncompressed body.

## 2. When should you compress, and when should you not?

GZIP compression usually benefits repetitive text-like payloads such as large JSON documents, exported reports, or batches of records sharing a schema. However, compression consumes CPU, allocates memory, and adds framing headers; for small messages, it can **increase** size and raise latency.

| Scenario | Assessment |
| --- | --- |
| Large JSON with repetitive fields over slow networks or long-lived queues | Can significantly reduce bytes; benchmark it |
| Very small messages, tens or a few hundred bytes | GZIP overhead and CPU cost can outweigh benefits |
| Body is already ZIP/GZIP, compressed media, or random bytes | Re-compressing yields little gain and can enlarge the payload |
| Multi-language consumers or third-party systems | Compress only when all receivers understand the encoding and contract |
| Ultra latency-sensitive processing | Measure CPU, compress/decompress time, and publish/consume throughput first |
| Payloads generated by untrusted sources | Bound **decompressed size** to prevent compression bombs |

There is no rule that "every message must be compressed." A practical approach is **selective compression by payload size, payload type, and consumer capability**, backed by an explicit contract/version.

## 3. How does GZipPostProcessor work?

`GZipPostProcessor` belongs to package:

```java
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;
```

It is a `MessagePostProcessor`: it takes a `Message`, compresses `body` with `GZIPOutputStream`, and updates related metadata. Its API provides these configuration options:

| API | Meaning |
| --- | --- |
| `new GZipPostProcessor()` | GZIP-compresses; by default sets Spring's header flag allowing receive-side auto-decompression |
| `new GZipPostProcessor(false)` | Compresses **without setting Spring's auto-decompress flag**; useful when decompression is explicitly managed by consumer contract |
| `setCopyProperties(true)` | Copies `MessageProperties` before mutating during compression, avoiding mutating the properties held by the original message object |
| `setEncodingDelimiter(...)` | Adjusts the delimiter between content-encoding parts for compatibility with older Spring consumers |
| `setOrder(...)` | Application order when multiple post-processors exist; needed when the pipeline has multiple transformations |

Per Spring AMQP documentation, by default `GZipPostProcessor` **reuses and mutates the original message's `MessageProperties`** for performance; if you retain a reference to the pre-compression message/properties for comparison, retries, or logging, consider `setCopyProperties(true)`.

### 3.1. Compressing a message manually

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;

Message source = MessageBuilder
        .withBody("Order summary report".getBytes(StandardCharsets.UTF_8))
        .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
        .setContentEncoding("UTF-8")
        .setMessageId("evt-1001")
        .build();

GZipPostProcessor gzip = new GZipPostProcessor();
gzip.setCopyProperties(true);

Message compressed = gzip.postProcessMessage(source);

// compressed.getBody() contains GZIP bytes
// compressed.getMessageProperties().getContentEncoding()
// reflects the GZIP layer along with the original encoding (if present).
```

This example **only constructs a compressed `Message` in Java** and does not publish it to RabbitMQ. Reading `compressed.getBody()` directly via `new String(..., UTF_8)` will not recover the original text because those are compressed bytes.

## 4. Integrating compression into RabbitTemplate

There are two distinct extension points: **compressing a single send** or **compressing every publish through a template**.

### 4.1. Compressing a single convertAndSend call

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;

public class ReportPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReportPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendReport(String reportJson) {
        rabbitTemplate.convertAndSend(
                "reports.events",
                "report.generated",
                reportJson,
                new GZipPostProcessor());
    }
}
```

In `convertAndSend(..., MessagePostProcessor)`, Spring converts `reportJson` into a `Message` **first**, then applies the post-processor to compress it. Because the post-processor is passed only on this call, other `convertAndSend` calls are unaffected by this example.

When sending JSON, `reportJson` here is a `String`; the default converter may set `contentType` corresponding to text. If you want the payload to actually carry `contentType=application/json`, use a JSON converter or build a `Message` with explicit properties. **GZIP does not convert text into JSON.**

### 4.2. Compressing all messages published via a template

`RabbitTemplate` provides `setBeforePublishPostProcessors(...)`. The processor runs **after the message is prepared for publishing and right before it is sent to RabbitMQ**.

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GzipPublisherConfiguration {

    @Bean("gzipRabbitTemplate")
    public RabbitTemplate gzipRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);

        GZipPostProcessor gzip = new GZipPostProcessor();
        gzip.setCopyProperties(true);

        template.setBeforePublishPostProcessors(gzip);
        return template;
    }
}
```

A publisher uses this template via its bean name:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate gzipRabbitTemplate;

    public OrderEventPublisher(
            @Qualifier("gzipRabbitTemplate") RabbitTemplate gzipRabbitTemplate) {
        this.gzipRabbitTemplate = gzipRabbitTemplate;
    }

    public void publish(String orderId) {
        gzipRabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                orderId);
    }
}
```

This example lets you use a **dedicated template** for flows that agreed on compression. Publishers using a different template will not automatically compress.

**Watch out for double compression:** if a template already has `GZipPostProcessor` in `beforePublishPostProcessors`, do not also pass a `GZipPostProcessor` on individual `convertAndSend` calls unless you intentionally want two compression layers and the receiver strips both. Double-compressed messages complicate the encoding chain and waste CPU.

### 4.3. Ordering with converter, batching, and publisher confirms

```text
Java object
    -> MessageConverter
    -> convertAndSend MessagePostProcessor (if passed)
    -> batch assembly (if BatchingStrategy is used)
    -> beforePublishPostProcessors (GZip)
    -> AMQP publish
    -> broker receipt / routing / queue
    -> publisher confirm/return (if configured and handled)
```

In `RabbitTemplate`'s batching mechanism, `beforePublishPostProcessors` are applied **after the batch has been assembled into a message and before publishing**, according to Spring AMQP documentation. This differs from compressing each individual message before batching. Do not alter this order when combining batching with custom content encodings without benchmarking and verifying.

Successful compression **is not a publisher confirm**. `RabbitTemplate.convertAndSend(...)` returning does not prove the broker persisted the message or a consumer processed it. Systems need publisher confirms/returns when send-side guarantees are required.

## 5. Decompressing by content encoding on the receiving side

The most error-prone part is that a consumer may receive **both compressed and uncompressed messages**. Decompress only based on **matching metadata and configured decoders**—do not run `GZIPInputStream` on every body.

Spring provides these related options:

| Component | Effect | When to choose |
| --- | --- | --- |
| `GUnzipPostProcessor` | Decompresses GZIP when encoding matches and the auto-decompress/`alwaysDecompress` flag permits | Contract accepts only GZIP or plain |
| `DelegatingDecompressingPostProcessor` | Selects decompression post-processor based on `contentEncoding`; supports `gzip`, `zip`, `deflate` by default | Multiple compression types exist or encoding-driven decompression is needed |
| `RabbitTemplate.setAfterReceivePostProcessors(...)` | Processes **messages received directly by the template** via `receive`/`receiveAndConvert`, etc. | Consumer uses `RabbitTemplate.receive(...)` APIs |
| Listener container `setAfterReceivePostProcessors(...)` | Processes messages **before the listener/converter receives them** | Using `@RabbitListener` / asynchronous consumers |

**Important:** configuring `RabbitTemplate.setAfterReceivePostProcessors(...)` **does not** automatically configure every `@RabbitListener`. Listeners run inside their own containers and require after-receive processors on the **container or listener container factory**.

### 5.1. What does the SPRING_AUTO_DECOMPRESS header mean?

`GZipPostProcessor` adds the `MessageProperties.SPRING_AUTO_DECOMPRESS` marker by default. Per Spring AMQP semantics:

- `new GUnzipPostProcessor()`: decompresses the supported type only when metadata has `SPRING_AUTO_DECOMPRESS` set to `true`.
- `new GUnzipPostProcessor(true)`: can decompress messages with a matching GZIP encoding **even when Spring's flag is absent**, convenient when receiving from external producers.
- `new DelegatingDecompressingPostProcessor()`: includes decoders for `gzip`, `zip`, and `deflate` by default to decompress by encoding, including compatibility with producers that do not set Spring's auto-decompress header.

**`alwaysDecompress=true` does not mean decompressing arbitrary bytes**: the processor still checks that `contentEncoding` belongs to a supported type. Nevertheless, `contentEncoding` supplied by a sender should be treated as untrusted input that may be wrong or spoofed; decompression can throw errors if the body format is invalid.

### 5.2. Configuring @RabbitListener to decompress GZIP

To have the listener receive a decompressed body, create a `SimpleRabbitListenerContainerFactory` configured with `GUnzipPostProcessor(true)`. Choose `true` when the contract allows receiving GZIP from both Spring producers and external producers that do not attach the auto-decompress flag.

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.postprocessor.GUnzipPostProcessor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GzipConsumerConfiguration {

    @Bean("gzipListenerContainerFactory")
    public SimpleRabbitListenerContainerFactory gzipListenerContainerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        GUnzipPostProcessor gunzip = new GUnzipPostProcessor(true);
        gunzip.setMaxDecompressedSize(4L * 1024 * 1024); // 4 MiB limit
        factory.setAfterReceivePostProcessors(gunzip);

        return factory;
    }
}
```

`setMaxDecompressedSize(...)` is available in Spring AMQP versions supporting this API (from compatible 2.4.x releases; check the Javadoc for your exact version). The 4 MiB limit is only an **example**; size it for your maximum permitted message size and pair it with additional controls to protect against tiny compressed payloads expanding massively.

The listener specifies the container factory:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(
            queues = "orders.created",
            containerFactory = "gzipListenerContainerFactory")
    public void onMessage(Message message) {
        // By now afterReceivePostProcessors have had a chance to decompress.
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);
        System.out.println("Received order " + orderId);
    }
}
```

This example shows a **UTF-8 text** flow. In a real application, validate `contentType` and schema before parsing, and ensure business idempotency before the listener completes processing.

### 5.3. When a consumer receives multiple compression algorithms

Use `DelegatingDecompressingPostProcessor` to pick the decoder based on `contentEncoding`:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.postprocessor.DelegatingDecompressingPostProcessor;
import org.springframework.context.annotation.Bean;

@Bean("multiEncodingListenerFactory")
public SimpleRabbitListenerContainerFactory multiEncodingListenerFactory(
        ConnectionFactory connectionFactory) {
    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setAfterReceivePostProcessors(
            new DelegatingDecompressingPostProcessor());

    return factory;
}
```

This is an **alternative** to the GZIP-only factory. Do not register both decoders on the same listener without intentional ordering; **decompressing twice** on a message with only one GZIP layer will fail.

For messages with `contentEncoding` `gzip`, the delegate chooses GZIP decompression; for `zip` or `deflate`, it uses the corresponding decoder. Messages without a supported compression encoding **should not be forced through GZIP decompression**. If your application contract **only allows gzip or plain**, use the factory in Section 5.2 and explicitly reject unsupported encodings rather than accepting extra algorithms.

### 5.4. When receiving messages via RabbitTemplate.receive()

If a synchronous consumer receives directly via `RabbitTemplate` **rather than through `@RabbitListener`**, configure the template itself:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.postprocessor.DelegatingDecompressingPostProcessor;

// Assume template is used for receiving; configure before use.
template.setAfterReceivePostProcessors(
        new DelegatingDecompressingPostProcessor());

// receiveAndConvert then receives the post-processed message;
// the returned Java type depends on the template's MessageConverter.
Object value = template.receiveAndConvert("orders.created");
```

**Do not mix up the two receive paths:** `RabbitTemplate.receive(...)` uses the template's `setAfterReceivePostProcessors`; `@RabbitListener` uses the listener container factory's after-receive processors.

## 6. Content encoding compatibility issues

### 6.1. Delimiter changes across Spring AMQP versions

When a payload already has an initial content encoding (such as `UTF-8`), the compressor needs to represent an additional compression layer. According to Spring AMQP documentation:

- Versions up to **2.2.11** used `:` as the delimiter between components.
- Starting in **2.2.12**, the delimiter became configurable, with the default changing to `, `.
- Decompressors in newer versions understand both forms. If a **producer ≥ 2.3** sends to a **consumer ≤ 2.2.11**, you may need to set `encodingDelimiter=":"` on the compressor until the consumer is upgraded.

Compatibility configuration example:

```java
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;

GZipPostProcessor gzip = new GZipPostProcessor();
gzip.setEncodingDelimiter(":"); // Only when legacy consumers require this format
```

This is a **metadata string compatibility** issue, not two different GZIP algorithms. When deploying services across mismatched versions, test actual round-trips against the exact versions in use.

### 6.2. Cross-language systems and Spring-specific headers

A Spring producer may set `SPRING_AUTO_DECOMPRESS`, but Python/Go/Node.js consumers are under no obligation to understand Spring-internal headers. Cross-service contracts should clearly define:

- `contentType` of the content after decompression;
- `contentEncoding` or compression algorithm convention;
- size limits and schema versions;
- whether **uncompressed** messages are accepted;
- handling policy when an encoding is unsupported.

If a consumer reads raw bytes and sees GZIP encoding, it must **decompress with that language's GZIP library before parsing JSON/text**. Having a Spring producer set an auto-decompress header does not cause an external consumer to change behavior automatically.

### 6.3. Avoid modifying content encoding independently in multiple places

Spring's compressor manages `contentEncoding` so layers can be stripped and previous encodings restored. Do not simultaneously:

1. Manually compress the body using `GZIPOutputStream`.
2. Manually set `contentEncoding=gzip`.
3. Also apply `GZipPostProcessor` in `RabbitTemplate`.

Unless you intentionally apply two compression layers and thoroughly verify them, doing so creates confusing metadata and can cause consumers to under- or over-decompress. **Choose one layer responsible for compression and encoding metadata** per publish path.

## 7. Complete example with exchange, queue, and binding

A learning application can use the following topology to verify the pipeline:

```mermaid
flowchart LR
    P["ReportPublisher"] -->|"RabbitTemplate<br/>GZIP before publish"| E["reports.events<br/>Topic exchange"]
    E -->|"report.generated"| Q["reports.generated<br/>Queue"]
    Q -->|"contentEncoding=gzip"| D["GUnzipPostProcessor<br/>after receive"]
    D --> L["@RabbitListener<br/>report consumer"]
```

Declare the topology with Spring AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ReportTopology {
    public static final String EXCHANGE = "reports.events";
    public static final String QUEUE = "reports.generated";
    public static final String ROUTING_KEY = "report.generated";

    @Bean
    public TopicExchange reportExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE).durable(true).build();
    }

    @Bean
    public Queue reportQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding reportBinding(
            Queue reportQueue,
            TopicExchange reportExchange) {
        return BindingBuilder.bind(reportQueue)
                .to(reportExchange)
                .with(ROUTING_KEY);
    }
}
```

If you want to run with the `reports.*` topology, update the exchange/queue/routing key names in the publisher and listener to stay **consistent**. Do not publish to `reports.events` while listening on `orders.created` expecting messages to jump between queues automatically.

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/reports}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
```

The `/reports` vhost must exist and the user must have matching permissions. RabbitMQ stores messages in the bound queue whether the body is compressed or not. With a properly configured `RabbitAdmin`, Spring can declare the exchange, queue, and binding once the connection is established.

**Practice task:** use the `gzipRabbitTemplate` bean from Section 4.2 to send to `ReportTopology.EXCHANGE` / `ReportTopology.ROUTING_KEY` and the listener factory from Section 5.2 to receive from `ReportTopology.QUEUE`. Inspect the data via `Message` to verify the decompressed text before switching to a String converter too early.

## 8. Verifying compression/decompression without RabbitMQ

Before running an end-to-end test, you can test the round-trip directly in a unit test using the post-processors. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.support.postprocessor.GUnzipPostProcessor;
import org.springframework.amqp.support.postprocessor.GZipPostProcessor;

class GzipMessageTest {

    @Test
    void compressionRoundTripKeepsBody() {
        byte[] originalBytes = """
                {"eventId":"evt-1","orderId":"ORD-1001"}
                """.getBytes(StandardCharsets.UTF_8);

        Message source = MessageBuilder.withBody(originalBytes)
                .setContentType(MessageProperties.CONTENT_TYPE_JSON)
                .setContentEncoding("UTF-8")
                .build();

        GZipPostProcessor gzip = new GZipPostProcessor();
        gzip.setCopyProperties(true);

        Message compressed = gzip.postProcessMessage(source);

        assertNotSame(source, compressed);
        assertEquals("UTF-8",
                source.getMessageProperties().getContentEncoding());

        // true: reads by content encoding even without relying on the Spring flag.
        GUnzipPostProcessor unzip = new GUnzipPostProcessor(true);
        Message decompressed = unzip.postProcessMessage(compressed);

        assertArrayEquals(originalBytes, decompressed.getBody());
        assertEquals("UTF-8",
                decompressed.getMessageProperties().getContentEncoding());
    }
}
```

This check shows that the **body is restored** and the original encoding is preserved/restored by the API. It does **not** prove the queue will receive the right routing key or that publisher confirms/consumer ACKs will succeed; those require separate integration tests.

### 8.1. Testing an uncompressed message

A consumer supporting both GZIP and plain messages should test:

```java
Message plain = MessageBuilder
        .withBody("ORD-1002".getBytes(StandardCharsets.UTF_8))
        .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
        .setContentEncoding("UTF-8")
        .build();

Message after = new GUnzipPostProcessor(true).postProcessMessage(plain);
// Does not attempt decompression if content encoding is not gzip.
assertArrayEquals(plain.getBody(), after.getBody());
```

This snippet extends the previous test and assumes `assertArrayEquals`, `Message`, `MessageBuilder`, `MessageProperties`, and `StandardCharsets` are imported. If a message claims GZIP in metadata but has a corrupted body, the decoder **must fail** rather than treating it as valid text.

### 8.2. Live test against RabbitMQ

In a test environment:

1. Start RabbitMQ with the configured vhost and create the exchange–binding–queue topology.
2. Use a publisher with `GZipPostProcessor` to send a sufficiently large text/JSON message.
3. Pause the listener and inspect `contentEncoding` and body length using an appropriate inspection tool. GZIP data cannot be read directly as plain text.
4. Enable the listener factory with `GUnzipPostProcessor`/delegate; verify the body is restored accurately, the message is ACKed, and it is removed from the queue.
5. Send an **uncompressed** message with `UTF-8` encoding to confirm mixed-mode support.
6. Test sending a message with mismatched encoding or corrupted GZIP, and observe the error in the **after-receive processor before the `@RabbitListener` method**.
7. Test producer–consumer across different Spring versions and verify the `contentEncoding` delimiter if needed.

To observe the broker:

```bash
rabbitmqctl list_exchanges -p /reports name type
rabbitmqctl list_queues -p /reports name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /reports source_name destination_name routing_key
```

The RabbitMQ Management UI also helps monitor message counts, publish/consume rates, and ACKs. If a listener consumes continuously, `messages_ready=0` right after publishing may simply mean the message was already processed.

## 9. Common errors

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Consumer sees "garbage" bytes, JSON parser fails | Body was compressed, yet listener/converter read it directly; missing after-receive processor | Decompress according to encoding **before conversion** |
| `GZIPInputStream` throws header or EOF error | Uncompressed body marked as gzip, corrupted data, or already decompressed | Verify contract, ensure processor runs once, check message integrity |
| Only `RabbitTemplate.receive()` works while `@RabbitListener` fails | Only configured `RabbitTemplate.setAfterReceivePostProcessors` | Configure on the listener container factory |
| Plain messages mistakenly decompressed | Custom code runs GZIP on all bytes ignoring `contentEncoding` | Use `GUnzipPostProcessor`/delegate by encoding and validate metadata |
| New producer, older Spring consumer fails on encoding | Delimiter mismatch between `, ` and `:` | Check versions; use `setEncodingDelimiter(":")` when genuinely required |
| Original message's content encoding changes unexpectedly after compression | By default compressor may mutate shared mutable properties | Set `setCopyProperties(true)` if keeping the original reference |
| Compressed message does not shrink | Small payload, already compressed, or high-entropy data | Compress selectively; measure compression ratio and CPU |
| Listener repeatedly fails decompression / requeues forever | Malformed message retried without bound | Bound retries, reject without requeue, use DLX/quarantine per contract |
| Memory spike risk during decompression | Small compressed payload expands into a huge one | Cap decompressed size and prefetch/concurrency |
| Publish succeeds yet consumer sees no message | Wrong exchange, binding, routing key, vhost, or queue | Separate routing bugs from compression bugs |
| Message arrives in queue then expires | TTL, policy, or consumer falling behind | Monitor expiration/DLX; compression does not disable TTL rules |

## 10. Security, performance, and reliability

### 10.1. GZIP is not encryption

GZIP compression **provides no content confidentiality**. If messages contain sensitive data, you need TLS, per-vhost/exchange RabbitMQ permissions, secret management, and proper logging policies. Do not dump full decompressed bodies containing personal data into debug logs.

Sender-supplied metadata is also not authentication proof; consumers must validate data types, schemas, and input bounds before executing business logic.

### 10.2. Avoiding decompression bombs

A tiny compressed message can expand into a massive amount of data. Therefore:

- Bound **decompressed size**, not just compressed `body.length`.
- Use `setMaxDecompressedSize(...)` on `GUnzipPostProcessor` when supported by your Spring AMQP version and set an appropriate cap.
- Bound prefetch/concurrency when consumers process large messages; monitor CPU/RAM and parse durations.
- Validate schemas, collection sizes, and string lengths after decompression; never blindly trust `contentType` or external headers.
- Apply reject/DLQ policies for malformed data instead of retrying infinitely.

### 10.3. Compression and delivery confirmation are separate concerns

| Mechanism | What does it solve? | What does it NOT guarantee? |
| --- | --- | --- |
| `GZipPostProcessor` | Shrinks body bytes with GZIP and records metadata | That the message reached the broker or was ACKed by a consumer |
| `GUnzipPostProcessor` | Restores body before the consumer | That business logic committed successfully |
| Publisher confirm | Broker reports publish handling status at the broker | That all consumers finished processing |
| Publisher return | Mandatory message could not be routed to any queue | That every expected queue exists |
| Consumer ACK | Delivery was confirmed per consumer/container logic | That no duplicate processing risk exists from other publish attempts |
| Retry + DLX | Handles transient failures or routes errors to a managed path | End-to-end exactly-once |
| AMQP transaction | Transaction boundary of an AMQP channel | Atomic commit with external databases outside RabbitMQ |

If a publisher retries due to an ambiguous confirm result or a consumer disconnects before ACKing, the same event can appear again. Thus, a **stable event ID and idempotency** remain essential even when the body is compressed accurately.

### 10.4. Which metrics should you monitor?

On the producer, track **pre-/post-compression sizes**, compression ratio, CPU, compression duration, publish counts, confirms/returns, and errors. On the consumer, track decompression duration, decompressed sizes, encoding errors, parse failure rates, business latency, and DLQ counts. On RabbitMQ, track queue depth, ready/unacked counts, publish/ack rates, and memory/disk alarms.

Measure real quality across the **entire pipeline**, not just the byte size of one sample body. Higher compression levels can shrink network/disk usage while spiking CPU enough to lower overall throughput.

## 11. Pre-deployment checklist

- [ ] Identify which services compress and which decompress; do not assume every consumer supports GZIP.
- [ ] Set `contentType` for the **post-decompression** data and `contentEncoding` for the actual encoding layers.
- [ ] Choose either per-send `convertAndSend(..., MessagePostProcessor)` or template-wide `setBeforePublishPostProcessors`, avoiding double compression.
- [ ] For `@RabbitListener`, configure after-receive processors on the **container factory**, not just `RabbitTemplate`.
- [ ] Use `GUnzipPostProcessor` if only gzip is supported, or a controlled delegate if multiple algorithms are needed.
- [ ] Decide whether to accept producers that omit `SPRING_AUTO_DECOMPRESS`; understand the difference of `alwaysDecompress`.
- [ ] Test **compressed messages, uncompressed messages, wrong encodings, corrupted bodies, and oversized decompressed payloads**.
- [ ] Verify content-encoding delimiter compatibility when services run different Spring AMQP versions.
- [ ] Cap decompressed size, prefetch/concurrency, and CPU/RAM resources.
- [ ] When retaining the original message, consider `GZipPostProcessor.setCopyProperties(true)`.
- [ ] Design publisher confirms/returns, consumer ACKs, retries, DLX, event IDs, and idempotency independently of compression.
- [ ] Measure compression ratios, processing time, and post-deploy error metrics before enabling compression across all traffic.

**Key takeaway:** `GZipPostProcessor` compresses the **body** before RabbitMQ receives the message; `contentEncoding` describes the compression so the consumer knows how to restore the data. The receiving side should decompress only when algorithm and metadata match, doing so **before String/JSON/DTO conversion**. Combining proper compression configuration with publisher confirms, ACKs, retry/dead-lettering, idempotency, and observability builds a reliable asynchronous Spring AMQP pipeline.

### Official references

- [Spring AMQP — Modifying Messages: Compression and More](https://docs.spring.io/spring-amqp/reference/amqp/post-processing.html)
- [Spring AMQP API — GZipPostProcessor](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/postprocessor/GZipPostProcessor.html)
- [Spring AMQP API — GUnzipPostProcessor](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/postprocessor/GUnzipPostProcessor.html)
- [Spring AMQP API — DelegatingDecompressingPostProcessor](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/postprocessor/DelegatingDecompressingPostProcessor.html)
- [Spring AMQP API — AbstractDecompressingPostProcessor](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/support/postprocessor/AbstractDecompressingPostProcessor.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
