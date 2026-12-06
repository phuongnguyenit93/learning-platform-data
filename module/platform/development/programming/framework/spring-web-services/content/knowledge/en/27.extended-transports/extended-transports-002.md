# Sending and Receiving SOAP over JMS and Configuring the Message Listener

## 1. When Should SOAP Be Transported over JMS?

**Spring Web Services (Spring-WS)** builds SOAP services using a **contract-first** approach: XSD describes data structures, WSDL describes messages/operations/bindings, and endpoints execute business logic. SOAP is commonly transmitted over HTTP, but enterprise systems sometimes need a message broker to decouple send and processing times, absorb traffic bursts, route by queue, and integrate with systems already built on Java Message Service (JMS).

**SOAP over JMS** keeps the SOAP Envelope and XML contract unchanged while carrying the SOAP message over a JMS Destination instead of an HTTP endpoint. In Spring-WS, the client typically uses **`JmsMessageSender`** together with `WebServiceTemplate`; the server uses **`WebServiceMessageListener`** to receive a JMS Message, convert it into a SOAP message, and hand it off to `MessageDispatcher` and endpoint mappings for processing.

This lesson uses an `OrderService` example with a `SubmitOrder` operation defined by XSD/WSDL. The client sends a SOAP request to the `orders.request.v1` queue; the consumer receives the message, routes it to the endpoint based on the XML payload, and processes the order. For request/response, the result is sent to a reply destination; for one-way messaging, the broker can hold the message until the consumer is ready to process it.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the SOAP-over-JMS architecture and how it differs from SOAP over HTTP.
2. Distinguish JMS Queue, Topic, Destination, ConnectionFactory, Connection, Session, Producer, and Consumer.
3. Configure a `WebServiceTemplate` + `JmsMessageSender` client with a JMS URI.
4. Configure a server using `WebServiceMessageListener` + `DefaultMessageListenerContainer`.
5. Understand synchronous request/response, temporary queues, `replyToName`, out-of-band replies, and correlation.
6. Distinguish SOAP action/operation routing from JMS destination/selector routing.
7. Design persistence, acknowledgement, transactions, redelivery, DLQ, and idempotency.
8. Manage timeouts, concurrency, backpressure, delivery guarantees, and ordering.
9. Verify broker security, SOAP WS-Security, payload size limits, and sensitive data protection.
10. Run end-to-end tests against a real broker, handle errors, and operate in production.

**Version note:** Spring-WS 4.x runs on Java 17/Spring Framework 6 and the Jakarta ecosystem; JMS integration must use the Jakarta Messaging API and a compatible provider. Older Spring-WS projects may use `javax.jms`. Never mix both namespaces in the same runtime. The examples focus on Spring-WS 4.x, Spring JMS, and compatible Artemis/ActiveMQ; verify your dependency BOM/provider before compiling.

## 2. The SOAP Envelope Stays the Same; the Transport Changes

In SOAP over HTTP, the client POSTs an Envelope to a URL:

```text
POST https://orders.example.org/soap/orders
Content-Type: text/xml; charset=UTF-8
SOAPAction: "urn:orders:SubmitOrder"

<soap:Envelope>...</soap:Envelope>
```

In SOAP over JMS, the client sends a message body containing SOAP XML/bytes to a destination:

```text
JMS destination: orders.request.v1
JMS message type: BytesMessage
JMS properties:
  SOAPAction = urn:orders:SubmitOrder
  JMSReplyTo = temporary-or-configured-reply-destination
  JMSCorrelationID = request-correlation-id

Body:
  SOAP Envelope bytes
```

The SOAP payload still follows the contract. However, URIs, HTTP status codes, and HTTP headers do not automatically exist in JMS. JMS has its own message headers/properties, so both sides must agree on **how SOAP metadata maps to JMS**.

### 2.1. Architecture Diagram

```mermaid
flowchart LR
    C["SOAP consumer"] --> W["WebServiceTemplate"]
    W --> S["JmsMessageSender"]
    S --> F["JMS ConnectionFactory"]
    F --> Q[("orders.request.v1")]
    Q --> L["DefaultMessageListenerContainer"]
    L --> M["WebServiceMessageListener"]
    M --> D["MessageDispatcher"]
    D --> E["@Endpoint SubmitOrder"]
    E --> A["Application service / DB"]
    E --> R["SOAP response"]
    R --> RP[("Reply destination")]
    RP --> S
    S --> W
    W --> C
```

On the client, `WebServiceTemplate` remains responsible for SOAP marshalling/unmarshalling, callbacks, fault handling, and interceptors. `JmsMessageSender` turns the message into a JMS message and waits for a response in request/response mode. On the server, the listener container pulls the JMS Message and invokes `WebServiceMessageListener`; the listener passes the SOAP message into `MessageDispatcher` to process it via core Spring-WS.

**The broker does not understand XSD/WSDL on its own.** The broker sees destinations, headers/properties, and bytes/text; only the SOAP layer parses the Envelope, QName, SOAPAction, or endpoint mapping.

### 2.2. SOAP over JMS Is Not a New SOAP Protocol

- SOAP 1.1/1.2 Envelopes keep their respective namespaces and structures.
- Request/response XSDs still govern the XML payload.
- WSDL service/port/binding still describe the SOAP service; transport/binding metadata must match the profile agreed upon by both parties.
- Endpoint methods like `@PayloadRoot` still route by payload QName.
- JMS provides delivery, queues/topics, metadata, persistence, and transaction semantics.

Do not assume a SOAP/HTTP WSDL can simply replace its URL with `jms:` and work with any client. SOAP over JMS has separately defined profiles/metadata and exchange rules; interoperability tests with actual consumers/providers are required.

## 3. JMS Concepts You Must Know First

JMS is a Java messaging API. Providers such as ActiveMQ Artemis, ActiveMQ Classic, or IBM MQ implement their own brokers/protocols; application code uses the JMS API and `ConnectionFactory`.

| Component | Meaning | Example |
|---|---|---|
| `ConnectionFactory` | Creates connections to a JMS provider | Artemis ConnectionFactory |
| `Connection` | Connection to the broker | SOAP consumer's connection |
| `Session` | Context for creating/consuming messages and transactions/acknowledgement | JMS Session |
| `Destination` | Target for sending/receiving: Queue or Topic | `orders.request.v1` |
| `MessageProducer` | Sends JMS messages | Producer sending SOAP bytes |
| `MessageConsumer` | Receives JMS messages | Consumer on the request queue |
| `MessageListener` | Callback for asynchronous message handling | `WebServiceMessageListener` |
| `BytesMessage` | Body is a byte stream | SOAP Envelope bytes |
| `TextMessage` | Body is a String | SOAP XML text |
| JMS properties | Key/value metadata | Action, tenant code, schema version |
| `JMSReplyTo` | Reply destination for the message | Temporary queue |
| `JMSCorrelationID` | Pairs request and response | Request ID |

