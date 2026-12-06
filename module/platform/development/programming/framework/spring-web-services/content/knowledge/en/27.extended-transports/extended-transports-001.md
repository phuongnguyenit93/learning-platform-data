# Decoupling SOAP Processing from HTTP and Checking Version-Supported Transports

## 1. Scenario: The Same SOAP Contract, but Not Every Request Travels Over HTTP

An ordering system has implemented a **Spring Web Services (Spring-WS)** service using a **contract-first** approach: an XSD defines `SubmitOrderRequest`/`SubmitOrderResponse`, a WSDL publishes the operation, JAXB maps XML to Java, and an `@Endpoint` handles business logic. Initially, partners call it over HTTPS:

```text
SOAP client --HTTPS POST /ws/orders--> Spring-WS endpoint
```

Later, the company wants to add a channel to receive SOAP over a **JMS queue** to reduce reliance on direct HTTP connections and integrate with an existing broker:

```text
SOAP client --JMS queue--> Broker --> Spring-WS endpoint
```

Do you have to rewrite the XSD, JAXB models, and business logic? **Not necessarily.** Spring-WS has an architecture that separates **XML/SOAP message processing** from several **transport adapter** layers. However, this does **not** mean every transport is supported by default in every version, or that you can switch from HTTP to JMS simply by changing a URI.

For example, the operational questions are completely different:

- HTTP request/response uses sockets and HTTP status codes; JMS uses queues/topics, acknowledgements, redelivery, correlation, and reply destinations.
- HTTPS verifies the server via TLS; a broker has its own security/ACL and sometimes separate TLS.
- A WSDL 1.1 SOAP/HTTP binding does not automatically describe all JMS/email semantics.
- A SOAP Fault is **message content**, whereas HTTP 500, broker timeouts, or JMS redelivery are **transport behavior**.
- A client/Spring-WS version might support `JmsMessageSender`, yet the project may lack `spring-ws-support` or use an incompatible JMS API.

This lesson belongs to the **Extended Transports** chapter of the `SPRING_WEB_SERVICES` module. The knowledge applies to contract-first SOAP services, XSD/WSDL, JAXB, endpoints, SOAP Faults/interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the boundary between **SOAP Envelope/Body/Header**, Spring-WS dispatch, and HTTP/JMS/mail transports.
2. Understand the roles of `WebServiceMessage`, `WebServiceMessageFactory`, `MessageContext`, `WebServiceMessageReceiver`, `MessageDispatcher`, and `WebServiceMessageSender`.
3. Distinguish client and server configurations: `MessageDispatcherServlet` for HTTP, `WebServiceMessageListener` for JMS, and `MailMessageReceiver` for email in versions that support them.
4. Know how to **verify which transports are actually supported by the version and classpath**, rather than inferring from old blog posts or IDE imports.
5. Design message exchange patterns for synchronous HTTP, JMS request/reply or asynchronous messaging, correlation IDs, retry/ack/DLQ, and idempotency.
6. Control transport-specific headers/destinations without coupling business code to HTTP.
7. Preserve the XML contract when changing transports while **distinguishing WSDL binding, endpoint address, and delivery protocol**.
8. Build a two-tier test suite: SOAP endpoint logic with mocks and transport adapters with broker/network integration.

## 2. What Does “SOAP Is Independent of HTTP” Mean Exactly?

SOAP defines an **XML Envelope** structure with a Header, Body, and Fault. HTTP is one of the mechanisms for carrying SOAP messages, **not a mandatory part of every SOAP Envelope**.

### 2.1. A SOAP Message and an HTTP Response Are Two Different Objects

A SOAP 1.1 message:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

When sent over HTTP, a protocol layer is added:

```http
POST /ws/orders HTTP/1.1
Host: soap.partner.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

These are **illustrative** HTTP request headers; the SOAP Envelope resides in the body below them. With JMS, the SOAP payload may reside in a `BytesMessage` instead of an HTTP body, so **there is no automatic equivalent to an HTTP status line or HTTP `Content-Type`**.

### 2.2. What Can Be Kept, and What Must Be Redesigned?

| Component | Can it be kept when moving HTTP → JMS? | Notes |
| --- | --- | --- |
| XSD request/response schema | **Usually yes** | Keep the same QName/version when sharing the data contract |
| SOAP Envelope version | Conditionally | Both sides must use the same SOAP 1.1/1.2 message factory |
| JAXB generated classes | **Usually yes** | Do not inject transport metadata into the JAXB domain model |
| `@Endpoint` / `@PayloadRoot` | **Reusable** | Dispatcher/endpoint mappings are configured accordingly |
| Business service | **Should be reused** | Should not read `HttpServletRequest` directly |
| SOAP Fault payload | Possible | Delivery/ack and transport-level failure semantics differ |
| HTTP URL/`SOAPAction` header | **Not automatically preserved** | JMS destinations/metadata are a separate concern |
| HTTP status codes | **No** | JMS uses ack/transactions/error routing/DLQ |
| WSDL SOAP/HTTP binding | **Cannot be treated as a JMS binding** | Contract publication must accurately describe transport-specific deployment |
| Authentication | Not automatic | Broker TLS/ACL differs from HTTPS/mTLS; WS-Security can work across transports |
| Metrics, timeouts | Conceptually yes | Measurement and configuration differ |

### 2.3. Transport-Agnostic Does Not Mean Transport-Invisible

An endpoint can process the same payload across multiple adapters. However, information such as **HTTP source address**, **JMS correlation ID**, and **mail sender** still belongs to the transport. If a business rule needs tenant/partner identity, provide **a trustworthy abstraction** after authentication rather than reading arbitrary headers directly.

**Transport independence is a bounded architectural decision**, not a promise that every header, response timing, and error behaves identically across HTTP, JMS, and email.

## 3. How Spring-WS Decouples Transports

### 3.1. Conceptual Server Flow

```mermaid
flowchart TD
    H["HTTP/HTTPS\nMessageDispatcherServlet"] --> A["Transport adapter"]
    J["JMS queue\nWebServiceMessageListener"] --> A
    M["Email\nMailMessageReceiver"] --> A
    A --> F["WebServiceMessageFactory\nSOAP Message"]
    F --> C["MessageContext"]
    C --> D["SoapMessageDispatcher\nEndpointMapping/Interceptors"]
    D --> E["@Endpoint\nJAXB payload"]
    E --> S["Business Service"]
    E --> R["SOAP response / Fault"]
    R --> A
```

This diagram illustrates the **logical architecture**. In actual runtime execution, the adapter/receiver may create the message from input before calling `WebServiceMessageReceiver`; the exact order of security/validation/response writing depends on the transport and pipeline.

### 3.2. Key Abstractions

| API/class | Role | Depends on HTTP? |
| --- | --- | --- |
| `WebServiceMessage` | Represents an XML/SOAP message | Not tied to HTTP |
| `SoapMessage` | SOAP-specific header/body/fault API | Tied to SOAP, not HTTP-specific |
| `WebServiceMessageFactory` | Parses/creates `WebServiceMessage` | Not necessarily HTTP |
| `MessageContext` | Holds request/response and processing state | Not necessarily HTTP |
| `WebServiceMessageReceiver` | Server-side receiver accepting context from transport adapter | Transport-neutral interface |
| `SoapMessageDispatcher` | Maps to endpoints, interceptors, exception handling | Primarily SOAP/endpoint |
| `EndpointMapping` | Selects handler by payload/action/... | Not bound to HTTP URLs |
| `WebServiceMessageSender` | Client-side factory creating `WebServiceConnection` for a URI | **Transport-specific implementation** |
| `WebServiceConnection` | Abstract request/response connection | Implementation depends on HTTP/JMS/mail |
| `TransportContext` | Accesses underlying connection when needed | Contains transport-specific data |

**The most important separation:** `MessageDispatcher` processes `MessageContext`, while the transport layer reads and writes bytes/messages from an HTTP servlet, JMS broker, or mail store.

### 3.3. HTTP Server: `MessageDispatcherServlet`

For HTTP, the servlet layer receives requests and connects them to the Spring-WS dispatcher:

```text
HTTP POST
  -> Servlet container
  -> MessageDispatcherServlet
  -> SOAP message factory
  -> SoapMessageDispatcher
  -> @PayloadRoot endpoint
  -> SOAP response/Fault
  -> HTTP response
```

`MessageDispatcherServlet` is also convenient for dynamically publishing WSDLs over HTTP when configured. However, **SOAP business processing** can exist independently of whether an HTTP servlet is registered.

### 3.4. JMS Server: `WebServiceMessageListener`

In Spring-WS **4.1.4**, `org.springframework.ws.transport.jms.WebServiceMessageListener` is a `jakarta.jms` `SessionAwareMessageListener` and requires:

- A JMS `ConnectionFactory`;
- A Spring `MessageListenerContainer`;
- A `WebServiceMessageFactory`;
- A `WebServiceMessageReceiver`, typically `SoapMessageDispatcher`;
- A configured broker and destination.

```text
JMS RequestQueue
    -> listener container
    -> WebServiceMessageListener
    -> SOAP message factory
    -> SoapMessageDispatcher
    -> @Endpoint
    -> SOAP reply/Fault (depending on request/reply policy)
```

This is **not** an ordinary `@JmsListener` receiving a `String` and calling a business method directly. The Spring-WS listener is an adapter that converts a JMS message into a **SOAP WebServiceMessage** and hands it to the SOAP dispatch pipeline.

### 3.5. Client: `WebServiceTemplate` and `WebServiceMessageSender`

`WebServiceTemplate` accepts a target `URI` (default URI or per-call URI), then uses the matching message sender:

```text
JAXB request
    -> WebServiceTemplate
       -> WebServiceMessageFactory
       -> ClientInterceptor / WS-Security
       -> WebServiceMessageSender
          -> HTTP URLConnection / HttpClient / JMS / Mail / ...
       <- response/Fault if exchange pattern has a reply
    -> JAXB response / Fault handling
```

Changing `defaultUri` from `https:` to `jms:` is **not enough** if `WebServiceTemplate` only has an HTTP sender. You need a sender that actually supports the URI, along with provider dependencies and a broker connection.

### 3.6. Mistakes from Leaking Transport Details into Business Code

An example to avoid in core services:

```java
// Anti-pattern: business code depends on HTTP across all transports.
public OrderStatus getOrder(
        GetOrderRequestType request,
        jakarta.servlet.http.HttpServletRequest httpRequest) {
    String caller = httpRequest.getHeader("X-Partner");
    // ...
    return findOrder(request.getOrderId());
}
```

When running over JMS, `HttpServletRequest` does not exist. Instead:

```java
public record AuthenticatedPartnerContext(
    String partnerId,
    String correlationId,
    String channel
) {}

