# One-Way Messages, Responses, and Wait Time Limits

A SOAP client successfully calling an operation does not mean it always receives a SOAP response. Some operations only accept a message and process it; others must return a result immediately within the same exchange; and some integrations send a request to a queue and receive the result over another channel seconds or minutes later. If an application treats every case as synchronous request–response, it risks holding threads too long, causing duplicate business actions on retry, or mistaking an **HTTP 202 / JMS enqueue acknowledgment** for business completion.

In **Spring Web Services (Spring-WS)**, `WebServiceTemplate` provides the API for sending/receiving SOAP messages, while `WebServiceMessageSender` implementations handle transports such as **HTTP, JMS, email, and XMPP**. Each transport has its own response behavior and wait limits. Choosing the right model requires distinguishing the **message exchange pattern (MEP)** in the WSDL contract, **transport acknowledgments**, **SOAP responses/Faults**, and **asynchronous business outcomes**.

This lesson belongs to the **Extended Transports** chapter of the **SPRING_WEB_SERVICES** module: developing contract-first SOAP services with XSD/WSDL, JAXB/OXM, endpoints, and SOAP clients, while handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. The focus is on choosing appropriate **one-way messages, responses, and wait time limits**; configuring HTTP/JMS; and handling late responses, retries, correlation, and idempotency.

## 1. Four Types of “Confirmation” to Distinguish

A SOAP interaction can involve several distinct confirmation milestones:

| Confirmation type | Meaning | Example | What it does NOT prove |
| --- | --- | --- | --- |
| **Transport accepted** | Transport received/sent the message at protocol level | HTTP `202 Accepted`, broker accepts JMS `send()` | That the endpoint processed it or business logic committed |
| **SOAP response** | SOAP peer returned a response message per MEP | `SubmitOrderResponse` or SOAP Fault | That downstream side effects completed durably unless committed by the response |
| **Application acknowledgment** | Application confirms accepting a request per contract | `accepted=true`, `requestId=...` | That background work has finished |
| **Business completion** | Business work completed as defined by the contract | `status=COMPLETED`, invoice issued | That other downstream systems are synced unless guaranteed |

For instance, a client POSTs to an HTTP endpoint and receives `202 Accepted`. It knows only that the server/proxy **accepted the request for processing** per HTTP semantics. If the contract requires the final outcome, the client still needs polling, callbacks, or a status lookup request using `requestId`.

**Never collapse** “sent”, “enqueued”, “SOAP processed”, and “business committed” into a single `SUCCESS` state.

## 2. Message Exchange Pattern Models

In WSDL 1.1, two operation styles are common:

| WSDL operation | Message exchange | Meaning |
| --- | --- | --- |
| **One-way** | Single `input` message | Consumer receives request; operation defines no `output` message |
| **Request-response** | `input` then `output`, or Fault | Caller sends request and waits for response within the exchange |

WSDL describes the **logical contract**. Bindings and transports govern how messages are exchanged on the wire; not every one-way operation turns into an HTTP POST with zero transport-level response.

### 2.1. One-Way Operation in WSDL

Example `SubmitOrder` operation with input only:

~~~xml
<wsdl:portType name="OrderPortType"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="urn:example:orders:v1">
    <wsdl:operation name="SubmitOrder">
        <wsdl:input message="tns:SubmitOrderRequestMessage"/>
    </wsdl:operation>
</wsdl:portType>
~~~

**This is a `portType` excerpt**; a complete WSDL must also declare `wsdl:message`, `wsdl:binding`, `wsdl:service`/`port`, and transport addresses. There is no `wsdl:output` on this operation: the caller does not wait for a SOAP output message under this MEP.

Example `GetOrderStatus` as request-response:

~~~xml
<wsdl:operation name="GetOrderStatus">
    <wsdl:input message="tns:GetOrderStatusRequestMessage"/>
    <wsdl:output message="tns:GetOrderStatusResponseMessage"/>
    <wsdl:fault name="OrderFault" message="tns:OrderFaultMessage"/>
</wsdl:operation>
~~~

The caller waits for a response or Fault. That does not mean the client should wait indefinitely; timeouts remain part of runtime design.

### 2.2. One-Way and Request-Response Flow Diagrams

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant T as Transport
    participant S as SOAP server
    participant B as Business service
    C->>T: SubmitOrder request
    T->>S: Deliver SOAP message
    S->>B: Accept / enqueue
    B-->>S: Accepted (per contract)
    S-->>T: Transport acknowledgment
    T-->>C: HTTP 202 / transport result
    Note over B: Work can continue afterward
~~~

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant T as HTTP/JMS
    participant S as SOAP server
    participant B as Business service
    C->>T: GetOrderStatus request
    T->>S: Deliver SOAP message
    S->>B: Execute query
    B-->>S: Status result
    S-->>T: SOAP response
    T-->>C: Response within receive deadline
~~~

In the first flow, HTTP or a broker can still return a transport-level signal while background work continues. In the second flow, the client holds the call until it receives a response/Fault or hits its wait limit.

## 3. One-Way Does Not Mean “No Response of Any Kind”

This is a common source of design errors:

- **WSDL one-way:** the operation defines no SOAP output message.
- **HTTP:** the server must still complete the HTTP exchange with status/headers; it may return `202 Accepted` or another status depending on binding/implementation.
- **JMS:** the message sender sends a JMS Message; unless request/reply is used, the client needs no SOAP reply message.
- **Application acknowledgment:** may live in an HTTP status, JMS send result, or separate message, but its semantics must be specified in the contract.
- **Callback/status query:** if the caller needs the post-processing result, provide another operation/message with explicit correlation.

`HTTP 202` is not a SOAP response body and does not prove a database transaction committed. Similarly, `JmsTemplate.send(...)` returning does not prove the listener processed the message.

### 3.1. Three Designs That Look Similar but Have Different Contracts

| Design | Request | Response | Used for |
| --- | --- | --- | --- |
| **Fire-and-forget** | SOAP one-way message | No SOAP output; may have transport acceptance | Events/notifications needing no immediate outcome |
| **Synchronous request-response** | SOAP input | SOAP output or Fault | Queries/commands requiring immediate results |
| **Asynchronous command + status** | SOAP submit | Ack with request ID; result queried or pushed via callback later | Long-running work, background jobs, queue integrations |