### 3.1. How Do Queue and Topic Differ?

| Destination | Basic semantics | When to use |
|---|---|---|
| **Queue (point-to-point)** | One message is delivered to one competing consumer, per delivery/selector/broker policy | One request needs one worker to process it |
| **Topic (publish/subscribe)** | Messages are distributed to matching subscriptions per durable/non-durable semantics | Broadcasting events to multiple subscribers |

For SOAP request/response, a **queue** is usually easier to manage because competing workers process each request once. A topic does not inherently provide request/response semantics; it requires separate subscription, reply destination, and correlation design. Multiple instances consuming the same queue typically share the load; a message is not broadcast to all instances by default.

### 3.2. JMS Messages Have Headers and Properties

Standard headers can include:

- `JMSMessageID`: Provider-assigned ID.
- `JMSCorrelationID`: Links a message to a request/response or workflow.
- `JMSReplyTo`: Destination where responses are sent.
- `JMSType`: Application-defined message type.
- `JMSExpiration`, `JMSPriority`, `JMSDeliveryMode`: Expiration, priority, and delivery mode.
- `JMSRedelivered`: Indicates the message was redelivered at least once per provider semantics.

**JMS properties** are application-level metadata; they are not SOAP XML elements. Use standardized property names, validate data types, and never let callers arbitrarily control destinations or selectors.

### 3.3. Spring-WS JMS URIs

`JmsMessageSender` accepts URIs in the format:

```text
jms:<destination>[?param-name=value&param-name=value]
```

Parameters documented in the sender's Javadoc:

| Parameter | Meaning |
|---|---|
| `deliveryMode` | `PERSISTENT` or `NON_PERSISTENT` |
| `messageType` | `BINARY_MESSAGE` (default) or `TEXT_MESSAGE` |
| `priority` | JMS message priority (0–9) |
| `replyToName` | Destination to receive the SOAP response |
| `timeToLive` | JMS message lifetime in milliseconds |

Examples:

```text
jms:orders.request.v1
jms:orders.request.v1?deliveryMode=PERSISTENT
jms:orders.request.v1?replyToName=orders.reply.v1
jms:orders.request.v1?priority=5&timeToLive=30000
```

If `replyToName` is omitted, the Spring-WS sender uses a **temporary queue** as the reply destination. Temporary queues require broker support and must be managed according to request/connection lifecycles; in distributed environments or where policies disallow temporary destinations, pre-provisioned static reply queues may be more appropriate.

**Prefer `BytesMessage`** for binary SOAP transport. Spring-WS recommends this type because `TextMessage` does not support attachments and character encodings reliably. If `TextMessage` is used for a legacy system, both parties must agree on charset, BOM, content encoding, and payload limits.

## 4. Request/Response and One-Way over JMS

Two communication patterns are commonly used.

### 4.1. Synchronous Request/Response

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant Q as Request queue
    participant S as SOAP listener/endpoint
    participant R as Reply queue
    C->>Q: SOAP request + JMSReplyTo + Correlation
    Q->>S: Deliver request
    S->>S: Parse SOAP / dispatch endpoint
    S->>R: SOAP response + correlation
    R-->>C: Correlated response
    C-->>C: Unmarshal SOAP response
```

The client thread waits for the response until completion or timeout. Even though the message passes through a queue, the `marshalSendAndReceive` API can still present synchronous semantics to the caller. If the service takes longer than the timeout, the caller may time out **while the server is still processing**.

Some systems use temporary reply queues; others use persistent reply destinations paired with `JMSCorrelationID`. Check actual sender/provider mapping and configure `replyToName` if needed.

### 4.2. One-Way/Asynchronous

```mermaid
sequenceDiagram
    participant C as Producer
    participant Q as orders.request.v1
    participant S as Worker
    participant A as Application
    C->>Q: SOAP request
    Q-->>C: Broker accepts message
    Note over C: Producer can finish early
    Q->>S: Deliver message
    S->>A: Validate and process
    A-->>S: Commit result
    S-->>Q: ACK per transaction/ack policy
