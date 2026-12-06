# WebServiceMessageSender, WebServiceConnection, and Transport Selection

In **Spring Web Services (Spring-WS)**, when calling a SOAP service from a Java application, we often see a short line like `webServiceTemplate.marshalSendAndReceive(request)`. However, behind that call lies selecting the transport protocol, opening a connection, putting the SOAP Envelope onto the wire, receiving the response, and distinguishing network errors from a **SOAP Fault**. The two core abstractions of this layer are **`WebServiceMessageSender`** and **`WebServiceConnection`**.

This lesson belongs to the **HTTP and Connections** chapter of the `SPRING_WEB_SERVICES` module. It focuses on how Spring-WS selects a transport for a URI, the roles of sender and connection, configuring HTTP/HTTPS or other transports, timeout and connection pooling boundaries, TLS/certificates, error behavior, and how to test SOAP contract-first send/receive flows with XSD/WSDL, JAXB, interceptors, and WS-Security.

> **Design principle:** `WebServiceMessageSender` is responsible for **delivering the message over a transport**; `WebServiceConnection` represents **a single connection/exchange with a destination**. They do not decide the QName, do not validate XSD on their own, and do not enforce WS-Security by default. Choosing the wrong transport or misconfiguring the connection can prevent even a completely valid SOAP contract from integrating.

## 1. Where Do These Two Abstractions Sit in a Spring-WS Client?

A client call typically passes through these layers:

```mermaid
flowchart TD
    A["Application creates JAXB request"] --> B["WebServiceTemplate"]
    B --> C["Marshaller + SOAP MessageFactory"]
    C --> D["SOAP request + Header / SOAPAction"]
    D --> E["Select WebServiceMessageSender by URI"]
    E --> F["createConnection(uri)"]
    F --> G["WebServiceConnection"]
    G --> H["send SOAP message"]
    H --> I["HTTP(S), JMS, or supported transport"]
    I --> J["Partner SOAP endpoint"]
    J --> K["Response / Fault / transport error"]
    K --> G
    G --> L["receive / error / fault handling"]
    L --> M["Unmarshaller, interceptor, and application"]
```

This diagram is a **conceptual model** and does not assert the exact order of every internal call across all Spring-WS versions. For example, a client-side interceptor can modify the message before it is sent; HTTP error and Fault handling depend on the connection and template implementations.

The components have distinct responsibilities:

| Component | Primary responsibility | Does not replace |
| --- | --- | --- |
| `WebServiceTemplate` | Coordinates SOAP sending, callbacks, interceptors, marshalling, fault handling | Does not define XSD/WSDL itself |
| `WebServiceMessageFactory` | Creates/reads SOAP messages per implementation and SOAP version | Does not choose the destination URL |
| `Marshaller` / `Unmarshaller` | Converts Java ↔ XML payload, e.g. `Jaxb2Marshaller` | Does not open HTTP connections |
| **`WebServiceMessageSender`** | Supports a URI/transport type and creates the appropriate connection | Does not choose the business operation |
| **`WebServiceConnection`** | Sends/receives messages, exposes exchange error/Fault status, closes the connection | Not a repository or application service |
| `ClientInterceptor` | Participates in request/response/fault on the **client** side | Not a server `EndpointInterceptor` |
| SOAP client contract | XSD/WSDL, QName, SOAPAction, SOAP version, WS-Security policy | Does not replace TLS/network configuration |

**Distinguish three paths:** the WSDL GET URL for inspecting the contract; the SOAP POST endpoint URI for calling business logic; and the SOAPAction or QName for identifying the operation. The sender only checks whether it can handle the transport/URI; it **does not read the operation name and pick a server automatically**.

## 2. `WebServiceMessageSender`: Selecting Transport and Creating Connections

The `org.springframework.ws.transport.WebServiceMessageSender` interface represents a component capable of creating connections for a destination URI. Two operations to know:

```java
// Conceptual API signature of WebServiceMessageSender:
boolean supports(java.net.URI uri);
WebServiceConnection createConnection(java.net.URI uri)
        throws java.io.IOException;
```

The signature above is intended to explain responsibilities; it is **not a complete class** and you must use the exact interface from the Spring-WS version you are running.

- **`supports(uri)`**: whether the sender supports the scheme/delivery mechanism for this URI. For example, a sender built for HTTP/HTTPS typically does not handle JMS URIs.
- **`createConnection(uri)`**: initializes a connection to exchange a SOAP message with the corresponding destination. When the actual socket is opened, a connection is leased from a pool, or the TLS handshake runs may vary by implementation.
- A template can be configured with **a single sender** or, when the API supports it, a **list of senders** for multiple URI types.
- When no sender matches the URI, the fault lies in the transport/destination configuration; do not alter the XSD or JAXB to fix it.

### A Sender Is Not a Single Shared Connection

A `WebServiceMessageSender` is usually configured as a shared bean. It can create **many** `WebServiceConnection` instances for different requests. With an HTTP client that uses connection pooling, API-level connections may reuse the underlying **TCP connections**, but that is a strategy of the HTTP client/pool—it does not mean sharing a single `WebServiceConnection` object across two calling threads.

```text
One WebServiceMessageSender
  ├── WebServiceConnection for call A
  ├── WebServiceConnection for call B
  └── WebServiceConnection for call C

Each call has its own message/response/lifecycle.
The sender can safely share an HTTP client + pool as configured.
```

