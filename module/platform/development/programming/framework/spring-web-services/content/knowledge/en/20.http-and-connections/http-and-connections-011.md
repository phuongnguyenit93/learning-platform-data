# Connection Release, Error Responses, and Connection Reuse

In a Spring Web Services (Spring-WS) application, receiving a SOAP response does not automatically mean every resource from that call has been freed. Conversely, **closing a logical connection after each request does not necessarily close the physical TCP socket**: with HTTP keep-alive and a connection pool, the library can return eligible connections to the pool for the next request to reuse. These two seemingly conflicting goals—**timely release** and **efficient reuse**—actually reinforce each other.

Common mistakes in SOAP clients include returning a response `InputStream`/`Source` to read later, ignoring SOAP Faults when HTTP returns 500, auto-retrying every connection failure, or configuring a pool without a connection-acquisition timeout. Those mistakes cause **connection leaks**, pool exhaustion, "stream closed" failures, half-read XML, duplicate business executions, and sensitive data leaking into logs.

This lesson belongs to the **HTTP and Connections** chapter of the **SPRING_WEB_SERVICES** module. We situate the transport lifecycle alongside **contract-first** architecture: XSD/WSDL defines request/response payloads and SOAP Faults; JAXB/OXM maps XML; `WebServiceTemplate` coordinates the client; SOAP message senders manage HTTP; and interceptors, TLS/mTLS, WS-Security, certificates, and compatibility tests protect enterprise integrations.

> **Principle:** let `WebServiceTemplate` own the connection/response lifecycle; read and transform required data into a detached result **inside the callback/extractor**; and configure keep-alive, pooling, timeouts, Fault handling, and retries under measured policies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **SOAP message**, **HTTP request/response**, **logical connection**, **TCP/TLS connection**, **connection lease**, **pool**, and **business transaction**.
2. Describe how `WebServiceTemplate` builds/sends requests, reads responses, classifies errors, invokes extractors, and cleans up connections.
3. Explain why `WebServiceConnection.close()` or closing an HTTP response **does not always mean** destroying a reusable socket.
4. Spot signs of connection leaks, stale pooled connections, unconsumed response streams, pool exhaustion, and lease timeouts.
5. Design clients that read SOAP Bodies and attachments cleanly within lifecycle boundaries using JAXB/OXM or `WebServiceMessageExtractor<T>`.
6. Distinguish valid SOAP Faults from non-SOAP HTTP errors, parsing failures, TLS errors, timeouts, and business errors.
7. Configure **pool size**, connect timeouts, connection-request timeouts, response/read timeouts, keep-alive, TTL, and idle eviction.
8. Base retry decisions on **idempotency**, Fault codes, failure stage, and whether the server may have already committed business state.
9. Write mock and real integration tests proving connections return to the pool, Fault responses are handled properly, and data never bleeds across requests.

## 2. Five Lifecycles You Must Not Conflate

```mermaid
flowchart LR
    A["Business call"] --> B["SOAP exchange"]
    B --> C["HTTP request/response"]
    C --> D["Pool lease"]
    D --> E["TCP/TLS connection"]
    E --> F["Reusable socket"]
    B --> G["XSD/WSDL + Fault policy"]
```

In a synchronous call, an application receives a SOAP result and returns a Java DTO. Underneath, resource scopes have very different lifetimes:

| Scope | Start / end | What matters |
|---|---|---|
| **Business operation** | Client service starts until outcome or timeout | Can continue on the server even after a client timeout. |
| **SOAP exchange** | Build request → receive response/Fault or fail | Must honor WSDL/SOAP version and message semantics. |
| **HTTP exchange** | Send HTTP request → process HTTP status, headers, entity | An HTTP response can hold a SOAP Fault or proxy HTML error. |
| **Connection lease** | Pool grants connection for one request → released | Must return the lease cleanly so other requests do not stall. |
| **TCP/TLS connection** | Socket/handshake setup → idle/reuse/close | May serve multiple HTTP exchanges when conditions permit. |

**Releasing the logical connection** means the application no longer occupies that exchange's resources. **Retaining the physical socket** means the pool verified it is eligible for reuse. If a response was corrupted or not consumed/closed per API rules, the pool may have to **discard the socket** instead of reusing it—that is safe behavior, not a "connection leak."

### Common Misconceptions

- "Calling `close()` kills HTTP keep-alive"—**not necessarily**; response/exchange `close()` usually releases usage rights while the pool decides reuse.
- "Once we have a pool, we never need to worry about the response body"—**false**; entity streams and leases still require clean handling.
- "HTTP 200 means the business operation succeeded"—**false**; the SOAP Body still needs parsing and validation.
- "HTTP 500 is always a Java server crash"—**false**; SOAP 1.1 Faults normally arrive with HTTP 500 per the HTTP binding.
- "A timeout means the server never wrote to the DB"—**false**; the server may have committed while the response got lost.
- "One singleton `WebServiceTemplate` equals one TCP connection"—**false**; the sender/pool manages multiple connections.

## 3. Spring-WS: Who Owns Which Resources?

Key roles on the SOAP client:

| Component | Responsibility |
|---|---|
| `WebServiceTemplate` | Coordinates send/receive, callbacks, extractors, client interceptors, fault/error handling, and per-call cleanup. |
| `WebServiceMessageSender` | Creates connections for a URI/transport; selects HTTP stack and transport settings. |
| `WebServiceConnection` | Represents a single exchange with a destination; provides send/receive and close. |
| HTTP client / connection manager | Manages sockets, keep-alive, pooling, stale/idle eviction, and TLS as configured. |
| `WebServiceMessageFactory` | Creates/reads SOAP or corresponding message types. |
| `WebServiceMessageCallback` | Writes Body/Headers/`SOAPAction` onto the request within call scope. |
| `WebServiceMessageExtractor<T>` | Reads the response and returns a result detached from the message/stream. |
| `FaultMessageResolver` | Processes SOAP Faults instead of handing them to the normal business response path. |
| JAXB/OXM | Marshals/unmarshals payloads per XSD binding, optionally with schema validation. |

Typical stack:

```text
OrderServiceClient
    -> WebServiceTemplate
         -> SOAP callback / JAXB request
         -> ClientInterceptor chain
         -> WebServiceMessageSender
              -> HTTP client
                   -> connection pool
                   -> TCP socket + TLS
         <- HTTP response entity / SOAP message
         -> SOAP Fault/error classification
         -> JAXB unmarshaller or extractor
         -> return detached domain result
    -> business code
```

**Never call `getOutputStream()` or `connection.close()` directly in business code** when using `WebServiceTemplate`. The template orchestrates them; manual interference muddies ownership and easily closes responses before unmarshalling.

### One Owner per Resource

If an application **creates its own** `CloseableHttpClient` as a singleton pool, the application is responsible for **closing the HTTP client when the Spring context shuts down**, never after each SOAP request. Conversely, each response/connection lease is released **per call**.

If a helper opens a separate stream or temp file to save an attachment, that helper owns closing its stream/file. Never assume the template closing an HTTP connection also closes files you opened yourself.

## 4. XSD/WSDL Contract Underpinning the HTTP Response

Consider an order-status lookup SOAP service. Business namespace:

```text
urn:example:orders:v1
```

Example XSD `orders-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="OrderNotFoundFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In document/literal WSDL 1.1, the input message part references `ord:GetOrderStatusRequest`, the output part references `ord:GetOrderStatusResponse`, and a declared fault can reference `ord:OrderNotFoundFault` in `wsdl:fault` and `soap:fault` on the binding.

```text
Body request QName:
  {urn:example:orders:v1}GetOrderStatusRequest