```

The producer receives send/commit confirmation according to the JMS configuration, but that **does not mean business processing is complete**. If processing status is needed, design a status lookup operation or a separate event/result queue with correlation/business IDs.

### 4.3. Do Not Confuse Types of Acknowledgement

- **Producer send completion:** the sending application finished the send call; durability still depends on persistence/provider/transactions.
- **Broker persistence/commit:** the broker accepted and stored the message per configured guarantees.
- **Consumer acknowledgement/transaction commit:** the broker considers the message processed per ack/transaction mode.
- **Business success:** the application committed the required business changes or outcomes.

These milestones occur at different times. Do not return SOAP success before business commit if the contract requires a synchronous result. Do not ACK a message before persisting data if consistency is required; design an appropriate transaction/outbox pattern.

## 5. A JMS Queue Does Not Replace XSD/WSDL and Endpoint Mapping

Suppose there are two operations:

- `SubmitOrder`: `{https://example.org/orders/v1}SubmitOrderRequest`
- `CancelOrder`: `{https://example.org/orders/v1}CancelOrderRequest`

They can share the queue `orders.request.v1`; endpoint mapping distinguishes them by payload QName. Destinations can also be split by service/priority/tenant, which is a messaging routing decision.

| Routing layer | Routing key | Handled by |
|---|---|---|
| Broker destination | Queue/Topic name | JMS provider |
| JMS selector | Message properties/headers | Broker/consumer |
| Spring-WS endpoint mapping | Payload root QName, SOAP Action, or matching mapping | `MessageDispatcher` |
| Business authorization | Principal, tenant, resource permission | Application/domain |

**`SOAPAction` does not automatically turn into a JMS destination.** A JMS property can carry the action if the sender/provider/profile supports mapping it, but endpoint mapping must be configured to read the right metadata; do not rely on an HTTP header that does not exist in JMS.

### 5.1. Contract-First Still Matters

XSD/WSDL must remain stable and independent of Java implementation details. The broker does not check:

- Whether the namespace/QName is right.
- Whether required XML elements are present.
- Whether values satisfy XSD facets.
- Whether the operation is authorized.
- Whether SOAP Fault details match the contract.


## 6. Configuring the SOAP Client with `JmsMessageSender`

The Spring-WS sender uses Spring JMS to send a `WebServiceMessage` as a JMS Message and receive a response if the caller uses request/response. The transport URI uses the `jms:` scheme.

### 6.1. Java Configuration for Client (Spring-WS 4.x)

```java
package org.example.orders.soap.client;

import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.jms.JmsMessageSender;

@Configuration
public class OrdersJmsClientConfiguration {

    @Bean
    public SaajSoapMessageFactory ordersSoapMessageFactory() {
        return new SaajSoapMessageFactory();
    }

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }

    @Bean
    public JmsMessageSender ordersJmsMessageSender(
            ConnectionFactory connectionFactory) {
        JmsMessageSender sender =
            new JmsMessageSender(connectionFactory);
        sender.setReceiveTimeout(15_000L);
        return sender;
    }

    @Bean
    public WebServiceTemplate ordersJmsTemplate(
            SaajSoapMessageFactory soapFactory,
            Jaxb2Marshaller marshaller,
            JmsMessageSender sender) {
        WebServiceTemplate template = new WebServiceTemplate(soapFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(sender);
        template.setDefaultUri(
            "jms:orders.request.v1?deliveryMode=PERSISTENT");
        return template;
    }
}
```

This is a request/response client template. The JMS provider, broker URL, credentials, destination resolver, and connection lifecycle must be configured in the application. `Jaxb2Marshaller` needs the actual JAXB package generated by XJC; the example omits XSD source and generated classes.

### 6.2. Invoking an Operation per Contract

```java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public SubmitOrderResponse submit(SubmitOrderRequest request) {
        return (SubmitOrderResponse) template.marshalSendAndReceive(
            request,
            new SoapActionCallback("urn:orders:SubmitOrder"));
    }
}
```

This example assumes request/response are direct JAXB root objects. If XJC generates `JAXBElement`/`ObjectFactory`, use the appropriate root object from the generated package. `SOAPAction` must match the WSDL/profile and agreed mapping; **it is not an HTTP header automatically carried by the broker**.

### 6.3. Set a Finite Receive Timeout

The Spring-WS 4.x `JmsMessageSender` Javadoc indicates that `setReceiveTimeout(...)` defaults to `-1`, meaning waiting to receive **without a time limit**. Therefore, request/response clients need a finite timeout, such as the 15 seconds shown above. Actual values must be based on SLAs, broker queueing, service latency, and caller deadlines.

Distinguish clearly:

- `timeToLive` in the JMS URI limits the lifetime of the **request message on the broker**.
- `setReceiveTimeout` limits how long the client waits for the **response message**.
- An HTTP caller/API gateway timeout (if any) is a deadline at another layer.
- Reaching the receive timeout does not prove the server has not processed or committed the business operation.

If the client times out after the provider has committed the order, blindly retrying `SubmitOrder` may create duplicate orders. Use a business request ID/idempotency and status lookup to handle uncertain outcomes.

### 6.4. Temporary Reply Queue and Named Reply Queue

- **Temporary reply queue:** Used by Spring-WS when `replyToName` is not configured. Useful for short-lived request/response, but depends on the provider allowing temporary destinations and the client maintaining an appropriate lifecycle.
- **Named reply queue:** `replyToName` specifies a fixed destination, fitting policies that require pre-provisioned destinations.
- **Out-of-band reply:** Decouples request and response into separate flows processed later by a consumer; does not block the initial thread waiting directly for a response.

With a shared named reply queue across multiple callers, **correlation is mandatory by design**. Clients must match the exact response to their request; never grab the first message in the queue as the current caller's result.

## 7. Configuring the Receiver: Listener Container + WebServiceMessageListener

Spring-WS server-side JMS transport uses `WebServiceMessageListener` to integrate with Spring JMS `MessageListenerContainer`. The listener needs a `WebServiceMessageFactory` and a `WebServiceMessageReceiver` (typically `MessageDispatcher`) to parse and dispatch SOAP messages.

### 7.1. Server-Side Processing Model

```mermaid
sequenceDiagram
    participant B as JMS Broker
    participant C as DefaultMessageListenerContainer
    participant L as WebServiceMessageListener
    participant D as MessageDispatcher
    participant E as Endpoint mapping
    participant A as Domain service
    B->>C: Deliver BytesMessage
    C->>L: onMessage
    L->>L: Create SOAP message from JMS body
    L->>D: Receive WebServiceMessage
    D->>E: Resolve payload/action
    E->>A: Invoke endpoint
    A-->>E: Result or exception
    E-->>D: SOAP response/Fault
    D-->>L: Response message
    L-->>B: Reply if request-response path
    C-->>B: ACK/commit by container policy
```

The listener container manages consumption, concurrency, transactions/acknowledgement, and lifecycle. `WebServiceMessageListener` connects the JMS message to the SOAP message factory and Spring-WS receiver. `MessageDispatcher` does not need to know whether the request arrived over HTTP or JMS.

### 7.2. XML Listener Container Configuration

Example Spring XML structure per the Spring-WS reference:

```xml
<beans>
    <bean id="connectionFactory"
          class="org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory">
        <property name="brokerURL" value="tcp://broker.internal:61616"/>
    </bean>

    <bean id="soapMessageFactory"
          class="org.springframework.ws.soap.saaj.SaajSoapMessageFactory"/>

    <bean id="ordersMessageDispatcher"
          class="org.springframework.ws.soap.server.SoapMessageDispatcher">
        <property name="endpointMappings">
            <bean class="org.springframework.ws.server.endpoint.mapping.PayloadRootAnnotationMethodEndpointMapping"/>
        </property>
    </bean>

    <bean id="ordersJmsMessageListener"
          class="org.springframework.ws.transport.jms.WebServiceMessageListener">
        <property name="messageFactory" ref="soapMessageFactory"/>
        <property name="messageReceiver" ref="ordersMessageDispatcher"/>
    </bean>

    <bean id="ordersJmsListenerContainer"
          class="org.springframework.jms.listener.DefaultMessageListenerContainer">
        <property name="connectionFactory" ref="connectionFactory"/>
        <property name="destinationName" value="orders.request.v1"/>
        <property name="messageListener" ref="ordersJmsMessageListener"/>
        <property name="concurrentConsumers" value="3"/>
        <property name="maxConcurrentConsumers" value="8"/>
        <property name="sessionTransacted" value="true"/>
    </bean>
</beans>
```

This is a **configuration skeleton**. Broker URL/credentials must be externalized; never hardcode secrets. Package/class names for the Artemis `ConnectionFactory` depend on version. Endpoint mappings, endpoint adapters, OXM, and interceptors must match your application's Spring-WS setup; do not assume the dispatcher automatically discovers endpoints if the `ApplicationContext` lacks required beans/mappings.

`DefaultMessageListenerContainer` above starts with 3 consumers and can scale up to 8. These numbers are purely illustrative, not production sizing.

### 7.3. Java Configuration for Listener Container

Assuming SOAP factory and `MessageDispatcher` already exist:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.listener.DefaultMessageListenerContainer;
import org.springframework.ws.soap.server.SoapMessageDispatcher;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.jms.WebServiceMessageListener;

@Configuration
public class OrdersJmsServerConfiguration {

    @Bean
    public WebServiceMessageListener ordersJmsListener(
            SaajSoapMessageFactory soapMessageFactory,
            SoapMessageDispatcher messageDispatcher) {
        WebServiceMessageListener listener =
            new WebServiceMessageListener();
        listener.setMessageFactory(soapMessageFactory);
        listener.setMessageReceiver(messageDispatcher);
        return listener;
    }

    @Bean
    public DefaultMessageListenerContainer ordersListenerContainer(
            ConnectionFactory connectionFactory,
            WebServiceMessageListener ordersJmsListener) {
        DefaultMessageListenerContainer container =
            new DefaultMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.setDestinationName("orders.request.v1");
        container.setMessageListener(ordersJmsListener);
        container.setConcurrentConsumers(3);
        container.setMaxConcurrentConsumers(8);
        container.setSessionTransacted(true);
        return container;
    }
}
```

This snippet focuses on listener setup, not complete dispatcher configuration. Endpoint beans, endpoint mappings, and endpoint adapters must reside in the same `ApplicationContext` used by the receiver. Let the Spring lifecycle manage the container; do not repeatedly start/stop it per request.

### 7.4. Endpoints Still Use Familiar Spring-WS Mechanisms

```java
@Endpoint
public class OrdersEndpoint {
    private static final String NS =
        "https://example.org/orders/v1";

    private final OrderApplicationService service;

    public OrdersEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        OrderResult result = service.submit(request);
        return mapResponse(result);
    }
}
```

This is an illustrative endpoint; `SubmitOrderRequest`/`SubmitOrderResponse` are generated from XSD and service/domain types must be implemented. Whether requests arrive over HTTP or JMS, endpoint mapping by payload QName uses the exact same mechanism. Transport-specific details should be handled at the transport/message listener layer instead of embedded in business methods.

## 8. Transactions, Acknowledgement, and Redelivery

JMS provides delivery semantics, but does not automatically turn business logic into an infallible distributed transaction. When a consumer receives a SOAP request, steps may include: broker delivers the JMS message; Spring-WS parses SOAP and dispatches the endpoint; the domain service writes to the database; a SOAP response is generated; the listener finishes and the JMS Session commits/acknowledges.

### 8.1. What Does Session Transaction Mean?

With Spring JMS `DefaultMessageListenerContainer`, enabling `sessionTransacted` places message reception/acknowledgement inside a JMS Session transaction. When the listener completes normally, the transaction commits; when processing fails, rollback can trigger broker redelivery according to its redelivery policy.

However, **a JMS transaction does not automatically encompass a database transaction** in simple local configurations. If the database commits and the process crashes before the JMS ACK commits, the broker can redeliver and run the endpoint again. If JMS commits before the database write succeeds, the business update can be lost. Never claim “exactly once” merely because `sessionTransacted` is enabled.

### 8.2. Local Transaction, XA, and Outbox/Inbox

| Approach | Benefit | Limitation |
|---|---|---|
| JMS local transaction | Atomically acknowledges/rolls back within the JMS Session | Not atomic with DB by default |
| Separate DB transaction | Domain data consistency | Crash can occur between DB commit and JMS ACK |
| XA/JTA transaction | Can coordinate JMS + DB via two-phase commit if provider/resources support it | Complexity, overhead, and recovery concerns |
| Inbox + idempotent handler | Eliminates duplicates by message/business ID | Requires storing unique IDs in the DB |
| Outbox pattern | Commits domain update and event in the same DB transaction | Publisher requires retry/monitoring |

In many integration systems, **at-least-once delivery + idempotent processing** is more practical than claiming exactly-once. If DB–JMS consistency is needed, explicitly choose between XA or outbox/inbox and test crashes/restarts.

### 8.3. Inbox Deduplication Example

```sql
CREATE TABLE processed_soap_messages (
    message_id VARCHAR(100) PRIMARY KEY,
    operation_name VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL
);
```

Business flow:

1. Extract a stable request ID from the business payload or trusted metadata.
2. Within the **same DB transaction** as the order update, insert the ID into the inbox table.
3. If a unique constraint indicates the ID already exists, return the stored result or safely skip per policy.
4. Commit business data and the inbox record together.
5. Then let the listener complete so the JMS transaction commits/acknowledges.
6. If a crash happens before JMS ACK, redelivery hits the inbox record and avoids creating the order again.

Do not use `JMSMessageID` as the sole idempotency key if producer retries can generate a new ID for the same request. Use a stable business request ID unique per partner/tenant/operation.

### 8.4. Redelivery and Dead Letter Queue

A failing message may be redelivered multiple times due to process crashes, JMS rollbacks, unavailable database/downstream services, SOAP parsing errors, or endpoint exceptions.

Configure on the broker/provider:

- Maximum delivery attempts.
- Redelivery delay/backoff.
- Dead Letter Queue (DLQ) after the retry limit.
- Monitoring for message age, delivery count, and queue depth.
- Procedures for root-cause inspection, fixing, and approved DLQ replay.

**Never retry permanently failing messages forever.** XSD-invalid XML, unsupported QNames, or invalid requests should go through proper fault handling instead of tying up worker threads indefinitely.

### 8.5. Does a SOAP Fault Mean JMS Rollback?

No. A SOAP Fault can be **a valid response** from a SOAP service; in request/response, the listener can send the Fault to the reply destination and consider the request processed. An exception causing a JMS listener rollback is a different path. Whether an exception maps to a Fault or a rollback depends on the Spring-WS listener, exception resolvers, message handling, and transaction configuration.

Test separately: intentional business Faults; transient infrastructure failures; malformed messages; and uncertain states after side effects.

## 9. Concurrency, Throughput, and Backpressure

`DefaultMessageListenerContainer` coordinates the number of JMS consumers. A queue with 3 consumers can process 3 requests concurrently; dynamic scaling can grow up to a configured maximum.

| Parameter/concept | Effect | Considerations |
|---|---|---|
| `concurrentConsumers` | Initial consumers | Threads, DB pool, CPU, and partner limits |
| `maxConcurrentConsumers` | Consumer ceiling when dynamically scaling | Must not exceed downstream system capacity |
| Prefetch (provider-specific) | Broker pre-delivers messages | Affects fairness and client-held message count |
| Queue depth | Number of waiting messages | Observe alongside message age |
| Message age | Age of messages | Critical when SLAs have deadlines |
| Processing latency | Endpoint execution time | Worker/timeout sizing |
| Redelivery count | Number of redeliveries | Detects poison messages |

### 9.1. Do Not Increase Concurrency Blindly

Raising listener consumers from 8 to 80 can exhaust database connection pools, flood partners with outbound calls, spike heap memory as each request holds SOAP/JAXB objects, and create contention on order records.

Size capacity around the **smallest bottleneck**: CPU, DB pool, downstream services, broker I/O, or partner quotas. The numbers 3–8 in the examples are illustrative only.

### 9.2. Backpressure and Queue Limits

A durable queue does not mean infinite capacity. Set:

- Broker queue max size/quotas.
- Producer flow control/throttling.
- Application rate limits per tenant/partner.
- Bounded consumer concurrency.
- TTLs for stale messages if the contract permits expiration.
- Alerts when queue depth/message age cross thresholds.
- Payload size and temporary storage quotas.

When the broker rejects due to fullness, the producer must receive a clear send error. Do not simply expand queue capacity; huge backlogs can cause messages to arrive past their business deadlines.

### 9.3. Ordering Is Not Globally Guaranteed Automatically

A queue with a single sequential consumer preserves order more easily, whereas multiple consumers can finish processing out of arrival order. Multiple producers, redelivery, priorities, and failover also affect ordering.

If business logic requires ordering per `orderId`, use broker-supported partitioning/grouping keys, serialize processing within a group, persist sequence/version numbers in business data, and reject out-of-order updates in the domain. Never assume `JMSMessageID` or broker timestamps define business order.

## 10. JMS Selectors and Message Routing

A JMS selector is an expression filtering by message headers/properties, for example:

```sql
serviceVersion = 'v1' AND priorityCode BETWEEN 1 AND 5
```

A consumer receives only messages matching its selector; other messages remain on the destination for other consumers per broker semantics.

### 10.1. Example: Splitting Consumers by Version

```text
orders.request.v1
  consumer-v1: property schemaVersion = '1'

