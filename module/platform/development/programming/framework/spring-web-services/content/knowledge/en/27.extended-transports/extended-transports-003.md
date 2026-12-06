# BytesMessage, TextMessage, and Bidirectional Compatibility Requirements

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, SOAP can travel over JMS instead of HTTP. Spring Web Services (Spring-WS) provides `JmsMessageSender` to convert a `WebServiceMessage` into a JMS Message, send it via a Queue/Topic, and receive a response if configured. Two common JMS message types are `BytesMessage` and `TextMessage`. They differ in semantics, read/write APIs, and limitations; producer and consumer must agree on message type, encoding, and request-reply behavior.

After this lesson, you will be able to distinguish both message types, configure Spring-WS JMS URIs, understand server response types, choose between `BytesMessage` and `TextMessage`, verify Unicode/MTOM handling, design correlation/`replyTo`, control TTL/redelivery, and test cross-party provider compatibility.

## 1. JMS Transport in Spring-WS

Spring-WS uses the `WebServiceMessage` abstraction for SOAP messages regardless of transport. `JmsMessageSender` converts this message into a JMS Message, sends it to a destination, and waits for a response if configured for request-reply. On the server side, `JmsMessageReceiver` receives the JMS message, hands it off to `WebServiceMessageReceiver`/`MessageDispatcher`, and invokes the endpoint.

```mermaid
flowchart LR
  A["SOAP client"] --> B["WebServiceTemplate"]
  B --> C["JmsMessageSender"]
  C --> D["BytesMessage or TextMessage"]
  D --> E["JMS Queue / Broker"]
  E --> F["JmsMessageReceiver"]
  F --> G["MessageDispatcher / Endpoint"]
  G --> H["JMS response"]
  H --> E
  E --> C
  C --> B
```

The JMS message type is a transport wrapper around the SOAP payload. It does not change the SOAP Envelope, SOAP 1.1/1.2, WSDL binding, or JAXB contract.

## 2. How Do `BytesMessage` and `TextMessage` Differ?

| Characteristic | `BytesMessage` | `TextMessage` |
| --- | --- | --- |
| Body | Byte sequence | `String` value |
| Body API | `writeBytes`/`readBytes`/`reset` | `setText`/`getText` |
| Encoding | Defined by serialization contract | `String` converted across JMS/provider boundary |
| Binary data | Suitable | Not intended for it |
| SOAP XML | Suitable, preserves exact bytes | Usable if both sides agree on encoding |
| MIME/MTOM | Appropriate choice | Does not reliably support attachments/encoding per Spring-WS recommendation |
| Consumer | Must read `BytesMessage` | Must read `TextMessage` |

`BytesMessage` holds raw bytes and does not inherently know whether they are UTF-8 or XML. Both sides must agree on byte serialization, typically UTF-8. `TextMessage` holds a Java/JMS `String`; it is convenient for legacy consumers reading text, but does not accurately represent serialized MIME packages or binary attachments.

## 3. Why Does Spring-WS Use `BytesMessage` by Default?

`JmsMessageSender` sends `BytesMessage` by default. You can override this to `TextMessage` using the URI parameter `messageType=TEXT_MESSAGE`. Spring-WS documentation recommends `BytesMessage` because `TextMessage` does not reliably support attachments and character encodings. It is the better choice for SOAP with MIME attachments/MTOM and when strict encoding control is needed.

Example JMS URIs:

```text
jms:OrdersRequestQueue
jms:OrdersRequestQueue?messageType=TEXT_MESSAGE
jms:OrdersRequestQueue?priority=5&deliveryMode=PERSISTENT
jms:OrdersRequestQueue?replyToName=OrdersReplyQueue
```

`BINARY_MESSAGE` is the sender's default; `TEXT_MESSAGE` selects text mode. This parameter selects the JMS Message type, not SOAP 1.1/1.2.

## 4. When to Use `BytesMessage`?