Body response QName:
  {urn:example:orders:v1}GetOrderStatusResponse

Fault detail QName (when declared):
  {urn:example:orders:v1}OrderNotFoundFault
```

The client must validate these **after** transport receives the HTTP entity. A well-tuned pool never turns a response with the wrong root QName into a valid reply.

### SOAP 1.1 Request over HTTP

```http
POST /soap/orders HTTP/1.1
Host: partner.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrderStatus"
Connection: keep-alive

[SOAP 1.1 Envelope containing GetOrderStatusRequest]
```

`Connection: keep-alive` illustrates HTTP/1.1 semantics. Do not inject this header manually to **force** reuse: client, server, proxies, and HTTP version determine whether a connection stays open. Clean up properly and configure the connection manager first.

### Successful SOAP 1.1 Response

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

[SOAP 1.1 Envelope containing GetOrderStatusResponse]
```

`HTTP 200` indicates HTTP transport success, yet the client must still validate SOAP version, XML/QNames, JAXB mappings, and XSD/business rules before trusting the data.

## 5. When HTTP 500 Is Still a Valid SOAP Response

A SOAP service may return a SOAP Fault when an order does not exist. Under the SOAP 1.1 HTTP binding, HTTP status **500** is the standard way to carry a protocol-valid SOAP Fault:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

[SOAP 1.1 Envelope containing soap:Fault]
```

Example SOAP Body:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order does not exist</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:orderId>ORD-404</ord:orderId>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

**HTTP 500 with a SOAP Fault** differs from **HTTP 500 with a reverse-proxy HTML error page**. They require separate branches:

- Parsed SOAP Fault → process via `FaultMessageResolver` and contract fault detail.
- HTML/plain-text/empty body → classify as HTTP transport/proxy error; **never try to unmarshal into `GetOrderStatusResponse`**.
- HTTP 401/403 from a gateway → HTTP-level authentication/authorization failure; likely has no SOAP Envelope.
- TLS handshake failure → no HTTP response arrived; never expect a SOAP Fault XML.

**Never write `if (status >= 400) retry();` as a blanket SOAP client policy.** A sender-side Fault like `ORDER_NOT_FOUND` should rarely retry blindly; a gateway 503 may retry if the operation is safe and budget remains; timeouts carry unknown business outcomes.

## 6. SOAP 1.1, SOAP 1.2, and HTTP Statuses

The SOAP version is determined by the **Envelope namespace and binding**, not by prefix names like `soap` or `env`.

| Aspect | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common `Content-Type` | `text/xml` | `application/soap+xml` |
| Action | HTTP `SOAPAction` header per binding | Media-type `action` parameter and/or addressing policy |
| Sender-side fault | `soap:Client` | `env:Sender` |
| Receiver-side fault | `soap:Server` | `env:Receiver` |
| Fault text | `faultstring` | `Reason/Text` |
| Fault detail | `detail` | `Detail` |
| HTTP status on Fault | SOAP 1.1 HTTP binding normally uses 500 | Per SOAP 1.2 HTTP binding and fault class; do not force all Faults to 500 |

In SOAP 1.2, HTTP status mapping follows different rules for Sender, Receiver, and VersionMismatch faults—some map to 400 or 500 per binding. **Never invent a custom status table** and apply it across gateways and SOAP versions without checking the WSDL, binding, and live responses.

### HTTP 202 Accepted and One-Way Operations

HTTP 202 may relate to one-way or accepted processing, yet **never guarantees the business transaction finished**. On operations with a mandatory WSDL output, a response lacking a SOAP Body must be treated as a **contract mismatch**.

If a SOAP service accepts a job request and returns a `jobId`, that is still a request–response business contract. If truly one-way, the client must not demand a `GetOrderStatusResponse` as completion proof; use a separate query, callback, or reconciliation flow.

## 7. Where Does `WebServiceTemplate` Perform Cleanup?

`WebServiceTemplate` coordinates a synchronous call: builds the request, runs callbacks, sends via the message sender, receives the message, checks errors/Faults, runs the response extractor, and cleans up the connection internally.

```mermaid
sequenceDiagram
    participant B as Business code
    participant T as WebServiceTemplate
    participant P as Connection pool
    participant R as SOAP remote service
    participant X as Response extractor
    B->>T: sendAndReceive(...)
    T->>P: Lease connection/transport
    P-->>T: Lease
    T->>R: SOAP HTTP request
    R-->>T: HTTP status + SOAP response/Fault
    alt Business response
        T->>X: extractData(message)
        X-->>T: Detached DTO
    else SOAP Fault
        T->>T: FaultMessageResolver
    else Transport / parse error
        T->>T: Propagate classified exception
    end
    T->>P: Release lease in cleanup
    P-->>T: Reuse socket or discard
    T-->>B: Result or exception
```

This is a conceptual model; the **exact order** of callbacks, interceptors, and fault/error checks depends on Spring-WS version and sender. What the application relies on is **API ownership**: the template cleans up connections it created, even when an extractor or Fault handler throws.

### Never Close the Connection Inside an Extractor

```java
WebServiceMessageExtractor<OrderResult> extractor = message -> {
    // Right: read the response while WebServiceTemplate still owns the message.
    Object bound = marshaller.unmarshal(message.getPayloadSource());
    return toDetachedResult(bound);
};
```

`toDetachedResult` is an application helper you implement. An extractor **must never**:

- Call `close()` on the connection owned by the template.
- Return an `InputStream` tied to the HTTP response.
- Cache the `WebServiceMessage` for deferred parsing.
- Spawn `CompletableFuture.supplyAsync` to read `Source` after the extractor returns.
- Close a singleton `CloseableHttpClient` after each request.
- Retry the same request inside the callback or extractor.

If the extractor opens its own resources (e.g., an output stream or temp file to copy an attachment), close your own resources with `try-with-resources`/`finally` without confusing them with the template-owned transport.

## 8. Closing an Exchange Differs from Closing the Physical Socket

Several APIs overload `close()` for distinct lifecycles:

```text
Logical close of HTTP response / WebServiceConnection
    -> completes consumption of the response body
    -> releases resources back to the connection manager
    -> pool may reuse the physical connection
       or proactively close it if no longer eligible

Close HTTP client / PoolingConnectionManager on application shutdown
    -> shuts down the pool and all pool-owned connections
    -> stops serving new SOAP calls
```

Reuse may not happen when:

- The response body is not consumed/drained per transport rules.
- The server sends `Connection: close` or a proxy closes the socket.
- The HTTP connection exceeded its **time-to-live** or keep-alive timeout.
- The socket reset, hit an I/O error, or TLS state became invalid.
- The pool exceeded its idle connection limit.
- The server/load balancer dropped idle connections.
- HTTP version or proxy policy handles connection reuse differently from HTTP/1.1 keep-alive.

**Reuse** is a conditional performance optimization, never a guarantee that two requests always share one socket. After an I/O error, **discarding the connection** is the right outcome.

### Why Can a Pool Exhaust Without Any Heap "Leak"?

A thread waiting on a very slow SOAP response **still holds a valid lease**. When concurrent calls hit max connections and all wait on the remote, subsequent calls hit **connection-request timeout**. That is **load/remote-latency pool exhaustion**, distinct from leaks caused by missing releases. Use metrics to tell them apart.

## 9. Never Return a `Source` or Stream Beyond Response Scope

Anti-pattern:

```java
import javax.xml.transform.Source;