public interface OrderQueryService {
    OrderStatus getOrder(
        String orderId,
        AuthenticatedPartnerContext caller
    );
}
```

**Note:** `AuthenticatedPartnerContext` must be **constructed from a trustworthy authentication/authorization mechanism**, not by copying a self-declared client header and labeling it “authenticated”.

## 4. Transport Map: What Is Confirmed in Spring-WS 4.1.4?

The Spring-WS **4.1.4 reference documentation, published 2026-06-10**, documents client/server transports and distinguishes the `spring-ws-core` module from `spring-ws-support`.

| Transport | Components described in 4.1.4 docs/Javadoc | Requirements to run |
| --- | --- | --- |
| HTTP/HTTPS server | `MessageDispatcherServlet`; embedded HTTP handler depending on config | Servlet/web server, Spring-WS core, message factory |
| HTTP/HTTPS client | `HttpUrlConnectionMessageSender`, `HttpComponents5MessageSender`, `JdkHttpClientMessageSender`, and other API options | HTTP client implementation, TLS/auth/timeout |
| JMS client | `JmsMessageSender` | `spring-ws-support`, Spring JMS, **Jakarta JMS** provider/connection factory |
| JMS server | `WebServiceMessageListener` + listener container | `spring-ws-support`, JMS broker, message factory, dispatcher |
| Email client | `MailMessageSender` | `spring-ws-support`, mail provider + SMTP/POP3/IMAP configuration |
| Email server | `MailMessageReceiver` | `spring-ws-support`, mail folder/polling/SMTP |
| Embedded HTTP server | `SimpleHttpServerFactoryBean` + `WebServiceMessageReceiverHttpHandler` | Corresponding embedded server API/config |
| XMPP | `XmppMessageSender` and server-side transport classes in reference | `spring-ws-support`, XMPP library/server, and **compatibility validation** |

**Key implementation takeaway:** “a class appears in Javadoc” is evidence that **the API is published in that artifact/version**; it **does not prove** that your project's runtime dependencies, broker, drivers, security, classpath, and integration tests work.

### 4.1. Be Careful When Applying Old Examples

Spring-WS 2.x/3.x examples may use:

```text
javax.jms.*
javax.mail.*
org.apache.http.* (HttpClient 4)
Spring Framework 5
```

In a Spring-WS 4.x stack, you typically encounter:

```text
jakarta.jms.*
Jakarta Mail APIs depending on dependencies
Spring Framework 6.x
Java 17+
Apache HttpClient 5 APIs if choosing the corresponding sender
```

According to the **4.1.4** reference documentation, the runtime requires **Java 17** and is built on **Spring Framework 6.x**. Do not copy a `javax.jms.Session` snippet from an old post to run in 4.1.4's `WebServiceMessageListener`, which declares `jakarta.jms.Session`.

### 4.2. Do Not Conflate “Listed” with “Supported for Your Use Case”

Having `MailMessageSender` does not mean email transport is suitable for a payment API requiring sub-second latency, strict deadlines, precise retries, or synchronous responses. Similarly, having `XmppMessageSender` in the API does not guarantee that XMPP library/security/SASL versions fit your current production environment.

A valid support conclusion must record **artifact version + class + dependency/provider + test result + limitation**; do not simply check off “Spring-WS supports JMS”.

## 5. Five-Layer Process to Verify Transport Support on Your Deployed Version

Never answer “yes” or “no” based solely on an online example. Verify across **five layers**, and record the date and version so the conclusion remains auditable.

### 5.1. Layer 1 — Identify the Exact Spring-WS Version

In a Maven project:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.ws,org.springframework
```

If the output is long, narrow it to specific artifacts:

```bash
mvn dependency:tree \
  -Dincludes=org.springframework.ws:spring-ws-core

mvn dependency:tree \
  -Dincludes=org.springframework.ws:spring-ws-support
```

These are **commands for learners to run in a Maven project**, not actual outputs from this lesson. Check `spring-ws-core`, `spring-ws-support`, `spring-xml`, Spring Framework, and the Java runtime — especially when using Spring Boot dependency management.

Do not infer the Spring-WS version from the name `spring-boot-starter-web-services` without checking the dependency tree or resolved artifacts.

### 5.2. Layer 2 — Open the Exact Reference/Javadoc for That Version

Verified APIs in Spring-WS 4.1.4:

```text
org.springframework.ws.transport.WebServiceMessageSender
org.springframework.ws.transport.jms.JmsMessageSender
org.springframework.ws.transport.jms.WebServiceMessageListener
org.springframework.ws.transport.mail.MailMessageSender
org.springframework.ws.transport.mail.MailMessageReceiver
org.springframework.ws.transport.xmpp.XmppMessageSender
```

Sources:

- Spring-WS 4.1.4 Reference, sections `5.2 Transports` and `6.1.1 URIs and Transports`.
- Spring-WS 4.1.4 Javadoc for each class/constructor/setter.

**Select docs matching the running artifact**, rather than jumping to `current`/`SNAPSHOT` when a project is pinned to 3.x or 4.0.x.

### 5.3. Layer 3 — Check Modules and Transitive Dependencies

`spring-ws-core` does not guarantee all JMS/mail/XMPP classes are present. The 4.1.4 documentation notes that **`spring-ws-support` contains the additional transports**. A project with only the HTTP starter may not pull these dependencies.

Items to verify:

- Is `spring-ws-support` on the compile/runtime classpath?
- Does `spring-jms` match the Spring Framework version?
- Is the JMS API `jakarta.jms` or `javax.jms` in the specific stack?
- Does the `ConnectionFactory` implement a JMS API compatible with the listener/container?
- Do SAAJ/JAXB/XML message factories work on the current Java runtime?
- For Mail/XMPP: do the provider, protocol library, TLS/auth, and modules exist?

A compiling dependency does not prove runtime compatibility if the classpath or container supplies a different class version.

### 5.4. Layer 4 — Confirm the Exact API Signatures

For example, in Spring-WS 4.1.4, Javadoc confirms:

```java
new JmsMessageSender(jakartaJmsConnectionFactory);
jmsSender.setReceiveTimeout(5_000);
```

`JmsMessageSender` also has `supports(URI, UriSource)` to check whether a URI matches the transport and URI source. Note:

- `supports(...)` returning `true` only confirms **the sender accepts the URI type/destination structure under its policy**.
- It **does not prove** that the broker is running, the user has permission to send to the queue, replies return, or network/TLS is valid.
- The 4.1.4 Javadoc marks the older `supports(URI)` as **deprecated**, recommending `supports(URI, UriSource)` introduced in **3.1.9**.

### 5.5. Layer 5 — Run Smoke/Integration Tests on the Real Stack

The system must demonstrate at least:

1. `ConnectionFactory` connects to the broker using the test environment's actual user/credentials.
2. The sender delivers a SOAP `BytesMessage` to the target destination.
3. The listener container receives the message, creates a `WebServiceMessage`, and dispatches to the right `@Endpoint`.
4. A SOAP Fault is returned through the appropriate reply mechanism (when request/reply is used).
5. Correlation, timeout, redelivery, and DLQ operate according to the operational contract.
6. No duplicate side effects occur when the broker redelivers.
7. TLS/ACL and WS-Security policies apply properly on both sender and receiver.

### 5.6. Compatibility Matrix Template to Keep in the Project

| Field | Example record |
| --- | --- |
| Spring-WS version | `4.1.4` (**only an example checked against docs**) |
| Spring Framework | Application's resolved version |
| Java | Vendor + build + actual runtime version |
| Transport | JMS request/reply |
| Spring-WS class | `JmsMessageSender` + `WebServiceMessageListener` |
| Dependency | `spring-ws-support`, `spring-jms`, matching provider |
| API namespace | `jakarta.jms.*` for the 4.1.4 example |
| Broker/provider | Name/version in the environment |
| URI | `jms:Orders.Request?replyToName=Orders.Reply` |
| Reply mode | Temporary queue or named queue |
| Message type | `BytesMessage` |
| Authn/ACL | Broker identity/allowed destinations |
| Fault/retry | SOAP Fault vs JMS nack/redelivery/DLQ |
| Integration test | Pass/Fail + build ID/date |
| Unverified | Specific edge cases or constraints |

**Do not** use a template containing “Pass” to claim your environment passed; the table must be filled from real test results.

## 6. Contract-First: Keep the Payload Contract, Verify Transport Binding Separately

Suppose the XSD defines:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="ord:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="ord:GetOrderResponseType"/>
</xs:schema>
```

`GetOrderRequest` has the QName:

```text
{urn:example:orders:v1}GetOrderRequest
```

Whether a request arrives via HTTP or JMS, the SOAP Body root can still keep **the same QName and the same XSD**.

### 6.1. SOAP Envelope Does Not Automatically Carry HTTP Headers

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

This is the SOAP payload processed by the application. When sent over HTTP, the HTTP request carries metadata like `SOAPAction` and `Content-Type`. When sent over JMS, the broker uses JMS destination, message ID, correlation ID, reply-to destination, delivery mode, and headers/properties.

Do not stuff an HTTP `SOAPAction` into JMS properties and assume every endpoint mapping will interpret it like HTTP `SOAPAction`. If routing requires an action, agree on a **SOAP message header (such as WS-Addressing Action)** or a transport mapping that is genuinely supported, and test it.

### 6.2. WSDL `soap:binding` Still Means HTTP

A WSDL 1.1 file typically contains:

```xml
<!-- Excerpt: omits definitions, messages, portType... -->
<wsdl:binding
    name="OrdersSoap11HttpBinding"
    type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

`transport="http://schemas.xmlsoap.org/soap/http"` describes a **SOAP/HTTP binding**, not “any kind of XML delivery”. If the application adds a JMS endpoint, **do not** simply do:

```xml
<!-- Semantically wrong: keeps the HTTP binding while changing the address to JMS
     and claiming the WSDL supports JMS. -->
<soap:address location="jms:Orders.Request"/>
```

Many WSDL clients and code-generation tools expect HTTP semantics when the binding states HTTP. Document separately the **JMS URI, provider, reply strategy, QoS, correlation, and fault handling**, and choose a WSDL extension/binding **actually supported by both sides** when publishing a non-HTTP contract.

### 6.3. One Service Can Have Multiple Deployment Bindings

Conceptual design:

```text
Logical operation:
  GetOrder(GetOrderRequest) -> GetOrderResponse

SOAP XML contract:
  namespace = urn:example:orders:v1
  request QName = {urn:example:orders:v1}GetOrderRequest

Deployment A:
  SOAP 1.1 / HTTP(S)
  URL = https://api.example.org/ws/orders

Deployment B:
  SOAP 1.1 / JMS
  Request destination = Orders.Request
  Reply destination = Orders.Reply
  Broker/provider details = agreed out of band
```

The same logical operation can be served through two adapters, but **this requires explicit design and configuration**, not a toggle that enables all transports in Spring-WS.

### 6.4. JAXB and `@PayloadRoot` Handle the Payload, Not the Transport

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrdersService ordersService;

    public OrdersEndpoint(OrdersService ordersService) {
        this.ordersService = ordersService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponseType getOrder(
            @RequestPayload GetOrderRequestType request) {

        return ordersService.getOrder(request.getOrderId());
    }
}
```

This is an endpoint skeleton using **hypothetical** JAXB classes and an application-defined `OrdersService`. Depending on XJC/global element bindings and adapters, the response may require `JAXBElement<GetOrderResponseType>`/`@XmlRootElement`; do not copy this method blindly without checking your schema.

The endpoint **does not call `HttpServletRequest`**; it receives the JAXB payload from the SOAP dispatcher. If endpoint mappings/adapters and the JAXB context are configured for both HTTP and JMS, the same business logic can be reused.

### 6.5. Parts That Still Must Be Versioned Outside XSD

- SOAP 1.1/1.2 message factory and XML Envelope namespace.
- WSDL binding/location and client deployment metadata.
- WS-Addressing version/action URI if used.
- JMS provider/destination format/reply strategy.
- Transport security (HTTPS/mTLS or broker TLS/SASL/ACL).
- Encoding, binary vs. text, attachment/MTOM capabilities.
- Retry/idempotency/delivery guarantees, timeout/SLA.

**Schema version ≠ transport version ≠ library version.** Moving from HTTP → JMS can keep XSD v1 while still requiring a supplemental deployment contract.

## 7. The `TransportContext` Boundary: When to Use It and When to Avoid It

Spring-WS provides `TransportContextHolder` to access the current `TransportContext`/`WebServiceConnection`. This is useful when an adapter needs genuine transport metadata, but **easily destroys endpoint independence if every connection is cast to HTTP**.

### 7.1. Risky Pattern

```java
// Anti-pattern: assumes every request arrives through an HTTP servlet.
TransportContext transportContext =
    TransportContextHolder.getTransportContext();

HttpServletConnection http =
    (HttpServletConnection) transportContext.getConnection();