Prefer `BytesMessage` when:
- Serialized SOAP XML must be preserved in a specific encoding.
- The SOAP message carries MIME attachments, SwA, or MTOM/XOP.
- Producer and consumer run on heterogeneous runtimes.
- Implicit `String` conversion must be avoided.
- The payload contains binary content or serialized MIME packages.
- Explicit control over bytes, size limits, and parser behavior is desired.

`BytesMessage` does not make systems compatible automatically. You must still align on encoding, XML declaration, SOAP version, message factory, attachment handling, maximum message size, and provider behavior. When a custom consumer reads the body, manage the cursor/`reset` and enforce size limits; never allocate unbounded buffers based on unvalidated lengths.

## 5. When to Use `TextMessage`?

`TextMessage` may be necessary when a legacy system only reads JMS `TextMessage` or an integration component accepts only XML strings. Choose it only when:
- Both producer and consumer support `TextMessage`.
- No attachments/MTOM or binary MIME packages are needed.
- Encoding/Unicode conversion has been tested on the real provider.
- The same payload is not repeatedly encoded/decoded.
- Rules for BOM, XML declaration, and line endings are defined.
- The consumer does not hard-cast to `BytesMessage`.

Do not pick `TextMessage` solely because a SOAP payload is XML text. An XML document still has an encoding and may accompany MIME attachments; a `String` representation does not replace full transport semantics.

## 6. Configuring `JmsMessageSender` on the Client

Example Spring configuration, assuming `ConnectionFactory` and JAXB marshaller are already configured:

```java
@Configuration
class SoapJmsClientConfiguration {

    @Bean
    JmsMessageSender jmsMessageSender(
            ConnectionFactory connectionFactory) {
        JmsMessageSender sender = new JmsMessageSender();
        sender.setConnectionFactory(connectionFactory);
        return sender;
    }

    @Bean
    WebServiceTemplate ordersTemplate(
            SaajSoapMessageFactory messageFactory,
            Jaxb2Marshaller marshaller,
            JmsMessageSender sender) {
        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(sender);
        template.setDefaultUri("jms:OrdersRequestQueue");
        return template;
    }
}
```

This is a skeleton: imports, JAXB context, and `ConnectionFactory` must come from the project. For `TextMessage`, the URI can be `jms:OrdersRequestQueue?messageType=TEXT_MESSAGE`. Check API namespaces and dependency versions: Spring-WS 4.x belongs to the Jakarta ecosystem; never mix `javax.jms` and `jakarta.jms` arbitrarily.

## 7. Server-Side Response Type and Bidirectional Compatibility

`JmsReceiverConnection` creates a response of the same type as the request the server received:
- `BytesMessage` request → `BytesMessage` response.
- `TextMessage` request → `TextMessage` response.

This creates an end-to-end constraint. If a client sends a `BytesMessage`, the client receiver must be able to read a `BytesMessage` response. A legacy client that only reads `TextMessage` will break if the request/response flow switches to bytes without an adapter.

| Client request | Server receives | Server creates response | Client must read |
| --- | --- | --- | --- |
| `BytesMessage` | `BytesMessage` | `BytesMessage` | `BytesMessage` |
| `TextMessage` | `TextMessage` | `TextMessage` | `TextMessage` |
| `BytesMessage` | `TextMessage`-only listener | Fails to dispatch properly | Incompatible |
| `TextMessage` | `TextMessage` | `TextMessage` | `BytesMessage`-only client will fail |

Never assume the broker automatically converts `BytesMessage` to `TextMessage` or vice versa. JMS providers typically preserve message types; any conversion is a specific integration feature that must be tested.

## 8. `JmsMessageSender` URI Options

A JMS URI follows `jms:<destination>[?param=value&...]`. Common parameters:

| Parameter | Meaning |
| --- | --- |
| `messageType` | `BINARY_MESSAGE` (default) or `TEXT_MESSAGE`. |
| `replyToName` | Named destination for responses; otherwise the sender uses a temporary queue. |
| `deliveryMode` | `PERSISTENT` or `NON_PERSISTENT`. |
| `priority` | JMS priority from 0 to 9. |
| `timeToLive` | Message age on the broker, in milliseconds. |