Source unsafe = webServiceTemplate.sendAndReceive(
    endpointUri,
    requestCallback,
    response -> response.getPayloadSource()
);

// Reading Source after the template finished is dangerous:
transformer.transform(unsafe, someResult);
```

This might "accidentally" work when buffered as a `DOMSource`, yet **Spring-WS makes no lifecycle promise here**. With a `StreamSource` or streaming message factory, the source can point to a closed socket/stream or one reassigned to another request.

The right way is extracting into a detached object **inside the extractor**:

```java
import java.io.IOException;
import javax.xml.transform.Source;
import org.springframework.ws.client.core.WebServiceMessageExtractor;

public record OrderResult(
    String requestId,
    String orderId,
    String status
) {}

WebServiceMessageExtractor<OrderResult> extractor = message -> {
    Source payload = message.getPayloadSource();

    if (payload == null) {
        throw new IOException("Expected SOAP response payload");
    }

    Object value = marshaller.unmarshal(payload);

    if (value instanceof jakarta.xml.bind.JAXBElement<?> root) {
        value = root.getValue();
    }

    if (!(value instanceof GetOrderStatusResponse response)) {
        throw new IllegalStateException("Unexpected response type");
    }

    return new OrderResult(
        response.getRequestId(),
        response.getOrderId(),
        response.getStatus()
    );
};
```

Assumes `GetOrderStatusResponse` was generated by XJC from XSD, `marshaller` is a configured `Jaxb2Marshaller`, and remaining imports/beans live in the app. This is an **illustrative snippet inside a method/config**, not a standalone Java file.

By the time `extractData(...)` returns, the record holds materialized `String` values with zero references to `Source` or `WebServiceMessage`.

### Attachments/MTOM Are Even Riskier

When a SOAP Body uses `xop:Include`, real bytes live in MIME attachments. Returning a message-backed `DataHandler` or stream fails the same way. For small files, perform a **bounded copy** inside the call; for large files, stream directly into application-owned storage and return an **ID/path/metadata** only once copying completes. Close streams **you opened**, compute checksums, and clean up temp files on error.

## 10. Low-Level Connection Management: Use Only When Needed

Most projects should stick to `WebServiceTemplate`. If writing a low-level transport helper, enforce `try/finally`:

```java
// Low-level Java API sketch: sender, uri,
// requestMessage, and factory are initialized by the app.
WebServiceConnection connection =
    sender.createConnection(uri);

try {
    connection.send(requestMessage);

    if (connection.hasError()) {
        // Read/classify error per SOAP/HTTP policy.
    }

    WebServiceMessage response = connection.receive(factory);

    if (response != null) {
        // Parse response/Fault right here;
        // never return a Source tied to the connection.
    }
} finally {
    connection.close();
}
```

`WebServiceConnection` belongs to `org.springframework.ws.transport`; this is an **illustrative skeleton**, omitting `hasFault`, HTTP status checks, Fault resolvers, security interceptors, timeouts, and exception handling. Therefore **never copy it verbatim to replace `WebServiceTemplate` in production**.

In resource-handling code, `finally` is vital because exceptions occur during:

- Building/sending the SOAP request.
- TLS handshake / HTTP write.
- Receiving headers/status or response body.
- XML parsing and XSD/JAXB unmarshalling.
- SOAP Fault parsing.
- Extractor or client interceptor logic.
- Timeouts, remote resets, or interrupted I/O.

Failing to release on error leaks a lease per failure; after a burst of errors, the pool starves completely even after the remote server recovers.

### Application Shutdown: Lifecycle Differs from Per-Call Cleanup

When the application owns a singleton HTTP client/connection manager, close it **on Spring application context shutdown**, after stopping new traffic and letting in-flight calls drain within shutdown limits. Closing the pool after each call kills keep-alive; skipping shutdown cleanup leaves threads and sockets dangling.

## 11. Minimal Spring-WS JAXB Client Without Manual Connection Holding

```java
package org.example.orders.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();
        m.setContextPath("org.example.orders.contract");
        return m;
    }

    @Bean
    public WebServiceTemplate ordersTemplate(
            Jaxb2Marshaller ordersMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setDefaultUri(
            "https://partner.example.org/soap/orders"
        );
        return template;
    }
}
```

`contextPath` assumes JAXB `ObjectFactory`/`jaxb.index` metadata using `jakarta.xml.bind` on Spring Boot 3/Spring-WS 4. On Java 17, `javax.xml.namespace.QName` remains the standard XML API. Alongside these sample beans, wire your chosen transport sender, TLS, and timeout configs.

Invoking the client:

```java
public GetOrderStatusResponse getStatus(
        GetOrderStatusRequest request) {

    Object result = ordersTemplate.marshalSendAndReceive(
        request,
        message -> {
            if (message instanceof SoapMessage soap) {
                soap.setSoapAction(
                    "urn:example:orders:GetOrderStatus"
                );
            }
        }
    );

    if (result instanceof jakarta.xml.bind.JAXBElement<?> e) {
        result = e.getValue();
    }

    if (!(result instanceof GetOrderStatusResponse response)) {
        throw new IllegalStateException(
            "Unexpected or missing SOAP output"
        );
    }

    return response;
}
```

This method lives inside a client class injected with `ordersTemplate` and JAXB/`SoapMessage` imports. Never mutate `defaultUri` on a shared `ordersTemplate` between requests; to call multiple endpoints, use URI overloads or dedicated preconfigured client beans.

`WebServiceTemplate` handles per-call connection cleanup; client code should never wrap `marshalSendAndReceive` in `try (WebServiceConnection ...)` because the caller does not own the connection directly.

## 12. Connection Pooling: Explicit Bounds Required

A shared HTTP client/connection pool reduces TCP and TLS handshake overhead across repeated SOAP calls. Still, size the pool from **actual traffic, latency, and partner limits**, not "more connections is always better."

Concept:

```text
Application threads
    │
    ├── SOAP call 1 ── lease A ──> TCP/TLS connection A
    ├── SOAP call 2 ── lease B ──> TCP/TLS connection B
    ├── SOAP call 3 ── wait for available lease
    └── ...
             Pool (max total / max per route)
                 ├── leased
                 ├── available/idle
                 └── pending/waiting
```

Essential parameters:

| Parameter | Meaning | Risk when missing |
|---|---|---|
| `maxTotal` | Maximum connections across the pool | Excessive sockets, file descriptors, and CPU on both sides |
| `maxPerRoute` | Limit to a single destination/route | One partner monopolizes the pool or gets overwhelmed |
| Connection-request timeout | Time waiting to **borrow a connection from the pool** | Threads wait forever when the pool is busy |
| Connect timeout | Time waiting to establish a connection | Calls hang when a target is unreachable |
| Read/response timeout | Time waiting for response/data | Slow remotes pin leases indefinitely |
| Connection TTL | Maximum lifetime of a connection | Reusing sockets too long in changing networks |
| Idle eviction | Purges sockets idle too long | Reusing sockets closed by proxies/servers |
| Keep-alive policy | How long eligible connections remain idle | Reusing based on wrong idle-timeout assumptions |
| Shutdown close | Closes the pool on shutdown | Leaking sockets/threads on app exit |

**Three distinct timeouts:** waiting for a lease, establishing TCP/TLS, and waiting for a response. Setting only a connect timeout leaves calls vulnerable to hanging on pool leases or slow SOAP responses.

### Apache HttpClient 5 Configuration Example

On a Spring-WS stack **supporting `HttpComponents5MessageSender`**, pooling with Apache HttpClient 5 looks like:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpComponents5MessageSender;

@Configuration
public class PooledSoapTransportConfiguration {

    @Bean(destroyMethod = "close")
    public CloseableHttpClient soapHttpClient() {

        ConnectionConfig connectionConfig =
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .build();

        PoolingHttpClientConnectionManager pool =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        RequestConfig requestConfig =
            RequestConfig.custom()
                .setConnectionRequestTimeout(
                    Timeout.ofSeconds(2)
                )
                .setResponseTimeout(
                    Timeout.ofSeconds(10)
                )
                .build();

        return HttpClients.custom()
            .setConnectionManager(pool)
            .setDefaultRequestConfig(requestConfig)
            .evictExpiredConnections()
            .evictIdleConnections(TimeValue.ofSeconds(30))
            .build();
    }

    @Bean
    public WebServiceTemplate pooledOrdersTemplate(
            Jaxb2Marshaller ordersMarshaller,
            CloseableHttpClient soapHttpClient) {

        HttpComponents5MessageSender sender =
            new HttpComponents5MessageSender(soapHttpClient);

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);
        template.setMessageSender(sender);
        template.setDefaultUri(
            "https://partner.example.org/soap/orders"
        );
        return template;
    }
}
```