orders.request.v2
  consumer-v2: property schemaVersion = '2'
```

You can separate destinations instead of using complex selectors. Selectors only work when producers send properties with exact expected types and the provider supports the syntax. The SOAP payload must still be validated against the corresponding XSD/version.

### 10.2. Do Not Trust Caller-Supplied Properties

Metadata such as `tenantId`, `priorityCode`, `schemaVersion`, or `replyDestination` can affect routing and resources. Enforce value allowlists, type/length checks, and authorization when affecting tenants/resources; never let callers supply arbitrary JNDI destinations or selectors; never use unverified properties as identity.

If property-based routing affects security, place the data in a trusted security context or sign/verify SOAP claims per policy.

## 11. Securing SOAP over JMS

JMS removes HTTP transport, but **does not remove security requirements**.

| Layer | Controls |
|---|---|
| Broker connectivity | Broker TLS protocol, broker authentication, certificate validation |
| Authorization | ACL permissions to connect/send/consume/browse destinations |
| SOAP message | WS-Security UsernameToken/X.509/SAML, signature/encryption if needed |
| Payload | XML parser hardening, XSD validation, size/depth limits |
| Application | Tenant/resource authorization, idempotency, auditing |
| Operations | Secrets management, DLQ access, log redaction |

### 11.1. Broker TLS and WS-Security Are Different

TLS to the broker protects producer/consumer ↔ broker connections. The broker itself can still read the SOAP message bytes since that is the payload being transported. If the architecture requires that **brokers/intermediaries cannot read SOAP contents**, use WS-Security message-level encryption targeting the appropriate recipient. Single-hop TLS does not replace end-to-end message encryption.

### 11.2. Identity and ACLs

- Each producer/consumer should use a distinct service identity.
- Separate permissions to send to request queues, receive replies, consume DLQs, and browse messages.
- Do not grant service consumers admin/delete privileges across all queues unless necessary.
- Manage broker credentials/certificates via a secret manager.
- Restrict temporary destinations per broker policy.
- With broker mTLS, validate CA/hostname/identity; never configure trust-all.
- Never allow arbitrary properties to dictate destinations the application sends to or receives from.

### 11.3. WS-Security Still Resides Inside the SOAP Envelope

`Wss4jSecurityInterceptor` can verify/sign/encrypt SOAP messages when the SOAP layer processes them; JMS merely carries the bytes. Ensure the security interceptor is registered in the right pipeline, validation runs before domain operations, signatures cover Body/headers per profile, and replay policies work even when messages sit in a queue for a long time.

**Key point:** a JMS message might wait in a queue for several minutes while a SOAP `wsu:Timestamp` has a shorter validity window. When the consumer receives it, the validator could reject the expired timestamp. Align TTLs, queue latency, and security freshness windows; never disable timestamp validation just to let old messages pass.

## 12. Correlation, Reply Routing, and Out-of-Band Replies

Request/response over JMS must pair each response with its original request. JMS provides `JMSCorrelationID` and `JMSReplyTo`; the Spring-WS sender can use a temporary destination or a fixed reply destination depending on the URI/provider.

### 12.1. Correlation Model

```mermaid
sequenceDiagram
    participant C as Client
    participant Q as Request queue
    participant S as SOAP service
    participant R as Reply queue
    C->>Q: Request (JMSReplyTo=R, request-id)
    Q->>S: Request
    S->>S: Dispatch + process
    S->>R: Response (correlation-id)
    R-->>C: Matching response