**Do not store a `WebServiceConnection` in a singleton and call `send` repeatedly from multiple threads.** Keep responsibilities separated: configure the sender/pool long-term, while the connection/exchange belongs to each individual call.

## 3. `WebServiceConnection`: Lifecycle of a Send/Receive Exchange

The `org.springframework.ws.transport.WebServiceConnection` interface abstracts the message exchange between the client and the destination. Common operations include:

| API / operation group | Meaning |
| --- | --- |
| `getUri()` | Address the connection is connecting to |
| `send(WebServiceMessage)` | Writes the SOAP message onto the transport |
| `receive(WebServiceMessageFactory)` | Reads the response message and uses the factory to build a SOAP message |
| `hasError()` / `getErrorMessage()` | Error signal at the connection/transport layer |
| `hasFault()` | Signal related to a SOAP Fault according to transport/implementation rules |
| `close()` | Releases exchange resources; with a pool, may return the connection to the pool |

These describe the **meaning of the abstraction**, not a guarantee that every transport supports the same synchronous request-response model, HTTP status, or sockets. For example, JMS has correlation/reply destinations and different semantics from HTTP; an asynchronous transport may require a dedicated adapter/profile.

### Conceptual Cycle

```text
(1) Template selects a URI-compatible sender
(2) Sender creates a WebServiceConnection for the URI
(3) Template/marshaller prepares the SOAP message
(4) Client callbacks/interceptors are processed as configured
(5) Connection sends the message
(6) Connection receives a response or reports a transport error
(7) Template distinguishes SOAP response, SOAP Fault, and transport error
(8) Client unmarshals the response or propagates the error to the caller
(9) Connection closes/releases resources
```

On the normal path, the template manages closing the connection **even when an exception occurs**, as supported by the implementation. If you write a custom sender/connection, you must guarantee resource release across success, Fault, timeout, and IOException paths.

**Do not confuse `connection.close()` with always closing the physical TCP socket.** With HTTP keep-alive/pooling, closing an exchange may release or return the connection to the pool for reuse. Exact behavior belongs to the HTTP client, response body consumption state, and connection manager policy.

## 4. Same XSD/WSDL Contract, Different Transports

SOAP is a messaging protocol. Enterprise integrations commonly use **SOAP over HTTP(S)**, though there are profiles and infrastructures that carry SOAP over JMS or other transports when both Spring-WS and the partner support them.

| Concern | HTTP/HTTPS | JMS (when compatible sender/receiver exist) |
| --- | --- | --- |
| Address | `https://host/context/ws` | Broker URI/destination per supported sender syntax |
| Model | Standard HTTP request-response | Message queue/topic, correlation/reply destination depending on design |
| Transport security | TLS, proxy, mTLS, HTTP authentication | Broker connection, authentication, authorization, JMS provider TLS |
| Timeout | Connect/read/connection-pool timeouts | Send/reply/receive timeout and broker delivery semantics |
| Error reporting | HTTP status + SOAP Fault if present | Broker/client exception and SOAP Fault in reply message if supported by profile |
| Retry | Consider idempotency when a response is lost | Must account for duplicate delivery, ack, redelivery, and transactional boundaries |
| Routing | HTTP URI + SOAPAction/QName on the server | JMS destination + correlation/profile + SOAP contract |

**Do not assume that just because both carry SOAP XML, the exact same WSDL HTTP binding works unchanged for JMS.** A JMS-based integration requires explicit agreement on endpoint addressing, request-reply correlation, error/fault messages, and message properties.

For most public SOAP APIs, **HTTPS** is the pragmatic default thanks to the WSDL/SOAP client ecosystem and gateway, TLS, and proxy infrastructure. Use JMS when integration requirements genuinely demand messaging/broker semantics and both sides have a matching profile; do not pick JMS merely to "work around" HTTP timeouts.

## 5. Minimal HTTP Sender Configuration in Spring Boot