**Scope note:** this illustrates **Apache HttpClient 5 + compatible Spring-WS sender**; verify class names, constructors (e.g., `SimpleHttpComponents5MessageSender` + `RemoveSoapHeadersInterceptor` in Spring-WS 4.1+), and timeout APIs against your Maven/Gradle-resolved versions. Never mix legacy `HttpComponentsMessageSender` with `HttpComponents5MessageSender`.

Values `100`/`20`/`2s`/`3s`/`10s`/`30s` are **illustrative**, not default production recommendations. Specifically:

- If a partner grants your app only 10 connections, `maxPerRoute=20` is too high.
- A 10-second response timeout may fail legitimately long-running operations.
- `evictIdleConnections` should reflect the load balancer's idle timeout; it still does not guarantee sockets never go stale.
- When the app owns `CloseableHttpClient` as a bean, `destroyMethod="close"` closes the pool on context shutdown—**never** close the client inside `getStatus(...)`.
- Apply custom TLS/mTLS, proxy, and reuse settings on the HTTP client cleanly without disabling SSL verification.
- Monitor the pool and load-test before finalizing production values.

If using a different HTTP client, exact APIs differ. **The principles of pool/lease/timeout/cleanup stay identical**, while class and setter names follow your chosen sender.

## 13. Classifying Errors: HTTP Transport Errors Differ from SOAP Faults

When a response returns, classify the **exact failure layer**. A version-valid SOAP Fault XML belongs to **fault handling**, whereas an HTTP error lacking an Envelope belongs to **transport/error handling**.

| Scenario | Valid SOAP message? | Error the app should see | Auto-retry? |
|---|---|---|---|
| HTTP 200, valid SOAP Body | Yes | None; returns JAXB/DTO | Not needed |
| HTTP 500, SOAP 1.1 Fault | Yes | `SoapFaultClientException` / typed fault per config | Depends on Fault code and domain |
| HTTP 401/403 from gateway | Unlikely | Transport auth/authorization error | Usually **no** without changing credentials |
| HTTP 404 due to wrong URL | Usually no | Transport URI/routing error | Never retry blindly |
| HTTP 429/503 from proxy | Possibly no | Rate limit / service unavailable | Only with budget, backoff, and policy |
| HTTP 200, Body XML has wrong QName | SOAP parses, contract fails | Schema/unmarshal error | Not by default |
| HTTP 500, HTML error page | Not SOAP | Transport/invalid response error | Reconsider after classification |
| TLS handshake/certificate error | No HTTP response | TLS/security transport exception | Never disable verification to retry |
| Connect timeout | Unknown if request transmitted | Network/timeout error | Per operation and idempotency |
| Read timeout after sending | Business outcome unknown | **Indeterminate** outcome | Safe only with dedup contract |
| Invalid WS-Security SOAP Header | Possibly SOAP Fault | Security fault or client exception | Never retry blindly |

`WebServiceTemplate` normally detects SOAP Faults via the message factory and `FaultMessageResolver`. When a service follows the SOAP binding, callers see `SoapFaultClientException` rather than an unmarshalled business reply.

### 13.1. Catching and Classifying Exceptions at the Application Boundary

```java
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;

public OrderResult callPartner(GetOrderStatusRequest request) {

    try {
        return parseOrderResult(
            webServiceTemplate.marshalSendAndReceive(request)
        );
    } catch (SoapFaultClientException fault) {
        // SOAP Fault carrying contract meaning.
        // Map fault code + detail QName; do not blindly parse faultstring.
        throw mapSoapFault(fault);
    } catch (WebServiceTransportException transport) {
        // HTTP status/transport reply that cannot be handled as SOAP.
        throw mapTransportFailure(transport);
    } catch (WebServiceIOException io) {
        // Connection or I/O error; outcome may be unknown.
        throw mapNetworkFailure(io);
    }
}
```

This is an **architectural skeleton**, not a standalone Java class: `parseOrderResult`, `mapSoapFault`, `mapTransportFailure`, and `mapNetworkFailure` are application-implemented; check exact exception types against your Spring-WS version. Some JAXB/XML errors wrap in other runtime exceptions, so test your full error taxonomy rather than relying only on three catch blocks.

The catch ordering highlights distinct branches; verify the exact exception hierarchy emitted by your transport sender in your runtime version.

### 13.2. Never Swallow Exceptions and Return a Fake Response

Anti-pattern:

```java
try {
    return partnerClient.submitOrder(request);
} catch (Exception ignored) {
    return new SubmitOrderResult("SUCCESS");
}
```

If a timeout happens after the server persisted the order, returning fake success destroys reconciliation. Equally, asserting "definitely not processed" can be wrong. Model an **indeterminate outcome state** and run reconciliation when business rules permit.

## 14. Two `WebServiceTemplate` HTTP Check Flags to Understand Before Touching

Spring-WS provides settings such as:

- `setCheckConnectionForError(...)`: controls checking transport connection error flags.
- `setCheckConnectionForFault(...)`: controls checking transport connection Fault flags.

**Never treat these as a magic switch to "fix HTTP 500."** When a partner returns a valid SOAP Fault with a non-standard HTTP status, apps occasionally tune fault/error checks for compatibility. Yet disabling checks without thorough tests can pass **proxy HTML error pages into the JAXB unmarshaller** or silently drop Faults.

Safe workflow:

1. Capture real **HTTP status, `Content-Type`, and SOAP Envelope** in synthetic tests.
2. Verify the WSDL SOAP version and HTTP binding rules.
3. Observe how your active Spring-WS version and sender classify the response.
4. Adjust these flags only after proving the exact incompatibility.
5. Verify `FaultMessageResolver` still receives expected SOAP Faults.
6. Verify HTTP 401/403, 404, 500 HTML, and timeouts are never mistaken for success.
7. Never disable XML Signature or TLS checks just to "make the fault handler run."

Never write:

```java
template.setCheckConnectionForError(false);
template.setCheckConnectionForFault(false);
```

as a "default template for all partners." That snippet shows **flags you must not flip casually**. Always back deviations with dedicated integration tests.

## 15. HTTP Keep-Alive, Connection Reuse, and Stale Sockets

HTTP/1.1 supports persistent connections; a pooled HTTP client can reuse an existing socket for a new SOAP request. Between calls, however:

- The SOAP server may close idle connections after a timeout.
- Load balancers or NAT proxies may drop silent connections.
- Idle keep-alive, connection TTL, or TLS sessions may expire.
- The service may rotate IPs or backend targets.
- Unnoticed TCP resets or remote closes may occur.

```mermaid
sequenceDiagram
    participant A as SOAP client
    participant P as Pool
    participant G as Gateway
    A->>P: Lease idle connection
    P-->>A: Old socket
    Note over G: Gateway closed socket while idle
    A->>G: SOAP HTTP request
    G--xA: Connection reset / EOF
    A->>P: Discard broken socket, release lease
    Note over P: New connection opened only when needed
    A->>P: Retry if policy permits
    P-->>A: Fresh socket
```

Errors like "connection reset," "unexpected EOF," or `NoHttpResponseException` **can** stem from stale pooled connections, yet never diagnose from the exception string alone: remote crashes, proxies, network drops, or TLS failures look similar.

### Ways to Reduce Stale Reuse

- Tune connection TTL and idle eviction below server/proxy idle timeouts.
- Enable validate-after-inactivity where supported by your HTTP client/manager.
- Avoid infinite keep-alive when load balancers reap idle sockets quickly.
- Track reset/EOF rates, connection create/close counts, and retry rates.
- Retry **only** when the operation is idempotent or the server deduplicates safely.
- Never pin one connection "forever" trying to dodge handshakes.

### Why Not Send `Connection: close` on Every Request?

Doing so avoids some stale-socket errors at the cost of constant TCP/TLS handshakes, higher latency, higher CPU, and ephemeral port exhaustion under load. Use it only as a **temporary diagnostic measure** or if mandated by partner policy; the lasting solution is proper pool/idle validation settings.

## 16. Pool Sizing Must Be Grounded in Measurements and Partner Limits

A rough estimate using throughput and concurrency:

```text
Concurrent in-flight SOAP calls
    ≈ request rate (calls/sec) × average response time (sec)
```

For instance, 40 SOAP calls/second at 0.25 seconds mean response time gives ~10 average in-flight calls. Yet **never** pick `maxPerRoute=10` straight away: account for P95/P99 tail latency, bursts, timeouts, headroom, and partner quotas.

| Metric | Meaning |
|---|---|
| Leased connections | Connections currently in use by requests |
| Available/idle | Connections eligible for reuse |
| Pending lease requests | Threads/calls waiting for a connection |
| Pool max | Configured ceiling |
| Connection creation rate | New sockets opened instead of reused |
| Stale/reset/EOF rate | Indicator of network drops or mismatched idle timeouts |
| SOAP call duration P50/P95/P99 | End-to-end latency |
| Lease wait duration | Separates slow remotes from undersized pools |
| Fault rate by category | Separates business Faults, validation, security, and transport |

**Example reading stats from Apache HttpClient 5's pool manager** (when the app manages the bean):

```java
import org.apache.hc.core5.pool.PoolStats;

PoolStats stats = poolManager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

`poolManager` is an injected application bean. This snippet illustrates pool-stats APIs, not a complete metrics exporter. For per-route metrics, use the corresponding route-stats API while bounding endpoint label cardinality.

### Two Distinct Phenomena to Separate

**Undersized pool without leaks:** `leased` hits max, `pending` climbs during remote P99 spikes, and both recover once responses finish. Fixes include controlled pool sizing, tighter timeouts, faster remotes, or throttling concurrency.

**Connection leaks or held streams:** `leased`/`pending` climb and never recover even after traffic stops, indicating responses or streams went unclosed along a code path—especially in custom HTTP clients outside `WebServiceTemplate`. Audit lifecycles and test faults/timeouts rather than raising `max` to hide the leak.

## 17. Retries, Idempotency, and Indeterminate Outcomes

When a SOAP client times out, at least three things could have happened:

1. The request **never reached the server**.
2. The request reached the server, which **did not commit** business state.
3. The server **committed**, yet the response dropped or the client timed out reading it.

The client **cannot tell from a read timeout alone** which occurred. Retries must align with operation semantics.

### Retry Decision Matrix

| Operation / failure | Eligible to retry? | Conditions |
|---|---|---|
| `GetOrderStatus` read query, transient network error | Yes | No side effects; bounded attempts; backoff/jitter |
| `CreateOrder` on read timeout | Only with guarantees | Reuse idempotency key; atomic server dedup; reconciliation |
| `CancelOrder` on timeout | Contract-dependent | Idempotent state transition or dedup key |
| SOAP Fault `OrderNotFoundFault` | Usually no | Retry only if domain state can change and policy permits |
| SOAP Fault `env:Sender` from invalid XSD | No | Fix request/contract first |
| SOAP Fault `env:Receiver` from transient error | Consider conditionally | Match fault code, retryability, and idempotency |
| HTTP 401/403 | Never retry blindly | Fix credentials/auth; use reliable token refresh |
| HTTP 429/503 with retry guidance | Yes | Honor retry policy, rate limits, and idempotency |
| Invalid TLS certificate | No | Fix trust/cert/hostname; never disable verification |
| Connection reset during send | Not by default | Do not assume server never saw it; check request semantics |

### Idempotency Keys Must Belong to the Contract

For mutating operations, include a `requestId`/`idempotencyKey` in the SOAP Body or Header published in XSD/WSDL/policy:

```xml
<ord:CreateOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:requestId>REQ-2026-0007</ord:requestId>
    <ord:customerId>CUS-100</ord:customerId>
</ord:CreateOrderRequest>
```

The server must enforce **atomic deduplication** keyed appropriately—typically scoped by tenant namespace with database constraints/transactions. Checking `if (!exists(key)) insert(...)` without DB-level synchronization allows duplicates under concurrent retries or multiple replicas.

Retries should:

1. Reuse the same idempotency key for **one logical operation**.
2. Enforce upper bounds on attempts, total deadline, and exponential backoff with jitter.
3. Never retry confirmed schema or permission errors.
4. Respect partner quotas, circuit breakers, and rate limits.
5. Support **status query or reconciliation** when outcomes are unknown.
6. Log events safely with correlation ID, attempt number, and error category—never raw SOAP requests.

**Never implement retries inside `WebServiceMessageExtractor`.** An extractor only reads the single response owned by that call; retry orchestration lives in the outer service client.

## 18. The Server Must Release Resources Properly Too

On a Spring-WS server, `MessageDispatcherServlet` and the servlet container own the HTTP lifecycle; endpoints focus on SOAP payloads. A stateless `@Endpoint` must never manage HTTP sockets directly or store servlet streams in instance fields.

Example:

```java
@Endpoint
public final class OrderEndpoint {

    private static final String NS =
        "urn:example:orders:v1";

    private final OrderQueryService service;

    public OrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        return service.getStatus(request.getOrderId());
    }
}
```

This is an endpoint skeleton; service, generated JAXB types, and imports are project-supplied. Never store:

```java
private InputStream currentRequestBody;
private OutputStream currentResponseStream;
private SoapMessage lastResponse;
```

on a singleton endpoint to "save memory." Those are per-request state, causing race conditions and leaking resources past request lifetime.

### Server-Side Error Responses

When a business service throws `OrderNotFoundException`, an `EndpointExceptionResolver` generates a SOAP Fault. When XSD validation fails, `PayloadValidatingInterceptor` can reject before the endpoint method runs. TLS/HTTP authentication errors stop before the servlet and **emit no SOAP Fault**.

Ensure:

- SOAP Faults match the contract version and declared parts.
- Interceptors never swallow or drain response bodies while logging errors.
- No second response is written after the servlet container commits the HTTP response.
- Endpoints never open DB cursors/streams and return lazy objects read by the SOAP marshaller after transactions/resources close.
- Code never closes the servlet response stream before the message factory finishes serializing.
- Custom exception handlers never swallow errors leaving HTTP status and SOAP Body in conflict.

## 19. Errors Mid-Write or Mid-Read: Handling Partial Output

A tricky case occurs when a server or proxy **sends HTTP headers** and drops the connection mid-XML:

```text
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<soap:Envelope ...>
  <soap:Body>
    <ord:GetOrderStatusResponse>
      <ord:requestId>REQ-2026-0007</ord:requestId>
      <!-- connection dropped here -->