```

Multiple conventions exist for request-response matching: a provider may copy the request's `JMSMessageID` into the response's correlation ID, or the application/profile may use a business request ID. Verify actual sender/listener behavior and agree with partners. Never assume every broker sets response correlation by the same rule.

### 12.2. Using a Shared Reply Queue

If multiple client instances listen on a shared reply queue, secure correlation is required:

- Correlation IDs must remain unique long enough while messages are valid.
- Consumers filter by correlation (selectors or sender-managed correlation).
- One response must never be consumed accidentally by another client instance.
- Include timeouts, metadata cleanup, and handling for late responses.
- Never use predictable or caller-spoofable message IDs for authorization.

Temporary queues often reduce reply contention since destinations are scoped to the request/client lifecycle. Named reply queues simplify ACL provisioning and broker observability, but require clear correlation/demultiplexing.

### 12.3. Out-of-Band Replies

The Spring-WS reference also describes out-of-band JMS replies. This is useful when a consumer sends a request and processes the response later in a separate message flow:

1. The request includes an agreed business request ID/correlation ID.
2. The provider processes it and sends the result to an agreed reply destination.
3. An independent component consumes the reply and updates state.
4. The caller queries the result or receives notification over another channel.

This is an **asynchronous workflow**, not the semantics of a simple blocking request/response call. When needed, split it into a separate API/application service so callers do not mistake “enqueued” for “order created”.

## 13. SOAP Faults and JMS Errors Must Be Distinguished

| Error type | Example | Handling |
|---|---|---|
| SOAP Client/Sender Fault | Wrong QName/syntax, invalid data | Fault per contract; usually do not retry |
| SOAP Server/Receiver Fault | Domain service temporarily unavailable | Retry depending on business rules, idempotency, and policy |
| JMS transport failure | Broker unavailable, missing destination, send rejected | Transport exception, bounded retries |
| Receive timeout | Broker delivers no response before deadline | Processing state may be unknown |
| Serialization failure | Cannot build JMS payload from SOAP message | Fix JAXB/message factory/contract |
| Listener failure | Consumer exception, JMS rollback | Redelivery/backoff/DLQ |
| Poison message | Payload consistently causes consumer failure | Quarantine/DLQ and analyze |
| Authorization failure | Invalid broker ACL or SOAP identity | Reject, do not retry blindly |

### 13.1. A SOAP Fault Can Be a Valid Message Response

In request/response, a SOAP Fault can be sent to the reply destination as a SOAP response. The client SOAP layer must parse the Fault and distinguish it from JMS receive/send errors. Not every Fault should trigger broker redelivery.

Conversely, if the listener throws an exception causing a JMS transaction rollback, the broker may redeliver the message; prevent permanent errors from creating redelivery loops. Exception resolvers, transaction policies, and DLQs must align.

### 13.2. Timeout Does Not Mean the Request Was Not Processed

The client sends a request, the server receives it and commits to the database, but the reply is delayed or lost. The client hits its receive timeout and does not know the result. This is **outcome unknown**.

How to handle it:

- Use a stable request ID/idempotency key.
- Provide a status lookup operation if the workflow requires it.
- Retry using the same idempotency key; never generate a new business ID.
- Persist processed results on the server to return the same outcome on duplicates.
- Run reconciliation for requests left in an unknown state.

### 13.3. Controlled Error Queue/DLQ Replay

Before replaying a DLQ:

1. Classify whether the error stemmed from payload, contract, credentials, broker, or dependencies.
2. Determine whether the request already caused side effects or committed.
3. Check business idempotency and duplicate status.
4. Fix the root cause before bulk replaying.
5. Replay in throttled batches while watching queue depth and consumer lag.
6. Preserve correlation/request IDs for auditing.
7. Never alter SOAP bytes or message properties in ways that break signatures or the contract.

## 14. Testing JMS Transport with a Real Broker

Mock SOAP endpoints verify XML handling and endpoint mapping, but **do not prove JMS broker delivery, transactions, reply routing, or redelivery**. You need a real test broker (embedded/containerized test broker or integration environment) alongside a Spring JMS listener container.

### 14.1. Test Layers

| Test type | Goal |
|---|---|
| JAXB/SOAP unit test | Marshal/unmarshal XSD payload, namespaces, SOAP Faults |
| Spring-WS endpoint test | Payload QName, endpoint mapping, exception resolvers |
| JMS sender integration | Send `BytesMessage`, destination resolution, reply handling |
| JMS listener integration | `MessageListenerContainer` receives and dispatches SOAP |
| Transaction/redelivery test | Rollback, redelivery count, DLQ |
| Timeout/correlation test | Responses reach the right request; timeouts handle unknown outcomes |
| Broker security test | TLS/authentication/ACL/destination permissions |
| Load test | Queue depth, throughput, concurrency, memory, and backpressure |
| Interoperability test | Cross-stack consumer/provider per SOAP-over-JMS profile |

### 14.2. End-to-End Request/Response Test

1. Start the test broker and provision request/reply queues.
2. Initialize the Spring-WS server with `WebServiceMessageListener` and endpoint mappings.
3. Initialize the client with `WebServiceTemplate`, a SOAP message factory, and `JmsMessageSender`.
4. Send a valid JAXB request to `orders.request.v1`.
5. Verify the server endpoint is invoked once on the happy path.
6. Verify the SOAP response unmarshals per contract and correlation matches.
7. Send an unsupported payload QName; verify the Fault/error path works properly.
8. Stop the consumer to build backlog; verify finite client timeouts.
9. Restart the consumer and verify backlogged messages process per persistence/TTL policy.
10. Send from two callers concurrently; ensure responses never cross.

### 14.3. Transaction and Duplicate Tests

- Intentionally throw an exception before DB commit; verify JMS rollback/redelivery.
- Commit DB, then simulate a crash before JMS ACK; verify redelivery creates the business record only once.
- Send the same business request ID multiple times; verify response/records adhere to idempotency policy.
- Send a poison message; verify maximum attempts and DLQ routing.
- Fix the dependency and replay a DLQ message; verify no duplicate side effects.
- Test that business SOAP Faults do not trigger unintended redelivery loops.

### 14.4. Selector, Ordering, and Concurrency Tests

- Two consumers with different selectors receive only their assigned `schemaVersion`.
- Without selectors: consumers compete on the same queue per broker behavior.
- Send concurrent messages for the same order ID; verify domain invariants/order versions.
- Ramp consumer concurrency from low to target; observe DB pool, CPU, heap, and broker throughput.
- Test broker flow control/queue full conditions and producer backpressure.
- Test restarts/failovers, consumer reconnects, and message redelivery.

### 14.5. SOAP Security over JMS Tests

- Send a SOAP request with a valid WS-Security signature; server validates before domain execution.
- Invalid signatures, untrusted certificates, or expired timestamps must be rejected.
- Hold a request in the queue longer than the timestamp lifetime; verify freshness policies enforce properly without silently disabling security.
- Test broker TLS/ACLs independently of WS-Security.
- If using SOAP attachments/MTOM, verify message type/encoding preserves MIME bytes; `BytesMessage` is preferred by Spring-WS.
- Never log SOAP Security Headers, passwords, tokens, or attachment bytes.

## 15. Observability and Operations

### 15.1. Metrics to Track

| Metric | Meaning |
|---|---|
| Queue depth | Number of waiting messages |
| Oldest message age | Age of the oldest message |
| Enqueue/dequeue rate | Send/receive throughput |
| Consumer count | Active listeners |
| Processing latency | Endpoint processing duration |
| Redelivery count | Number of redeliveries |
| DLQ depth | Messages requiring investigation |
| Send failure | Broker/destination/producer errors |
| Reply timeout | Client missed response deadline |
| SOAP Fault rate | Structured contract/business errors |
| Correlation mismatch | Reply failed to match a request |
| Transaction rollback | Listener/JMS transaction failures |

Do not use raw order IDs or tenant IDs as metric labels if they cause high cardinality or leak data. Use normalized partner/service/operation/version labels.

### 15.2. Logs and Tracing

A safe log entry can include a validated correlation ID, static destination, operation QName, message size, delivery count, elapsed time, and outcome category. Never log full SOAP Envelopes by default if payloads contain PII/credentials. If payload debugging is required, restrict it to test environments with strict masking and retention.

Trace contexts can be propagated through standardized JMS properties if the tracing stack supports it. Never allow caller-supplied trace metadata to act as a trusted security identity.

### 15.3. Operating Brokers and Listeners

- Provision queues/topics, DLQs, and expiry queues prior to release.
- Separate ACLs for producers, consumers, and operators.
- Monitor broker TLS, certificate rotation, and credential rotation.
- Track broker disk usage/persistence journals, paging, and flow control.
- Manage listener container lifecycle, graceful shutdown, and message draining.
- Size worker concurrency to match DB/downstream capacity.
- Maintain dashboards for queue age/depth and DLQ alerts.
- Maintain runbooks for poison messages, retry storms, and broker outages.

## 16. Common Errors and Troubleshooting Table

| Symptom | Possible cause | Where to investigate |
|---|---|---|
| `WebServiceTemplate` does not pick JMS sender | URI lacks `jms:` scheme or sender not configured | `defaultUri`, `supports(uri)`, sender bean |
| Broker never sees requests | Wrong `ConnectionFactory`/broker URL/credentials/destination | Producer exceptions, broker logs, ACLs |
| Request enters queue, server ignores it | Listener container stopped/listening on wrong destination | Container lifecycle, `destinationName`, consumer metrics |
| JAXB error | Mismatched generated classes/`contextPath`/root QName | XSD, `ObjectFactory`, JAXB context |
| SOAP endpoint not mapped | Incorrect namespace/`localPart`/action | `PayloadRoot` mapping, SOAP Body |
| Request/response hangs forever | Default `receiveTimeout` is `-1` | `JmsMessageSender.setReceiveTimeout` |
| Client times out, server still creates order | Receive timeout before business/reply completes | Idempotency, status lookup, reply path |
| Reply reaches wrong caller | Shared reply queue missing correlation | `JMSCorrelationID`/selectors, sender config |
| Message redelivered repeatedly | Exception/rollback or crash | Delivery count, transactions, exception handling |
| DLQ grows rapidly | Poison messages or downstream outage | Error classification, backoff, schema/security |
| Duplicate DB updates | At-least-once delivery with non-idempotent handler | Inbox/unique request ID |
| Queue depth climbs steadily | Producer faster than consumer | Capacity, scaling, rate limits, downstream |
| Out-of-order updates | Multiple consumers, retries/partitions | Sequence/version, grouping |
| SOAP Fault causes redelivery loop | Fault/exception treated as listener failure | Fault resolver and JMS transaction |
| Text/encoding corruption | `TextMessage`, charset/BOM mismatch | Switch to `BytesMessage` if possible |
| Unreadable attachments | `TextMessage` or transport drops binary reliability | `BytesMessage`/MTOM integration test |
| Broker TLS handshake fails | CA/hostname/client cert mismatch | Truststore, SAN, mTLS, broker logs |
| WS-Security timestamp expired | Queue age exceeds token TTL | Queue latency, TTL, Timestamp window |
| Consumer fails to scale | `maxConcurrentConsumers`/consumer limits | Container config/provider settings |
| Shutdown spikes redeliveries | In-flight work not drained | Graceful shutdown, transaction boundaries |

### Investigation Procedure

1. Verify whether the message reached the broker, its destination, and delivery mode.
2. Verify whether the listener container is actively receiving messages.
3. Inspect JMS Message type, correlation, `replyTo`, expiration, and redelivery flags.
4. Separate SOAP parse/validation Faults from JMS transport exceptions.
5. Check DB/JMS transaction boundaries and potential duplicates.
6. Inspect queue age/depth, consumer count, and downstream health.
7. Reproduce using fixtures against a real broker; never arbitrarily edit production payloads.
8. Verify WSDL/XSD, WS-Security, and broker ACLs independently.

## 17. Hands-On SOAP-over-JMS Integration Lab

Build a small application for the `SubmitOrder` operation using contract-first design and a test broker.

### Phase A — Contract and Generated Code

1. Create an XSD with global elements `SubmitOrderRequest` and `SubmitOrderResponse` in namespace `https://example.org/orders/v1`.
2. Create a document/literal WSDL describing the operation and appropriate SOAP binding.
3. Generate JAXB classes with XJC; verify QNames/root objects and package context.
4. Write a Spring-WS endpoint using `@PayloadRoot` and a domain service.
5. Test JAXB marshalling/unmarshalling and SOAP Fault payloads independently.