A straightforward approach is creating an `HttpUrlConnectionMessageSender` and passing it into `WebServiceTemplate`. This sender is built on Java's `HttpURLConnection`, which is often suitable for basic examples and services with modest HTTP requirements.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class OrdersHttpClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.acme.orders.soap.v1");
        return marshaller;
    }

    @Bean
    public HttpUrlConnectionMessageSender ordersMessageSender() {
        HttpUrlConnectionMessageSender sender =
                new HttpUrlConnectionMessageSender();
        // Timeouts will be designed and configured properly in a later section.
        return sender;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller,
            HttpUrlConnectionMessageSender ordersMessageSender) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setMessageSender(ordersMessageSender);
        template.setDefaultUri(
                "https://orders.partner.example/ws");
        return template;
    }
}
```

This snippet assumes JAXB classes generated from XSD in package `com.acme.orders.soap.v1`, appropriate Spring-WS/Spring OXM dependencies, and an example HTTPS target. In a real project, the URI must come from **verified deployment configuration**, not hardcoded in Java source.

### What This Configuration Actually Does

1. `ordersMarshaller()` defines how XML payloads ↔ JAXB objects are converted.
2. `ordersMessageSender()` creates the sender for HTTP/HTTPS.
3. `template.setMessageSender(...)` attaches the configured sender to the client.
4. `template.setDefaultUri(...)` specifies the SOAP destination when a call does not pass a URI.
5. `marshalSendAndReceive(request)` uses these components to send the request and receive the response or Fault.

**Setting the URI alone does not configure TLS truststores/mTLS, setting a sender alone does not define SOAPAction, and setting a marshaller alone does not guarantee XSD validation is enabled.** Each of these has its own responsibility.

### Avoid Mixing Auto-Configuration and Overlapping Manual Configuration

Spring Boot / Spring-WS starters may provide a message factory, template builder, or supporting client beans depending on the version. When defining a `WebServiceTemplate` manually, verify **which bean is actually injected**, that the sender takes effect, and that necessary customizations are applied rather than assuming every auto-configured bean applies to a template you instantiate with `new`.

## 6. Sending a SOAP Request with JAXB and SOAPAction

Suppose a WSDL 1.1 contract publishes operation `GetOrder` with input element:

```text
{https://example.com/orders/v1}GetOrderRequest
```

and SOAPAction:

```text
urn:example:orders:v1:GetOrder
```

A client using `WebServiceTemplate`:

```java
import java.math.BigInteger;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public class OrdersSoapClient {

    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(BigInteger.valueOf(id));

        return template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                    "urn:example:orders:v1:GetOrder"));
    }
}
```

In this example, `GetOrderRequest` is assumed to be generated by XJC, `orderId` is mapped to `BigInteger`, and the JAXB class has an appropriate root mapping. If the generated model is a named complex type lacking `@XmlRootElement`, use `JAXBElement` from `ObjectFactory`. Because this lesson focuses on transport, the method returns `Object`; in production code, cast/convert the result to the DTO/JAXB response or unwrap `JAXBElement` according to your model.

**`SoapActionCallback` does not open a connection and does not select a transport.** It modifies the SOAP message metadata before the sender transmits it; the URI is still supplied by the template's `defaultUri` or a URI overload.

Example of a valid SOAP 1.1 request that the client can send to an HTTP endpoint:

```http
POST /ws HTTP/1.1
Host: orders.partner.example
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
```

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

In this example, the HTTP sender is responsible for sending the HTTP request, while the message factory/serializer produces the SOAP Envelope and JAXB builds the `GetOrderRequest` payload. The XML is **illustrative on the wire**; prefixes may differ as long as the namespace URI and local name are correct. If the contract uses SOAP 1.2, the media type/Envelope and action representation must change consistently with the WSDL binding, not just the HTTP sender.

## 7. Selecting a Sender by URI: Single vs. Multiple Transports

For a project using only HTTPS, one HTTP sender is usually enough. When an application needs multiple transport types, `WebServiceTemplate` has an API to configure a list of senders. In principle, the template picks a matching sender based on `supports(uri)`.

Structural example:

```java
// Fragment inside a @Configuration class.
@Bean
public WebServiceTemplate multiTransportTemplate(
        Jaxb2Marshaller marshaller,
        WebServiceMessageSender httpSender,
        WebServiceMessageSender otherSender) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setMessageSenders(
            new WebServiceMessageSender[] {
                    httpSender, otherSender
            });
    return template;
}
```

`WebServiceMessageSender` above is the interface imported from `org.springframework.ws.transport`; `otherSender` is a real configured bean, **not a built-in class defined in this fragment**. This example only illustrates that one template can hold multiple senders; it does not ask you to write an empty sender.

Cases:

| URI | Selected sender | Risks to verify |
| --- | --- | --- |
| `https://partner.example/ws` | HTTP/HTTPS sender supporting `https` | TLS, proxy, certificates, and credentials |
| `http://localhost:8080/ws` | HTTP sender supporting `http` | Appropriate only for controlled local/test setups |
| JMS URI matching JMS sender syntax | Compatible JMS sender if registered | Broker, queue, reply, timeout, correlation |
| URI with a scheme unsupported by any sender | No valid sender selected | Does not silently fall back to HTTP |
| Two senders both report supporting a URI | Decided by framework configuration/selection order | Avoid ambiguous routing; test which sender is actually used |

If you need an HTTP client with pooling and specific TLS settings, you can use an HTTP sender implementation backed by a Spring-WS-supported HTTP client library. **Class names and APIs are highly version-dependent**: some branches have `HttpComponentsMessageSender` and some have senders targeting Apache HttpClient 5. Do not copy classes from a different Spring-WS/HttpClient version without checking your dependencies and release documentation.

### When Should You Split into Multiple Templates?

If two endpoints have **different truststores, client certificates, HTTP authentication, or WS-Security policies**, sharing one template with a URI override can accidentally send the same credentials to the new destination. In that case, you should:

- Create **separate clients/templates per destination group sharing a security policy**, or
- Use an explicit transport/credential resolver keyed by destination and tested against secret leakage.

Having two senders that both support HTTPS does not mean the template will automatically pick the sender with the right certificate for a given hostname. You must define an explicit sender/client selection strategy rather than expecting `supports(uri)` to solve access control.

## 8. HTTP(S) Senders and Connection Pooling

HTTP(S) is the most common transport for Spring-WS SOAP clients. At high volume—especially with many short requests—**connection pooling** saves TCP/TLS setup overhead and helps control concurrency.

Key characteristics:

- `HttpUrlConnectionMessageSender` uses Java's `HttpURLConnection` stack. Keep-alive/socket reuse is managed by the JVM/implementation and environment; **do not assume it provides a configurable HTTP pool like Apache HttpClient**.
- A sender backed by a dedicated HTTP client can use a connection manager/pool to control max connections, keep-alive, proxy, TLS, and granular timeouts.
- The pool is typically configured as a **long-lived resource** and shared safely; `WebServiceConnection` remains **per-call exchange**.
- Pool resources must not be held indefinitely when a response goes unconsumed or a connection is not released; monitor pool leases, timeouts, and leaks.