String sourceAddress =
    http.getHttpServletRequest().getRemoteAddr();
```

This may be valid in an **HTTP-only adapter**, but causes a `ClassCastException` or null context on the JMS/mail path. It should not appear in a core business service or shared endpoint.

### 7.2. Designing Dedicated Adapters

```java
public interface CallerContextResolver {
    AuthenticatedPartnerContext resolve();
}

public record AuthenticatedPartnerContext(
    String partnerId,
    String correlationId,
    String transport
) {}
```

Each transport adapter is responsible for constructing an **authenticated** context, for example:

- HTTP: verified principal/token, mTLS identity trusted by the gateway/container.
- JMS: broker-verified user/workload identity or policy-verified signed SOAP identity.
- Email: authenticated mailbox + **message-level signature** if the mail source is not sufficiently trusted.

Never trust `JMSCorrelationID`, HTTP `X-Partner`, or mail `From` as an authenticated sender identity merely because they contain a value.

### 7.3. Boundary for Timeouts and Observability

A business service can accept a `RequestExecutionContext` carrying a **normalized** deadline/correlation ID. The HTTP adapter translates the HTTP deadline; the JMS adapter translates message age/TTL or request SLA. Core services never directly read `HttpServletRequest` or `jakarta.jms.Message`.

## 8. JMS Client with `JmsMessageSender` (Spring-WS 4.1.4 Example)

JMS is the clearest illustration of **changing the transport while preserving the SOAP contract**. The client side uses `WebServiceTemplate` just like HTTP, but swaps the message sender.

### 8.1. Reading JMS URIs in Spring-WS

The 4.1.4 Javadoc describes the format:

```text
jms:<destination>[?param-name=param-value][&param-name=param-value]
```

Examples:

```text
jms:Orders.Request
jms:Orders.Request?replyToName=Orders.Reply
jms:Orders.Request?deliveryMode=PERSISTENT&priority=4
jms:Orders.Request?messageType=TEXT_MESSAGE
```

Parameters listed in the 4.1.4 Javadoc:

| Parameter | Purpose |
| --- | --- |
| `deliveryMode` | `PERSISTENT` or `NON_PERSISTENT` when sending requests |
| `messageType` | `BINARY_MESSAGE` (default) or `TEXT_MESSAGE` |
| `priority` | JMS message priority from 0–9 |
| `replyToName` | Name of reply destination; if omitted, defaults to a **temporary queue** |
| `timeToLive` | Request message TTL in milliseconds |

**These URIs are examples for the Spring-WS JMS sender**, not universal JMS URIs with identical meaning across every library.

### 8.2. Why Prefer `BytesMessage`?

Per the 4.1.4 reference/Javadoc, `JmsMessageSender` sends **`BytesMessage`** by default. `TextMessage` can be enabled via URI parameter, but `BytesMessage` is usually more suitable for SOAP because it:

- Preserves the exact byte sequence/charset serialized by the SOAP message factory.
- Avoids discrepancies during String/encoding conversion.
- Handles attachments better depending on supported transport/message factory capabilities.

Do not assume every MTOM/SOAP attachment will automatically work across a broker. If binary attachments are used, **actually test message serialization, size, MIME boundaries, and JAXB/XOP** on both sender and receiver.

### 8.3. Java Client Configuration with Spring Beans

This example assumes the project already has a **valid `jakarta.jms.ConnectionFactory`** connected to a sandbox broker and a `Jaxb2Marshaller` pointing to the JAXB-generated package:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.jms.JmsMessageSender;

@Configuration
public class OrdersSoapJmsClientConfiguration {

    @Bean
    public JmsMessageSender ordersJmsMessageSender(
            ConnectionFactory connectionFactory) {

        JmsMessageSender sender =
            new JmsMessageSender(connectionFactory);
        sender.setReceiveTimeout(5_000); // milliseconds
        return sender;
    }

    @Bean
    public WebServiceTemplate ordersJmsWebServiceTemplate(
            SaajSoapMessageFactory soapMessageFactory,
            Jaxb2Marshaller ordersJaxbMarshaller,
            JmsMessageSender ordersJmsMessageSender) {

        WebServiceTemplate template =
            new WebServiceTemplate(soapMessageFactory);

        template.setMarshaller(ordersJaxbMarshaller);
        template.setUnmarshaller(ordersJaxbMarshaller);
        template.setMessageSender(ordersJmsMessageSender);
        template.setDefaultUri(
            "jms:Orders.Request?replyToName=Orders.Reply"
        );
        return template;
    }
}
```

This is a **client adapter template** based on Spring-WS 4.1.4 APIs. The other beans must be provided:

- `SaajSoapMessageFactory` properly configured for SOAP 1.1/1.2 with a supported provider.
- `Jaxb2Marshaller` with context path/packages matching the XSD.
- `jakarta.jms.ConnectionFactory` from a real broker/provider.
- Security/TLS/broker credentials loaded from a secret source, never hardcoded.
- Destinations `Orders.Request`/`Orders.Reply` configured and authorized on the broker.

Do not assume Spring Boot auto-creates all of these beans solely by declaring `spring-boot-starter-web-services`.

### 8.4. Sending a JAXB SOAP Payload

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.client.core.WebServiceTemplate;

public final class OrdersJmsSoapGateway {

    private final WebServiceTemplate template;
    private final ObjectFactory objectFactory =
        new ObjectFactory();

    public OrdersJmsSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponseType getOrder(String orderId) {
        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId(orderId);

        JAXBElement<GetOrderRequestType> root =
            objectFactory.createGetOrderRequest(request);

        Object result = template.marshalSendAndReceive(root);
        if (result instanceof JAXBElement<?> element
                && element.getValue()
                    instanceof GetOrderResponseType response) {
            return response;
        }
        throw new IllegalStateException(
            "Unexpected SOAP JAXB response"
        );
    }
}
```

`ObjectFactory`, `GetOrderRequestType`, and `GetOrderResponseType` are **hypothetical JAXB model classes**. If the JAXB generator produces a direct `@XmlRootElement`-annotated response, the client must handle that case as well. Beyond checking the Java type, production code should verify the **response QName**, XSD contract, and SOAP Fault before mapping to a domain model.

This example uses **request/reply**; `marshalSendAndReceive` should not be used to treat a message as **fire-and-forget** when the contract has no response channel.

### 8.5. Default Timeout Must Be Explicitly Decided

The 4.1.4 `JmsMessageSender` Javadoc notes `DEFAULT_RECEIVE_TIMEOUT=-1`, which means waiting **without a timeout**. A production client should never accidentally block worker threads indefinitely when a reply does not arrive.

Choose a timeout aligned with the SLA, factoring in broker latency, processing time, and the operation's nature. If the client times out after the broker/server has already processed the request, **do not assume the server did not commit**.

### 8.6. Do Not Equate JMS `timeToLive` with Receive Timeout

`timeToLive` applies to the expiration lifetime of the JMS request message. `setReceiveTimeout(...)` controls how long the sender **waits to receive a reply**.

Two different values:

```text
JMS request TTL = 30s:
  The broker may consider the message expired after 30s.

Client receive timeout = 5s:
  The client gives up waiting for a reply after 5s.
```

A request may still sit in the broker or be processed **after the client has timed out**, depending on TTL, queue backlog, transactions, and processing. This is why correlation, status checks, and idempotency must be designed.

### 8.7. Temporary Reply Queue vs. Named Reply Queue

Omitting `replyToName` typically causes the 4.1.4 sender to use a **temporary queue**. This can suit direct request/reply, but requires considering connection lifetime and whether the broker supports temporary destinations.

Declaring:

```text
jms:Orders.Request?replyToName=Orders.Reply
```

does not automatically guarantee that multiple concurrent requests sharing a reply queue will correlate properly. Check:

- `JMSCorrelationID`/`JMSMessageID` relationship.
- Reply selectors and consumer behavior of the sender/provider.
- Whether multiple client instances share a single named reply queue.
- Expired replies, disconnects, duplicates, and dead-letter routing.

**Do not build a shared reply queue mechanism without testing concurrency and correlation matching of the framework/provider.**

## 9. JMS Server: Connecting the Broker Listener to the SOAP Dispatcher

The `JmsMessageSender` client is only half of the setup. The server side needs a matching **transport receiver** and endpoint mapping.

### 9.1. Processing Model

```mermaid
sequenceDiagram
    participant C as SOAP JMS client
    participant Q as JMS RequestQueue
    participant L as Spring JMS Listener Container
    participant W as WebServiceMessageListener
    participant D as SoapMessageDispatcher
    participant B as Orders Endpoint/Service
    participant R as JMS ReplyQueue
    C->>Q: BytesMessage with SOAP Envelope
    Q->>L: Broker delivers request
    L->>W: onMessage(message, session)
    W->>D: WebServiceMessage/MessageContext
    D->>B: @PayloadRoot GetOrderRequest
    B-->>D: GetOrderResponse
    D-->>W: SOAP response
    W->>R: JMS reply per policy
    R-->>C: Client receives/matches reply
```

In version 4.1.4, `WebServiceMessageListener` implements Spring's `SessionAwareMessageListener<jakarta.jms.Message>`. It converts a JMS `BytesMessage`/`TextMessage` into SOAP via `WebServiceMessageFactory` and invokes the receiver.

### 9.2. Bean-Level Listener and Message Receiver Configuration

Java example:

```java
import jakarta.jms.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.listener.DefaultMessageListenerContainer;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.transport.WebServiceMessageReceiver;
import org.springframework.ws.transport.jms.WebServiceMessageListener;

@Configuration
public class OrdersSoapJmsServerAdapter {

    @Bean
    public WebServiceMessageListener ordersJmsListener(
            WebServiceMessageFactory soapMessageFactory,
            WebServiceMessageReceiver ordersSoapReceiver) {

        WebServiceMessageListener listener =
            new WebServiceMessageListener();
        listener.setMessageFactory(soapMessageFactory);
        listener.setMessageReceiver(ordersSoapReceiver);
        return listener;
    }