### Phase B — Broker and Server Listener

6. Run a test broker compatible with the application's JMS API (Jakarta for Spring-WS 4.x stacks).
7. Provision the request queue `orders.request.v1` and reply destination if using named replies.
8. Configure `ConnectionFactory`, SOAP message factory, `MessageDispatcher`, and `WebServiceMessageListener`.
9. Wire the listener into `DefaultMessageListenerContainer`.
10. Enable appropriate session transactions, configure consumer counts, and set up graceful shutdown.
11. Send a test message to confirm the broker delivers it and the endpoint is invoked.
12. Verify SOAP responses/Faults are sent to the right reply destination in the request/response path.

### Phase C — Client

13. Configure `JmsMessageSender` with the same `ConnectionFactory`.
14. Configure `WebServiceTemplate` with JAXB marshaller/unmarshaller and the JMS message sender.
15. Set the JMS URI, delivery mode, and a finite receive timeout.
16. Call `SubmitOrder` via `marshalSendAndReceive` and verify the response.
17. Send two concurrent requests to verify correlation/reply isolation.
18. Test both temporary reply queues and named reply queues per broker policy.

### Phase D — Durability and Error Handling

19. Stop the consumer, enqueue a message, and check persistence/TTL.
20. Restart the consumer and verify the backlog drains properly.
21. Throw an exception before DB commit; verify rollback/redelivery.
22. Commit the DB, then simulate a crash before JMS ACK; verify inbox/idempotency prevents duplicate orders.
23. Send a malformed SOAP request; verify Fault/quarantine/DLQ avoids infinite loops.
24. Simulate a transient downstream outage; observe redelivery delay/backoff.
25. Replay a DLQ message after fixing the root cause; verify the business effect occurs only once.
26. Create queue backlog older than the WS-Security timestamp window; verify freshness policy enforcement.
27. Test queue-full conditions, unavailable broker, and client receive timeouts.