Examples:

```text
jms:OrdersRequestQueue?deliveryMode=PERSISTENT&priority=4
jms:OrdersRequestQueue?replyToName=OrdersReplyQueue&timeToLive=30000
jms:LegacyOrdersQueue?messageType=TEXT_MESSAGE
```

Cross-check parameters against the Javadoc for your exact version. `timeToLive` is not the client's synchronous wait timeout: TTL controls message expiration at the broker; reply timeout is a separate mechanism.

## 9. Request-Reply, `replyTo`, and Correlation

A JMS request-reply flow requires:
- A request destination.
- `JMSReplyTo` or a temporary reply queue.
- `JMSCorrelationID` to match responses with requests.
- A response wait timeout.
- Policies for handling late or duplicate replies.
- Acknowledgement and transaction boundaries.

If multiple clients share a reply queue, correlation IDs and selectors/listeners must ensure each client receives only its own response. Temporary queues require broker permission and must live long enough.

```mermaid
sequenceDiagram
 participant C as SOAP client
 participant Q as Request Queue
 participant S as JMS SOAP listener
 participant R as Reply Queue
 C->>Q: Request + correlation
 Q->>S: BytesMessage or TextMessage
 S->>S: Dispatch SOAP endpoint
 S->>R: Response, same message type
 R->>C: Matching reply
 C->>C: Parse SOAP response/Fault
```

A correlation ID is not a business idempotency key. Correlation pairs replies with requests; idempotency protects business side effects on retries/redelivery.

## 10. Character Encoding and Unicode

### 10.1. `BytesMessage`

With `BytesMessage`, the producer serializes SOAP XML using an agreed encoding, usually UTF-8. The XML declaration must match the byte stream:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:SubmitOrder xmlns:ord="urn:example:orders:v1">
  <ord:customerName>Nguyễn Ánh</ord:customerName>