    @Bean
    public DefaultMessageListenerContainer ordersJmsContainer(
            ConnectionFactory connectionFactory,
            WebServiceMessageListener ordersJmsListener) {

        DefaultMessageListenerContainer container =
            new DefaultMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.setDestinationName("Orders.Request");
        container.setMessageListener(ordersJmsListener);
        // Transaction/ack/concurrency settings must follow broker policy.
        return container;
    }
}
```

**This is an adapter snippet, not a standalone runnable application.** The `ordersSoapReceiver` bean must be a **`WebServiceMessageReceiver`/`SoapMessageDispatcher` configured with endpoint mappings, adapters/interceptors, and exception resolvers** from the Spring-WS context. Do not instantiate an empty `new SoapMessageDispatcher()` and expect it to discover all `@Endpoint` beans automatically.

In projects with multiple `WebServiceMessageReceiver` beans, use `@Qualifier` to select the right dispatcher. Likewise, choose the right `WebServiceMessageFactory` if the application uses SOAP 1.1 and SOAP 1.2 simultaneously.

### 9.3. `@Endpoint` and `@PayloadRoot` Beans Can Be Reused

When `SoapMessageDispatcher` is properly configured and receives the same contract QName, the endpoint in section 6.4 still handles:

```text
{urn:example:orders:v1}GetOrderRequest
```

Requests from both HTTP and JMS clients can reach **the same business service** if the application deliberately wires both transport adapters to the appropriate dispatcher/endpoint configuration.

### 9.4. Transactions and Acknowledgements Are Not SOAP Faults

The listener container/broker decides:

- Whether the session is transacted.
- When the message is acknowledged/committed.
- How redelivery behaves when a listener fails or rolls back.
- Delivery attempts, poison message handling, and DLQ policy.
- Acknowledgement regarding reply send success/failure.

A SOAP endpoint can also **validly produce a SOAP Fault** without throwing an exception to the listener container. In that case, the broker **does not automatically know** to roll back the request just because the SOAP Body contains a Fault.

Therefore:

**A business SOAP Fault and a JMS delivery failure are two independent outcomes.**

For instance, an `ORDER_NOT_FOUND` Fault can be treated as a valid response and the broker acknowledges the request. Conversely, a transient database error may require rollback/redelivery **if** transaction/idempotency policies and listener integration allow it.

### 9.5. Do Not Rely on a Single Boolean to Determine Whether a Transaction Committed

An exception occurring after the business service commits but before sending the JMS reply can cause the broker to redeliver the request. That is not proof the first transaction never ran.

To handle this:

- Define clear transaction boundaries.
- Use a stable business idempotency key.
- Persist processing state/transaction outcomes.
- Design a transactional outbox or equivalent mechanism if DB → broker consistency is required.
- Test duplicates/redelivery and lost-reply scenarios.

### 9.6. Queue or Topic?

A **queue** generally fits request/reply where one handler group processes each unit of work; a **topic** is for publish/subscribe fan-out. Do not turn a SOAP request/reply flow into a topic to “scale” when you want a single endpoint to process the request; consumer subscription semantics can cause multiple executions.

For JMS publishers, `setPubSubDomain(...)`/destination resolvers in Spring JMS and the URI/provider must be configured consistently; do not assume naming a destination “Topic” is sufficient.

## 10. Correlation: Three Types of IDs Often Confused

A SOAP request over JMS usually involves at least three identifiers:

| ID | Where it lives | Meaning |
| --- | --- | --- |
| `JMSMessageID` | JMS broker/header | Broker identification of the JMS message |
| `JMSCorrelationID` | JMS header | Links request to reply per application/provider rules |
| WS-Addressing `wsa:MessageID` | SOAP Header | SOAP message identifier at the WS-Addressing layer |
| Business `transactionId`/`idempotencyKey` | SOAP Body/Header per contract | Prevents duplicate side effects, business lookup |

They **do not synchronize automatically**. A message may be redelivered by the broker with altered JMS delivery properties, while the business transaction ID must remain stable to identify the same transaction.

### 10.1. A Request/Reply Flow Often Has Two Correlation Layers

```text
JMS layer:
  request JMSMessageID = broker-generated ID
  reply JMSCorrelationID = agreed ID to match the request

SOAP layer:
  request wsa:MessageID = SOAP message ID
  response wsa:RelatesTo = referenced SOAP request ID

Business layer:
  request transactionId = TX-100
  server deduplicates operations by TX-100 (+ caller/operation)
```

**Both JMS and WS-A mechanisms are not always required.** If a profile does not use WS-A, JMS correlation still works. When WS-A is present, the application may need to verify both layers to prevent reply mismatches.

### 10.2. Reply Mismatch Scenario

Two client instances A and B send requests to `Orders.Request` and wait on `Orders.Reply`. If the reply consumer does not filter `JMSCorrelationID` properly, A could read B's reply.

Therefore, test:

1. Two concurrent requests from different clients.
2. Broker redelivery or delayed replies.
3. Replies arriving after the original client's timeout.
4. Duplicate replies on a shared queue.
5. Ensuring no wrong-message selection occurs.

Never write consumer logic that “takes the first message in the reply queue” in a concurrent system.

### 10.3. Do Not Mechanically Use `JMSMessageID` as an Idempotency Key

A sender retrying a business action may generate a **new `JMSMessageID`**, yet it is still the same transaction. Conversely, broker redelivery might preserve the same ID or add redelivery metadata, so idempotency must be tied to **business semantics** and authorization, not just a transport ID.

### 10.4. WS-Addressing `ReplyTo` Is Not `JMSReplyTo`

`wsa:ReplyTo` is a SOAP Header EPR; `JMSReplyTo` is a JMS header/destination. In a non-HTTP integration they may relate according to a profile, but they **are not automatically synonymous or mapped bidirectionally** unless sender/receiver are explicitly configured and tested for it.

If supporting non-anonymous WS-Addressing replies, verify:

- Does a sender exist for the URI in the EPR?
- Is that destination allowed by security policy?
- Who actually sends the response (transport request/reply logic or a WS-A out-of-band dispatcher)?
- If both mechanisms are enabled, is there a risk of sending two replies?

## 11. Retries, Delivery Guarantees, Idempotency, and DLQ

### 11.1. “At-Least-Once Delivery” Does Not Become “Exactly-Once Business Execution” Automatically

A broker can redeliver a message when:

- The consumer crashes before acknowledgement;
- The session transaction rolls back;
- The network/connection resets;
- Sending the reply fails;
- Broker/consumer failover occurs.

If a `PayOrder` SOAP request writes a payment to the database before consumer ack, a redelivery could execute `PayOrder` again.

```mermaid
sequenceDiagram
    participant Q as JMS broker
    participant L as SOAP listener
    participant DB as Database
    Q->>L: PayOrder(TX-100)
    L->>DB: Commit payment TX-100
    DB-->>L: Commit OK
    Note over L: Crash before JMS ack
    Q->>L: Redelivery PayOrder(TX-100)
    Note over L: Must check idempotency/state
    L->>DB: Query existing result TX-100
    DB-->>L: Already processed
    L-->>Q: Reply cached result / ack per policy
```

### 11.2. Keep Four Concepts Separate

| Concept | Meaning |
| --- | --- |
| JMS delivery mode | Persistence hint for message storage per JMS provider/broker |
| JMS transaction/ack | Controls message reprocessing when consumer/transaction fails |
| Retry policy | When to retry an operation, broker send, or reply wait |
| Business idempotency | Prevents a logical transaction from causing multiple side effects |

**`PERSISTENT` does not mean “exactly-once payment”.** And `NON_PERSISTENT` does not mean “no duplicates”. These are separate axes.

### 11.3. Timeout-After-Commit Scenario

The client waits 5 seconds for a reply; the server receives the request at second 2 and commits at second 4, but the reply is delayed until second 6. The client sees a timeout.

Actual state:

```text
clientObservation = timeout
serverBusinessState = committed
replyState = late
outcomeFromClientPerspective = UNKNOWN
```

Correct action: query status by transaction ID or retry using a **server-supported idempotency key**. Never blindly retry `CancelOrder`/`PayOrder` assuming it was not processed.

### 11.4. DLQ for Poison Messages and Bounded Retries

An XSD-invalid SOAP request will not become valid after 100 redeliveries. Design:

- Classification of permanent errors (schema, auth, unsupported operation) vs. transient broker/DB errors.
- Bounded retry counts and appropriate backoff.
- A dead-letter queue (DLQ) for unprocessable messages per policy.
- Quarantine/redaction for sensitive data stored in the DLQ.
- Clear alerting and reprocessing procedures to avoid replaying side effects.

### 11.5. SOAP Fault vs. Broker Redelivery Policy

| SOAP outcome | Meaning | How should the broker handle it? |
| --- | --- | --- |
| Normal `GetOrderResponse` | Business success | Usually ack/commit if reply send succeeds |
| SOAP Fault `INVALID_ORDER_ID` | Permanent contract/business failure | Can send Fault reply and ack; do not retry indefinitely |
| SOAP Fault `ACCESS_DENIED` | Security rejection | Ack/quarantine per security policy, do not retry identically |
| SOAP Fault `TEMPORARY_UNAVAILABLE` | Transient service failure if contract defines it | Policy decides between Fault reply or rollback/redelivery |
| JVM crash before ack | Unknown status | Broker redelivery may occur; server must be idempotent |
| Reply lost | Client timeout, operation may have committed | Correlation/status lookup/idempotency |

The final decision is an **application + broker transaction policy**, not a single mandatory SOAP/JMS behavior applied to every service.

## 12. Email and XMPP: Having an API Does Not Mean Real-Time Request/Reply Suitability

### 12.1. Email Transport in Spring-WS 4.1.4

The 4.1.4 Reference describes:

- `MailMessageSender`: client builds a mail message from `WebServiceMessage`, sends via SMTP, and can wait for a reply via POP3/IMAP.
- `MailMessageReceiver`: server monitors a mailbox, converts mail to a SOAP message, and sends replies via SMTP.
- `MonitoringStrategy`: defaults to polling, described in the reference with a default interval of **five minutes**; can be configured for polling or IMAP IDLE when the mail server supports it.

Example URI:

```text
mailto:orders@example.org?subject=SOAP%20Request
```

The application also needs a `transportUri` to SMTP and a `storeUri` to POP3/IMAP. These values must follow proper secret/TLS policies; **never put SMTP passwords directly in source code or URI logs**.

### 12.2. Email Has Many Characteristics Unlike HTTP

| Aspect | HTTP sync | Email transport |
| --- | --- | --- |
| Delivery latency | Usually measured by request deadline/HTTP response | Can be slow due to mail routing/polling |
| Message order | Connection/request-level semantics | No request-stream ordering guarantee |
| Duplicates | Possible via client retry | Possible via mail delivery, retries, mailbox processing |
| Sender identity | TLS/auth/HTTP security | Mail `From` is **not self-authenticating**; requires mail-layer and message-layer trust |
| Reply | HTTP response on connection | New email from remote mailbox |
| Error handling | HTTP status + SOAP Fault | Bounce, undeliverable, timeout, SOAP Fault mail |
| Retention | Access logs/temp buffers per policy | Inbox/archive/backup/retention |

Therefore, email transport is usually better suited for agreed-upon **legacy/batch/asynchronous** workflows, not as a convenient substitute for low-latency synchronous APIs.

### 12.3. XMPP Transport

The 4.1.4 Reference also describes `XmppMessageSender` and `XmppMessageReceiver` based on Smack/XMPP. This transport may involve:

- XMPP server/account authentication;
- User/room/address semantics;
- Message delivery/reply mapping;
- Presence/network/session behavior;
- Server/library-dependent TLS/SASL/security protocols.

**Do not assume the existence of API classes equates to library/provider compatibility.** With XMPP in particular, verify resolved dependency versions, authentication protocols, hostname verification, and end-to-end SOAP interoperability.

### 12.4. An Embedded HTTP Server Is Still HTTP

Spring-WS includes `SimpleHttpServerFactoryBean`, `WebServiceMessageReceiverHttpHandler`, and `WsdlDefinitionHttpHandler` in the reference. This provides **an HTTP reception path without a full servlet container**, but **is not a non-HTTP transport**.

The 4.1.4 Reference notes that the embedded HTTP server is intended for **testing**. Do not treat it as a default production replacement for a hardened servlet container or gateway in enterprise systems.

### 12.5. MTOM Is Not a Transport Either

MTOM/XOP optimizes binary content within SOAP serialization. It is **not** a delivery protocol replacing JMS/HTTP/mail. Support for carrying attachments, MIME, size limits, and caching varies by `WebServiceMessageFactory` and sender/provider.

**Keep them distinct:** transport = message delivery channel; MTOM = binary data representation/packaging mechanism for SOAP.

## 13. Security When Moving from HTTPS to Brokers/Mail

### 13.1. Broker TLS Differs from HTTPS and XML Signature

A SOAP request may travel through:

```text
SOAP client --TLS--> JMS broker --TLS/TCP--> SOAP consumer
```

Independent layers:

| Mechanism | Protects | Does not automatically guarantee |
| --- | --- | --- |
| TLS/mTLS to broker | Protects client↔broker link, authenticates broker/client per config | End-to-end SOAP message integrity across all intermediaries |
| Broker ACL/authorization | Producer/consumer permissions on queue/topic | Whether caller is authorized for `CancelOrder` in business logic |
| WS-Security Signature | Integrity/authenticity of signed SOAP parts | Queue ACL or TLS endpoint identity |
| WS-Security Encryption | Confidentiality of encrypted SOAP parts | Broker backlog, retention, DLQ policy |
| XSD/JAXB validation | Payload conforms to contract | Sender trust/authorization |
| Input quotas | Byte limits/XML depth/attachments | Message security policy |

HTTPS may use a TLS server certificate and mTLS; a JMS broker uses TLS, SASL, or other credentials. **HTTP Basic/Bearer/mTLS authentication does not automatically migrate to JMS** by changing the URI.

### 13.2. Authenticating the Sender in a Broker

A JMS message has headers such as `JMSCorrelationID`, `JMSReplyTo`, and user properties. They are **not inherently authenticated identities** for business logic:

- A broker-authenticated producer may be mapped to a workload identity if the provider supports it and the mechanism is trustworthy.
- A JMS application property named `partnerId` can be self-asserted by the producer.
- `JMSReplyTo` may be a destination specified by the producer; verify permission to send to that destination.
- WS-Security signer identity (if required by contract) must be verified at the SOAP layer.

Similarly, an email `From` header or XMPP sender string does not replace message authentication and business authorization.

### 13.3. Out-of-Band `ReplyTo`/`FaultTo`: Risk of Connecting to Untrusted Destinations

In WS-Addressing, a request may carry:

```xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        jms:Orders.Replies
    </wsa:Address>