```mermaid
flowchart LR
    A["N concurrent requests"] --> B["WebServiceTemplate"]
    B --> C["HTTP sender"]
    C --> D["Connection manager / pool"]
    D --> E["TCP/TLS connection 1"]
    D --> F["TCP/TLS connection 2"]
    D --> G["TCP/TLS connection ..."]
    E --> H["Partner SOAP endpoint"]
    F --> H
    G --> H
```

An HTTP connection pool **does not make a state-changing operation idempotent**. It optimizes transport resources; it does not solve duplicate messages, retries, transactions, or tenant authorization.

### Three Easily Confused Timeout Groups

| Timeout | Where measurement starts | Commonly happens when |
| --- | --- | --- |
| **Connection request / pool lease timeout** | Waiting for an available connection from the pool | Pool is exhausted under high load or connections are held too long |
| **Connect timeout** | Establishing the connection to the target | DNS/network/port/route does not respond in time |
| **Response/read timeout** | Waiting for response data on the connection after sending | Server processes slowly, network stalls, or response never completes |

Not every message sender exposes all **three** timeout groups through the same API. TLS handshake duration, DNS resolution, proxy connection, and socket operations may be accounted for differently depending on the HTTP client/implementation. Check the sender in use and test with simulated network faults.

Example on a Spring-WS branch where `HttpUrlConnectionMessageSender` accepts timeout setters in **milliseconds**:

```java
HttpUrlConnectionMessageSender sender =
        new HttpUrlConnectionMessageSender();

// Example common API on branches with setConnectionTimeout(int)
// and setReadTimeout(int); verify the actual version signature.
sender.setConnectionTimeout(3_000);
sender.setReadTimeout(10_000);
```

These values are **illustrative figures only**. Choose timeouts based on SLOs, real load, partner latency, and operation characteristics. Do not blindly apply these numbers to every system. With an Apache HTTP sender, setters may live on the HTTP client/connection manager, accept `Duration`, or use a different API depending on the version.

## 9. TLS, mTLS, and Certificates When Changing Destinations

When the URI is `https://...`, the sender/HTTP client must establish TLS. Configuration areas include:

| Need | Component |
| --- | --- |
| Verify server certificate | Trusted truststore/CA chain and hostname verification |
| mTLS client certificate | Keystore containing client key/cert and HTTP client SSL configuration |
| Restrict TLS protocol/ciphers | JVM or HTTP client TLS context/policy |
| Connect via proxy | Proxy config, route, authentication, CONNECT for HTTPS if needed |
| Certificate rotation | Process to update trust/identity, reload or restart by design |
| Partner isolation | Never reuse mTLS credentials against policy when switching endpoints |

Keep in mind:

1. **HTTPS is not automatically WS-Security.** TLS protects the transport channel; WS-Security may require tokens, XML Signature, or encryption inside the SOAP Header/Body.
2. **A valid server certificate does not prove the caller is allowed to access tenant data**; authorization remains a separate step.
3. **Never enable trust-all mode** or disable hostname verification to work around certificate errors. Doing so opens the door to sending data and tokens to a spoofed endpoint.
4. If one template serves multiple targets and its sender uses a shared client certificate, verify whether partner policy permits it.

### Mismatch Between Actual URL and WSDL Address

A WSDL may be downloaded from a public URL while `soap:address` contains an internal hostname because the server sits behind a reverse proxy without proper rewrite/forwarded headers. In that case, verify the **valid public endpoint** rather than sending requests to an internal hostname outside your control.

When switching a URI to a disaster-recovery region or a second partner, the client must still verify the XSD/WSDL contract, SOAPAction, WS-Security policy, and matching certificates. **Transport support for a destination does not mean contract compatibility.**

## 10. SOAP 1.1, SOAP 1.2, and Message Factory

The sender transports the SOAP message, whereas `WebServiceMessageFactory` and the message implementation determine the SOAP structure. For common HTTP bindings:

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |
| SOAPAction | HTTP header `SOAPAction` per SOAP 1.1 | Action may appear in the media type `action` parameter |
| Request-side Fault code | `Client` | `Sender` |
| Processing-side Fault code | `Server` | `Receiver` |

Example initializing a SOAP 1.2 message factory in a Spring-WS version with corresponding SAAJ support:

```java
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

SaajSoapMessageFactory factory =
        new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_12);

// In Spring configuration, pass the factory
// into the WebServiceTemplate constructor or appropriate setter.
```

This is a fragment and does not show full bean initialization; Spring normally manages bean lifecycle through the container. SAAJ/Jakarta SOAP libraries must match your Spring-WS version.

**Do not expect swapping `HttpUrlConnectionMessageSender` for an Apache HTTP sender to automatically turn SOAP 1.1 into SOAP 1.2.** That change lives in the message factory/binding, not in the transport sender. When the SOAP version is wrong, the server may return a `VersionMismatch` Fault or an HTTP/protocol error during parsing.

## 11. SOAP Faults and Connection Errors Are Not the Same Category

`WebServiceConnection` provides error/fault methods so the client layer can distinguish situations, yet not every HTTP error is a SOAP Fault.