### Phase E — Security and Performance

28. Configure TLS and broker authentication/ACLs.
29. Enable WS-Security signature validation for SOAP requests if required by profile.
30. Send an invalid signature/untrusted certificate; prove the endpoint is not invoked.
31. Test consumer concurrency, queue depth, oldest message age, and DB pool saturation.
32. Test graceful shutdown and broker/consumer failover.
33. Test interoperability from a non-Spring-WS SOAP client/provider if cross-platform partners exist.
34. Document destination provisioning, DLQ replay procedures, and service metrics monitoring.

### Self-Check Questions

1. Which parts of a SOAP contract stay the same in SOAP over JMS, and which transport parts change?
2. Why does the broker not route by XSD QName automatically?
3. How do Queues and Topics differ for multiple consumer instances?
4. Why does Spring-WS prefer JMS `BytesMessage`?
5. How do temporary reply queues differ from named reply queues in lifecycle and operations?
6. How does `JMSCorrelationID` prevent cross-talk between callers' responses?
7. What is noteworthy about `JmsMessageSender`'s default `receiveTimeout`?
8. How does a request's TTL differ from the caller's receive timeout?
9. Does a client timeout prove the server has not committed the order?
10. Why does `sessionTransacted` not automatically create an atomic transaction with the database?
11. How do inbox/outbox patterns handle duplicate/crash windows?
12. Does a SOAP Fault always cause the broker to redeliver the request?
13. Why do poison messages need maximum delivery attempts and a DLQ?
14. When raising listener concurrency, which dependencies can become bottlenecks?
15. What kinds of metadata do JMS selectors filter on?
16. How does TLS to the broker differ from WS-Security message encryption?
17. Why can queue delays cause WS-Security Timestamps to expire?
18. What test proves response correlation works under concurrent callers?
19. When should you use out-of-band replies instead of blocking request/response?
20. Which metrics indicate producer rates are outpacing consumer capacity?