</wsa:ReplyTo>
```

This is a logical EPR example, **not proof that every stack accepts `jms:` in every WSDL/profile**. If a server can open outbound connections to a URI **supplied by a remote client**, there is a risk of being tricked into sending messages/network traffic to unauthorized destinations.

In Spring-WS 4.1.4, `WebServiceMessageSender` provides the API:

```java
boolean supports(
    URI uri,
    WebServiceMessageSender.UriSource uriSource
);
```

`UriSource.APPLICATION` denotes an application-controlled URI; `UriSource.REMOTE` denotes a URI influenced by a remote sender. The Javadoc states that senders apply **stricter checks** for `REMOTE`.

Example:

```java
import java.net.URI;
import org.springframework.ws.transport.WebServiceMessageSender;

URI destination = URI.create("jms:Orders.Replies");

boolean allowed = jmsSender.supports(
    destination,
    WebServiceMessageSender.UriSource.REMOTE
);
```

`jmsSender` is a configured `JmsMessageSender`. This check only confirms **the URI is allowed by the sender**, not broker ACLs or whether the destination actually exists.

### 13.4. `DestinationPolicy` and Allowlists

The 4.1.4 Javadoc for `JmsMessageSender` states that by default it checks destination/reply-to names for indirection patterns like JNDI/LDAP/RMI when the URI is remote-controlled. The `setDestinationPolicy(...)` API allows adding custom allowlists and rules.

For an enterprise application, you might permit only:

```text
Allowed reply destinations:
  Orders.Replies.PartnerA
  Orders.Replies.PartnerB

Disallowed:
  Any unregistered or unauthorized destination
```

Do not install a custom policy that “relaxes” default checks without understanding the security implications. When adding valid names, combine rules **at the same security boundary**, and test remote-supplied URIs alongside broker ACLs.

### 13.5. Security Interceptors Must Run Before Out-of-Band Dispatch

The 4.1.4 Reference notes for WS-Addressing non-anonymous `ReplyTo`/`FaultTo` that security interceptors must execute before the addressing interceptor so an unauthenticated request cannot cause the server to send a Fault to an attacker-specified URL/destination. Spring-WS documents ordering mechanisms for `Wss4jSecurityInterceptor` and `AddressingEndpointInterceptor`.

Applications still need:

- Exact verification of security profile, signed parts, and caller authorization.
- Destination allowlist/denylist restricting schemes, names, and external networks.
- Broker ACLs, TLS, and certificate validation on the sender.
- Rate limiting/concurrency controls against request storms and reply floods.
- Never trusting a user-supplied `FaultTo` before authentication merely because the XML is well-formed.

**A syntactically valid reply destination is not necessarily a business-authorized destination.**

### 13.6. XML Security and Data Persisted Longer in a Broker

With HTTP, requests usually have a short connection-bound lifecycle; with JMS, SOAP messages may remain in queues/DLQs much longer. To reduce risk:

1. Limit message bytes, XML nesting depth, entity expansion, and attachments.
2. Disable XXE/external DTDs in the actual parser used.
3. Apply storage encryption/retention/deletion policies on the broker.
4. Never log raw SOAP Bodies, `wsse:Security`, keys, or bearer tokens.
5. Use WS-Security encryption/signing when protecting content across intermediaries.
6. Configure timestamp/replay policies for real queue delays; do not set unreasonable windows that reject legitimate queued traffic.

### 13.7. Do Not Treat Multiple Protection Layers as “the Same Certificate”

A JMS broker has its own TLS server certificate; the SOAP signer has its own X.509 certificate; SOAP payload recipient encryption may use another certificate. The broker client's keystore/truststore is not automatically used by WSS4J to verify SOAP signatures. Explicitly configure each key's purpose.

## 14. SOAP Faults vs. Transport Errors: Classifying Accurately

### 14.1. Multi-Transport Error Matrix

| Scenario | Is there SOAP Fault XML? | What does the client see? |
| --- | --- | --- |
| Endpoint throws business exception, resolver builds Fault | **Yes**, if message is processed into a Fault | `SoapFaultClientException` or custom resolver when response is received |
| HTTP 401/403 before SOAP | Usually no | HTTP transport/security error |
| HTTP 502 HTML from proxy | No | HTTP protocol/transport error; do not JAXB-unmarshal HTML |
| JMS broker missing queue | No | JMS destination/access exception |
| JMS send cannot connect to broker | No | JMS/transport I/O failure |
| JMS request processed, reply lost | Unknown | Receive timeout; **outcome unknown** |
| JMS request redelivered | Not necessarily | Risk of duplicate business execution without idempotency |
| JMS listener receives malformed SOAP | Possibly no | Parser failure, rollback/ack/DLQ per policy |
| JMS listener receives valid SOAP but no endpoint mapping | May create Fault/dispatch error | Depends on exception mapping and reply |
| Mail SMTP accepts, reply never reaches inbox | Unknown | Timeout, mail routing/bounce, or message lost |
| Invalid WS-Security signature in SOAP | May return security Fault | SOAP Fault if pipeline can send reply |
| Wrong JAXB response QName | Not necessarily a SOAP Fault | XML mapping/unmarshal error |

### 14.2. A SOAP Fault Is Not a JMS Nack

A SOAP Fault can be **a successfully processed response at the delivery layer**:

```xml
<soap:Fault
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <faultcode>soap:Client</faultcode>
    <faultstring>Order ID is invalid</faultstring>
</soap:Fault>
```

This is an **illustrative Fault excerpt** that must be wrapped in a valid SOAP Envelope/Body during actual transmission. A JMS consumer may generate the Fault and then acknowledge the message. The broker does not interpret “Client fault” semantics to roll back automatically.

### 14.3. Do Not Treat a Timeout as a Definite Server Failure

If `WebServiceTemplate.marshalSendAndReceive(...)` throws an exception because no JMS reply arrived within 5 seconds:

```text
Known:
  Client did not receive a response within the timeout.

Unknown:
  Did the server receive the request?
  Did the server commit the DB?
  Was the reply sent but delayed?
  Did the broker redeliver?
```

Hence the need for correlation IDs + transaction status/query APIs + idempotency keys. In particular, never retry operations with side effects based solely on exception class.

### 14.4. Fault Detail and Schema Do Not Change Because of JMS

If the system defines a Fault Detail in XSD, its QName/code must uphold the contract regardless of whether the transport is HTTP or JMS:

```xml
<err:OrderError
    xmlns:err="urn:example:orders:fault:v1">
    <err:code>ORDER_NOT_FOUND</err:code>
    <err:requestId>req-42</err:requestId>
</err:OrderError>
```

However, **how the Fault reaches the client**, deadlines, and broker acknowledgements can differ. Do not translate a JMS exception into `ORDER_NOT_FOUND`, because a transport failure does not prove a business outcome.

### 14.5. Three Outcomes for Side-Effecting Operations

```text
SUCCESS:
  Valid SOAP response; business outcome confirmed.

KNOWN_FAILURE:
  Clear business SOAP Fault or request rejected prior to sending.

OUTCOME_UNKNOWN:
  Delivery may have occurred, but no sufficient confirmation response arrived.
```

For `OUTCOME_UNKNOWN`, prefer querying status or retrying through an idempotent protocol agreed upon by both parties.

## 15. Observability and Monitoring for Extended Transports

### 15.1. Metrics to Keep Separate

| Metric | HTTP | JMS | Mail |
| --- | --- | --- | --- |
| Inbound request count | HTTP POST count | Messages consumed | Incoming mailbox messages |
| Latency | HTTP request duration | Queue wait + processing + reply wait | SMTP/IMAP delivery + processing |
| Backlog | Open/in-flight requests | Queue depth/consumer lag | Mailbox unread/processing age |
| Retries | Client retry/proxy | Broker redelivery/DLQ | SMTP retry/re-poll |
| Errors | HTTP status + SOAP Fault | Broker/JMS errors + SOAP Fault | SMTP/IMAP errors + SOAP Fault |
| Security | TLS/HTTP auth/mTLS | Broker TLS/ACL + WS-Security | Mail auth/TLS + WS-Security |
| Correlation | HTTP trace ID/WS-A | `JMSCorrelationID` + WS-A/business ID | Mail Message-ID + WS-A/business ID |

A SOAP XML parser may process the same payload, but the performance budget must include **queue/broker/mail delivery wait time**, not just `@Endpoint` execution time.

### 15.2. Safe Log Metadata Template

```text
operation=GetOrder
channel=JMS
partner=PartnerA
destinationAlias=orders-request
requestId=req-42
businessTransactionId=TX-100
soapQName={urn:example:orders:v1}GetOrderRequest
deliveryAttempt=2
queueWaitMs=340
endpointDurationMs=28
outcome=SOAP_FAULT
faultPublicCode=ORDER_NOT_FOUND
```

This is a **recommended format**, not metric/log fields automatically emitted by Spring-WS. Apply ID validation/truncation, redaction, and access control.

**Never log full SOAP Envelopes**, broker credentials, JWTs, private keys, WS-Security UsernameToken/signatures, raw XML Bodies containing PII, or complete mail headers with sensitive info.

### 15.3. Queue Wait Time and Endpoint Processing Time Are Different

A request waiting 30 seconds in a queue and taking 20 ms in SOAP processing does not meet a “1-second end-to-end” SLA. Measure:

```text
endToEndLatency
  = producer send latency
  + queue waiting time
  + consumer processing time
  + reply send / receive wait
  + network/provider overhead
```

This is a conceptual breakdown, not an exact formula to be derived from a single timestamp without clock synchronization.

### 15.4. Recommended Metrics

```text
soap_messages_total{transport,operation,outcome}
soap_transport_errors_total{transport,category}
soap_endpoint_duration_seconds{operation}
soap_queue_lag_seconds{destination}
soap_jms_redeliveries_total{destination}
soap_jms_dlq_messages{destination}
soap_reply_timeouts_total{transport,operation}
```

Labels must be **low-cardinality**; never use `JMSMessageID`, WS-A `MessageID`, or user ID as metric labels. Keep separate broker metrics for queue depth, consumers, storage/TTL, and DLQ.

### 15.5. An Alert Must Look at Both Request and Broker State

For example, `soap_reply_timeouts_total` rises while `soap_endpoint_duration_seconds` stays flat. Possible causes include queue backlog, missing reply destination, consumer correlation mismatch, or broker networking. Do not rush to increase endpoint CPU/heap without checking queue lag and reply routing.

## 16. Testing SOAP Dispatch Independently of Transport

### 16.1. Two Distinct Testing Goals

**SOAP endpoint-level tests**: prove that a given XML request QName is handled properly by the dispatcher/endpoint, returning the corresponding JAXB response or SOAP Fault.

**Transport adapter-level tests**: prove that HTTP/JMS/mail input is converted **accurately** into a SOAP message, and that addressing/reply/correlation/ack and security work.

Testing only the endpoint with mocks and claiming JMS works is wrong; conversely, seeing a JMS message consumed and assuming JAXB/schema validation is correct is also wrong.

### 16.2. Server-Side Spring-WS Mocks

`MockWebServiceClient` from `spring-ws-test` lets you test `WebServiceMessageReceiver`/dispatchers without HTTP sockets or a broker. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class OrdersEndpointDispatchTest {

    private final ApplicationContext applicationContext =
        TestContextFactory.ordersContext();

    @Test
    void routesGetOrderByPayloadQName() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource response = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(response));
    }
}
```