If an API accepts an order and returns `SubmitOrderResponse` containing a `requestId`, treat that as an **application-contract acknowledgment**. The WSDL operation itself is request-response, even though the underlying business work has not finished yet.

## 4. Spring-WS `WebServiceTemplate`: Sending and Receiving Responses

`WebServiceTemplate` is the central client abstraction. It uses a `WebServiceMessageFactory` to build SOAP messages and a `WebServiceMessageSender` to send over a URI/transport. APIs like `marshalSendAndReceive`, `sendAndReceive`, and `sendSourceAndReceive` are designed for **sending and reading a response if present**.

Request-response example with JAXB:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;

public final class OrderClient {
    private final WebServiceTemplate template;

    public OrderClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderStatusResponse getStatus(
            GetOrderStatusRequest request) {
        Object response = template.marshalSendAndReceive(
                "https://api.example.org/soap/orders",
                request);
        if (response == null) {
            throw new IllegalStateException(
                    "No SOAP response received for request-response operation");
        }
        return (GetOrderStatusResponse) response;
    }
}
~~~

This example assumes JAXB generated models and marshaller/unmarshaller are properly configured. Depending on the API/MEP and transport, `WebServiceTemplate` may return `null` when no response is received; never coerce every `null` into success when the contract requires an output.

### 4.1. What Does the Boolean / Response Callback Indicate?

An overload of `sendAndReceive(...)` taking a response callback can return `true` if a response was received and `false` if none arrived. This is **the client API's message-receipt status**, not a business transaction confirmation flag.

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;

boolean responseReceived = template.sendAndReceive(
        requestMessage -> {
            // Build SOAP request Header/Body per contract.
        },
        responseMessage -> {
            // Read SOAP response inside callback.
        });

if (!responseReceived) {
    // No response received in this exchange.
}
~~~

This is an **illustrative API skeleton**; use exact callbacks/imports for your Spring-WS version. Never use the callback to swallow SOAP Faults or infer business success.

### 4.2. Single-Message Sending APIs

Spring-WS client APIs offer `sendAndReceive`/`marshalSendAndReceive` overloads centered on request-response. For one-way transports, the peer sending no SOAP output does not mean every layer has no response; HTTP still returns a status. **Choose the right sender/connection semantics and verify binding behavior**.

Another option is using the transport API directly (for example, a JMS producer for one-way events) when the application needs to **enqueue a message to a broker without waiting for a SOAP reply**. You then manage destinations, message conversion, delivery mode, transactions/ack, and correlation per architecture. Never assume a `WebServiceTemplate` request-response overload turns into a fire-and-forget queue send merely by setting timeout to 0.

## 5. Designing Contracts for Submit, Acknowledgment, and Status Queries

A practical asynchronous model should provide three operations:

1. `SubmitDocument`: accepts the command, validates the contract, and returns an acknowledgment with `requestId`.
2. `GetDocumentStatus`: queries status by `requestId`.
3. `CancelDocument` (if business rules permit): requests cancellation and returns the cancellation-acceptance status.

### 5.1. Illustrative XSD

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:doc="urn:example:documents:v1"
           targetNamespace="urn:example:documents:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="ProcessingStatus">
    <xs:restriction base="xs:string">
      <xs:enumeration value="ACCEPTED"/>
      <xs:enumeration value="PROCESSING"/>
      <xs:enumeration value="COMPLETED"/>
      <xs:enumeration value="FAILED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="SubmitDocumentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientRequestId" type="xs:string"/>
        <xs:element name="documentName" type="xs:string"/>
        <xs:element name="content" type="xs:base64Binary"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="SubmitDocumentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
        <xs:element name="status" type="doc:ProcessingStatus"/>
        <xs:element name="acceptedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetDocumentStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetDocumentStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="requestId" type="xs:string"/>
        <xs:element name="status" type="doc:ProcessingStatus"/>
        <xs:element name="resultReference" type="xs:anyURI"
                    minOccurs="0"/>
        <xs:element name="failureCode" type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

This is a simplified schema illustrating the contract. In production projects, extract reusable types, define length/pattern bounds on IDs, handle `minOccurs`/`nillable` explicitly, secure `resultReference`, and publish fault details.

### 5.2. Status Is a Rule-Governed State Machine

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
    ACCEPTED --> CANCELLED
    PROCESSING --> CANCELLED
~~~

`COMPLETED`, `FAILED`, and `CANCELLED` are terminal states in this example. Define which transitions are allowed, how long statuses are retained, how late cancellations are handled, and whether `FAILED` retries automatically or requires a new request. Never let clients guess state from response timing.