```mermaid
flowchart TD
    A["Client sent SOAP message"] --> B{"HTTP/transport response received?"}
    B -->|"No"| C["DNS/TLS/timeout/connection exception"]
    B -->|"Yes"| D{"Valid SOAP Envelope parsed?"}
    D -->|"No"| E["HTTP gateway/error or invalid XML"]
    D -->|"Yes"| F{"SOAP Body contains Fault?"}
    F -->|"Yes"| G["SoapFaultClientException / custom fault handling"]
    F -->|"No"| H["Unmarshal SOAP response"]
    H --> I{"Payload matches JAXB/XSD?"}
    I -->|"No"| J["Client OXM/contract error"]
    I -->|"Yes"| K["Business result"]
```

This is a **conceptual diagnostic decision tree**. Implementation details may check HTTP status and faults before or after parsing depending on the protocol and sender class in use.

| Situation | Example | Is there a SOAP Fault to read? |
| --- | --- | --- |
| TCP connection refused | `Connection refused` | No |
| TLS handshake failed | `SSLHandshakeException` | No |
| Gateway returns HTML 502 | Non-SOAP HTTP response | Usually no |
| Server returns HTTP 500 with SOAP 1.1 Fault | `soap:Fault` in Body | Yes |
| Client receives valid SOAP 1.2 Fault | `env:Fault` | Yes |
| Server returns SOAP response that client JAXB cannot read | Wrong QName/enum | Not necessarily |
| Client fails to marshal request before sending | `XmlMappingException` | No |
| JMS broker fails to deliver message | JMS exception | No SOAP Fault from endpoint |

In Spring-WS, `WebServiceTemplate` handles transport errors and SOAP Faults; in standard clients, a Fault is typically represented as `SoapFaultClientException`. If an application installs a custom fault resolver/handler, behavior may differ. **Do not catch every exception and relabel it as a "SOAP Fault"**; HTTP status codes and SSL errors are not XML fault codes.

### What Does HTTP Status Mean?

SOAP 1.1 over HTTP typically uses HTTP 500 for SOAP errors; the SOAP 1.2 binding has its own HTTP status rules. An API gateway/filter may return HTTP 401, 403, 429, 502, or 503 before the Spring-WS endpoint is even invoked. Therefore the client must inspect **Content-Type, Envelope namespace, and fault code** when it actually receives a SOAP response.

Do not judge success solely by HTTP 200; a non-conformant application might return a Fault with status 200, or return an HTML error page with status 200. Tests must distinguish **transport status** from **SOAP Body**.

## 12. Configuring One vs. Multiple Senders and Data Security

In a multi-partner system, choose the organization carefully:

| Option | Appropriate when | Risks |
| --- | --- | --- |
| One template, one HTTP sender | One endpoint group sharing credentials/policy | Unsuitable if partners differ in mTLS/WS-Security |
| One template with multiple senders by scheme | Actually calling multiple transport types | Easy to confuse HTTP/JMS semantics and specific policies |
| Multiple templates/gateways per partner | Truststore, client cert, SOAP version, or policy differs | Needs clean config management to avoid misconfigured duplication |
| Custom sender/HTTP client | Specific pooling/proxy/TLS/telemetry needs | Maintenance cost, upgrade risks, and resource leaks |

A **URI** provided in an incoming user request is no reason to open a connection directly. Calling:

```java
// Anti-pattern: endpointUri arbitrarily chosen by user/SOAP header.
template.marshalSendAndReceive(endpointUri, request);
```

exposes the application to **SSRF**, internal network access, leaking tokens/credentials to unauthorized hosts, or cross-tenant data transfer. Design a server-side **destination registry** instead:

```java
import java.net.URI;
import java.util.Map;

public final class SoapDestinationRegistry {
    public enum Target { ORDERS_PRIMARY, ORDERS_DR }

    private static final Map<Target, URI> DESTINATIONS = Map.of(
        Target.ORDERS_PRIMARY,
        URI.create("https://orders-primary.example/ws"),
        Target.ORDERS_DR,
        URI.create("https://orders-dr.example/ws")
    );

    public static URI resolve(Target target) {
        URI uri = DESTINATIONS.get(target);
        if (uri == null) {
            throw new IllegalArgumentException("Target not permitted");
        }
        return uri;
    }
}
```

This example only permits selecting from **preconfigured destinations**. For dynamic configuration, validate scheme/host/port/path, DNS/redirects, and egress policy. If a user selects a region/tenant, the server must verify the principal is authorized for that route before sending. **`supports(uri)` only says the sender understands the scheme, not that the URI is authorized or secure.**

## 13. HTTP Redirects, Proxies, and Authentication

An HTTP sender may have to interact with proxies or encounter redirect responses:

- **301/302/307/308**: do not assume every HTTP client preserves the POST body, SOAPAction, and authentication across redirects. For state-changing SOAP operations, a redirect can resend requests unexpectedly.
- **HTTP proxy/CONNECT**: affects connection host/port, SSL tunneling, authentication, timeouts, and logging.
- **HTTP 401/407**: an HTTP or proxy authentication failure can occur **before the SOAP endpoint ever receives the message**.
- **Persistent connections**: gateway idle timeouts can close pooled connections that sat unused; the sender/pool should handle stale connection checks where supported.
- **Credential forwarding**: when changing hosts, do not carry bearer tokens/Basic auth/mTLS identity to out-of-policy destinations.

**Recommendation:** by default allow redirects only to approved destinations, or disable automatic redirects for SOAP POSTs if policy requires. For failover, **choose the target proactively via a registry** rather than relying on uncontrolled redirects from an arbitrary endpoint.

## 14. JMS Transport: Conditions and Differences from HTTP