`TestContextFactory` is a **hypothetical** test helper; the test runs only when the Spring context has valid endpoint mappings, response generation, and JAXB configuration. It **does not open a JMS connection or test the broker or retry/ack**.

### 16.3. Client-Side Spring-WS Mocks

`MockWebServiceServer` can attach to `WebServiceTemplate` to verify the client marshals the right SOAP request:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

class OrdersClientSoapTest {

    @Test
    void serializesTheExpectedSoapBody() {
        WebServiceTemplate template =
            TestSoapClientFactory.createJaxbTemplate();

        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource response = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        server.expect(payload(request))
              .andRespond(withPayload(response));

        OrdersJmsSoapGateway gateway = new OrdersJmsSoapGateway(template);
        gateway.getOrder("ORD-100");

        server.verify();
    }
}
```

`TestSoapClientFactory` is a hypothetical helper creating the appropriate JAXB template. `MockWebServiceServer` replaces the message sender in tests to simulate the server, so **passing this test does not prove `JmsMessageSender` successfully connects to a broker**.

### 16.4. Schema/Fault Tests at the SOAP Layer

Add tests for:

1. Request QName with wrong namespace.
2. XSD-invalid payload.
3. SOAP 1.1/1.2 mismatch.
4. SOAP Fault code/detail matching the contract.
5. WSS4J Signature/Encryption if applicable.
6. `wsa:Action`/`MessageID`/`RelatesTo` headers when required by the profile.
7. Ensuring the business service is not invoked after security/validation failures.

These tests help stabilize the SOAP contract before adding JMS transport.

## 17. JMS Broker Integration Tests: Proving Real Transport Behavior

### 17.1. Components to Run

A JMS test suite should use:

- A vendor-compatible sandbox/embedded test broker;
- A JMS `ConnectionFactory` matching the **exact Jakarta JMS version** for the running Spring-WS;
- Client `JmsMessageSender`;
- Server `WebServiceMessageListener` + `DefaultMessageListenerContainer`;
- `WebServiceMessageFactory`, `SoapMessageDispatcher`, and JAXB classes;
- Request/reply destinations and test credentials/ACLs;
- Observation of message IDs/correlation/ack/redelivery from the broker.

For instance, a containerized Artemis broker can be used when the stack matches, though not every project has to use Artemis. Tests must use **the provider actually supported in deployment**.

### 17.2. Request/Reply Smoke Test

```mermaid
sequenceDiagram
    participant T as Integration Test
    participant C as JmsMessageSender
    participant Q as RequestQueue
    participant S as WebServiceMessageListener
    participant E as SoapMessageDispatcher + Endpoint
    participant R as ReplyQueue
    T->>C: getOrder(ORD-100)
    C->>Q: BytesMessage SOAP request
    Q->>S: Deliver message
    S->>E: Parse + dispatch
    E-->>S: SOAP response
    S->>R: JMS reply
    R-->>C: Match correlated reply
    C-->>T: JAXB response
```

Assertions:

- Reply body root QName matches `GetOrderResponse`.
- `status`/`orderId` match expected sample values.
- Sender uses the right request destination.
- Reply correlation matches the request per provider/framework behavior.
- No orphaned messages remain on queues after the test (excluding intentional retention policies).
- The test has a finite timeout so it does not hang indefinitely if the broker fails.

### 17.3. JMS Fault Test

Send a `GetOrderRequest` with a nonexistent ID and expect the server to return a `ORDER_NOT_FOUND` SOAP Fault, if specified by the service contract.

Verify:

1. The Fault arrives as a **SOAP message**, not JSON or a broker exception.
2. The client Fault resolver receives/decodes the Fault detail with the correct QName.
3. The request is acknowledged/committed per policy without infinite redelivery.
4. The server triggers no business side effects.

### 17.4. Testing Broker Errors Separately from SOAP Faults

Temporarily stop the sandbox broker or use an unauthorized destination. The result must be a **JMS/transport exception** with useful diagnostics, never translated into a business SOAP Fault such as `ORDER_NOT_FOUND`.

### 17.5. Concurrency and Named Reply Queues

Run multiple distinct requests concurrently:

```text
A -> GetOrder(ORD-101)
B -> GetOrder(ORD-102)
C -> GetOrder(ORD-103)
```

The broker may return replies out of send order. Assertions must verify that **A receives only ORD-101**, B receives only ORD-102, and C receives only ORD-103, even when responses complete out of order.

Repeat tests with:

- Explicit `replyToName`;
- Default temporary reply queue;
- Two client instances sharing a broker;
- Reply timeouts and late replies;
- Duplicate replies/consumer reconnects.

### 17.6. Consumer Crash/Redelivery and Idempotency Tests

Simulate:

1. Consumer receives `PayOrder` with `transactionId=TX-42`.
2. Business service commits the transaction successfully.
3. Consumer stops before acknowledgement/reply.
4. Broker redelivers the request.
5. Business service determines TX-42 was already processed and **does not create a second payment**.

This test matters far more than merely verifying `setSessionTransacted(true)` is in the code: **delivery semantics alone do not guarantee business exactly-once execution**.

### 17.7. DLQ Tests

Send a schema-invalid SOAP request to the test queue and verify:

- No infinite retries.
- Rejection/Fault/quarantine according to policy.
- After the configured retry count, the poison message enters the DLQ if designed that way.
- The DLQ does not retain unprotected credentials/PII indefinitely.
- Operators have a safe way to inspect and reprocess.

### 17.8. Resource/Security Budget Tests

- SOAP payload exceeding byte limit.
- XML containing a DTD rejected.
- JMS message containing raw XML that is not a SOAP Envelope.
- Message lacking a valid WS-Security Signature when required by contract.
- Caller lacking queue or resource permissions even when broker connection succeeds.
- Reply-to destination outside the allowlist.
- MIME/MTOM payload exceeding attachment budget.

### 17.9. Never Use Production Queues for Negative Tests

Tests for DLQs, timeouts, malformed SOAP, and redelivery must run on an **isolated** test/sandbox broker. Never intentionally trigger broker failovers/replays, send malicious messages, or disable ACLs in production just to test behavior.

## 18. Pre-Deployment “Is It Supported by This Version?” Checklist

| Question | How to verify | If not met |
| --- | --- | --- |
| Which Spring-WS version is running? | Resolved dependencies and runtime logs | Do not conclude support yet |
| Is `spring-ws-support` present? | Dependency tree/runtime classpath | Add the matching module/version via dependency management |
| Is `JmsMessageSender` in the exact Javadoc? | Artifact-version Javadoc | Do not copy APIs from another version |
| Are client and server JMS APIs aligned? | `jakarta.jms` vs. `javax.jms` signatures | Fix dependencies/provider; avoid mixed classpaths |
| Is a working broker/`ConnectionFactory` available? | Integration connection test | Configure provider/credentials/network |
| Is the URI scheme supported by the sender? | `supports(uri, UriSource.APPLICATION)` | Pick appropriate sender/URI |
| Is the destination allowed? | Broker ACL and `DestinationPolicy` | Restrict/register destinations |
| Is the message type appropriate? | Bytes/Text + attachments/encoding tests | Switch to `BytesMessage` or fix compatibility |
| Does request/reply work? | Response, correlation, timeout tests | Do not use in production yet |
| Are errors/Faults accurate? | SOAP Fault vs. JMS transport negative tests | Design dedicated error mapping |
| Are redelivery/idempotency safe? | Crash-after-commit tests | Add transaction ID, status check, dedup |
| Does WSDL describe the transport accurately? | Binding/address review with partner | Do not mispublish SOAP/HTTP binding for JMS |
| Does WS-Security work over the broker? | Signature/encryption/trust tests | Protect the message; do not rely solely on broker TLS |
| Are Mail/XMPP operationally verified? | Protocol/library/handshake tests | Do not treat as production-supported yet |
| Are runbooks/metrics/SLAs in place? | Observability/operations review | Do not shift primary traffic |

### 18.1. Explicitly State the Conclusion Level

```text
AVAILABLE_IN_API:
  Class exists in the matching artifact/Javadoc version.

CLASSPATH_READY:
  Module/provider dependencies resolved.

CONFIGURED:
  Beans, destinations, credentials, and trust configured.

INTEGRATION_TESTED:
  Tested over a real broker/network with happy/negative paths.

PRODUCTION_APPROVED:
  Reviewed for security, SLA, retries, DLQ, and operations/rollout.
```

Never substitute `AVAILABLE_IN_API` for `PRODUCTION_APPROVED`. This prevents premature conclusions like “Spring-WS has the support class, let's deploy”.

## 19. Troubleshooting When Changing or Adding a Transport

### 19.1. Troubleshooting Table

| Symptom | Possible cause | Check first |
| --- | --- | --- |
| IDE cannot find `JmsMessageSender` | Missing `spring-ws-support` | Resolved dependency and exact package |
| `ClassNotFoundException`/`NoClassDefFoundError` at startup | Missing JMS/provider transitive dependency | Runtime classpath, versions |
| `javax.jms` vs. `jakarta.jms` errors | Mixing legacy APIs/libraries with Spring-WS 4.x | Dependency tree, constructor/listener signatures |
| `WebServiceTemplate` has no sender for `jms:` URI | Only HTTP sender configured | `setMessageSender(...)` or `setMessageSenders(...)` |
| JMS URI rejected by sender | Incompatible scheme/parameter/policy | `supports(uri, UriSource)`, destination policy |
| `InvalidDestinationException` or queue cannot resolve | Broker missing destination/ACL/resolver | Queue name, broker config, connection identity |
| JMS message sent successfully, endpoint does not run | Consumer container not running/wrong queue | Broker queue depth, consumer count, listener config |
| Endpoint cannot find handler | Invalid endpoint mappings/`@PayloadRoot` | Payload QName, dispatcher/context setup |
| JAXB marshal fails before send | Wrong root `JAXBElement`/context path | XSD binding, `ObjectFactory` |
| SOAP version mismatch | Sender/receiver message factories differ on SOAP 1.1/1.2 | Envelope namespace, factory versions |
| Fault never returns to client | Wrong reply destination/consumer/correlation | `JMSReplyTo`, `receiveTimeout`, broker reply queue |
| Client hangs with no response | Infinite receive timeout or lost reply | `setReceiveTimeout`, queue lag, broker state |
| Named reply queue mixes up responses | Concurrent consumers not matching correlation | `JMSCorrelationID`/selectors and concurrency tests |
| Temporary reply queue fails | Broker disallows temp queues or connection lifecycle issue | Broker ACL/provider capabilities |
| Server runs same operation twice | Broker redelivery after ack/commit failure | Business transaction ID/deduplication |
| SOAP Fault treated as broker error | Error classifier conflates two layers | Inspect SOAP Fault body vs. JMS exception |
| Poison message retries infinitely | No max redelivery/DLQ | Listener transaction/rollback, DLQ config |
| Valid SOAP Body, but WSDL/JAX-WS client cannot call JMS | WSDL only has SOAP/HTTP binding | Transport contract/binding interoperability |
| WS-Security signature mismatch only over JMS | Different serialization/encoding/headers/rewriting | Wire SOAP bytes, signed parts, provider |
| JMS broker TLS succeeds, SOAP signer untrusted | TLS trust differs from WS-Security trust | WSS4J Crypto/PKI config |
| Email message not processed immediately | Polling/IMAP IDLE and mail routing delays | `MonitoringStrategy`, mailbox status |
| XMPP API present, cannot connect | Provider/Smack/server/TLS-SASL mismatch | Dependency/handshake smoke test |
| Embedded HTTP used as production gateway | Misunderstanding role of testing transport | Reference version + production network review |
| Out-of-band Fault sent to unauthorized target | Remote-supplied `FaultTo`/URI lacks policy | `UriSource.REMOTE`, `DestinationPolicy`, security order |
| `SOAPAction` header vanishes when moving to JMS | HTTP headers are not transported automatically | SOAP routing profile and WS-A/Body QName |
| WSDL endpoint URL is right, wrong JMS queue | WSDL/HTTP config does not control JMS destination | JMS URI and listener destination |

### 19.2. Layered Investigation Sequence

```text
1. Can the SOAP client marshal the request with the right XSD/QName?
    no  -> JAXB / XSD / MessageFactory
    yes