</ord:SubmitOrder>
```

If the bytes are UTF-8 while the declaration specifies ISO-8859-1, the consumer may decode them incorrectly. Avoid converting bytes to a `String` with the platform default charset and re-encoding.

### 10.2. `TextMessage`

`TextMessage` stores a `String`. On the Spring-WS server side, the `textMessageEncoding` property sets the encoding used when reading/writing `TextMessage`; the `JmsMessageReceiver` 4.1.4 API documents UTF-8 as the default. For custom consumers/producers, agree on encoding and avoid repeated encode/decode cycles. Never rely on the OS locale as a contract.

### 10.3. Unicode Tests

Test ASCII, accented Vietnamese characters, combining marks, non-BMP characters, XML entity escaping, quotation marks, and large payloads. Compare semantic `String` content after parsing when testing XML content; verify exact bytes when the contract specifies byte encoding.

## 11. XML Declaration, BOM, and Line Endings

Factors that can break legacy parsers:
- Missing XML declaration or mismatched encoding.
- UTF-8 BOM.
- CRLF vs. LF.
- Whitespace before the XML declaration.
- Invalid byte sequences.
- `TextMessage` passing a `String` through a provider with differing behavior.
- Double encoding: UTF-8 bytes decoded with the wrong charset and re-encoded.

Do not strip BOMs or normalize all bytes without knowing consumer behavior. Build fixtures and run them across each provider/message type in your compatibility suite.

## 12. SOAP Attachments and MTOM

Spring-WS prefers `BytesMessage` because `TextMessage` does not reliably support attachments and character encodings. SOAP with Attachments/MTOM can produce a MIME multipart package containing the SOAP part, MIME headers, Content-IDs, and binary parts. `TextMessage` holds only a `String` and cannot accurately represent a full binary MIME package.

When attachments are required:
- Choose `BytesMessage`.
- Verify MIME boundaries, Content-IDs, and XOP references.
- Enforce total size and per-part limits.
- Verify streaming/buffering, temporary storage, and cleanup.
- Verify integrity/signatures per policy.

Never Base64-encode files into a `TextMessage` just to force them over the transport if the contract was not designed that way; payload size increases and semantics/performance change.

## 13. SOAP 1.1/1.2 Is Independent of JMS Type

| Combination | Meaning |
| --- | --- |
| `BytesMessage` + SOAP 1.1 | Bytes contain serialized SOAP 1.1. |
| `BytesMessage` + SOAP 1.2 | Bytes contain serialized SOAP 1.2. |
| `TextMessage` + SOAP 1.1 | `String` contains SOAP 1.1 XML per encoding profile. |
| `TextMessage` + SOAP 1.2 | `String` contains SOAP 1.2 XML per encoding profile. |

The message type does not determine the SOAP version. The server must configure the right message factory and endpoint binding. Never switch the JMS type to fix Envelope namespace or SOAP Fault format errors.

## 14. JMS Headers Differ from SOAP Headers

JMS metadata includes `JMSCorrelationID`, `JMSReplyTo`, expiration, priority, delivery mode, redelivery flag, and application properties. The SOAP Header sits inside the Envelope. The two layers are independent.

- `JMSCorrelationID` pairs request and reply.
- `JMSReplyTo` indicates the reply destination.
- JMS properties can be used for routing/selectors.
- SOAP Headers carry WS-Addressing or business context per WSDL/policy.

Do not treat `JMSCorrelationID` as a WS-Addressing `MessageID` without an explicit mapping. JMS headers are not covered by XML Signatures over the SOAP Body/Header; message-level security must be checked separately.

## 15. Delivery Mode, TTL, and Priority

`PERSISTENT` instructs the broker to persist messages per its durability/provider configuration; `NON_PERSISTENT` has lighter semantics and may lose messages on provider failure. TTL governs expiry; priority offers delivery preference without guaranteeing strict ordering on every broker.

If a request expires or a reply arrives late, the client may time out even though the endpoint processed it. Monitor expired messages, dead-letter queues, late replies, and broker persistence. Set TTL based on business requirements, never substituting response timeout for TTL.

## 16. Transactions, Acknowledgement, and Redelivery

A JMS listener can use transacted sessions or acknowledgement modes per container/provider. When an endpoint fails:
- The message may roll back and redeliver.
- Redelivery count may increment until the message reaches the DLQ.
- A business transaction may commit while the JMS acknowledgement fails, leading to redelivery.
- The reply may be sent before or after transaction commit depending on wiring.

Never assume end-to-end exactly-once semantics. Use a business request ID, a deduplication/inbox table, unique constraints, and transaction design to handle duplicates. A correlation ID does not prevent duplicate business processing.

## 17. Queue and Topic

SOAP request-reply typically suits a Queue because one consumer processes the request and sends one matching response. Topic broadcasts can deliver a request to multiple subscribers, causing multiple executions or replies. If using a Topic, define durable subscriptions, consumer counts, reply semantics, selectors, correlation, and duplicate handling.

Never switch a Queue to a Topic just to increase fan-out without designing request-reply semantics.

## 18. Provider Compatibility

Spring-WS abstractions do not erase broker differences. When choosing ActiveMQ Artemis, ActiveMQ Classic, IBM MQ, or another provider, verify:
- JMS API namespace/version and `ConnectionFactory`.
- Client library/provider versions.
- Destination naming/JNDI/destination resolvers.
- `BytesMessage`/`TextMessage` handling.
- Temporary/named reply queues and permissions.
- Message size/large-message limits.
- TTL, priority, persistence, and expiry.
- Correlation properties and selectors.
- Transactions, acknowledgement, redelivery, and DLQs.
- Charset/Unicode behavior with non-Java consumers.

Never mix client/provider versions or `javax`/`jakarta` APIs unless confirmed by the compatibility matrix. Keep provider-specific tuning in adapters/configuration while keeping the application contract's semantics stable.

## 19. Migrating from `TextMessage` to `BytesMessage`

Changing the JMS message type is a transport contract change; never turn on byte producers while consumers still hard-cast to `TextMessage`.

Migration path:
1. Inventory producers, consumers, listeners, queues, APIs/providers, and versions.
2. Verify server response type behavior relative to request type.
3. Create a new versioned queue/route or an adapter accepting both types.
4. Add metrics distinguishing `BytesMessage` and `TextMessage`.
5. Migrate a subset of producers to `BytesMessage`.
6. Test Unicode, SOAP payloads, Faults, correlation, and attachments.
7. Migrate consumers and monitor redelivery/DLQ/expiry.
8. Retire `TextMessage` once no legacy consumers remain.
9. Keep a rollback route during the migration window.

Never dual-send write operations to the same service without idempotency or a side-effect-free shadow flow.

## 20. Adapter Supporting Both Message Types

A legacy adapter can branch on message class:

```java
Message message = consumer.receive(timeout);