Some Spring-WS releases support JMS via `JmsMessageSender` and corresponding receiver/listener components. Exact class names, configuration namespaces, Jakarta/Javax JMS dependencies, and JMS URI syntax **depend on the Spring-WS/Spring Framework version**. Do not copy a JMS URI from the Internet into production without confirming your project's sender implementation.

Conceptual design:

```text
Java application
  -> WebServiceTemplate
     -> JMS sender configured with ConnectionFactory
     -> broker destination/queue
        -> SOAP server-side JMS listener/receiver
        -> message reply destination and correlation ID
     -> client receives SOAP response or timeout
```

Mandatory questions before choosing JMS:

1. **Does the partner support the corresponding SOAP/JMS binding/profile?** Not every SOAP server using HTTP `MessageDispatcherServlet` automatically listens on JMS.
2. **Destination addressing:** queue/topic, naming conventions, and the sender's URI parser.
3. **Request–reply handling:** `JMSReplyTo`, `JMSCorrelationID`, or profile correlation mechanism, and response expiration.
4. **Delivery semantics:** durable/non-durable, acknowledgement, redelivery, duplicate messages, and out-of-order delivery.
5. **Transactions/idempotency:** a message may be redelivered after a broker or consumer error; business logic must not duplicate effects.
6. **Security and networking:** broker ACLs, TLS, credentials, network segmentation, logging without exposing SOAP payloads.
7. **Fault semantics:** distinguish broker exceptions from a SOAP Fault message returned by the consumer.
8. **Message limits:** size, encoding, attachments, MTOM, and broker limits.

SOAP over JMS is useful when messaging integration is required, but **a JMS sender does not automatically turn an HTTP SOAP service into a JMS service**. Both client and server sides, along with a compatible transport contract, must be configured.

## 15. When Do You Need a Custom `WebServiceMessageSender`?

A custom sender may be necessary when infrastructure uses a specialized transport not supported out of the box by Spring-WS or requires a proprietary transport mechanism. However, prefer existing senders and custom message sender/client interceptors first, because implementing your own connection increases responsibility:

```java
// Structural illustrative code, NOT a complete class.
public final class SpecialTransportSender
        implements WebServiceMessageSender {

    @Override
    public boolean supports(URI uri) {
        return "special".equalsIgnoreCase(uri.getScheme());
    }

    @Override
    public WebServiceConnection createConnection(URI uri)
            throws IOException {
        // Validate destination policy, configure transport, and create
        // a connection with proper send/receive/error/fault/close behavior.
        throw new UnsupportedOperationException("Implementation required");
    }
}
```

This fragment requires imports for `java.net.URI`, `java.io.IOException`, `WebServiceMessageSender`, and `WebServiceConnection` from Spring-WS; it intentionally **does not work** because there is no concrete `special` protocol.

A real custom connection must define:

- How to serialize `WebServiceMessage` onto the transport and deserialize the response via `WebServiceMessageFactory`.
- Timeouts, cancellation, thread safety, and lifecycle of streams/sockets/buffers.
- Error status, Fault detection, request–reply correlation, and missing-response cases.
- URI security, authentication, certificates, proxy handling, and credential scoping.
- Ensuring `close()` thoroughly cleans up resources even along exception paths.
- Observability, metrics, retries, idempotency, and load testing.

**Do not write a custom sender just to change SOAPAction or add a SOAP Header.** For that, `WebServiceMessageCallback` or `ClientInterceptor` at the message layer is the right fit.

## 16. Testing `WebServiceMessageSender` and `WebServiceConnection`

Tests should separate two objectives:

**SOAP message layer:** `MockWebServiceServer` helps verify outgoing payloads, SOAPAction, and `WebServiceTemplate` responses without depending on real HTTP networking. It is valuable for verifying JAXB/contracts and client logic. However, a mock sender **does not prove** that real TCP/TLS, proxies, pooling, or timeouts are configured correctly.

**Transport integration layer:** run a controlled HTTP test server or staging endpoint, invoke it with the **real configured sender**, and inspect the outgoing request and incoming response. If using JMS, use an appropriate test broker (embedded/Testcontainers or staging environment) with real producer/consumer behavior.

A unit example of the client API (illustrative code for Spring-WS Test; check the API signatures of your version):

```java
import static org.springframework.ws.test.client.RequestMatchers.connectionTo;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;

// template is already configured with marshaller/unmarshaller.
MockWebServiceServer server =
        MockWebServiceServer.createServer(template);

server.expect(connectionTo("https://orders.partner.example/ws"))
      .andExpect(payload(new StringSource("""
          <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
              <ord:orderId>42</ord:orderId>
          </ord:GetOrderRequest>
          """)))
      .andRespond(withPayload(new StringSource("""
          <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
              <ord:status>PAID</ord:status>
          </ord:GetOrderResponse>
          """)));

template.marshalSendAndReceive(validJaxbRequest);
server.verify();
```

`validJaxbRequest` is a JAXB object generated from XSD, `template` is a configured bean, and the code uses Java text blocks. This is a **test fragment**, not a standalone test class. Its goal is to verify URI/payload **at the template layer**; it does not test connection timeouts or TLS.

### What Must Integration Tests Observe?

- Actual URI and HTTP method, including context path behind proxies.
- Content-Type/SOAPAction/Envelope according to SOAP 1.1 or SOAP 1.2.
- TLS certificate validation, mTLS identity, and HTTP credentials.
- Connect duration, pool wait time, response wait time, and timeout errors.
- `WebServiceConnection` is released with no leaks under load or when SOAP Faults occur.
- Non-SOAP HTTP statuses, valid SOAP Faults, and successful responses.
- Payload/XSD, JAXB objects, and WS-Security contents matching the contract.
- No tokens/payloads sent to hosts outside the allowlist on redirects.
- Failover/retry operations have idempotency and clear contracts.