```

Even with status 200, the Body is **not well-formed** and holds no valid SOAP result. The client must:

- Report a **transport/read/XML parse failure**, never returning partial data as success.
- Release the connection/lease; a socket with a truncated response must not be casually reused.
- Record the error category and correlation ID without logging raw payloads containing PII.
- For mutating operations, treat the outcome as **unknown**, using reconciliation/idempotency on retry.
- Verify response `Content-Length`/`Transfer-Encoding`, timeouts, and proxy behavior via integration tests.

The reverse bug: HTTP 500 arrives with gateway HTML and a client blindly casts to `SoapMessage`. Handle at transport/error-classification layers instead of ignoring parse exceptions or mistaking them for business Faults.

### When a Connection Errors, Never "Return It as a Good Socket"

Modern connection managers flag I/O/TLS failures to discard broken connections. Never hold raw sockets manually or push them back into pools arbitrarily. Releasing the lease is mandatory; **reusing the physical connection happens only when the HTTP stack confirms it is safe**.

## 20. MTOM, Large Attachments, and Lease Hold Duration

SOAP with MTOM/XOP can return huge PDF/XML/binary attachments. Reading a 500 MB attachment inside `WebServiceMessageExtractor` holds the lease for a long time, yet passing an attachment stream out of the extractor breaks lifecycle safety.

Two options:

| Data | Handling | Conditions |
|---|---|---|
| Small payload | JAXB unmarshal/DTO inside extractor | Validate XSD/QName and size |
| Small attachment | Bounded copy into `byte[]` | Ensure sensitive data stays within policy |
| Large attachment | Stream directly into safe storage/file inside extractor | Enforce max size, checksums, disk quotas, cleanup |
| Background processing needed | Save snapshot/completed file inside extractor | Worker receives ID/path only, never the response stream |
| Unknown content length | Count actual bytes while copying; abort over cap | Never trust `Content-Length` blindly |

Large-file flow diagram:

```mermaid
sequenceDiagram
    participant T as WebServiceTemplate
    participant E as Extractor
    participant F as Application storage
    participant B as Business worker
    T->>E: WebServiceMessage + attachment stream
    E->>F: Stream copy with size cap and checksum
    F-->>E: Storage ID once copy completes
    E-->>T: DetachedAttachment(storageId, size)
    Note over T: Clean up response, release lease
    T-->>B: DetachedAttachment
    B->>F: Read content by storage ID
```

**Never** place a response-backed `Source`/`DataHandler`/stream onto a queue for a worker to read later. For application-owned temp files, enforce TTLs, error cleanup, and encryption at rest.

## 21. How TLS/mTLS, Proxies, and WS-Security Affect Pooling

A connection pool reuses **sockets/TLS connections** for eligible routes. It must never turn an authenticated connection to Server A into a shortcut to Server B or bypass hostname verification when contacting partners.

Verify independently:

- **Truststore:** which CAs/certificates are trusted; manage rotation and expiry.
- **Hostname verification:** URL host matches the certificate per TLS rules; never disable over handshake errors.
- **mTLS client certificate:** keystore/key alias matches policy; rotation does not leave old pooled connections holding stale identity forever.
- **Proxies:** TLS tunneling, routing, HTTP 407, and proxy/load-balancer idle timeouts.
- **Connection TTL:** caps socket age to aid rotation and network changes; still does not guarantee instant certificate cutover while active sockets live.
- **WS-Security:** signs/verifies XML messages **per SOAP exchange**, never once for an entire pool.

### Security Config Must Never Store Per-Request Tokens on Shared Beans

Sharing a singleton `WebServiceTemplate` and HTTP pool does not permit storing:

```java
private String currentUsernameToken;
private String lastTenant;
private SoapMessage currentRequest;
```

inside a singleton interceptor. Concurrent SOAP calls will bleed A's token/tenant into B's request. Build callbacks and SOAP messages **per request**, keeping security contexts explicit, verified, and lifecycle-isolated.

SOAP Headers, `SOAPAction`, and WS-Addressing `wsa:Action` do not control TCP keep-alive. They belong to message/contract layers above the HTTP connection manager. Never inspect per-message `wsa:MessageID` to infer whether a socket was reused.

## 22. Observability: Proving Release and Reuse Without Logging Raw SOAP

To know whether pooling works effectively, combine **transport/pool metrics** with safe SOAP client events.

Sample log event:

```text
event=soap_client_completed
partner=orders
operation=GetOrderStatus
soapVersion=1.1
outcome=SOAP_FAULT
faultCategory=BUSINESS
businessErrorCode=ORDER_NOT_FOUND
attempt=1
durationMs=186
correlationId=corr-903
```

This is a suggested format, not default framework output. Never log raw `faultstring`, full `soap:Envelope`, tokens, private keys, certificates, customer PII, or XML Bodies without explicit policy approval.

### Metric Pairs to Watch Together

| SOAP layer | HTTP/pool layer | Interpretation |
|---|---|---|
| Rising P99 latency | Rising pending leases, max leased | Pool lacks capacity or slow remote pins leases |
| Rising SOAP Faults | Healthy pool | Business/schema/security issue, not connectivity |
| Rising transport errors | Rising connection resets | Suspect network, stale pool, or proxy |
| Rising client timeouts | Leases held long | Slow remote, read timeout, or deadline breach |
| Dropping throughput | Rising connection creation | Poor reuse / TLS handshake overhead |
| Rising 401/403 | TLS connections stable | HTTP auth/authorization failure, not a pool leak |
| Rising 500 HTML | SOAP Fault count flat | Gateway/proxy/app failing outside SOAP |
| Fails only under concurrency | Abnormal pending/leased | Audit pool sizing, thread safety, stream ownership |

**Pool numbers** alone never reveal which SOAP requests committed. Business reconciliation requires domain-level transaction IDs and idempotency keys.

## 23. Testing SOAP Clients with `MockWebServiceServer`

`MockWebServiceServer` verifies `WebServiceTemplate` SOAP payloads and Fault handling in fast unit/integration tests with no real HTTP server. It **does not prove** keep-alive or pooling because transport is mocked.

Example test for a success response:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.Test;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;

class OrdersClientTest {

    @Test
    void readsResponseByContract() {
        MockWebServiceServer mock =
            MockWebServiceServer.createServer(webServiceTemplate);

        StringSource request = new StringSource("""
            <ord:GetOrderStatusRequest xmlns:ord="urn:example:orders:v1">
                <ord:requestId>REQ-101</ord:requestId>
                <ord:orderId>ORD-200</ord:orderId>
            </ord:GetOrderStatusRequest>
            """);

        StringSource response = new StringSource("""
            <x:GetOrderStatusResponse xmlns:x="urn:example:orders:v1">
                <x:requestId>REQ-101</x:requestId>
                <x:orderId>ORD-200</x:orderId>
                <x:status>SHIPPED</x:status>
            </x:GetOrderStatusResponse>
            """);

        mock.expect(payload(request))
            .andRespond(withPayload(response));

        OrderResult result = client.getStatus("REQ-101", "ORD-200");

        assertEquals("REQ-101", result.requestId());
        assertEquals("ORD-200", result.orderId());
        assertEquals("SHIPPED", result.status());
        mock.verify();
    }
}
```