if (message instanceof BytesMessage bytes) {
    bytes.reset();
    // Read bytes with a configured upper size limit.
    processSoapBytes(bytes);
} else if (message instanceof TextMessage text) {
    processSoapText(text.getText());
} else {
    throw new UnsupportedOperationException(
            "Unsupported JMS message type");
}
```

This is pseudocode at the adapter boundary, not a replacement for Spring-WS `JmsMessageReceiver`. When reading a `BytesMessage`, handle length, cursor, end-of-stream, `reset`, `IOException`, and size limits. Never allocate large buffers based on an unvalidated body length. After migration, narrow the adapter down to the finalized message type.

## 21. Compatibility Test Matrix

| ID | Producer | Consumer | Expected behavior |
| --- | --- | --- | --- |
| T01 | UTF-8 Bytes | Spring-WS bytes receiver | SOAP parses successfully. |
| T02 | ASCII Text | Text receiver | Passes per profile. |
| T03 | Vietnamese Text | UTF-8 text receiver | No mojibake. |
| T04 | UTF-8 bytes, wrong XML declaration | Bytes receiver | Encoding error detected. |
| T05 | Text with BOM | Text receiver | Clear, tested behavior. |
| T06 | Bytes + MTOM | MTOM endpoint | Attachment preserved. |
| T07 | Text + MTOM | Consumer | Attachments unsupported; fails clearly. |
| T08 | Bytes request | `JmsReceiverConnection` | Bytes response. |
| T09 | Text request | `JmsReceiverConnection` | Text response. |
| T10 | Bytes producer | Text-only consumer | Compatibility rejection. |
| T11 | Text producer | Bytes-only consumer | Compatibility rejection. |
| T12 | SOAP 1.1 over Bytes | SOAP 1.1 factory | Passes. |
| T13 | SOAP 1.2 over Bytes | SOAP 1.2 factory | Passes. |
| T14 | Wrong SOAP version | Incompatible factory | Protocol failure. |
| T15 | Queue request-reply | ReplyTo/correlation | Matches the right response. |
| T16 | Shared reply queue | Multiple clients | No cross-client reply consumption. |
| T17 | Short TTL | Broker | Observable expiry. |
| T18 | Persistent request | Broker restart test | Behavior matches provider config. |
| T19 | Endpoint exception | Transacted listener | Redelivery/DLQ matches policy. |
| T20 | Late response | Client | Not assigned to a new request. |
| T21 | Unsupported JMS class | Adapter | Controlled rejection. |
| T22 | Oversized `BytesMessage` | Consumer | Enforces size limit without OOM. |
| T23 | Malformed SOAP bytes | `MessageFactory` | Reject/Fault per policy. |
| T24 | SOAP Fault response | Client | Fault resolver maps correctly. |
| T25 | JMS correlation differs from WS-Addressing ID | Mapping layer | Does not treat both IDs as automatically identical. |

## 22. Troubleshooting

| Symptom | Cause | Check |
| --- | --- | --- |
| `ClassCastException` in listener | Consumer hard-casts `TextMessage`/`BytesMessage`. | Actual JMS class and listener code. |
| Client times out with no reply | Wrong `ReplyTo`/correlation or listener did not reply. | `JMSReplyTo`, `JMSCorrelationID`, and queue metrics. |
| `BytesMessage` arrives but XML parse fails | Wrong encoding/declaration or cursor/reset error. | Bytes/charset/read logic. |
| `TextMessage` mojibake | Inconsistent encoding/provider conversion. | `textMessageEncoding` and UTF-8. |
| MTOM fails | Using `TextMessage` or lost MIME parts. | `BytesMessage`/Content-ID/boundaries. |
| Response has unexpected type | Server response matches request type. | `JmsReceiverConnection` behavior. |
| Temporary queue rejected | Broker policy disallows temporary destinations. | ACLs or named reply queue. |
| Reply delivered to wrong client | Shared reply queue missing correlation filtering. | Selectors/listeners. |
| Message expires | Short TTL or broker delay. | `JMSExpiration`/expiry queue. |
| Duplicate business transaction | Redelivery/timeout without idempotency. | Business request ID/deduplication. |
| Unicode errors | Charset policy/provider mismatch. | Test non-ASCII characters on a real broker. |
| SOAP 1.2 parsing error | Factory/binding configured for SOAP 1.1 only. | `SoapVersion`/WSDL binding. |

## 23. Exercises and Answers

1. **What does `JmsMessageSender` send by default?** `BytesMessage` (`BINARY_MESSAGE`).
2. **How do you select `TextMessage`?** Use `messageType=TEXT_MESSAGE` in the JMS URI.
3. **Why is `BytesMessage` preferred?** `TextMessage` does not reliably support attachments and character encodings.
4. **Can `TextMessage` carry SOAP XML?** Yes, if both sides agree on text/encoding and no attachments are present.
5. **Does `BytesMessage` inherently know it is UTF-8?** No; encoding belongs to the serialization contract.
6. **What will a server receiving a `BytesMessage` return?** `JmsReceiverConnection` creates a `BytesMessage` response.
7. **What happens when a Text producer meets a bytes-only consumer?** Incompatible without an adapter.
8. **Can `TextMessage` use MTOM?** Not recommended; use `BytesMessage`.
9. **Does SOAP 1.2 require `BytesMessage`?** No; SOAP version and JMS message type are independent.
10. **Is TTL the response timeout?** No; TTL controls expiration at the broker.
11. **Does a correlation ID prevent duplicates?** No; idempotency/business request IDs are required.
12. **What if `replyToName` is omitted?** The sender uses a temporary queue per Javadoc.
13. **Unicode corruption in `TextMessage`?** Check `textMessageEncoding` and provider conversions.
14. **Listener hard-casts `TextMessage`?** `BytesMessage` causes incompatibility; align types or add an adapter.
15. **Can one queue hold both types?** Possibly depending on the broker; consumers must read both or route separately.
16. **Does `PERSISTENT` mean exactly-once?** No; transactions and deduplication are still needed.
17. **Are JMS Headers the same as SOAP Headers?** No; they belong to separate layers.
18. **Can `javax`/`jakarta` JMS be mixed?** Not arbitrarily; APIs and providers must be compatible.

## 24. Deployment Checklist

- [ ] Identify broker/provider and JMS API namespace/version.
- [ ] Agree on `BytesMessage` or `TextMessage` between producer and consumer.
- [ ] Specify `messageType` explicitly in JMS URIs and partner contracts.
- [ ] If using `TextMessage`, confirm no attachments/MTOM and test Unicode.
- [ ] If using `BytesMessage`, agree on charset/XML declaration.
- [ ] Configure `JmsMessageSender` and `JmsMessageReceiver`/Listener for the exact version.
- [ ] Verify response message type matches request type.
- [ ] Design Queue/Topic semantics.
- [ ] Configure `replyTo`, correlation, and response timeouts.
- [ ] Separate correlation IDs from idempotency keys.
- [ ] Test TTL, `deliveryMode`, priority, and expiry.
- [ ] Test transactions, ack, redelivery, and DLQ.
- [ ] Test UTF-8, BOM, line endings, and invalid bytes.
- [ ] Test SOAP 1.1/1.2 independently of JMS type.
- [ ] Test MTOM/attachments using `BytesMessage`.
- [ ] Bound message size, memory, and temporary storage.
- [ ] Run interoperability tests on the target provider/broker.
- [ ] Never log raw SOAP payloads/tokens/PII.
- [ ] Prepare a `TextMessage` → `BytesMessage` migration/rollback plan.
- [ ] Monitor metrics for message class, queue depth, expiry, redelivery, DLQ, and timeouts.

## 25. Official References

1. [Spring-WS 4.1.4 Reference — JMS transport](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `JmsMessageSender`, JMS URIs, and `BytesMessage`/`TextMessage`.
2. [Spring-WS 4.1.4 JmsMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageSender.html) — `messageType`, `replyToName`, `deliveryMode`, `priority`, `timeToLive`.
3. [Spring-WS 4.1.4 JmsReceiverConnection API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsReceiverConnection.html) — response type matching request type.
4. [Spring-WS 4.1.4 JmsMessageReceiver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageReceiver.html) — `BytesMessage`/`TextMessage` and `textMessageEncoding`.
5. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/) — message types, headers, delivery, and transactions.
6. [Jakarta Messaging 3.1 API](https://jakarta.ee/specifications/messaging/3.1/apidocs/) — `BytesMessage`/`TextMessage`.
7. [ActiveMQ Artemis Documentation](https://activemq.apache.org/components/artemis/documentation/latest/) — broker/client, queues, and message configuration.
8. [ActiveMQ Classic Documentation](https://activemq.apache.org/components/classic/documentation/) — provider-specific compatibility.
9. [W3C SOAP 1.1](https://www.w3.org/TR/SOAP/) and [SOAP 1.2](https://www.w3.org/TR/soap12-part1/) — Envelope/Fault independent of JMS.
10. [W3C XML 1.0](https://www.w3.org/TR/xml/) — XML declaration/encoding.
11. [RFC 3629 UTF-8](https://www.rfc-editor.org/rfc/rfc3629.html) — UTF-8 encoding.
12. [OASIS WS-Security](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html) — SOAP message security; JMS headers are separate metadata.

**Example scope:** This lesson targets Spring-WS 4.1.4, Jakarta Messaging, and Java 17+. Snippets are skeletons requiring a `ConnectionFactory`, broker, JAXB types, and matching provider versions. STEP 4 does not run Maven/Gradle/JMS broker tests. Verify `JmsMessageSender`/`JmsReceiverConnection` Javadoc, API namespaces, and provider compatibility matrices before applying; never assume the broker automatically converts between `BytesMessage` and `TextMessage`.

## Summary

**`BytesMessage` and `TextMessage` are not unconditionally interchangeable.** Spring-WS `JmsMessageSender` sends `BytesMessage` by default, allows selecting `TextMessage` via `messageType=TEXT_MESSAGE`, and recommends `BytesMessage` because attachments and character encodings are supported more reliably. On the server side, `JmsReceiverConnection` creates a response matching the received message type; producer and consumer must agree on the message type or use a controlled adapter.

End-to-end compatibility also depends on encoding, SOAP version, WSDL/XSD, `replyTo`/correlation, TTL, transactions, redelivery, providers, and listeners. Prefer `BytesMessage` for SOAP transport; use `TextMessage` only when legacy contracts require it and Unicode/no-attachment behavior is thoroughly tested. Roll out incrementally, monitor message types, and safeguard idempotency during transitions so SOAP over JMS integrates reliably across platforms and brokers.