2. Is a sender configured to handle the chosen URI?
    no  -> Version / spring-ws-support / setMessageSender
    yes
3. Does the broker/provider accept sending to the destination?
    no  -> ConnectionFactory / ACL / URI / broker network
    yes
4. Did the JMS listener/container consume the message?
    no  -> Queue name / consumer / transaction / backlog
    yes
5. Did SoapMessageDispatcher map to the right @Endpoint?
    no  -> PayloadRoot / endpoint mappings / SOAP version
    yes
6. What is the WS-Security / XSD / business outcome?
    fault -> SOAP response contract & error category
    success
7. Where was the reply sent? Was correlation accurate?
    no  -> JMSReplyTo / broker / selector / timeout
    yes -> JAXB unmarshal / caller
```

### 19.3. Mistake of Debugging Solely with HTTP Tools

A successful `curl` HTTP POST to `/ws` **does not prove the JMS listener/queue is configured correctly**. Similarly, seeing `jms:Orders.Request` in `WebServiceTemplate` does not prove the WSDL publishes a valid JMS binding.

Maintain two runbooks:

- **SOAP contract runbook:** QName, XSD, SOAP version, Fault, WS-Security, JAXB.
- **Transport runbook:** broker/queue, URI, ACL, timeout, reply/correlation, ack, DLQ, metrics.

### 19.4. A Servlet/JSP Error Is Not Necessarily JMS-Related

If the HTTP `MessageDispatcherServlet` uses the wrong context path, only the HTTP adapter may return 404 while the JMS listener still dispatches fine. Do not treat an HTTP 404 as proof that the entire SOAP business service is down, and do not try fixing JMS queues when the actual bug is a servlet mapping.

## 20. Practice Exercises with Solutions

### Exercise 1. Does SOAP Require HTTP?

An engineer says: “SOAP is XML sent via HTTP POST; without HTTP there is no SOAP.”

**Answer:** Incorrect. SOAP defines an XML message envelope/processing model; HTTP is one common transport/binding. Spring-WS offers other transport adapters like JMS/email/XMPP in supported versions and dependencies. However, binding, delivery, and interoperability must be properly designed.

### Exercise 2. Is Replacing the HTTP URL with `jms:Orders.Request` Enough?

A client has a default `WebServiceTemplate` configured only with an HTTP message sender.

**Answer:** Not enough. You need `JmsMessageSender` from `spring-ws-support`, a JMS `ConnectionFactory`/provider, the right API version, destinations, broker ACLs, a reply/correlation policy, and integration tests.

### Exercise 3. Role of `MessageDispatcherServlet`?

**Answer:** It is the HTTP servlet adapter for Spring-WS dispatch and can publish WSDLs over HTTP. SOAP endpoint/business processing does not have to depend on the servlet; JMS can use `WebServiceMessageListener` to feed messages into the SOAP receiver/dispatcher.

### Exercise 4. What Does `WebServiceMessageListener` Do?

**Answer:** In Spring-WS 4.1.4, it is a Spring JMS `SessionAwareMessageListener<jakarta.jms.Message>` that converts JMS `BytesMessage`/`TextMessage` into a `WebServiceMessage` using a message factory and delegates it to `WebServiceMessageReceiver`.

### Exercise 5. Why Is `spring-ws-core` Not Enough?

**Answer:** Extended transports reside in `spring-ws-support` per the 4.1.4 Reference. You must check the support module, Spring JMS/mail/XMPP dependencies, and runtime providers — not just core or the Spring Boot starter.

### Exercise 6. Which Version's Docs Should You Read?

An application uses Spring-WS 3.x, but a developer copies `JmsMessageSender(jakarta.jms.ConnectionFactory)` from the 4.1.4 Javadoc.

**Answer:** This easily causes API namespace incompatibilities (e.g., `javax` ↔ `jakarta`). Always check the **resolved artifact version**, matching Javadoc, Java/Spring Framework/JMS provider, and compile/integration tests. Do not apply 4.x APIs to a 3.x stack.

### Exercise 7. Is `WebServiceMessageSender.supports(...)` Enough to Prove the Broker Works?

**Answer:** No. It only checks whether the sender accepts the URI under its policy, without opening a broker handshake or verifying queue permissions, reply paths, or transactions. Real send/receive tests through the broker are required.

### Exercise 8. Difference Between `UriSource.APPLICATION` and `UriSource.REMOTE`?

**Answer:** An application-controlled URI is chosen by the application; a remote-influenced URI is shaped by an external party, such as `wsa:ReplyTo`. Spring-WS 4.1.4 applies stricter checks for `REMOTE`; use `DestinationPolicy`/allowlists and never trust remote callback destinations blindly.

### Exercise 9. Does the SOAP Body QName Change When Moving HTTP → JMS?

**Answer:** Not necessarily. The same `GetOrderRequest` XSD contract can keep the QName `{urn:example:orders:v1}GetOrderRequest`. However, transport URIs, WSDL binding/deployment, and reply/ack/correlation must be designed separately.

### Exercise 10. Does a WSDL SOAP/HTTP Binding Become a JMS Binding by Changing `soap:address`?

**Answer:** No. `soap:binding transport="http://schemas.xmlsoap.org/soap/http"` still describes SOAP/HTTP. Using a `jms:` URI with a sender is a runtime configuration change; publishing JMS via WSDL requires an agreed-upon binding/extension/profile supported by both client and server.

### Exercise 11. JMS `BytesMessage` or `TextMessage`?

**Answer:** `JmsMessageSender` in 4.1.4 uses `BytesMessage` by default; the docs recommend it because text messages are less reliable with encodings/attachments. Use `TEXT_MESSAGE` only after testing SOAP/encoding and partner interoperability.

### Exercise 12. What Happens If `replyToName` Is Not Configured?

**Answer:** `JmsMessageSender` 4.1.4 uses a **temporary reply queue** per its Javadoc. Ensure the broker permits temporary destinations and that connection lifecycle/concurrency behavior is suitable.

### Exercise 13. Does `timeToLive` Replace `receiveTimeout`?

**Answer:** No. TTL governs JMS request message expiration; receive timeout caps how long the client waits for a reply. A request can finish processing after the client times out, leaving the outcome unknown.

### Exercise 14. Does a SOAP Fault Cause the Broker to Roll Back Automatically?

**Answer:** No. A SOAP Fault is an XML response with business/protocol meaning; JMS transaction/ack/rollback is governed by listener/container/application policies. An `INVALID_ORDER_ID` Fault can be returned and the request acknowledged.

### Exercise 15. Redelivery After Database Commit

A consumer commits `PayOrder(TX-42)` but crashes before ack. The broker redelivers the message.

**Answer:** Broker redelivery can cause duplicate side effects without business idempotency. Persist state keyed by transaction ID/caller/operation and return the previously processed result rather than re-running the payment.

### Exercise 16. Are These Three Identifiers the Same?

`JMSMessageID`, `JMSCorrelationID`, and `wsa:MessageID` appear in a single request.

**Answer:** Not automatically; they belong to distinct broker correlation and SOAP WS-Addressing layers. A business idempotency key is yet another layer. If linking is needed, design and test the mapping explicitly.

### Exercise 17. Two Clients Reading a Shared Reply Queue

A sends `ORD-101` and B sends `ORD-102`; the server replies to B first.

**Answer:** Clients must match replies using the proper correlation policy, never by grabbing “the first message”. Test named reply queues under concurrency, late/duplicate replies, and multiple client instances.

### Exercise 18. Does `MailMessageReceiver` Guarantee Fast Responses?

**Answer:** No. The 4.1.4 Reference describes a polling strategy defaulting to five minutes, or IMAP IDLE when supported; mail delivery also carries its own latency and retries. Never treat mail as a drop-in replacement for low-latency HTTPS SOAP request/response.

### Exercise 19. Are XMPP Classes in the API Production-Ready?

**Answer:** Not yet. You need a version-compatible XMPP/Smack provider, server auth/TLS, real message exchange, reply correlation, performance validation, and operations sign-off. “Class exists” is only `AVAILABLE_IN_API`.

### Exercise 20. Is `SimpleHttpServerFactoryBean` a Non-HTTP Transport?

**Answer:** No, it is still an HTTP server adapter (without a full servlet container). The 4.1.4 Reference describes it for testing purposes; do not treat it as a non-HTTP delivery alternative to JMS.

### Exercise 21. Is MTOM an Extended Transport?

**Answer:** No. MTOM/XOP is a serialization/attachment optimization for SOAP content. You still need a transport such as HTTP or JMS and must test attachment support on the sender/provider.

### Exercise 22. Do Broker TLS and WS-Security Replace Each Other?

**Answer:** No. Broker TLS secures the hop/connection to the broker, while WS-Security signs/encrypts SOAP parts across intermediaries. Separate trust/identity/authorization and XML parser security are still required.

### Exercise 23. Should a Remote-Supplied JMS `ReplyTo` Be Accepted for Any Destination?

**Answer:** No. Use `UriSource.REMOTE`/`DestinationPolicy`, allowlists, and broker ACLs, and authenticate callers before out-of-band replies. Avoid sending Faults/responses to attacker-chosen destinations.

### Exercise 24. Mock SOAP Tests Pass, but Production JMS Fails

`MockWebServiceClient` proves JAXB/`@Endpoint` are right, yet the broker does not deliver messages.

**Answer:** Mocks test only SOAP dispatch, not JMS transport. You must test `ConnectionFactory`, queues, listener containers, ACLs, message types, and reply/correlation/timeouts against a real broker runtime.

## 21. Case Study: Expanding a SOAP Endpoint from HTTPS-Only to Include JMS

### 21.1. Initial System

A service has:

```text
HTTPS endpoint:
  https://api.example.org/ws/orders

XSD:
  {urn:example:orders:v1}SubmitOrderRequest
  {urn:example:orders:v1}SubmitOrderResponse

Server:
  MessageDispatcherServlet
  @Endpoint OrdersEndpoint
  OrdersService

Client:
  WebServiceTemplate
  JAXB marshaller/unmarshaller
  HTTPS sender