This is a **core test snippet** requiring `webServiceTemplate`, `client`, `OrderResult`, and JAXB classes wired in test fixtures; it is not a standalone class. Using prefix `x` instead of `ord` in the response preserves identical QNames, so the result matches cleanly.

### Testing Faults and Error Behavior

Mock a SOAP Fault for `ORD-404` and assert the client maps it as a business error instead of an "empty response." Still, testing **HTTP 500 with a SOAP Fault** versus gateway HTML requires real HTTP integration tests; message-only mocks cannot accurately reproduce transport headers, statuses, streams, and cleanup.

Unit tests should confirm:

1. Callbacks marshal the right XSD root QName and `SOAPAction`.
2. Responses unmarshal completely without leaking `Source` outside.
3. SOAP Faults with typed `detail` map cleanly per contract.
4. Responses with mismatched namespaces/versions fail as contract errors.
5. Sensitive data is never logged raw.
6. Idempotency keys stay identical across retries of one logical operation.
7. Concurrent calls never mutate shared fields.

## 24. Real Integration Tests: Measuring Pooling and Cleanup

A real HTTP test suite runs against a controllable test SOAP server governing status codes, bodies, delays, and socket closures. Never use production certificates; use controlled test truststores and keystores.

### Recommended Test Matrix

| ID | Scenario | Outcome to assert |
|---|---|---|
| C01 | 100 sequential valid SOAP 1.1 requests | Right responses; pool reuses when server permits; sockets stay bounded |
| C02 | 30 concurrent requests, per-route max 10 | `leased <= max`; `pending` behaves cleanly; zero leaks |
| C03 | SOAP 1.1 HTTP 500 carrying `soap:Fault` | Client receives SOAP Fault, not HTML transport error |
| C04 | HTTP 500 carrying HTML error page | Transport/invalid response; never unmarshalled into JAXB DTO |
| C05 | HTTP 401/403 | Proper auth failure; never retries indefinitely |
| C06 | SOAP 1.2 Fault per binding | Code/Reason/Detail handled cleanly if client supports 1.2 |
| C07 | Server closes socket after response | Pool discards or reconnects safely |
| C08 | Gateway closes idle socket | Client handles reset/stale and retries only per policy |
| C09 | Connect timeout | Fails within bounds; never hangs |
| C10 | Pool lease timeout | Pending call fails on schedule; never blocks threads forever |
| C11 | Read timeout mid-body | Reports I/O/XML error; releases/discards connection |
| C12 | Client extractor throws exception | Template cleans up; pool never locks up |
| C13 | Server sends huge response | Size/timeout/heap caps hold; no raw body logging |
| C14 | MTOM attachment truncated mid-stream | Temp files deleted; never reports completion |
| C15 | Untrusted TLS certificate | Handshake fails; verification never disabled |
| C16 | Invalid mTLS client cert | Auth fails; no fake SOAP success |
| C17 | Invalid WS-Security Signature | Rejected before trusting business data |
| C18 | Timeout after server commits `CreateOrder` | Retries create no duplicates when deduped |
| C19 | Multi-replica client deployment | Each process pools independently; partner quota respected across fleet |
| C20 | Graceful shutdown | No dangling pooled sockets/threads; in-flight calls obey shutdown policy |

### Specific Criteria for C12

To prove "extractor throws" still releases the lease:

1. Configure a test HTTP client/pool with a tiny cap (e.g., max 2 connections) in the **test environment**.
2. Send several HTTP-valid SOAP responses where the extractor intentionally throws an exception.
3. After each exception, inspect `leased`/`available`/`pending` metrics.
4. Send a fresh successful request and assert it does not hit connection-request timeout.
5. Once traffic stops, assert `leased` drops back to baseline (usually 0).
6. Verify the pool holds onto no raw streams or stale attachments.
7. Never equate "no JVM `OutOfMemoryError`" with "reuse works."

### Specific Criteria for C03/C04

C03 and C04 share HTTP 500 yet **differ in Body**. Tests must verify:

- C03: message is a version-valid SOAP Envelope with Fault; Fault resolver extracts code/detail cleanly.
- C04: body is HTML or plain text; client refuses to force-map to a Java response and classifies as transport/invalid SOAP response.
- Both **release the connection lease** or discard non-reusable sockets.
- Never flip `checkConnectionForError`/`checkConnectionForFault` just to make one case pass while breaking the other.

## 25. Diagnosing Pool Exhaustion and Unstable Connections

| Symptom | Common cause | Remediation direction |
|---|---|---|
| "Connection request timeout" | Pool out of available slots, high leased, or leak | Measure leased/pending, latency, and response cleanup |
| "Read timed out" | Slow server, large body, network/proxy stall | Check response timeout, deadline, remote P99 |
| "Connection reset" after idle | Stale socket, LB idle timeout | Tune TTL/idle eviction/validation; verify retry rules |
| "Stream closed" after `sendAndReceive` | Returned `Source`/attachment stream from extractor | Read/copy inside extractor; return detached DTO |
| SOAP Fault mistaken for transport error | Unexpected HTTP/SOAP binding or Fault resolver | Inspect response status, Envelope, and policy |
| HTTP 500 HTML treated as JAXB error | Client tries parsing every 500 as SOAP | Classify transport/error responses separately |
| Low reuse, frequent TLS handshakes | Pooling bypassed, keep-alive off, tiny idle TTL | Check HTTP sender, proxy, metrics |
| Still timing out at 100 connections | High pending, slow remote, or low partner quota | Lower concurrency / circuit-break / optimize remote |
| Fails under multithreading | Mutable callback/extractor or shared JAXB object | Keep request state in local variables |
| 401/403 after certificate rotation | Stale credentials, mTLS/truststore policy mismatch | Audit cert rollout, pool TTL/rotation |
| Server finished yet client timed out | Lost response or tight read deadline | Query status / idempotency; never retry blindly |
| Body truncated despite status 200 | Proxy/server closed stream mid-response | Discard partial data; drop broken socket |
| Request never hits SOAP interceptor | Blocked earlier by TLS/HTTP/parser/mapping | Inspect transport/gateway layer |
| Heap spikes on large responses | Heavy JAXB materialization, XML/MTOM copies | Bound streaming/size; never log raw payloads |
| Shutdown hangs | Live HTTP client/pool threads, in-flight calls | Bean `destroyMethod="close"`, graceful shutdown |

### Step-by-Step Incident Investigation Checklist

1. Identify the **SOAP operation and partner URI** rather than guessing from an error string.
2. Separate **HTTP status**, **SOAP Fault**, **I/O exception**, and **business outcome**.
3. Check pool **`leased`/`available`/`pending`/`max`** metrics for the exact route.
4. Classify timeouts into **lease**, **connect**, **read**, or **business deadline**.
5. When XML is present, check SOAP version and Body/Fault detail **QName/XSD**.
6. If errors follow idle gaps, compare proxy and server idle/TTL/keep-alive windows.
7. If errors occur under concurrency, hunt for shared mutable fields, streams, or caches on clients/interceptors.
8. If extractors fail, verify no `Source`/`InputStream` escaped the extractor.
9. For security errors, check TLS/mTLS and WS-Security per policy; never disable verification.
10. Run C03/C04/C12 and retry/idempotency tests before shipping production fixes.
11. Adjust pool sizes or status flags only with evidence; monitor closely afterward.
12. Close incidents with a **root cause** and regression test, never just "restarting fixed it."