### 5.3. Endpoint Accepting and Returning an Acknowledgment

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class DocumentSubmissionEndpoint {
    private static final String NS = "urn:example:documents:v1";
    private final DocumentSubmissionService service;

    public DocumentSubmissionEndpoint(
            DocumentSubmissionService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitDocumentRequest")
    @ResponsePayload
    public SubmitDocumentResponse submit(
            @RequestPayload SubmitDocumentRequest request) {
        AcceptedDocument accepted = service.accept(request);

        SubmitDocumentResponse response = new SubmitDocumentResponse();
        response.setRequestId(accepted.requestId());
        response.setStatus(ProcessingStatus.ACCEPTED);
        response.setAcceptedAt(accepted.acceptedAt());
        return response;
    }
}
~~~

This is an illustrative skeleton: generated JAXB classes and `DocumentSubmissionService` are supplied by the application. An acknowledgment should be returned only after the system has **durably persisted the request** or met the exact semantics promised by the contract. Placing a task only in an in-memory executor and returning `ACCEPTED` risks losing confirmed work on process restart.

## 6. Decoupling Acceptance from Processing with a Queue

For long-running work, the endpoint can store the request and emit an event through a broker. A common pattern:

~~~mermaid
flowchart LR
    C["SOAP client"] --> H["Spring-WS endpoint"]
    H --> DB["Database<br/>request + status"]
    H --> O["Outbox record"]
    O --> P["Outbox publisher"]
    P --> Q["JMS queue"]
    Q --> W["Worker/consumer"]
    W --> B["Business processing"]
    B --> DB
    C --> S["GetDocumentStatus SOAP"]
    S --> DB
~~~

Persisting the request/status and the outbox record in the **same database transaction** avoids states where the DB has the request without an event, or the event fires before DB rollback. The publisher may resend outbox items, so consumers still require idempotency.

### 6.1. Server-Side JMS Receiver

Spring-WS provides `WebServiceMessageListener` to connect `MessageDispatcher` to a Spring JMS `MessageListenerContainer`. Conceptual configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.jms.WebServiceMessageListener;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.soap.server.SoapMessageDispatcher;

@Configuration
public class JmsSoapReceiverConfiguration {

    @Bean
    public SaajSoapMessageFactory jmsSoapMessageFactory() {
        return new SaajSoapMessageFactory();
    }

    @Bean
    public WebServiceMessageListener jmsSoapListener(
            SaajSoapMessageFactory messageFactory,
            SoapMessageDispatcher messageDispatcher) {
        WebServiceMessageListener listener =
                new WebServiceMessageListener();
        listener.setMessageFactory(messageFactory);
        listener.setMessageReceiver(messageDispatcher);
        return listener;
    }
}
~~~

This is abbreviated wiring illustrating the listener's role; a runnable application must also configure `ConnectionFactory`, listener container, destination, transaction manager, concurrency, error handlers, and compatible `MessageDispatcher`/endpoint mapping beans. **Do not copy this snippet and assume a listener container was created or the queue was provisioned.**

### 6.2. Client-Side JMS Sender

Spring-WS includes `JmsMessageSender`, using Spring's `ConnectionFactory` to convert `WebServiceMessage` into a JMS message. URIs can look like:

~~~text
jms:SubmitOrderQueue
jms:SubmitOrderQueue?deliveryMode=PERSISTENT
jms:RequestQueue?replyToName=ResponseQueue
jms:RequestQueue?priority=7&deliveryMode=PERSISTENT
~~~

Per Spring-WS Reference 4.1.4, `JmsMessageSender` uses `BytesMessage` by default; `TextMessage` can be configured via `messageType=TEXT_MESSAGE`, though **`BytesMessage` is recommended** because `TextMessage` does not support attachments and character encodings as reliably. If `replyToName` is provided, the sender uses the specified reply destination; otherwise, it defaults to a temporary queue. [Spring-WS Docs — JMS transport](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#transports-jms)

~~~java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.jms.JmsMessageSender;

@Configuration
public class JmsSoapClientConfiguration {

    @Bean
    public JmsMessageSender jmsMessageSender(
            ConnectionFactory connectionFactory) {
        JmsMessageSender sender = new JmsMessageSender();
        sender.setConnectionFactory(connectionFactory);
        sender.setReceiveTimeout(5_000);
        return sender;
    }

    @Bean
    public WebServiceTemplate jmsSoapTemplate(
            JmsMessageSender sender) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setDefaultUri("jms:RequestQueue?replyToName=ResponseQueue");
        template.setMessageSender(sender);
        return template;
    }
}
~~~

This sender configuration targets Spring-WS 4.1 / Jakarta JMS; you must also configure a message factory, marshaller/unmarshaller if using POJOs, and a real endpoint/broker. `setReceiveTimeout(5_000)` is a **5-second wait for a JMS response**, not the total timeout for the entire business workflow. Actual values must match your contract and SLA. If a queue is strictly one-way, pick a sender/API/delivery semantic that does not wait for a reply; never assume lowering receive timeout turns request-response into contract-compliant one-way messaging.

## 7. JMS Transport: Request/Reply, Queues, and Timeouts

JMS fits when two systems need to decouple processing times or avoid holding long HTTP connections. However, distinguish clearly:

- **Queue:** one competing consumer receives one message per broker/consumer semantics.
- **Topic:** delivers to subscribers per subscription semantics; durable/non-durable subscriptions affect delivery.
- **Temporary reply queue:** convenient for request/reply, but bound to connection/session lifecycles and unsuitable as a durable callback replacement after client disconnects.
- **Named reply queue:** suitable for persistent responses/callbacks, but requires correlation IDs and dedicated consume permissions.
- **Persistent delivery:** instructs the broker to persist messages per broker/store/transaction configuration; does not mean the consumer has processed them.

### 7.1. `JmsMessageSender` Receive Timeout

`JmsMessageSender.setReceiveTimeout(long)` controls the wait limit during receive:

| Value | Meaning in Spring JMS/`JmsMessageSender` | Consequence |
| --- | --- | --- |
| `-1` | Wait indefinitely | Thread can block forever if no response arrives |
| `0` | Do not wait / immediate receive per Spring JMS semantics | Response may not exist yet even though request was sent |
| `> 0` | Wait at most this many milliseconds | Once expired, caller gets no response for that exchange |

The default for `JmsMessageSender` per the Spring-WS 4.1.4 API is `-1`, meaning **blocking receive with no timeout**. Do not leave this default active unintentionally in request-response systems. [JmsMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageSender.html)

**Receive timeout = 0 does not mean durable one-way messaging or confirmed processing by the broker.** It only alters reply waiting behavior; producer send completion, transacted sessions, persistent delivery, broker acknowledgements, and consumer processing must be evaluated separately.

### 7.2. JMS `replyTo` and Correlation

In request/reply, the request message can carry `JMSReplyTo` and a correlation identifier. The response must reference the right request:

~~~text
Request:
  JMSMessageID = ID-1001
  JMSReplyTo   = ResponseQueue

Response:
  JMSCorrelationID = ID-1001
~~~

This is an illustrative model. Spring-WS/JMS senders and receivers handle part of the mechanics via URIs and destination resolvers; applications must still verify broker/provider behavior and how responses correlate, especially with named reply queues or concurrent calls.

Never share a single reply queue without a correlation strategy: request A's reply could be delivered to request B under concurrent calls.

## 8. HTTP Transport: Connecting, Receiving Responses, and Timeouts

For HTTP, `WebServiceTemplate` invokes `WebServiceMessageSender`. Spring-WS 4.1 provides senders including:

- `HttpUrlConnectionMessageSender`: based on JDK HTTP facilities.
- `JdkHttpClientMessageSender`: uses JDK `HttpClient`.
- `HttpComponents5MessageSender` and `SimpleHttpComponents5MessageSender`: based on Apache HttpClient 5, suited for authentication, pooling, and advanced configuration.

Spring-WS 4.1 example:

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

@Configuration
public class SoapHttpTransportConfiguration {

    @Bean
    public HttpComponents5MessageSender soapMessageSender() {
        HttpComponents5MessageSender sender =
                new HttpComponents5MessageSender();
        sender.setConnectionTimeout(Duration.ofSeconds(3));
        sender.setReadTimeout(Duration.ofSeconds(15));
        sender.setMaxTotalConnections(100);
        return sender;
    }
}
~~~

This snippet illustrates the `Duration` and pooling APIs in Spring-WS 4.1; verify `RequestConfig`/connection lease and TLS settings for your sender/provider. **A 3-second connect timeout is not a 3-second total deadline**, and a 15-second read timeout does not necessarily bound connection pool waits or multiple read/write attempts. `HttpComponents5MessageSender.setHttpClient(...)` was deprecated in Spring-WS 4.1.0 in favor of `SimpleHttpComponents5MessageSender`; when customizing HttpClient 5, use the recommended API for your version. [Spring-WS HttpComponents5MessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html)

### 8.1. Distinguishing Timeout Types

| Timeout | What it measures | Common failure |
| --- | --- | --- |
| **DNS/connect timeout** | Name resolution / TCP connect | Host unreachable, connection refused |
| **TLS handshake timeout** | TLS/certificate negotiation | Handshake stall/failure |
| **Connection pool lease timeout** | Waiting for an available pooled connection | Pool exhausted / lease timeout |
| **Response/read timeout** | Waiting for response data or next read per implementation | Socket read timeout |
| **JMS receive timeout** | Waiting for response message on reply destination | Receive timeout / no response |
| **Application deadline** | Total business time allowed by caller | Application-level cancellation/timeout transition |
| **Broker message TTL** | Time message remains alive in broker | Message expired / dead-lettered per policy |
| **Server processing deadline** | Time endpoint/worker is allowed to execute | Server timeout/cancellation if supported |

No single `timeout` parameter automatically bounds all layers. With retries, the overall deadline must include backoff intervals and every attempt.

### 8.2. Example Time Budget

~~~text
Overall application deadline:     20 s
Connection pool lease:              1 s
DNS/connect:                        3 s
TLS handshake:                      2 s (if configured separately)
Response/read:                     12 s
Client-side processing/margin:      2 s
~~~

This is solely an **illustrative budget**; do not sum numbers mechanically if phases overlap or timeouts apply per chunk. Measure p95/p99 and know exactly where the sender enforces each parameter.

## 9. Email and XMPP: Response Semantics Unlike HTTP/JMS

Spring-WS 4.1 continues to document extended transports:

### 9.1. Email Transport

`MailMessageSender` sends a SOAP request over SMTP, then waits for a reply delivered to a mailbox accessed via POP3/IMAP. Configuration requires:

- `defaultUri` in `mailto:...` form.
- `transportUri` for the outbound server (typically SMTP).
- `storeUri` for the inbound mailbox server (POP3 or IMAP).
- `receiveTimeout`/mail polling per API and client settings.

The Spring-WS 4.1.4 API documents `MailMessageSender`'s default receive timeout as **60 seconds**. This is a response wait limit, not a guarantee that email/SOAP processing finishes in one minute. [MailMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/mail/MailMessageSender.html)

Emails can arrive late, duplicated, or out of order; ensure correlation, invalid-message handling, sender authentication, and protection of sensitive data. Never use mailbox polling for low-SLA synchronous APIs.

### 9.2. XMPP Transport

`XmppMessageSender` sends SOAP messages over XMPP and listens for responses. Configure the connection and target JID/URI for your environment. Clients must handle disconnects, presence/sessions, message delivery semantics, and provider-specific response timeouts. Successfully sending an XMPP stanza does not automatically mean business work succeeded.

This transport is suitable only when both parties operate XMPP infrastructure and explicitly define identities, connection lifecycles, and routing; it is not an HTTP drop-in replacement merely by changing a URI.

## 10. A Timeout Does Not Mean Work Was Canceled

This is one of the most frequent design mistakes:

1. Client sends `PlaceOrder`.
2. Server receives it and starts processing.
3. Client hits its read timeout after 10 seconds.
4. Client receives no response and marks it “failed”.
5. Server completes and commits the order at 12 seconds.
6. Client retries the request assuming the first attempt failed.
7. Server creates a second order if idempotency is missing.

A client timeout tells you only that **the client did not receive a response within the limit**, not whether the server stopped working. Closing a TCP socket does not automatically roll back database transactions, queued messages, or running workers.

### 10.1. Client State Classification

~~~mermaid
stateDiagram-v2
    [*] --> NOT_SENT
    NOT_SENT --> SENT
    SENT --> RESPONSE_RECEIVED
    SENT --> TIMED_OUT_UNKNOWN
    TIMED_OUT_UNKNOWN --> RECONCILING
    RECONCILING --> COMPLETED
    RECONCILING --> FAILED
    RECONCILING --> ACCEPTED
    ACCEPTED --> PROCESSING
    PROCESSING --> COMPLETED
    PROCESSING --> FAILED
~~~

After a timeout, the accurate state is usually **UNKNOWN / OUTCOME_UNKNOWN**, never automatically `FAILED`. Clients should query by idempotency key/request ID or call a status lookup API before resending side-effecting commands.

### 10.2. Servers Need Their Own Deadlines and Cancellation Semantics

Servers/workers may enforce deadlines to bound resources, but:

- The server deadline should exceed or coordinate clearly with the caller's budget.
- Cancellation must propagate to execution layers that support it; closing an HTTP response does not automatically cancel DB/jobs.
- If work already committed, a late cancellation request must return an appropriate state.
- With queues, message TTL can expire a message before consumption; it does not necessarily cancel work already started by a consumer.
- Record status and correlation so clients can reconcile.

## 11. Retries, Idempotency, and Delivery Semantics

Timeouts and transport errors often yield **uncertain outcomes**: the server may have processed the request while the response was lost. Never blindly retry every SOAP call.

| Operation | Retry strategy | Conditions |
| --- | --- | --- |
| Read-only `GetOrderStatus` | Usually safe for bounded retries | Slightly stale/snapshot reads acceptable per contract |
| Side-effecting `SubmitOrder` | Retry with the same idempotency key | Server must deduplicate and return the same logical result |
| `CancelOrder` | Controlled retry, idempotent semantics | Already-completed cancellation creates no new side effects |
| Payment/transfer | Never retry blindly | Idempotency, reconciliation, and business references mandatory |
| JMS consumer processing event | May be redelivered | Consumer idempotent with proper transactions/ack |

### 11.1. Idempotency Keys in the Contract

Example request with `clientRequestId`:

~~~xml
<doc:SubmitDocumentRequest
    xmlns:doc="urn:example:documents:v1">
    <doc:clientRequestId>client-42-request-9001</doc:clientRequestId>
    <doc:documentName>report.pdf</doc:documentName>
    <doc:content>BASE64_DATA</doc:content>
</doc:SubmitDocumentRequest>
~~~

The server stores the composite key:

~~~text
authenticatedPartnerId + clientRequestId
           ↓
unique constraint / idempotency record
           ↓
payload fingerprint + request status + response reference
~~~

If the same partner resends the same `clientRequestId` with an equivalent payload, the server returns the known `requestId`/result instead of creating a new job. If the key matches but the payload differs, return a conflict/Fault per contract; never silently reuse an old result for different content.

**An idempotency key is not an authorization token.** It must be scoped to a verified principal/tenant; if client-chosen, prevent guessing or accessing another caller's request state.

### 11.2. Exponential Backoff and Jitter

Example bounded retry schedule:

~~~text
attempt 1: immediately
attempt 2: 500 ms + random jitter
attempt 3: 1 s + random jitter
attempt 4: 2 s + random jitter
stop: overall deadline reached or non-retryable fault
~~~

This schedule is illustrative. Production systems need retry budgets, max attempts, random jitter, circuit breakers, and differentiation between transient errors (connection resets, temporary 503s) and permanent errors (invalid XSD, authorization denied, certificate trust failures). Never retry immediately in an unbounded loop.

## 12. Correlation ID, `MessageID`, and Business Request ID

Three identifiers serve distinct purposes:

| Identifier | Used for | Example |
| --- | --- | --- |
| **Transport correlation** | Pairing JMS responses with requests or transport tracing | `JMSCorrelationID` |
| **WS-Addressing `MessageID` / `RelatesTo`** | Identifying SOAP messages and linking responses to requests | `urn:uuid:...` |
| **Business request ID / idempotency key** | Identifying a single business command across retries | `clientRequestId=...` |

Never use `MessageID` as an idempotency key unless the contract commits to that semantic: a valid retry may generate a new `MessageID`, yet must still be recognized as the same business request via its idempotency key.

### 12.1. WS-Addressing `ActionCallback`

Spring-WS supports WS-Addressing on clients via `ActionCallback`; the callback sets `Action` and `To`, while `MessageID`/correlation can follow policy and exchange rules. Example:

~~~java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

ActionCallback callback = new ActionCallback(
        URI.create("urn:example:documents:action:SubmitDocument"),
        new Addressing10(),
        URI.create("https://api.example.org/soap/documents"));

Object ack = template.marshalSendAndReceive(
        request, callback);
~~~

This example assumes `template` is configured with JAXB, a SOAP message factory, and a transport. `ActionCallback` generates WS-Addressing headers; it **does not automatically make request-response asynchronous**, create queues, or replace business request IDs.

### 12.2. Asynchronous Callback Responses

If the contract uses a non-anonymous `ReplyTo`, the server may send a new message to a callback endpoint. The architecture needs:

- A callback receiver with proper identity and TLS/WS-Security policies.
- Destination allowlists, SSRF protection, and permitting only registered callback URLs.
- Correlation using `MessageID`/`RelatesTo` and business request IDs.
- Handling duplicate/out-of-order callbacks and callbacks arriving before the client persists state.
- Delivery retries, dead-letter queues, and reconciliation if callbacks never arrive.

Never use an arbitrary callback URL from a SOAP Header as a destination for Faults or results without verifying ownership and destination allowlists.

## 13. SOAP Faults, HTTP Statuses, and Transport Errors

Spring-WS `WebServiceTemplate` uses `SoapFaultMessageResolver` by default. The API also checks connection errors and SOAP Fault indicators; HTTP error statuses may raise `WebServiceTransportException`, whereas SOAP Faults are handled at the message level. [WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html)

| Outcome | Layer | Handling approach |
| --- | --- | --- |
| SOAP 1.1 Client / SOAP 1.2 Sender Fault | Invalid request/policy | Do not retry without changing data/permissions |
| SOAP 1.1 Server / SOAP 1.2 Receiver Fault | Server processing error | Retry only if marked transient/idempotent by contract |
| HTTP 401/403 | HTTP authentication/authorization | Fix credentials/permissions; do not retry continuously |
| HTTP 404 | Endpoint/route missing | Check URI/deployment |
| HTTP 429/503 | Throttling / temporary unavailability | Respect `Retry-After` if present; retry within budget |
| HTTP 202 | Transport accepted, usually no final SOAP body | Obtain request ID/status per contract |
| Read timeout | Response not received in time | Outcome may be unknown; reconcile before retrying side effects |
| TLS handshake failure | Transport security | Check trust/hostname/cert; do not treat as SOAP Fault |
| JMS receive timeout | No reply within deadline | Consumer may still be processing the request |
| Malformed SOAP/XML | Parser/protocol | Do not retry the exact malformed message as-is |

An HTTP 500 error can contain either a SOAP Fault or an HTML/gateway error page. Clients must inspect the response content type/message and never force HTML bodies into SOAP Faults.

## 14. Timeouts and Faults in Client Code

Example handling timeouts and SOAP Faults separately at the application layer:

~~~java
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;

public SubmitDocumentResponse submit(
        WebServiceTemplate template,
        SubmitDocumentRequest request) {
    try {
        Object response = template.marshalSendAndReceive(request);
        if (response == null) {
            throw new SubmissionOutcomeUnknownException(
                    request.getClientRequestId());
        }
        return (SubmitDocumentResponse) response;
    } catch (SoapFaultClientException fault) {
        // SOAP Fault: classify by fault code/detail and contract.
        throw new SubmissionRejectedException(
                request.getClientRequestId(), fault);
    } catch (WebServiceIOException transport) {
        // Could be a network/read timeout after the server received the request.
        throw new SubmissionOutcomeUnknownException(
                request.getClientRequestId(), transport);
    }
}
~~~

This is an illustrative example; `SubmissionOutcomeUnknownException` and `SubmissionRejectedException` are application-defined exceptions. Transport errors may be wrapped in other `WebServiceClientException` subtypes depending on the sender and underlying HTTP library; classify by cause chain and policy. **Never label every transport exception as a timeout**, and never conclude the server did not execute.

### 14.1. Client Reconciliation

~~~java
public SubmissionStatus reconcile(String clientRequestId) {
    // Call GetDocumentStatus using clientRequestId or the requestId
    // received from a prior acknowledgment.
    // If status still cannot be determined, return UNKNOWN;
    // do not create a new command with a different idempotency key.
    throw new UnsupportedOperationException("Contract example");
}
~~~

If the response was lost on the first attempt before the client received `requestId`, the server must allow lookups by the **submitted `clientRequestId`** (scoped to the caller) or idempotency key so the client does not have to issue a new command.

## 15. Testing: One-Way, Responses, Timeouts, and Late Delivery

Testing must cover both message-level and transport-level behavior. `MockWebServiceServer` is great for verifying `WebServiceTemplate` sends the right SOAP request, but it does not fully simulate broker delivery, HTTP socket timeouts, or late replies over a real network.

### 15.1. Server-Side Tests

`MockWebServiceClient` can send SOAP requests into a Spring-WS application context and verify responses/Faults. Use it to check:

- One-way operations without outputs produce no out-of-contract business response.
- Requests failing XSD/Auth return the right Fault.
- Request IDs are persisted with initial state `ACCEPTED`.
- Duplicate idempotency keys do not spawn two jobs.
- Response bodies carry the right QName/schema for request-response operations.

For HTTP one-way/202 semantics, test using **HTTP integration tests** against a real servlet/container because mock SOAP clients do not necessarily reproduce transport status codes and headers.

### 15.2. Client-Side Tests

`MockWebServiceServer` lets you expect a SOAP request and return a simulated response:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

MockWebServiceServer mock =
        MockWebServiceServer.createServer(template);

mock.expect(payload(new StringSource(expectedRequestXml)))
    .andRespond(withPayload(new StringSource(expectedResponseXml)));

Object response = template.marshalSendAndReceive(request);

mock.verify();
~~~

This is a test skeleton; supply the proper matcher/response creator imports and JAXB setup. This test validates message content and client mapping. It **does not** test real read timeouts; testing timeouts requires an HTTP/JMS integration fixture capable of delaying responses deterministically.

### 15.3. Controlled Receive Timeout Testing

Broker test setup:

~~~text
1. Send a request with a correlation ID.
2. Broker/consumer receives the request.
3. Consumer delays the reply longer than receiveTimeout.
4. Client times out and records OUTCOME_UNKNOWN.
5. Consumer still finishes or emits the response afterward.
6. Client queries status by business request ID.
7. Verify only one business side effect occurred.
~~~

Avoid long `Thread.sleep()` calls in tests pretending to be production delays. Build test workers with latches/barriers or broker fixtures that control release timing; give timeout tests reasonable deadlines and clean up resources.

### 15.4. Minimum Test Matrix

| Test | Condition | Expected outcome |
| --- | --- | --- |
| One-way accepted | WSDL one-way, valid request | Transport/application ack per binding; no wait for business output |
| Request-response success | Server returns SOAP output | Client reads exact JAXB response |
| SOAP Fault | Server returns business/protocol Fault | Client classifies Fault, never treats as success |
| HTTP 202 | Server accepts command and returns accepted | Client records request ID / accepted status |
| HTTP 503 | Server temporarily unavailable | Bounded retry policy applies |
| Connect timeout | Server refuses/drops connection | No SOAP execution if request never arrived; transport classification |
| Read timeout | Server receives request but delays reply | Client outcome unknown, reconciliation |
| JMS receive timeout | No reply before deadline | Do not assume consumer never received request |
| Late reply | Reply arrives after client timeout | Never assigned to another request; correlate or discard per policy |
| Duplicate delivery | Broker redelivers message | Idempotent consumer, single business result |
| Retry same ID | Client resends same idempotency key | Same logical request/result |
| Retry different ID | Same command with new key | May create separate request; verify business policy |
| Queue expiry | Message exceeds TTL before consume | Clear dead-letter/expiry semantics |
| Consumer unavailable | Broker retains message | Persistence/retry/dead-letter per config |
| Client shutdown | Client disconnects while server runs | Server outcome does not auto-roll back |
| Callback duplicate/out of order | Multiple callback deliveries | State machine and correlation handle properly |

## 16. Observability and Operations

For debugging, log distinct timestamp milestones:

~~~text
request_created_at
request_sent_at
transport_accepted_at
server_received_at
business_started_at
business_completed_at
response_sent_at
client_response_received_at
~~~

These field names are application-defined telemetry. Never log SOAP Bodies/PII, usernames/passwords, WS-Security tokens, or attachment bytes. Use controlled correlation IDs and metrics broken down by partner/operation/status.

### 16.1. Suggested Metrics

| Metric | What it measures |
| --- | --- |
| `soap.request.sent.count` | Number of requests initiated |
| `soap.transport.accepted.count` | Observed transport acceptances |
| `soap.response.received.count` | Actual SOAP responses received |
| `soap.fault.count` | SOAP Faults by category |
| `soap.timeout.count` | Timeouts by layer (connect/read/JMS/application) |
| `soap.outcome.unknown.count` | Requests timing out with unknown server outcome |
| `soap.async.pending` | Requests currently awaiting processing |
| `soap.async.processing.duration` | Time from accepted to completed/failed |
| `soap.retry.count` | Retry attempts |
| `soap.idempotency.duplicate.count` | Duplicate requests deduplicated |
| `soap.deadletter.count` | Messages entering dead-letter queues |

These metrics are naming examples; the framework does not necessarily emit them out of the box.

### 16.2. Logging and Tracing

- Record `requestId`, `clientRequestId`, WS-Addressing `MessageID`, and JMS correlation according to their distinct roles.
- Distinguish events: `SENT`, `ACCEPTED`, `PROCESSING`, `COMPLETED`, `FAILED`, `TIMED_OUT_UNKNOWN`.
- Never log full response bodies when they contain sensitive data.
- Propagate trace contexts across transports/brokers using sanctioned mechanisms; never assume HTTP trace headers automatically appear in JMS messages.
- Monitor queue depth, oldest message age, consumer lag, redeliveries, and dead-letter queues.
- Alert on timeout/unknown rates, not just HTTP 5xx.

## 17. Diagnosing Common Failures

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Client receives `null` response | Transport received no response during exchange | Inspect MEP, HTTP status, JMS reply; never assume success |
| HTTP 202 while client expects SOAP payload | Confusing transport ack with business response | Return request ID/status or design polling/callbacks |
| JMS call hangs forever | Default receive timeout is `-1` | Set explicit timeout; inspect `replyTo`/consumer |
| JMS timeout despite consumer finishing | Late reply or correlation mismatch | Check response queue, `JMSCorrelationID`, and deadlines |
| Client retries create duplicate orders | Missing idempotency key or generating new key per retry | Deduplicate by principal + business request ID |
| HTTP read timeout yet order was created | Server took longer than client timeout | Use `UNKNOWN` state and reconciliation |
| SOAP Fault retried infinitely | Not separating permanent vs. transient faults | Classify fault codes/details and retry policies |
| Queue backlog grows | Slow consumers, low concurrency, or downstream bottleneck | Bound consumer scaling, apply backpressure, and alert |
| Message lost after acceptance | Non-persistent delivery/in-memory queue or bad ack | Broker persistence, transactions, outbox |
| Duplicate JMS delivery | At-least-once delivery/redelivery | Consumer idempotency and transactional processing |
| Response reaches wrong client | Mismanaged reply queue/correlation | Check unique correlation and concurrency |
| Callback hits internal URL | Caller-supplied `ReplyTo`/`FaultTo` lacks allowlist | `DestinationPolicy`, SSRF controls, partner verification |
| Email response never arrives | SMTP/POP3/IMAP polling, mailbox/filters, response mapping | Monitor transport/store and correlation |
| Slow XMPP responses | Session/disconnects/routing/presence | Connection lifecycle and timeout semantics |
| SOAP Fault lacks HTTP response | TLS/HTTP/parser failure prior to SOAP processing | Separate transport errors from SOAP Faults |

### Investigation Flow

~~~mermaid
flowchart TD
    A["Client reports timeout/no response"] --> B{"Was request sent?"}
    B -->|No| C["Local marshalling, DNS, connect/TLS"]
    B -->|Yes| D{"Did transport accept?"}
    D -->|Unclear| E["HTTP/broker logs, connection state, correlation"]
    D -->|Yes| F{"Did server receive SOAP?"}
    F -->|No| G["Gateway, queue, listener/container"]
    F -->|Yes| H{"Was business request committed/accepted?"}
    H -->|No| I["SOAP Fault, validation, transaction rollback"]
    H -->|Yes| J{"Was response/callback sent?"}
    J -->|No| K["ReplyTo, response queue, timeout, sender"]
    J -->|Yes| L["Client correlation, late response, parser"]
~~~

Investigate using **correlation IDs** across every layer; never rely on a single client “request timeout” log to conclude the server never ran.

## 18. Safety with Queues, Timeouts, and Callbacks

Asynchronous processing introduces additional attack and failure surfaces:

- **Queue poisoning:** contract-invalid messages repeatedly causing infinite consumer retries.
- **Replay/duplicates:** redelivery producing duplicate side effects without idempotency.
- **Unauthorized destinations:** unvalidated JMS URIs or reply destinations enabling indirection/JNDI-style routing.
- **Callback SSRF:** caller-selected HTTP `ReplyTo`/`FaultTo` URIs pointing to internal networks.
- **Denial of service:** long timeouts, unbounded pending messages, oversized payloads, or unlimited consumer concurrency.
- **Sensitive data retention:** persistent messages storing SOAP Bodies/attachments on brokers longer than expected.
- **Dead-letter leakage:** failed messages copied to queues with overly broad access controls.

Spring-WS 4.1 provides `DestinationPolicy` on message senders to add destination allowlists/validation. The JMS sender performs default checks for destination names showing indirection patterns; if an environment needs special names, configure explicit allowlists rather than disabling all checks. For out-of-band WS-Addressing callbacks, authenticate callers and validate URIs before opening outbound connections.

### 18.1. Queue Security

- TLS between application and broker, with destination-level authentication/authorization.
- Permit consumers/producers only on the queues a service actually needs.
- Limit message sizes, TTLs, redeliveries, and delivery counts.
- Configure dead-letter queues with ACLs, retention limits, and redrive procedures.
- Encrypt sensitive data at the message/storage layer if policy requires; WS-Security can add protection across intermediaries.
- Never place passwords, tokens, or private keys in JMS properties or logs.

### 18.2. Backpressure and Wait Limits

If clients produce faster than consumers process, queue backlogs grow. Never fix this by expanding queue depth or timeouts indefinitely. Instead, apply:

1. Bounded concurrency on both producers and consumers.
2. Rate limits/quotas per partner/tenant.
3. Admission control: reject or return busy when requests cannot be accepted sustainably.
4. Queue age/depth alerts, consumer lag, and dead-letter tracking.
5. End-to-end deadlines and expiry policies for commands that lose value.

**Message TTL does not replace business deadlines**: a worker that already received and started processing a message may continue running after the original message expired.

## 19. Practice Exercises

### Exercise 1 — Distinguishing One-Way and Request-Response

Design a WSDL with an input-only `SubmitOrder` and an input/output `GetOrderStatus`. Specify which transport acknowledgment the client receives and where the final result is obtained.

### Exercise 2 — HTTP 202 and Request ID

Build a submit endpoint returning `requestId` with status `ACCEPTED`. Simulate a slow worker and have the client call `GetDocumentStatus`. Prove that HTTP/ack success does not equal business completion.

### Exercise 3 — JMS Request/Reply

Use an Artemis/ActiveMQ test broker and `JmsMessageSender`. Configure `replyToName`, a 2-second `receiveTimeout`, and a consumer returning the response after 5 seconds. Observe the timeout, late response, and correlation.

### Exercise 4 — JMS One-Way Delivery

Send a message to a queue without a reply queue. Demonstrate that producer send completion and consumer processing are distinct milestones. Test persistent delivery, consumer restarts, and redelivery.

### Exercise 5 — HTTP Timeout

Use an HTTP integration server that delays the SOAP response past the read timeout while the server still commits business work. Verify the client enters `OUTCOME_UNKNOWN`, queries status before retrying, and avoids issuing a new command.

### Exercise 6 — Idempotency

Send two requests with the same `clientRequestId` and identical payloads; then send the same ID with a different payload. The first case must deduplicate, and the second must return a controlled conflict.

### Exercise 7 — Fault Classification

Generate a SOAP Sender/Client Fault, Receiver/Server Fault, HTTP 503, TLS failure, and read timeout. Identify which errors are retryable, which require fixing the request/credentials, and which yield an unknown outcome.

### Exercise 8 — Late/Duplicate Callbacks

Build a test callback endpoint receiving the same `RelatesTo` twice plus a response arriving after status is already `COMPLETED`. Prove the callback handler is idempotent and the state machine never transitions backward.

### Exercise 9 — Multi-Layer Deadlines

Define a 20-second application deadline; configure connect/read/JMS receive timeouts and a retry budget. Calculate the worst-case total across attempts and backoff, then adjust settings so it stays within SLA.

### Exercise 10 — Queue Backlog and Dead-Lettering

Stop the consumer, send valid requests, observe queue depth/age, then restart the consumer. Send additional XSD-invalid messages to verify poison-message handling, retry counts, and DLQ routing.

## 20. Implementation Checklist

| Area | Acceptance criteria |
| --- | --- |
| **MEP/contract** | WSDL defines one-way or request-response; ack/result semantics are clear |
| **Transport** | HTTP/JMS/email/XMPP selected to match topology and durability |
| **HTTP** | Connect/read/pool/overall deadlines configured and tested |
| **JMS** | Destination, persistent delivery, transactions, `replyTo`, receive timeout, and TTL defined |
| **Response** | SOAP response/Fault separated from transport ack and application ack |
| **Async status** | `requestId`, status state machine, expiry, and status queries published |
| **Correlation** | `JMSCorrelationID`, `MessageID`/`RelatesTo`, and business IDs never conflated |
| **Idempotency** | Retrying the same request creates no duplicate side effects |
| **Timeout** | Timeouts never auto-labeled business failures; reconciliation exists |
| **Retry** | Retries only transient/permitted faults with backoff/jitter/budget |
| **Queue reliability** | Outbox/transactional publishing, redelivery, DLQ, and consumer idempotency |
| **Callback** | Identity/allowlists, correlation, duplicate/out-of-order handling |
| **Security** | TLS/mTLS, WS-Security, broker ACLs, destination policies |
| **Resource limits** | Max payload, queue depth, concurrency, rate limits, and backpressure |
| **Testing** | Mock SOAP messages + HTTP/JMS integration + late/duplicate/timeout tests |
| **Observability** | Metrics for accepted/response/fault/timeout/unknown/pending/queue age |

## 21. References

- [Spring Web Services Reference 4.1.4 — Transports](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#transports): HTTP, JMS, email, XMPP, and transport configuration.
- [Spring-WS Reference — JMS transport](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#transports-jms): `WebServiceMessageListener`, `JmsMessageSender`, `replyToName`, `BytesMessage`/`TextMessage`.
- [Spring-WS WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html): client request/response flow, no-response behavior, and Fault resolvers.
- [Spring-WS WebServiceOperations API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceOperations.html): semantics of `marshalSendAndReceive`, `sendAndReceive`, and `sendSourceAndReceiveToResult`.
- [Spring-WS JmsMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageSender.html): `setReceiveTimeout`, destinations, `replyToName`, and delivery.
- [Spring-WS MailMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/mail/MailMessageSender.html): SMTP/POP3/IMAP and receive timeouts.
- [WSDL 1.1 Specification — Port Types and Operations](https://www.w3.org/TR/wsdl.html): operation patterns and input/output/fault messages.
- [HTTP Semantics — RFC 9110, `15.3.3`](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3): meaning of `202 Accepted`.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): delivery, acknowledgement, transactions, and messaging semantics.

**Conclusion:** Designing **one-way messages, responses, and wait time limits** in **SPRING_WEB_SERVICES** starts with picking the right WSDL MEP, then defining what transport acknowledgments, SOAP responses/Faults, and business completion mean. HTTP 202 or JMS send completion confirms only a transport milestone; a client timeout does not prove the server stopped; retrying without idempotency creates duplicate side effects. With Spring-WS, configure `WebServiceTemplate`/senders for the right transport, bound every wait layer, keep correlation and business request IDs separate, manage async state, and handle late replies, redelivery, and Faults per contract. Only when these conditions are tested over real HTTP/JMS beyond the mock message layer will SOAP integrations behave reliably under slow responses, transport disruptions, or long-running tasks.