```

A new partner wants to submit orders via a broker using queue `Orders.Submit.Request` and reply queue `Orders.Submit.Reply`. They also require protection against duplicate processing on broker redelivery.

### 21.2. Scope Preserved

Can be kept:

- `SubmitOrderRequest` and `SubmitOrderResponse` XSD QNames, when the data contract does not change.
- JAXB-generated request/response models.
- `OrdersEndpoint`/`OrdersService` free of `HttpServletRequest` dependencies.
- Business validation, order persistence, and domain error codes.
- SOAP Fault detail schema, if agreed upon in the message contract.

Cannot be kept by default:

- HTTPS endpoint URI.
- HTTP status/`SOAPAction` transport semantics.
- Security principal from HTTP token/mTLS.
- Client receive timeout/synchronous HTTP mode.
- Old retry logic.
- WSDL SOAP/HTTP binding for publishing the JMS deployment.

### 21.3. New Adapters

Client side:

```text
WebServiceTemplate + JmsMessageSender
    defaultUri = jms:Orders.Submit.Request
                 ?replyToName=Orders.Submit.Reply
    receiveTimeout = per SLA
    messageType = default BytesMessage
```

Server side:

```text
DefaultMessageListenerContainer
    destinationName = Orders.Submit.Request
    messageListener = WebServiceMessageListener

WebServiceMessageListener
    messageFactory = SoapMessageFactory
    messageReceiver = configured SoapMessageDispatcher

SoapMessageDispatcher
    -> OrdersEndpoint -> OrdersService
```

### 21.4. Delivery Contract Additions Required

Both parties need a **JMS deployment profile** document (in addition to the XSD/WSDL payload contract):

| Element | Example agreement |
| --- | --- |
| Broker | Approved address/protocol/provider |
| Destination | `Orders.Submit.Request` |
| Reply | `Orders.Submit.Reply` or temporary queue |
| Message type | `BytesMessage` |
| Charset/SOAP version | UTF-8 / SOAP 1.1 |
| Request TTL | Value per SLA |
| Client reply timeout | Value per SLA |
| Correlation | `JMSCorrelationID` matching policy |
| Idempotency | Immutable `orderSubmissionId` across retries |
| Ack/transaction | Defined consumer/session policy |
| Permanent error | SOAP Fault and ack/quarantine per policy |
| Transient error | Bounded retry/backoff + DLQ |
| Security | Broker TLS/ACL + WS-Security signer policy if required |
| Size limits | Max SOAP XML bytes, attachments/depth |
| Metrics | Queue lag, deliveries, faults, reply timeouts |

Do not copy the 5,000 ms timeout from section 8 into production without accounting for queue latency, batch size, and downstream SLAs.

### 21.5. Phased Rollout

```mermaid
flowchart TD
    A["1. Keep existing HTTP contract"] --> B["2. Build JMS adapter in test environment"]
    B --> C["3. Mock-test SOAP dispatcher/JAXB"]
    C --> D["4. Broker integration tests"]
    D --> E["5. Validate idempotency/redelivery/security"]
    E --> F["6. Shadow/canary traffic if appropriate"]
    F --> G["7. Production rollout + monitoring"]
    G --> H["8. Maintain HTTP or retire per contract"]
```

During canary, avoid **sending the same side-effecting command simultaneously over HTTP and JMS** unless cross-channel deduplication exists. Shadow traffic is easier for read-only operations; `SubmitOrder` requires test/staging or dry-run policies.

### 21.6. Required Pre-Cutover Evidence

- Proven handling of the same XSD/QName payload over both HTTP and JMS.
- Partner has a client/provider that genuinely supports JMS transport.
- Aligned broker ACLs, TLS, and SOAP signer trust.
- Accurate response/Fault correlation across concurrent clients.
- No duplicate orders on broker redelivery or client retry after timeout.
- Queue lag/DLQ/consumer count and alerts visible in monitoring.
- Rollback path to HTTP if contract permits, without creating duplicate side effects.

## 22. Production Checklist for HTTP-Independent Transports

| Category | Criteria |
| --- | --- |
| Module scope | Correct `SPRING_WEB_SERVICES` service, correct `spring-ws-core`/`spring-ws-support` modules? |
| Version | Recorded Spring-WS, Spring Framework, Java, Boot/provider versions and verification date? |
| Source of truth | Using version-matched reference/Javadoc rather than old blog posts? |
| API | Sender/receiver genuinely exist; methods/constructors not improperly deprecated? |
| Dependencies | `spring-ws-support`, `spring-jms`, compatible `jakarta.jms` provider present at runtime? |
| Message abstraction | Endpoint/`OrdersService` free of direct `HttpServletRequest` dependencies? |
| XML contract | XSD/WSDL data contract, SOAP QName, version, and JAXB mappings accurate? |
| WSDL binding | Not publishing an HTTP binding as a JMS contract without extensions/profiles? |
| SOAP factory | SOAP 1.1/1.2 and SAAJ/AXIOM/encoding aligned on both sides? |
| HTTP adapter | `MessageDispatcherServlet`/URL mappings unaffected by unintended changes? |
| JMS adapter | `WebServiceMessageListener` wired to the configured receiver/dispatcher? |
| JMS destinations | Queue/topic/resolver, producer/consumer identities, and broker ACLs correct? |
| Message type | `BytesMessage`/`TextMessage`/attachments tested for interoperability? |
| Reply | Temporary/named queue, matching correlation, cleanup, and late replies handled? |
| Timeout | Connect/send/reply/TTL/deadlines aligned with SLA; no infinite waits? |
| Transactions | Ack/rollback/commit/redelivery/DLQ clearly defined, not conflating SOAP Fault with nack? |
| Idempotency | Business transaction ID and duplicate handling survive retries/channels? |
| Error model | Distinguishes SOAP Fault, JMS exception, HTTP status, XML mapping, outcome unknown? |
| Broker security | TLS/ACL/auth, secrets, truststores, and network isolation configured? |
| WS-Security | Signature/encryption, signer trust, and signed parts verified if required? |
| Out-of-band destinations | `UriSource.REMOTE`/`DestinationPolicy`/allowlists and authentication sound? |
| Input quotas | XML bytes/depth/entities, attachments, and DLQ retention bounded? |
| Observability | Queue lag/reply timeout/redelivery metrics + SOAP Fault classification? |
| Tests | Mock SOAP tests **and** broker/network integration, concurrency, failure recovery? |
| Operations | Runbook, reprocessing, DLQ handling, rollout/rollback, and certificate rotation? |
| Partner proof | Partner confirmed message format, URI, security, and error/reply semantics? |

### 22.1. Concise Compatibility Report Template

```text
Module: SPRING_WEB_SERVICES
Feature: SOAP over JMS
Spring-WS artifact/version: ...
Spring Framework version: ...
Java/Jakarta JMS runtime: ...
Provider/broker version: ...
Sender class: ...
Receiver class: ...
Required dependency: ...
URI scheme/format: ...
Request/reply correlation contract: ...
Broker auth/TLS/ACL: ...
WS-Security: ...
Happy-path integration test: PASS/FAIL/NOT_RUN
Negative-path tests: PASS/FAIL/NOT_RUN
Redelivery/idempotency test: PASS/FAIL/NOT_RUN
Performance/SLA test: PASS/FAIL/NOT_RUN
Limitations: ...
Decision: API_ONLY / CONFIGURED / TESTED / APPROVED
Owner/review date: ...
```

In an actual report, **never enter `PASS` just because a class exists in the API**; fill it from recorded test runs.

### 22.2. When Not to Use an Extended Transport?

If partners only support HTTPS/SOAP HTTP bindings, forcing them onto JMS breaks interoperability. When your requirement is **internal buffering, retries, and asynchronous processing**, a better architecture is often:

```text
External SOAP/HTTPS
    -> Spring-WS boundary
    -> Internal queue / event workflow
    -> Domain service
```

In this model, **partners do not need SOAP-over-JMS**. Spring-WS remains HTTP at the external boundary, while the internal broker carries **domain commands/events** under their own contract. Do not confuse “having a broker in the system” with “needing to carry raw SOAP Envelopes over JMS”.

### 22.3. Base Architectural Decisions on Requirements, Not Available Features

| Need | Approach to consider |
| --- | --- |
| Partner has standard SOAP/HTTP contract | Keep HTTPS/WS-Security if SLA is met |
| Partner already operates a JMS SOAP profile | Use Spring-WS JMS adapter after version-specific testing |
| Need internal load decoupling while partner stays HTTP | HTTP SOAP boundary + internal queue |
| Legacy batching via mailbox | Mail transport only when protocol, latency, and security are acceptable |
| XMPP in specialized environments | Verify provider/security/interoperability; never assume |
| Only need an embedded HTTP test harness | `SimpleHttpServerFactoryBean` if suitable for testing |

## 23. Summary

**Spring-WS decouples SOAP messaging/dispatch from a single transport**, yet it does not give all transports identical semantics.

- `WebServiceMessage`, `MessageContext`, and `SoapMessageDispatcher` form the core of SOAP/endpoint processing; the HTTP servlet is just one adapter.
- The `WebServiceTemplate` client uses `WebServiceMessageSender` to send SOAP over an appropriate URI; `WebServiceConnection` abstracts the connection.
- Spring-WS **4.1.4** documents HTTP, JMS, email, embedded HTTP, and XMPP transports; extended options live in `spring-ws-support` and require proper dependencies/providers.
- `JmsMessageSender` + `WebServiceMessageListener` illustrate SOAP over JMS; the receiver requires a SOAP message factory, dispatcher, and listener container/broker.
- **Do not turn a WSDL SOAP/HTTP binding into JMS merely by editing the URL.** The XML contract can remain, while transport deployment, reply/correlation/ack/security must be agreed upon separately.
- **A SOAP Fault differs from a JMS/HTTP error.** A JMS timeout after sending can mean **OUTCOME_UNKNOWN**; redelivery does not automatically guarantee business exactly-once execution.
- `JMSMessageID`, `JMSCorrelationID`, WS-Addressing `MessageID`, and business idempotency keys do not automatically align.
- WS-Security, broker TLS/ACL, XML parser limits, and WS-Addressing destination policies guard distinct boundaries.
- To conclude a transport is **supported by your version**, verify artifact-specific Javadoc/reference, `spring-ws-support`, JMS `jakarta/javax` compatibility, provider/broker, and **end-to-end tests**.

### Mental Model to Remember

```text
Contract-first XSD / WSDL / JAXB
         |
         v
SOAP Envelope (Body + Header + Fault)
         |
    +----+------------------------------------+
    |    Spring-WS Message/Dispatch Layer    |
    |    MessageContext / SoapMessageDispatcher
    |    EndpointMapping / Interceptors      |
    |    @Endpoint -> Business Service       |
    +----+------------------------------------+
         |
    +----+---------------+------------------+
    | HTTP/HTTPS adapter | JMS adapter      | Mail/XMPP adapter
    | Servlet / sender   | Listener/sender  | Provider-specific
    +--------------------+------------------+------------------
         |
 Transport-specific:
  URI / authentication / reply / correlation
  timeout / retry / ack / fault delivery / metrics
```

**Practical conclusion:** “Spring-WS does not hardcode SOAP to HTTP” is an important design capability. But **“this transport is supported and safe on my system” must be proven with the right version, dependencies, sender/receiver, contract, and real broker/network testing.**

### References

- [Spring Web Services 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — sections `4.1 MessageContext`, `5.2 Transports`, `5.5 Endpoint mappings`, `6.1 WebServiceTemplate`.
- [Spring-WS 4.1.4 — WebServiceMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/WebServiceMessageSender.html) — `supports(URI, UriSource)`, destination policy.
- [Spring-WS 4.1.4 — JmsMessageSender API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageSender.html) — JMS URI, BytesMessage, `replyToName`, timeout.
- [Spring-WS 4.1.4 — WebServiceMessageListener API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/WebServiceMessageListener.html) — Jakarta JMS session-aware receiver.
- [Spring-WS 4.1.4 — JmsMessageReceiver API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/jms/JmsMessageReceiver.html).
- [Spring-WS 4.1.4 — Transport package](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/package-summary.html).
- [Spring Framework — JMS Integration](https://docs.spring.io/spring-framework/reference/integration/jms.html).
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/).
- [W3C — SOAP Version 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP Version 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — WSDL 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — Web Services Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