## 17. HTTP, Connection, and Transport Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | An HTTP sender supports `https://...` URI | `supports(uri)` matches and creates exchange |
| T02 | HTTP sender encounters unsupported URI | Does not silently pick another sender |
| T03 | Template has HTTPS defaultUri | Sends to the right URI via configured sender |
| T04 | Explicit URI overload call | Does not mutate global default URI |
| T05 | Two targets use the same HTTP sender | No mixing of requests/responses across exchanges |
| T06 | Template has list of HTTP/JMS senders | Sender matching the scheme is selected |
| T07 | URI uses scheme supported by no sender | Clear configuration error; no fallback to arbitrary endpoint |
| T08 | HTTP POST with SOAP 1.1 | `text/xml`/Envelope and SOAPAction match binding |
| T09 | HTTP POST with SOAP 1.2 | Media type/Envelope match SOAP version |
| T10 | WSDL GET URL mistakenly used as SOAP URI | Contract integration test catches it |
| T11 | Connect timeout | Classified as transport error; no fake Fault created |
| T12 | Read timeout after sending request | Client does not assume server definitely did not process it |
| T13 | Pool has no available connection | Pool lease timeout/metrics clearly reflect cause |
| T14 | HTTP 500 containing SOAP 1.1 Fault | Client reads fault code/detail per policy |
| T15 | Gateway returns HTTP 502 HTML | Does not attempt to unmarshal as valid SOAP response |
| T16 | Untrusted TLS certificate chain | Connection rejected; trust verification never disabled |
| T17 | TLS hostname mismatch | Request not sent to spoofed host |
| T18 | mTLS missing client certificate | Rejected by server security |
| T19 | Senders A and B use different credentials | No credential leakage to wrong destination |
| T20 | Proxy returns HTTP 407 | Classified as proxy authentication, not business Fault |
| T21 | Redirect to host outside registry | Rejected or controlled per egress policy |
| T22 | Stale persistent connection | Pool/HTTP sender handles broken connection per policy |
| T23 | Invalid XSD payload | Request/response validation detects error at proper layer |
| T24 | JAXB response has incompatible namespace | Reports OXM/contract error instead of blaming transport |
| T25 | Client sends wrong SOAPAction for operation | Endpoint rejects per mapping/policy |
| T26 | Invalid WS-Security signature/token | Security layer rejects without invoking business logic |
| T27 | SOAPAction callback and HTTP sender | Both cooperate properly; sender does not guess operation |
| T28 | High concurrent load | Pool, heap, and latency stay within limits |
| T29 | SOAP Fault occurs under high pool load | Connection released with no leak |
| T30 | HTTP request reset before receive | IOException/transport error reported consistently |
| T31 | Configured JMS request–reply | Correlation/reply destination matches profile |
| T32 | Broker redelivers message | Application idempotency prevents duplicate processing |
| T33 | JMS timeout | Lost reply not treated as a definite SOAP Fault |
| T34 | SOAP over JMS without server listener | Integration test reveals architectural mismatch |
| T35 | Switch endpoint to DR | Same WSDL/XSD/SOAPAction and matching TLS policy |
| T36 | Test client generated from WSDL against partner | Compatible HTTP binding, Faults, and QNames |

For cases T01–T07, you can write unit tests asserting `supports(uri)` and verifying sender configuration. **Do not call `createConnection()` against production merely as a connectivity probe**, because behavior and when network I/O starts depend on the implementation.

TLS, pooling, proxy, and JMS cases require a **real controlled transport environment**; a PASS from `MockWebServiceServer` alone is insufficient to certify transport quality.

## 18. Layer-by-Layer Troubleshooting

| Symptom | Priority layer to check | Remediation direction |
| --- | --- | --- |
| "No suitable message sender" or missing destination | Template/sender/URI | Check `setMessageSender(s)`, scheme, defaultUri, and overloads |
| `Connection refused` | TCP/host/port | Check DNS, firewall, and whether service is listening |
| `SSLHandshakeException` | TLS/certificate | Check trust chain, mTLS identity, and TLS protocol |
| HTTP 404/405 | URL/servlet mapping | POST SOAP to the right endpoint, not the WSDL URL |
| HTTP 401/403 | HTTP/security gateway | Check credentials/permissions; do not just edit JAXB |
| HTTP 407 | Proxy | Check proxy authentication and CONNECT policy |
| HTTP 502/503 HTML | Gateway/upstream | Do not parse the body as a SOAP Fault |
| `No endpoint mapping` in Fault | SOAPAction/QName/server config | Compare WSDL operation with the actual SOAP Body sent |
| `UnmarshallingFailureException` | JAXB/OXM | Compare payload/response XSD against generated model |
| SOAP Fault `Sender/Client` | Request contract or policy | Fix request, security, or action per fault detail |
| SOAP Fault `Receiver/Server` | Server processing side | Investigate backend and retry conditionally |
| Read timeout | Transport or upstream processing | Check transaction state / idempotency |
| Fails only under high load | Pool/GC/timeout | Measure active, idle, pending connections, heap, and latency |
| Fails only after deploying new gateway | Proxy/hostname/route | Check public URI, certificates, and HTTP headers |
| JMS reply never arrives | Broker/correlation/reply destination | Check selector/correlation/TTL and consumer |
| Retry creates duplicate transactions | Idempotency/transaction | Design idempotency keys and result-lookup checks |