## 18. Definition of Done — Spring-WS SOAP over JMS

A SOAP-over-JMS integration is ready only when:

### Contract and Transport

- [ ] Contract-first XSD/WSDL approved; SOAP version and endpoint namespaces consistent.
- [ ] JMS transport agreed by both parties; no assumptions of automatic SOAP/HTTP client compatibility.
- [ ] Queues/Topics, request/reply destinations, destination resolvers, and ACLs provisioned.
- [ ] JMS API namespace/version matches Spring-WS/Spring Framework/JMS provider; no `javax`/`jakarta` mixing.
- [ ] Client uses `WebServiceTemplate` + `JmsMessageSender` with accurate JMS URIs.
- [ ] Server uses `WebServiceMessageListener` + listener container + `MessageDispatcher` in the right `ApplicationContext`.
- [ ] `BytesMessage`/`TextMessage` choice and encoding agreed; `BytesMessage` preferred for binary/attachments.
- [ ] Request/reply correlation tested with concurrent callers.
- [ ] Finite receive timeout, TTL, and business deadlines designed separately.

### Reliability and Business Correctness

- [ ] JMS persistence/delivery mode, transaction/ack policy, and redelivery defined.
- [ ] Database/JMS consistency uses XA or outbox/inbox per chosen architecture.
- [ ] Business handlers are idempotent with stable request IDs.
- [ ] DLQ, poison-message policy, replay process, and auditing implemented.
- [ ] Timeouts treated as outcome unknown whenever the server might have committed.
- [ ] Queue limits, backpressure, rate limits, and consumer concurrency bounded.
- [ ] Ordering requirements enforced at broker/domain level; no assumption of global order.
- [ ] SOAP Faults, transport exceptions, and JMS rollbacks distinguished.

### Security, Testing, and Operations

- [ ] Broker TLS/authentication/ACLs properly configured; no hardcoded secrets.
- [ ] WS-Security validation/signature/encryption enabled per SOAP profile if required.
- [ ] Payload size limits, XML parser hardening, XSD validation, and domain authorization implemented.
- [ ] Timestamp lifetimes fit queue delays; replay/idempotency policies tested.
- [ ] Broker integration tests prove client send, server receive, endpoint dispatch, and reply correlation.
- [ ] Transaction/redelivery/DLQ/duplicate tests run against a real broker.
- [ ] Load tests run for queue depth, message age, throughput, consumer count, and memory.
- [ ] Graceful shutdown, reconnect/failover, and unavailable-broker scenarios tested.
- [ ] Safe metrics/logs in place; no sensitive SOAP secrets/payloads logged.
- [ ] Runbooks exist for provisioning destinations, DLQ handling, replay, capacity, and incident recovery.
- [ ] Interoperability tested with another SOAP stack if required by partners.

**Takeaway:** SOAP over JMS changes **how SOAP messages are transported and delivered**, not the XSD/WSDL, endpoint mapping, or SOAP security semantics. Spring-WS clients use `JmsMessageSender`; servers receive via `WebServiceMessageListener` inside a listener container. Running reliably requires combining correlation, finite receive timeouts, transaction/ack policies, idempotency, redelivery/DLQs, backpressure, broker security, and integration tests against a real broker.

## 19. References

- [Spring Web Services 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): client/server JMS transport, `WebServiceMessageListener`, listener containers, and out-of-band JMS replies.
- [Spring-WS 4.1.x — JmsMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/jms/JmsMessageSender.html): URI syntax, `messageType`, `deliveryMode`, `replyToName`, TTL, and receive timeout.
- [Spring-WS 4.1.x — JmsMessageReceiver API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/jms/JmsMessageReceiver.html): server-side reception of JMS `BytesMessage`/`TextMessage`.
- [Spring-WS 4.1.x — WebServiceMessageListener API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/jms/WebServiceMessageListener.html): listener bridging JMS Messages to Spring-WS `MessageReceiver`.
- [Spring Framework — JMS Support](https://docs.spring.io/spring-framework/reference/integration/jms.html): `ConnectionFactory`, listener containers, transactions, and Spring JMS.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): JMS API, Message headers/properties, queues/topics, sessions, and delivery.
- [Apache ActiveMQ Artemis Documentation](https://activemq.apache.org/components/artemis/documentation/): destinations, queues, consumers, persistence, redelivery, and dead letter addresses.
- [Apache ActiveMQ Classic Documentation](https://activemq.apache.org/components/classic/documentation): JMS provider configuration, queues/topics, transactions, and broker operations.
- [W3C — SOAP 1.2](https://www.w3.org/TR/soap12-part1/) and [WSDL 1.1](https://www.w3.org/TR/wsdl.html): SOAP Envelope/message model and service binding.
- [W3C — SOAP over JMS 1.0](https://www.w3.org/TR/soapjms/): SOAP/JMS transport binding, properties, and interoperability profile.
- [OASIS — WS-Security SOAP Message Security](https://docs.oasis-open.org/wss-m/wss/v1.1.1/os/wss-SOAPMessageSecurity-v1.1.1-os.html): SOAP message-level tokens, signatures, and encryption.
- [OWASP — Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html): SOAP authentication, XML security, and validation controls.