## 26. Hands-On Exercise: Designing a Load- and Fault-Resilient SOAP Client

**Context:** A system calls `GetOrderStatus` via SOAP 30 times/second, typically replying under 300 ms with P99 up to 3 seconds; proxies occasionally close idle sockets. Another operation, `CreateOrder`, is side-effecting and supports `requestId` as an idempotency key. The system mandates TLS/mTLS, WS-Security Signature verification on responses, and zero raw SOAP Body logging.

### Tasks

1. Inspect WSDL/XSD and document input/output/Fault QNames for each operation.
2. Configure `WebServiceTemplate` with `Jaxb2Marshaller` and an appropriate message sender.
3. Configure a shared connection pool capping `maxTotal` and `maxPerRoute` within partner quotas.
4. Set distinct connection-request, connect, and response/read timeouts plus a business deadline.
5. Design lifecycles: per-call cleanup via template, pool shutdown on context close.
6. Write `WebServiceMessageExtractor<OrderStatusResult>` returning only detached DTOs.
7. When XML carries an attachment, stream with bounds into safe storage inside the extractor.
8. Separate SOAP Faults from HTTP 500 HTML and TLS/I/O exceptions.
9. For `GetOrderStatus`, configure budgeted retries with backoff and jitter.
10. For `CreateOrder`, keep a stable idempotency key across retries, enforce atomic server dedup, and support status lookup.
11. Test pooled reuse over real HTTP when the server permits keep-alive.
12. Test server-closed idle sockets, truncated responses, extractor exceptions, and 401/403 responses.
13. Test SOAP 1.1 and 1.2 separately if the contract supports both.
14. Test mTLS/truststores and WS-Security signatures using test-only certificates and keys.
15. Emit pool metrics, Fault categories, latency, and retry counts without logging raw payloads.
16. Verify shutdown cleanly closes the HTTP client/pool after in-flight calls complete within policy bounds.

### Self-Check Questions

1. Why can calling `close()` on an HTTP exchange actually **help** connection reuse?
2. What is the difference between releasing a lease and closing a physical TCP/TLS socket?
3. When `WebServiceTemplate` is used properly, does application code need to call `WebServiceConnection.close()` after every request?
4. Why can an HTTP 500 response be a valid SOAP Fault in SOAP 1.1?
5. If HTTP 500 returns proxy HTML, should you try unmarshalling it as `GetOrderStatusResponse`?
6. Why can returning a `StreamSource` out of an extractor pass unit tests yet fail in production?
7. Which three timeouts must be configured separately on a pooled HTTP client?
8. Why can pool exhaustion be caused by remote P99 latency rather than a leak?
9. If a gateway closes idle sockets, how do you improve reuse without forcing `Connection: close` on every request?
10. Does a read timeout after `CreateOrder` prove the server never committed?
11. Should you retry every `soap:Client`/`env:Sender` SOAP Fault?
12. Why does TLS connection reuse not replace per-message WS-Security Signatures?
13. Should you store `currentTenant` inside a singleton client interceptor?
14. Why does a mocked SOAP server fail to prove pool reuse?
15. When an extractor throws an exception, which metric reveals whether the lease stayed pinned?
16. Do server `@PayloadRoot` and HTTP `SOAPAction` control how the pool opens or closes connections?

### Reference Answers

1. Closing/consuming the response cleanly returns the lease so the pool can reclaim usable connections.
2. A lease is per-exchange usage permission; the physical socket stays idle for reuse or is discarded afterward.
3. No; the template owns per-call cleanup.
4. SOAP 1.1's HTTP binding uses HTTP 500 to deliver Faults.
5. No; classify it as a transport/invalid SOAP response error.
6. Mocks/buffered DOMs have different lifetimes than real streaming connections.
7. Lease timeout, connect timeout, and response/read timeout—plus an overall business deadline.
8. Slow calls legitimately hold leases until completion or timeout.
9. Tune TTL, idle eviction, and validation below the load balancer's timeout and monitor resets.
10. No; the server may have committed while the response dropped.
11. No; input/schema/permission errors usually require fixing data or access rights.
12. TLS secures the channel; message signatures and signed parts are verified per SOAP message per policy.
13. No; per-request state will collide across concurrent threads.
14. Mocks bypass real HTTP pools and sockets.
15. `leased` drops back after failure, `pending` does not grow unboundedly, and the next request acquires a connection cleanly.
16. No; routing/message semantics are separate from the connection manager.

## 27. Pre-Production Checklist for SOAP Clients

- [ ] **XSD/WSDL** explicitly versioned; response and Fault detail QNames covered by compatibility tests.
- [ ] SOAP version, HTTP `Content-Type`, and `SOAPAction`/action match the partner binding.
- [ ] `WebServiceTemplate`/sender configured once; never mutated across concurrent requests.
- [ ] Connection pool sets `maxTotal` and `maxPerRoute` within partner quotas.
- [ ] Connection-request, connect, and response/read timeouts all explicitly configured.
- [ ] Business deadlines, rate limits, and backpressure protect against slow remotes.
- [ ] HTTP client/pool closed on application lifecycle shutdown, never per call.
- [ ] Callbacks/extractors never leak `Source`, `WebServiceMessage`, or response streams outside.
- [ ] Large responses/attachments enforce size caps, storage quotas, checksums, and error cleanup.
- [ ] SOAP Faults, HTTP transport errors, TLS failures, and contract mismatches classified distinctly.
- [ ] Retries never applied blanket-wide; mutating operations enforce idempotency/reconciliation.
- [ ] TLS hostname verification, truststores, and mTLS tested; key rotation planned.
- [ ] WS-Security tokens, timestamps, signatures, and signed parts verified per policy.
- [ ] XML parsers/transformers hardened and XSD validation independent of arbitrary sender schemas.
- [ ] Logs capture safe metadata only; raw XML with PII/tokens never logged.
- [ ] Pool (`leased`/`pending`/`available`), SOAP Fault, and P95/P99 latency metrics have dashboards/alerts.
- [ ] Integration tests cover HTTP 500 SOAP Fault vs. HTML, timeouts, truncated bodies, and stale sockets.
- [ ] Graceful shutdown, multithreading, and multi-replica behavior verified.

## 28. Summary

**Releasing a connection does not conflict with reusing a connection.** In Spring-WS, `WebServiceTemplate` manages a SOAP send–receive exchange and completes cleanup whether the call succeeds or throws. With a connection pool, returning the lease promptly gives the HTTP stack the **opportunity** to retain and reuse safe TCP/TLS sockets; when errors or stale sockets occur, discarding them is the right behavior.

SOAP clients must handle failures across layers: **HTTP transport**, **SOAP version/Fault**, **XSD/WSDL contract**, **JAXB/OXM**, **TLS/WS-Security**, and **business outcome**. An HTTP 500 can hold a valid SOAP Fault; an HTTP 200 can carry broken XML; a read timeout never proves the server did not commit. Therefore, never retry blindly, never leak streams past extractor scope, and never disable security or error checks to hide symptoms.

By combining **bounded pooling**, **explicit timeouts, leases, and cleanup**, **contract-accurate Fault handling**, **idempotency**, **stateless SOAP clients**, and **real HTTP/TLS integration tests**, Spring Web Services integrations handle high concurrency, reclaim resources reliably, and recover safely across enterprise boundaries.