### Investigation Sequence

1. **Effective URI:** which URI is the client actually calling, is there a per-call override, and does the sender support the scheme?
2. **Effective sender:** does the `WebServiceTemplate` instance have the intended message sender/HTTP client bean attached?
3. **Network path:** DNS, proxy, firewall, port, TLS/mTLS, credentials, and connection pool.
4. **Wire trace of request:** HTTP method, Content-Type, SOAPAction, and Envelope version.
5. **Response:** was a connection/HTTP response received or only an IOException? Is there a SOAP Envelope or just gateway HTML?
6. **SOAP-level:** Fault code, response QName, JAXB unmarshalling, XSD version, WS-Security.
7. **Retry policy:** is the operation idempotent, and might the server have already committed?
8. **Regression:** add tests using the real sender and transport behavior, not just a mocked client.

## 19. Exercise: Migrating from HTTP URLConnection to a Pooled HTTP Client

**Context:** A Spring-WS system calls a partner over HTTPS using `HttpUrlConnectionMessageSender`. Traffic grows, p95 latency rises, connection resets appear when the gateway closes idle connections, and the team wants to switch to a sender backed by a pooling HTTP client.

**Task:** analyze which classes should change, what must remain unchanged, and how to verify the result.

**Approach:**

1. Keep the **XSD/WSDL and JAXB model** unchanged if the contract has not changed. Do not modify the SOAP Body just because you changed the HTTP library.
2. Keep the **SOAP version and action** unchanged; do not assume the new sender upgrades SOAP 1.1 to SOAP 1.2.
3. Choose an HTTP sender compatible with the project's **Spring-WS / Apache HTTP client version**, configuring the pool with connection limits sized for load and per-host concurrency.
4. Configure connect/read/pool lease timeouts according to SLOs and real measurements. Handle idle/stale connections when the gateway closes connections.
5. Attach the new sender to the `WebServiceTemplate` or gateway in use and ensure the code does not accidentally create two separate templates with mismatched credentials.
6. Preserve/reconfigure TLS truststores, mTLS client certificates, proxy authentication, and hostname verification; never disable TLS verification.
7. Run tests covering SOAP 1.1/1.2, schema validation, Fault responses, HTTP 401/503, connection resets, timeouts, and concurrent load.
8. Measure pool metrics (`leased/available/pending` depending on HTTP client), throughput, p95/p99, memory, and error rates before and after the change.
9. Verify connection release along error paths, especially when responses are SOAP Faults or large HTTP error bodies.
10. Do not automatically retry all order-creation/payment-capture calls when a response is lost unless an idempotency policy is in place.

**Core answer:** replace the **sender/HTTP transport client**, not the XSD/WSDL/endpoint mapping; build tests ensuring wire protocol stays unchanged and pool/TLS operate correctly.

## 20. Spring-WS Transport Selection and Configuration Checklist

1. **Know the responsibilities:** `WebServiceMessageSender` selects/creates the transport, `WebServiceConnection` handles one exchange, `WebServiceMessageFactory` builds the SOAP message.
2. **Use the right URI:** SOAP endpoint for sending messages; WSDL/XSD URL for the contract.
3. **Choose a scheme-compatible sender** and verify `supports(uri)`; do not assume every sender supports every protocol.
4. **Keep one connection/exchange per call**; never share a `WebServiceConnection` across threads.
5. **Use `defaultUri`/per-call overrides properly**; do not mutate shared beans per request.
6. **Protect destinations:** destination allowlist/registry, DNS/redirect/egress policy, and tenant/region authorization.
7. **Manage sender/HTTP client/pool lifecycles**: release connections and shut down the pool on application stop.
8. **Configure timeouts per layer**: pool lease, connect, read/response, and retry bounds.
9. **Protect TLS/mTLS** with accurate truststores, certificates, and hostname verification; never trust-all.
10. **Align SOAP version, Content-Type, and SOAPAction** with the WSDL binding; the sender does not pick the operation.
11. **Separate SOAP Faults from HTTP/transport exceptions** in code and monitoring.
12. **Scope WS-Security/credentials per destination**, avoiding accidental leakage of tokens/certificates to other partners.
13. **Evaluate JMS independently**: broker, connection factory, queues, reply/correlation, and redelivery semantics.
14. **Test the JAXB/XSD/WSDL contract** for both requests and responses; never treat a successful connection as business compatibility.
15. **Test timeouts, TLS, proxies, pooling, load, and real transport**, not just template mocks.
16. **Design explicit retry/idempotency** before failing over state-changing operations.
17. **Keep logs safe**: log normalized URIs/destination keys, HTTP status/fault categories, and correlation IDs; never log tokens or sensitive SOAP Bodies.
18. **Verify Spring-WS and HTTP client versions** when using advanced sender classes to avoid incompatible APIs.

**Conclusion:** In Spring-WS, `WebServiceMessageSender` determines **how to reach the destination** and creates a `WebServiceConnection` for each exchange; the connection handles sending, receiving, and releasing transport-level resources. HTTP(S) is the standard choice for contract-first SOAP; JMS fits only when both sides agree on a messaging profile and infrastructure. A resilient client configures URIs, senders, pooling, timeouts, TLS, and credentials accurately per destination while **keeping SOAP/XSD/WSDL/JAXB logic, Fault handling, and WS-Security separate** so connection errors are never mistaken for contract errors and vice versa.
