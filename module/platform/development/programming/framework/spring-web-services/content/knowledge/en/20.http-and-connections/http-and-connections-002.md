# HttpUrlConnectionMessageSender for Basic HTTP Exchanges

## 1. The Problem: A SOAP Client Needs Reliable HTTP Send and Receive

A Java application uses **Spring Web Services (Spring-WS)** to call an ERP system's SOAP API. The team already has the XSD/WSDL, JAXB classes generated from the schema, a `WebServiceTemplate`, and a `getOrder(...)` method. Yet in a real environment, the request must travel over HTTP or HTTPS: establishing a connection, setting headers, transmitting the SOAP Envelope, waiting for a response, and handling errors.

Common issues show up right at this layer:

- The client connects on a developer machine but times out in staging.
- The partner returns `415 Unsupported Media Type` when the SOAP version and HTTP `Content-Type` do not match.
- HTTPS handshake fails because of a truststore or client certificate issue.
- An HTTP 500 containing a SOAP Fault is mistaken for a pure network error.
- Many synchronous calls wait too long and exhaust application threads.
- The team wants connection pooling, but the basic sender lacks pool controls like Apache HttpClient.

Spring-WS's **`HttpUrlConnectionMessageSender`** is a simple option for SOAP over HTTP(S) built on JDK's **`java.net.HttpURLConnection`**. It is a **transport adapter**, not a message factory, marshaller, or SOAP endpoint.

In the **SPRING_WEB_SERVICES** module, this lesson belongs to the **HTTP and Connections** chapter and focuses directly on **`HttpUrlConnectionMessageSender` for basic HTTP exchanges**. This bridges contract-first SOAP implementation (XSD/WSDL, JAXB, endpoints, clients) with production requirements such as SOAP Faults, interceptors, XML security, WS-Security, certificates, timeouts, and compatibility testing.

**Learning outcome:** after this lesson, you can explain the sender's lifecycle, configure it on `WebServiceTemplate`, set connect/read timeouts, understand HTTPS/mTLS boundaries, distinguish transport errors from SOAP Faults, decide when a pooled client is needed, and test the transport path beyond mocks.

## 2. Where Does `HttpUrlConnectionMessageSender` Sit?

A Spring-WS SOAP client typically consists of these layers:

```mermaid
flowchart TD
    A["Application calls OrderSoapGateway"] --> B["WebServiceTemplate"]
    B --> C["Jaxb2Marshaller: Java ↔ XML payload"]
    B --> D["SaajSoapMessageFactory: SOAP Envelope"]
    B --> E["ClientInterceptor / callback"]
    B --> F["HttpUrlConnectionMessageSender"]
    F --> G["JDK HttpURLConnection / HttpsURLConnection"]
    G --> H["HTTP(S) / proxy / network"]
    H --> I["Partner SOAP endpoint"]
```

**Responsibilities of each component:**

| Component | Primary responsibility | Does not handle |
|---|---|---|
| `WebServiceTemplate` | Coordinates a synchronous SOAP send/receive exchange | Does not define XML schemas |
| `Jaxb2Marshaller` | Marshals/unmarshals JAXB payloads | Does not open TCP connections |
| `SaajSoapMessageFactory` | Creates/reads SOAP Envelope/Header/Body | Does not decide TLS trust |
| `SoapActionCallback` | Sets the SOAP action for a request | Does not change the WSDL binding |
| `ClientInterceptor` | Processes messages before/after the call, security, audit | Does not replace the sender |
| **`HttpUrlConnectionMessageSender`** | Creates HTTP(S) connections using JDK APIs and basic transport config | Does not manage a pool like a dedicated HTTP client |
| `HttpURLConnection` | Executes HTTP communication via JDK handler | Does not understand Java JAXB/domain types |
| `HttpsURLConnection` | HTTPS variant with TLS/SSL | Does not automatically apply WS-Security XML Signature |

Package to import:

```java
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;
```

This class is an implementation of **`WebServiceMessageSender`**, attached to `WebServiceTemplate` via `setMessageSender(...)`. That lets the application swap transports without modifying every SOAP call site.

### 2.1. Distinguishing Three Often-Confused Concepts

A **SOAP message factory** such as `SaajSoapMessageFactory` creates SOAP messages and understands version 1.1/1.2. A **message sender** such as `HttpUrlConnectionMessageSender` carries the message over HTTP(S). A **marshaller** such as `Jaxb2Marshaller` converts application data into an XML payload.

If the partner or runtime reports `No SAAJ provider`, check the message factory and SAAJ dependencies first. If you get `SSLHandshakeException`, check the sender/JDK TLS layer. If JAXB reports the wrong namespace, check the XSD/generated bindings. Do not fix the wrong layer.

## 3. Underlying Architecture: JDK's `HttpURLConnection`

`HttpUrlConnectionMessageSender` uses the JDK's HTTP handler through `HttpURLConnection`. URLs with the `https` scheme use the HTTPS implementation (`HttpsURLConnection`), whereas `http` has no TLS.

Conceptually, each exchange needs to:

1. Receive the target URI from `WebServiceTemplate`.
2. Open an HTTP connection object through the JDK.
3. Configure send/receive properties, HTTP method, and timeouts.
4. Let Spring-WS write the SOAP request message to the output stream.
5. Receive the HTTP status/headers and response stream.
6. Let Spring-WS parse the SOAP response or raise a transport error.
7. Close resources once the exchange finishes.

This **does not mean every call definitely opens a brand-new TCP socket**. The JDK may reuse HTTP keep-alive connections at the implementation level depending on the server, proxy, stream state, and environment. However, this sender **does not provide dedicated pool controls** such as max connections per route, leased connection metrics, or pool acquisition timeouts.

### 3.1. Basic API and Limitations

```java
HttpUrlConnectionMessageSender sender =
        new HttpUrlConnectionMessageSender();

sender.setConnectionTimeout(3_000);
sender.setReadTimeout(10_000);
```

The example above uses the setter API taking **integer milliseconds** found in common Spring-WS versions. Check the Javadoc of your pinned version: parameter types and timeout configuration options may be extended across library releases.

Do not confuse:

- `setConnectionTimeout(3000)` does **not** mean 3000 seconds.
- `setReadTimeout(10000)` does **not** set the total duration of the entire business operation.
- These two timeouts do **not** configure an HTTP connection pool.
- The sender does not install retries, a circuit breaker, or idempotency on its own.

### 3.2. When Is This Option Sufficient?

It is usually appropriate when the client:

- Calls one or a few SOAP endpoints over HTTP(S) under moderate load.
- Wants to rely on JDK APIs with no extra HTTP client dependencies.
- Needs basic connect and read timeouts.
- Has an appropriate TLS setup in the JVM or verified HTTPS configuration.
- Does not require advanced connection pooling, complex HTTP authentication, or enterprise proxy controls.

If you have hundreds or thousands of concurrent requests, require pooling with operational metrics, complex authentication schemes, or multi-rule enterprise proxies, **evaluate an HTTP message sender backed by a dedicated HTTP client library** compatible with your Spring-WS version. Decide based on benchmarks and requirements rather than guessing which sender name sounds "stronger".

## 4. How Does a Synchronous SOAP Call Flow Through the Sender?

Suppose the application calls:

```java
Object raw = template.marshalSendAndReceive(
        request,
        new SoapActionCallback("urn:example:orders:GetOrder"));
```

Conceptual sequence:

```mermaid
sequenceDiagram
    participant A as Application / gateway
    participant T as WebServiceTemplate
    participant J as JAXB + SAAJ
    participant I as ClientInterceptor
    participant H as HttpUrlConnectionMessageSender
    participant C as JDK HttpURLConnection
    participant P as Partner SOAP endpoint
    A->>T: marshalSendAndReceive(request)
    T->>J: Create SOAP message and marshal payload
    J-->>T: SOAP request
    T->>T: WebServiceMessageCallback (SOAPAction/Header)
    T->>I: handleRequest
    T->>H: URI + WebServiceMessage
    H->>C: Open/activate HTTP(S) connection
    C->>P: HTTP POST + SOAP Envelope
    P-->>C: HTTP status + SOAP response/Fault
    C-->>H: response headers/body
    H-->>T: WebServiceMessage response
    alt Normal SOAP response
        T->>I: handleResponse
        T->>J: Unmarshal XML
        T-->>A: JAXB result
    else SOAP Fault
        T->>I: handleFault
        T-->>A: Fault resolver / exception
    else No SOAP message received
        T-->>A: Transport/IO exception
    end
```

This is a **responsibility diagram**, not a line-by-line trace of a specific framework version's internals. A connection object may be created before the request is marshalled depending on the implementation branch; the HTTP sender owns data exchange while the template decides the unmarshalling/Fault path.

### 4.1. Errors Can Occur Before or After Server Processing

| Stage | Error example | Consequence |
|---|---|---|
| Before connecting | Invalid URI, DNS resolution failure | Server almost certainly did not receive the request |
| TCP/TLS setup | Connection refused, TLS handshake failed | SOAP Body was likely not sent |
| Sending request | Broken pipe, gateway reset, socket error | Hard to know how many bytes reached the server |
| Waiting for response | Read timeout | Server **may already have processed** the command |
| Reading response | EOF/truncated response | Side effects may already have occurred |
| Parsing SOAP | Wrong Envelope version, invalid XML | Transport succeeded, but SOAP layer failed |
| Unmarshalling JAXB | Wrong QName or data type | SOAP protocol may be valid, but payload contract failed |

Therefore, **you cannot conclude "timeout = business action did not happen."** This is critical when deciding whether to retry an order-creation or payment operation.

## 5. Contract-First: XSD/WSDL Still Dictates the Wire Request

The sender does not know what `GetOrderRequest` is. The XSD dictates the payload, and the WSDL dictates the SOAP operation/binding. Suppose:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           xmlns:tns="urn:example:orders:v1"
           elementFormDefault="qualified">
  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

A WSDL 1.1 SOAP binding might specify:

```xml
<!-- Illustrative binding section, not a complete WSDL. -->
<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap:operation soapAction="urn:example:orders:GetOrder"/>
    <wsdl:input><soap:body use="literal"/></wsdl:input>
    <wsdl:output><soap:body use="literal"/></wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

Assume `xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"`, `xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"`, and `tns` is the WSDL namespace. The sender only handles HTTP(S) delivery; the **JAXB marshaller and message factory** ensure the SOAP XML matches the binding, while the callback sets the action.

### 5.1. A SOAP 1.1 HTTP POST

```http
POST /soap/orders HTTP/1.1
Host: erp.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

With SOAP 1.1 over HTTP, `Content-Type` is typically `text/xml`, and `SOAPAction` follows the WSDL binding. HTTP `Content-Type` is distinct from SOAP Headers. XML prefixes `soap` or `ord` may differ while keeping equivalent QNames.

If the server returns `415` because `application/json` or the wrong SOAP version was sent, **do not start by overriding the sender class to hardcode `Content-Type`**. Check `SaajSoapMessageFactory` and the WSDL binding; the sender transmits the message with the media type prepared by the SOAP stack.

### 5.2. SOAP 1.2

| Detail | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common media type | `text/xml` | `application/soap+xml` |
| Action over HTTP | `SOAPAction` header | `action` parameter on media type per binding |
| Fault | `faultcode`/`faultstring` | `Code`/`Reason` |

The JDK sender can carry SOAP 1.2 over HTTP(S) when the **message factory** builds an appropriate SOAP 1.2 message. For example:

```java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_12);
```

This is factory configuration, not `HttpUrlConnectionMessageSender` configuration. Switching SOAP versions must stay aligned across WSDL, SOAPAction/action, client, response/Faults, and schema tests.

**MTOM/XOP exception:** if the body carries binary attachments, the outer HTTP `Content-Type` may be `multipart/related`; inspect the root MIME part and policy rather than hard-matching against `text/xml`/`application/soap+xml`. A sender that can transmit MIME does not guarantee all attachments stream without consuming RAM.

## 6. Configuring `HttpUrlConnectionMessageSender` in Spring Boot

### 6.1. Dependencies and Layout

In compatible Spring Boot stacks, `spring-boot-starter-web-services` typically provides Spring-WS client/server infrastructure. JAXB requires matching runtime/bindings; modern Jakarta stacks use `jakarta.xml.bind.*` rather than mixing arbitrarily with legacy `javax.xml.bind.*`.

Example structure:

```text
src/main/
  java/com/example/orders/
    integration/erp/
      ErpSoapClientConfiguration.java
      ErpOrderGateway.java
      ErpOrderMapper.java
    application/
      OrderQueryService.java
    domain/
      OrderSnapshot.java
  resources/
    contracts/orders/v1/orders.xsd
    application.yml
target/generated-sources/jaxb/
  com/example/orders/soap/generated/v1/
```

Generated JAXB classes are produced from XSD during the build; **do not edit them directly**. If the XSD changes, regenerate and run tests.

### 6.2. HTTP Sender Bean with Timeouts

```java
package com.example.orders.integration.erp;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class ErpHttpSenderConfiguration {

    @Bean(name = "erpHttpSender")
    public HttpUrlConnectionMessageSender erpHttpSender() {
        HttpUrlConnectionMessageSender sender =
                new HttpUrlConnectionMessageSender();
        sender.setConnectionTimeout(3_000); // 3 seconds
        sender.setReadTimeout(10_000);       // 10 seconds
        return sender;
    }
}
```

The goal is setting finite bounds so a request never waits indefinitely due to missing timeouts. **3 seconds and 10 seconds are illustrative values only**: tune them based on partner latency, SLOs, thread/connection counts, and retry policies. Verify the millisecond `int` API against the Spring-WS version in your build.

### 6.3. JAXB Marshaller and SOAP Message Factory Beans

```java
package com.example.orders.integration.erp;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class ErpSoapBindingConfiguration {

    @Bean(name = "erpMarshaller")
    public Jaxb2Marshaller erpMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
                "com.example.orders.soap.generated.v1");
        return marshaller;
    }

    @Bean(name = "erpSoap11Factory")
    public SaajSoapMessageFactory erpSoap11Factory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

`setContextPath(...)` must match the actual package and JAXB metadata generated from the schema. Classes may carry `@XmlRootElement` or require `ObjectFactory`/`JAXBElement` depending on the generator and XSD structure. Do not guess from class names and modify generated sources to "match an example".

Because beans are managed by Spring, the factory is initialized by the bean lifecycle. If you instantiate `SaajSoapMessageFactory` with `new` in a test outside a Spring container, perform the required API initialization (such as `afterPropertiesSet()`).

### 6.4. Attaching the Sender to `WebServiceTemplate`

```java
package com.example.orders.integration.erp;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class ErpSoapClientConfiguration {

    @Bean(name = "erpWebServiceTemplate")
    public WebServiceTemplate erpWebServiceTemplate(
            @Qualifier("erpSoap11Factory")
            SaajSoapMessageFactory messageFactory,
            @Qualifier("erpMarshaller")
            Jaxb2Marshaller marshaller,
            @Qualifier("erpHttpSender")
            HttpUrlConnectionMessageSender sender) {

        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(sender);
        template.setDefaultUri("https://erp.example.org/soap/orders");
        return template;
    }
}
```

The address `erp.example.org` is an example, not a live callable endpoint. In production, externalize URLs and timeouts to environment-specific configuration with change control.

**Crucial point:** declaring a sender bean by itself does not guarantee `WebServiceTemplate` will use it. You must wire it via `setMessageSender(...)` or equivalent configuration, and verify no other template bean is accidentally injected into the gateway.

### 6.5. Environment Configuration, Not Hardcoding

An application often defines configuration like:

```yaml
erp:
  orders:
    endpoint: https://erp.example.org/soap/orders
    connect-timeout: 3s
    read-timeout: 10s
```

These are **application-defined property names**, not built-in Spring-WS properties. With `@ConfigurationProperties`, you can bind them to `Duration` and convert to milliseconds for the sender API. Check bounds: converting a huge `Duration` to `int` can overflow, and a value under 1 millisecond can round down to 0.

In some JDK timeout APIs, `0` represents an infinite wait. Therefore, **never silently turn an invalid configuration into 0**. Validate that timeouts are positive and within an organizationally approved range.

## 7. Writing a SOAP Gateway Using the Configured Sender

Keep Java classes generated from XSD at the **integration boundary**; do not leak `GetOrderRequest`/`GetOrderResponse` into the domain.

```java
package com.example.orders.domain;

public record OrderSnapshot(String orderId, String state) {
}
```

Client:

```java
package com.example.orders.integration.erp;

import com.example.orders.domain.OrderSnapshot;
import com.example.orders.soap.generated.v1.GetOrderRequest;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

@Component
public final class ErpOrderGateway {
    private static final String ACTION =
            "urn:example:orders:GetOrder";

    private final WebServiceTemplate template;

    public ErpOrderGateway(
            @Qualifier("erpWebServiceTemplate")
            WebServiceTemplate template) {
        this.template = template;
    }

    public OrderSnapshot getOrder(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object raw = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(ACTION));

        if (!(raw instanceof GetOrderResponse response)) {
            throw new IllegalStateException(
                    "Unexpected SOAP response type from ERP");
        }
        return new OrderSnapshot(response.getOrderId(),
                                 response.getState());
    }
}
```

This example assumes `GetOrderRequest`/`GetOrderResponse` were generated as root JAXB classes; if the schema produces `JAXBElement<T>`, wrap/unwrap via `ObjectFactory` and verify the QName. `OrderSnapshot` is a domain record owned by the application.

Here:

1. The gateway creates a fresh request **per invocation**.
2. `WebServiceTemplate` marshals JAXB and creates the SOAP Envelope.
3. `SoapActionCallback` sets the action from the WSDL.
4. `HttpUrlConnectionMessageSender` performs the HTTP(S) exchange with timeouts.
5. The template receives the response or SOAP Fault.
6. The gateway maps the JAXB response to a domain model.

**There is no need to call the sender directly from a business service.** Any case requiring raw HTTP sending or native `HttpURLConnection` access should stay wrapped inside a transport-specific adapter to avoid leaking dependencies into the domain.

### 7.1. Keep Singleton Clients Stateless Across Requests

Do not do this:

```java
// DO NOT: mutate configuration on a shared template.
template.setDefaultUri(partnerUriForCurrentCall);
Object result = template.marshalSendAndReceive(request);
```

If multiple threads mutate `defaultUri` concurrently, requests can be sent to the wrong partner. Likewise, do not store `currentPartnerId`, `currentOrderId`, or `Authorization` for the current call in mutable fields on a singleton sender/gateway.

If you must pick an endpoint per call, use the `WebServiceTemplate` overload that accepts an explicit URI **after allowlist/trust-policy validation**, or maintain separate templates per partner. Never accept arbitrary URLs from a SOAP payload or user input due to **server-side request forgery (SSRF)** risk.

## 8. Connect Timeout vs. Read Timeout: Knowing the Exact Difference

The two most common timeouts on `HttpURLConnection`:

| Setting | Conceptual scope | Error example |
|---|---|---|
| **Connect timeout** | Maximum time waiting to establish the connection per JDK/provider behavior | `java.net.SocketTimeoutException: connect timed out` |
| **Read timeout** | Time waiting for data from the stream while reading the response | `java.net.SocketTimeoutException: Read timed out` |
| **End-to-end deadline** | Total time budget covering DNS, connect, TLS, send, wait, parse, retry | Not automatically enforced by the two timeouts above alone |

For common Java APIs, connect/read timeouts take numeric values in milliseconds. **Read timeout is not the total duration of the entire response**: if bytes trickle in before each read wait exceeds the threshold, total reading time can still stretch longer. TLS negotiation, DNS, retries, and proxies also add latency.

### 8.1. Time-Budget Example

Suppose an operation must finish within 8 seconds to meet the application's SLO, yet the client configures:

```text
connect timeout = 3 seconds
read timeout    = 10 seconds
retry           = 2 additional attempts
```

This setup **does not guarantee completion within 8 seconds**. A call can exceed 8 seconds on the very first attempt; with retries, total duration grows even further.

A resilient design needs:

- An overall operation SLO/deadline.
- Connect and read timeouts aligned with that deadline.
- Max retry count, backoff, and jitter.
- Rules for which error types are retryable based on operation semantics.
- Cancellation/interruption strategy when budget expires.
- Concurrency limits to avoid exhausting application threads.

`HttpUrlConnectionMessageSender` does not provide a complete **deadline controller** or retry framework; pair it with an application/resilience layer or choose an appropriate transport.

### 8.2. Overly Short Timeouts Are Dangerous Too

Setting `readTimeout=100` milliseconds to "fail fast" can trigger false timeouts if the partner normally responds in 500 ms. When clients retry simultaneously, it can cause a **retry storm** that overwhelms the ERP system.

Measure p50/p95/p99 latency, TLS cost, proxy overhead, request sizes, and SLOs; rely on real metrics and capacity planning instead of merely cranking timeouts down to the minimum.

### 8.3. Timeout Value of 0

In `URLConnection`/`HttpURLConnection`, `0` typically means **no timeout** for the corresponding setters. An enterprise service generally does not want an external dependency call hanging forever. Validate configuration to prevent 0 caused by unit-conversion bugs as well as invalid negative values.

## 9. HTTP Connections, Keep-Alive, and Pooling

`HttpURLConnection` can use JDK-managed HTTP keep-alive mechanisms. Still, distinguish **implicit socket reuse** from an **explicitly configured/managed connection pool**.

| Capability | JDK `HttpURLConnection` via this sender | Dedicated HTTP client |
|---|---|---|
| Send SOAP via HTTP POST | Yes | Yes |
| Use HTTPS/TLS | Yes, via `HttpsURLConnection` | Yes |
| Connect/read timeouts | Yes | Yes |
| Implementation-managed socket keep-alive | Possibly | Usually has explicit policy |
| Max connections per host/route | No dedicated basic-sender API | Usually configurable |
| Pool leasing and acquisition timeout | No pool-managed concept in basic sender | Usually supported |
| Pool metrics: leased/available/pending | No basic-sender API | Usually supported |
| Advanced proxy/authentication | Depends on JDK/infra or custom code | Rich explicit options |
| High-load connection tuning | Limited customization | Better suited once benchmarked |

Do not make the sweeping claim that **`HttpUrlConnectionMessageSender` "never reuses connections."** The accurate statement is that **it does not give the application granular control over a connection manager/pool like a dedicated HTTP client does**.

### 9.1. When Should You Switch Senders?

Signals include:

- High concurrency to the same host where connection overhead or queueing rises.
- Need for `maxTotal`, `maxPerRoute`, idle eviction, and stale-connection policies.
- Need to traverse enterprise proxies with complex authentication and routing.
- Need for HTTP client metrics and pool acquisition timeout control.
- Need for deep TLS/HTTP customization reliably supported by the client library.

Different Spring-WS stacks may ship senders integrating **Apache HttpClient 4 or 5**, with different packages and configurations. **Do not copy classes/constructors from one HttpClient version to another.** Choose a sender compatible with your pinned dependencies, then test WSDL, SOAP version, Content-Type, Faults, and TLS.

### 9.2. The Sender Changes While the SOAP Contract Stays the Same

```mermaid
flowchart TD
    A["OrderSoapGateway"] --> B["WebServiceTemplate"]
    B --> C["JAXB + SOAP message factory"]
    B --> D{"Choose transport sender"}
    D --> E["HttpUrlConnectionMessageSender"]
    D --> F["Pooling Apache/JDK HTTP client sender"]
    E --> G["ERP SOAP endpoint"]
    F --> G
```

This is the strength of Spring-WS layering: the application gateway and JAXB schema do not need to change when the team only swaps the HTTP transport layer. Still, the new behavior requires **regression tests for headers, proxies, certificates, timeouts, and SOAP Faults**.

## 10. HTTPS, Certificates, and mTLS

When `defaultUri` begins with `https://`, `HttpUrlConnectionMessageSender` uses the JDK's HTTPS stack. **HTTPS is not equivalent to WS-Security**:

- **TLS** protects the transport channel and validates the server certificate.
- **mTLS** can also authenticate the client with a certificate at the transport channel.
- **WS-Security** protects the SOAP message content at the XML level (signature, encryption, tokens, timestamps) per policy.

### 10.1. Basic TLS Checks

1. Does the server certificate chain up to a trusted CA?
2. Does the URL hostname match the SAN/certificate?
3. Is the certificate expired or rejected by policy?
4. Is the client using a TLS version/cipher suite supported by both sides?
5. If mTLS is required: does the client have the right private key and certificate chain?
6. Which JDK and truststore are **actually** used at runtime?

Never resolve failures by installing a **trust-all `TrustManager`** or disabling **hostname verification**. Doing so prevents the client from properly verifying the server and can expose a man-in-the-middle vulnerability.

### 10.2. Truststore vs. Keystore

| Store | Holds | Used for |
|---|---|---|
| **Truststore** | Certificates/CAs the client trusts | Verifying the server certificate or peer where applicable |
| **Keystore** | Client private key and certificate chain (if any) | Client authentication in mTLS or signing when configured |

Never store real passwords or private keys in source code, public examples, or SOAP logs. In practice, use a secret manager, platform credential store, and automated rotation.

### 10.3. Per-Client vs. JVM-Wide TLS Configuration

The JDK provides default SSL context mechanisms and system properties, but they can affect **multiple HTTPS clients inside the same JVM**. When one application calls multiple partners with differing trust policies, mutating the default context or global hostname verifier at runtime is dangerous.

Design approach:

- Create isolated `SSLContext` instances per partner when trust/key material must be separated.
- Use a sender/HTTP client with an appropriate **per-client/per-connection TLS configuration** API.
- Never mutate global `HttpsURLConnection` defaults across concurrent calls.
- Verify the sender actually uses the configured context; never assume an `SSLContext` bean on the context is automatically wired into every connection.
- Write real mTLS connection tests using test certificates and truststores, not just SOAP payload unit tests.

### 10.4. SSL Handshake Timeouts and TLS Errors

An `SSLHandshakeException` can stem from the trust chain, hostname, client certificate, protocol/cipher, or server policy. It is **not a SOAP Fault**, as the error can happen before any SOAP request is transmitted. `SoapFaultClientException` applies only when the client has received a valid SOAP Fault.

Do not infinitely retry certificate errors; these usually require fixing configuration or rotating certificates.

## 11. Proxies, Redirects, Authentication, and HTTP Headers

In enterprise environments, clients often traverse outbound proxies or gateways. `HttpURLConnection` is governed by **JDK proxy configuration and HTTP handler behavior**. Exact configuration depends on deployment, JVM properties, network policies, and the sender class.

### 11.1. Proxies

Points to verify:

- Which endpoints go direct and which must traverse a proxy?
- Is HTTP CONNECT tunneling permitted for HTTPS?
- Does the proxy require authentication? Are credentials kept out of logs?
- Does the proxy impose body-size, idle-time, or response-time limits?
- Does the proxy rewrite `Content-Type`, `SOAPAction`, or return HTML errors instead of SOAP?

An application may connect directly with no trouble yet fail behind a proxy due to TLS interception, certificate trust, HTTP 407 Proxy Authentication Required, or URL rules.

**Do not set the proxy URL directly as the SOAP service's `defaultUri`.** The destination URI remains the WSDL SOAP endpoint; the transport/proxy layer handles network routing.

### 11.2. HTTP Authorization Differs from WS-Security

| Mechanism | Location | Effect |
|---|---|---|
| HTTP `Authorization` | HTTP headers | HTTP-level authentication (e.g., Basic/Bearer per policy) |
| mTLS client certificate | TLS handshake | Transport-layer client authentication |
| `wsse:UsernameToken` | SOAP Header | Message-level WS-Security token |
| XML Signature | SOAP Header + signed SOAP parts | Protects integrity and authenticity of signed XML nodes |

Never trust an arbitrary caller-supplied HTTP header like `X-PartnerId` as identity without gateway authentication and anti-spoofing. Likewise, merely adding `wsse:Security` to the SOAP Header does not guarantee signature verification.

The basic sender does not automatically enable HTTP Basic/Bearer or WS-Security simply because an endpoint uses HTTPS. If the partner mandates a specific authentication scheme, configure the sender/connection/interceptor to support it and test end-to-end.

### 11.3. Redirects Must Be Controlled

An HTTP endpoint returning 301/302/307/308 can point to a different address. `HttpURLConnection`'s automatic redirect behavior and how POST/headers are handled vary by JDK, HTTP status, and settings. For SOAP, **do not assume every redirect preserves the POST body, `SOAPAction`, and Authorization**.

Risks:

- Sending credentials or sensitive SOAP payloads to an unauthorized host.
- Downgrading from HTTPS to HTTP.
- Turning POST into another method or dropping the body.
- Triggering redirect loops or reaching internal URLs.

The safe approach is configuring the **approved final endpoint URL**, restricting redirects per transport policy, and validating allowed hosts/schemes. When a server moves, update configuration and the WSDL rather than relying on uncontrolled redirects.

### 11.4. `Content-Type` and `SOAPAction` Can Be Altered by Proxies

For SOAP 1.1, inspect:

```text
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
```

For SOAP 1.2:

```text
Content-Type: application/soap+xml; charset=utf-8; action="..."
```

These are **HTTP metadata**; SOAP Headers such as `wsse:Security` and `wsa:Action` live inside the Envelope. When an endpoint reports an action error, compare the actual wire values rather than only checking what you passed to `SoapActionCallback`.

## 12. SOAP Faults Differ from HTTP/Transport Errors

A SOAP 1.1 Fault response may look like:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Unknown order</faultstring>
      <detail>
        <err:code xmlns:err="urn:example:errors:v1">
          ORDER_NOT_FOUND
        </err:code>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

This is a **SOAP Fault** carried inside an HTTP response, even though the status is 500. Conversely, an HTTP 500 containing HTML from a reverse proxy is **not a SOAP Fault**.

### 12.1. Classification Table

| Observed result | Interpretation |
|---|---|
| HTTP 200 + valid SOAP response | Proceed to unmarshal and run business checks |
| HTTP 500 + SOAP Fault | `WebServiceTemplate` can handle via fault resolver |
| HTTP 400/415 + text/HTML | Likely rejected by an HTTP gateway before SOAP |
| HTTP 401/403/407 | HTTP authentication/authorization or proxy policy |
| TLS handshake error | No valid SOAP response received |
| Connect timeout | Likely never connected to the server |
| Read timeout after sending | Server processing outcome may be unknown |
| HTTP 200 + XML not matching XSD | Contract/unmarshal error despite transport success |

### 12.2. Client-Side Error Classification Code

```java
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;

public OrderSnapshot queryPartnerSafely(String orderId) {
    try {
        return gateway.getOrder(orderId);
    } catch (SoapFaultClientException fault) {
        throw new PartnerBusinessOrProtocolException(
                "ERP returned SOAP Fault", fault);
    } catch (WebServiceIOException io) {
        throw new PartnerUnavailableException(
                "ERP HTTP connection/stream failed", io);
    } catch (WebServiceTransportException transport) {
        throw new PartnerTransportStatusException(
                "ERP returned unexpected HTTP transport status", transport);
    }
}
```

`PartnerBusinessOrProtocolException`, `PartnerUnavailableException`, and `PartnerTransportStatusException` are **application-defined exceptions**; `gateway` and `OrderSnapshot` belong to the project. This shows how to structure error handling by category. Exact exception classes and detail/HTTP status contents must be checked against your Spring-WS version and transport sender.

**Do not collapse all errors into a fake `OrderSnapshot` with `state="FAILED"`.** Protocol, transport, and business errors carry different retry and alerting policies.

### 12.3. Why HTTP 500 Alone Is Not Conclusive

`WebServiceTemplate` has Fault detection logic alongside HTTP transport error detection. When the HTTP sender receives a response, Spring-WS must determine whether it is a SOAP Fault or a pure HTTP error. Exact behavior depends on the binding, sender, and framework version.

To diagnose accurately:

1. Record status code and `Content-Type` metadata.
2. Check whether the response body has a matching Envelope namespace.
3. If it is a SOAP Fault, extract code/reason/detail per the SOAP version.
4. If it is HTML/text, classify it as a transport/gateway failure.
5. Never write the full SOAP Body containing sensitive data or credentials to logs.

### 12.4. HTTP 202, Empty Responses, and One-Way Operations

Some SOAP patterns return HTTP 202 or no response payload. `marshalSendAndReceive` is built for **request–response** and should not be applied mechanically to one-way operations. For one-way WSDL operations, design the client API and confirm HTTP/transport behavior against the contract.

Never synthesize a `GetOrderResponse` from an empty response or treat `null` as always equivalent to business success. Distinguish operation types in the WSDL before choosing how to invoke `WebServiceTemplate`.

## 13. Retries, Idempotency, and Uncertain State

Suppose the ERP receives `CreateOrderRequest` and persists the order, yet the HTTP connection drops before the client receives `CreateOrderResponse`. If the client retries as a brand-new command, it may create **two orders**.

This is an **at-least-once delivery and idempotency** problem, not a bug unique to `HttpUrlConnectionMessageSender`.

### 13.1. Safe Rules

- **Read-only queries** such as `GetOrder` are easier to retry, though still require rate limits and verification that the query truly has no side effects.
- **Write commands** such as `CreateOrder` need a durable idempotency key per logical business request, supported by the server.
- Retries should enforce **max attempts, backoff, jitter**, and stay inside the deadline budget.
- Do not retry XSD-invalid payloads, HTTP 401 from bad credentials, or SOAP Faults like "invalid order" when the contract defines them as permanent failures.
- Under uncertain outcomes, consider **status query/reconciliation** instead of blindly resending the command.

### 13.2. Correlation ID vs. Idempotency Key

| Property | Purpose |
|---|---|
| `correlationId` | Links logs/traces across an execution flow |
| `clientRequestId` / idempotency key | Identifies one logical command across retries |
| `orderId` | Identifies the order entity |
| `wsu:Timestamp` | Checks freshness per WS-Security policy |

A retry attempt can carry a **new correlation ID** while keeping the **same idempotency key**. Generating a fresh idempotency key on every retry leaves the server unable to recognize duplicate commands.

### 13.3. Never Install Unconditional Retries Below the SOAP Gateway

If an HTTP client or resilience library automatically retries at the transport layer without the gateway's awareness, you can produce duplicate commands before application logic even sees the error. Retry policies must be designed **per operation semantics** and observed with metrics/tracing. Never treat a timeout as proof that the server did not receive the request.

## 14. Observability and Performance for Synchronous Calls

`HttpUrlConnectionMessageSender` serves synchronous requests: each call awaiting a response can hold an application thread. With 50 concurrent calls and a slow partner, server threads can remain occupied for extended periods.

### 14.1. Metrics Worth Measuring

| Metric | Meaning |
|---|---|
| Total latency p50/p95/p99 | Actual end-to-end call duration from the application's perspective |
| Connect timeout count | Connections failing to establish in time |
| Read timeout count | Data not arriving within the wait threshold |
| HTTP 4xx/5xx rate | Media type, auth, proxy, or upstream issues |
| SOAP Fault rate by code | Business/protocol errors returned by the partner |
| TLS failures | Certificate/trust/protocol issues |
| In-flight synchronous calls | Thread utilization and concurrency limits |
| Request/response bytes | XML sizes, attachments, and transport limits |
| JVM heap/GC | Cost of SAAJ trees, JAXB, validation, WS-Security |

Do not promise leased/available pool metrics like a dedicated pool if the actual sender exposes no such API.

### 14.2. One Way to Limit Concurrency

When a partner caps concurrent requests, the application can use a bulkhead/semaphore or bounded executor to protect itself. For synchronous calls:

```java
import java.util.concurrent.Semaphore;

public final class BoundedSoapGateway {
    private final Semaphore permits = new Semaphore(20);
    private final ErpOrderGateway delegate;

    public BoundedSoapGateway(ErpOrderGateway delegate) {
        this.delegate = delegate;
    }

    public OrderSnapshot getOrder(String id) throws InterruptedException {
        if (!permits.tryAcquire()) {
            throw new PartnerOverloadedException(
                    "SOAP capacity limit reached");
        }
        try {
            return delegate.getOrder(id);
        } finally {
            permits.release();
        }
    }
}
```

This is a **bulkhead example capping concurrent calls at 20**, not a built-in sender setting. `PartnerOverloadedException` is a project-defined exception. `tryAcquire()` rejects immediately when no slot is free; production variants may use bounded waiting, metrics, and fairness aligned with SLOs, but should never block indefinitely.

**Do not equate concurrency limiting with connection pooling.** Even with at most 20 concurrent calls, the JDK still controls socket reuse internally with no application-managed pool manager.

### 14.3. Large XML Payloads and SAAJ

The SOAP Body may be parsed into an SAAJ tree. JAXB unmarshalling allocates an additional object graph; XML validation and WS-Security may traverse or transform data multiple times. That creates CPU and heap overhead beyond HTTP transfer time.

If a payload is 10 MB of XML, do not assume peak heap usage is only 10 MB. Measure realistically under concurrency, attachment sizes, and response times. For bulk data, consider paging/batching or contracts designed for binary attachments.

## 15. Testing the Sender: Separating SOAP Mocks from Real HTTP Tests

### 15.1. What Can `MockWebServiceServer` Do?

`spring-ws-test` provides `MockWebServiceServer` to verify a `WebServiceTemplate` client:

- Correct JAXB request payload QName.
- SOAPAction/headers when matching matchers are used.
- Response unmarshalling and domain mapping.
- SOAP Fault handling.

However, **this mock opens no real network sockets and does not run `HttpURLConnection` against an external server**. Therefore, it:

- Does not prove connect/read timeouts take effect.
- Does not prove HTTPS certificate trust or mTLS.
- Does not inspect real proxy/redirect/HTTP `Content-Type` wire behavior.
- Does not prove TCP keep-alive or throughput under connection reuse.

That is why this lesson also requires **HTTP integration tests**.

### 15.2. Mock Test Verifying SOAP Payload

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.Test;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

@Test
void sendsCorrectSoapPayload() {
    MockWebServiceServer server =
            MockWebServiceServer.createServer(erpWebServiceTemplate);

    String request = """
        <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
          <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
        """;
    String response = """
        <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
          <o:orderId>ORD-1001</o:orderId>
          <o:state>CONFIRMED</o:state>
        </o:GetOrderResponse>
        """;

    server.expect(payload(new StringSource(request)))
          .andRespond(withPayload(new StringSource(response)));

    OrderSnapshot result = gateway.getOrder("ORD-1001");
    org.junit.jupiter.api.Assertions.assertEquals(
            "CONFIRMED", result.state());
    server.verify();
}
```

This snippet is meant to sit **inside a JUnit test class** with `erpWebServiceTemplate` and `gateway` injected; compiling requires the surrounding fields and test dependencies. It intentionally checks the payload without starting a real HTTP server. The test can also verify SOAPAction with matchers when supported by your `spring-ws-test` version.

## 16. HTTP Integration Test Using a Local Server

To verify the **real sender**, you need an HTTP server in the test environment. You can use WireMock, MockWebServer, an embedded servlet container, or JDK's `com.sun.net.httpserver.HttpServer`. The example below uses `HttpServer` in a minimal test (not executed with Gradle/build while authoring documentation).

### 16.1. Testing Real POST Delivery via `HttpURLConnection`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.soap.client.core.SoapActionCallback;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;
import org.springframework.xml.transform.StringResult;
import org.springframework.xml.transform.StringSource;

class HttpUrlConnectionMessageSenderTest {

    @Test
    void sendsRealHttpSoapPost() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicReference<String> receivedMethod = new AtomicReference<>();
        AtomicReference<String> receivedContentType = new AtomicReference<>();
        AtomicReference<String> receivedSoapAction = new AtomicReference<>();
        AtomicReference<String> receivedBody = new AtomicReference<>();

        server.createContext("/soap", exchange -> {
            try {
                receivedMethod.set(exchange.getRequestMethod());
                receivedContentType.set(
                        exchange.getRequestHeaders().getFirst("Content-Type"));
                receivedSoapAction.set(
                        exchange.getRequestHeaders().getFirst("SOAPAction"));
                receivedBody.set(new String(
                        exchange.getRequestBody().readAllBytes(),
                        StandardCharsets.UTF_8));

                String response = """
                    <soap:Envelope
                        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                        xmlns:o="urn:example:orders:v1">
                      <soap:Body>
                        <o:GetOrderResponse>
                          <o:orderId>ORD-1001</o:orderId>
                          <o:state>CONFIRMED</o:state>
                        </o:GetOrderResponse>
                      </soap:Body>
                    </soap:Envelope>
                    """;

                byte[] bytes = response.getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "text/xml; charset=utf-8");
                exchange.sendResponseHeaders(200, bytes.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
            factory.setSoapVersion(SoapVersion.SOAP_11);
            factory.afterPropertiesSet();

            HttpUrlConnectionMessageSender sender =
                    new HttpUrlConnectionMessageSender();
            sender.setConnectionTimeout(3_000);
            sender.setReadTimeout(5_000);

            WebServiceTemplate template = new WebServiceTemplate(factory);
            template.setMessageSender(sender);

            String request = """
                <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
                  <o:orderId>ORD-1001</o:orderId>
                </o:GetOrderRequest>
                """;
            StringResult result = new StringResult();
            String url = "http://127.0.0.1:"
                    + server.getAddress().getPort() + "/soap";

            boolean hasResponse = template.sendSourceAndReceiveToResult(
                    url,
                    new StringSource(request),
                    new SoapActionCallback("urn:example:orders:GetOrder"),
                    result);

            assertTrue(hasResponse);
            assertEquals("POST", receivedMethod.get());
            assertTrue(receivedContentType.get()
                    .toLowerCase().startsWith("text/xml"));
            assertTrue(receivedBody.get().contains("GetOrderRequest"));
            assertTrue(receivedSoapAction.get()
                    .contains("urn:example:orders:GetOrder"));
            assertTrue(result.toString().contains("GetOrderResponse"));
        } finally {
            server.stop(0);
        }
    }
}
```

The test illustrates Java 17+ and the `sendSourceAndReceiveToResult` overload accepting URI, `Source`, callback, and `Result` in common Spring-WS stacks. Verify the exact overload in your target framework version. `HttpServer` belongs to the JDK module `jdk.httpserver`; if the project uses module-path, test code may need `requires jdk.httpserver`.

**Value of this test:** it genuinely issues an HTTP POST to `127.0.0.1` and observes the method, `Content-Type`, `SOAPAction`, SOAP Body, and response. It does not yet verify HTTPS, mTLS, or timeouts.

### 16.2. Testing Timeouts

To verify `readTimeout`, stand up a test endpoint that intentionally delays its response **longer than the threshold** and assert the expected exception. For example:

```text
Test-only server:
  receive request
  wait before sending response headers/body
  wait duration > sender.readTimeout

Expected:
  WebServiceTemplate fails to receive SOAP response in time
  transport/IO error is reported
  cleanup and stop test server
```

Never run timeout tests against a live production ERP. In CI, sleep-based tests can be flaky under scheduling pressure; prefer controlled server/clock/latch coordination and sensible thresholds. Inspect the exception chain to distinguish connect timeouts from read timeouts without coupling tests to a specific JDK's message string.

### 16.3. Testing 500 SOAP Fault vs. 500 HTML

The two cases must behave differently:

**Case A — SOAP Fault:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Server</faultcode>
      <faultstring>ERP unavailable</faultstring>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

**Case B — reverse proxy returning a non-SOAP error:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/html

<html><body>Upstream error</body></html>
```

Expected: Case A flows through Spring-WS's SOAP Fault mechanism when the parser receives a valid Fault message; Case B must be classified as a transport/protocol error and **never unmarshalled into a successful JAXB response**.

### 16.4. Testing mTLS and Proxies

These behaviors cannot be verified using a plain HTTP `HttpServer` alone:

- Run an HTTPS test server with a test certificate and trusted truststore.
- If mTLS is required, configure the server to demand a client certificate and assert the client identity is accepted.
- Test with a rejected, hostname-mismatched, or expired certificate to confirm failure behavior.
- Place a test proxy between client and server to check CONNECT/authentication and HTTP limits.
- Compare the SOAP Envelope/`Content-Type`/`SOAPAction` before and after the proxy.

Never disable TLS verification just to "pass an integration test"; configure test certificates according to policy.

## 17. Troubleshooting Common Issues

| Symptom | Likely cause | What to check |
|---|---|---|
| `Connection refused` | No listener on host/port, firewall, service down | URI, DNS, firewall, health endpoint |
| `Connect timed out` | Unable to establish TCP within limit | Network path, proxy, firewall, connect timeout |
| `Read timed out` | Connected, but bytes did not arrive in time | ERP latency, read timeout, load, response streaming |
| `UnknownHostException` | Bad DNS or hostname | URI configuration, DNS resolution |
| `SSLHandshakeException` | Truststore, certificate, cipher/protocol, or mTLS error | Trust chain, hostname, keystore, certificate policy |
| HTTP `407 Proxy Authentication Required` | Proxy demands credentials | Proxy/auth config; keep secrets out of logs |
| HTTP `415 Unsupported Media Type` | Wrong SOAP version or `Content-Type` | WSDL binding, `SaajSoapMessageFactory`, HTTP media type |
| HTTP `401/403` | HTTP-layer authentication/authorization | Auth policy, token/client cert, and identity |
| SOAP VersionMismatch | Envelope has wrong version | SOAP 1.1/1.2 namespace, message factory |
| `SoapFaultClientException` | Partner returned a SOAP Fault | Fault code/reason/detail per WSDL |
| `JAXBException`/unexpected root | XSD/JAXB bindings mismatch | QName, generated classes, `ObjectFactory` |
| Missing `SOAPAction` header | Binding/callback/proxy differs from expectation | WSDL, raw HTTP request, proxy |
| HTML response causes XML parser error | Gateway returned non-SOAP error | HTTP status and response `Content-Type` |
| Read timeout after sending `CreateOrder` | Response lost; server may have committed | Idempotency/reconciliation before retry |
| Errors appear only under load | Thread exhaustion, JDK connection reuse, server overload | Concurrency, latency, heap, sender suitability |
| Using this sender but seeing no pool metrics | No dedicated pool manager in sender | Evaluate a pooling-capable sender |
| URI hits wrong partner | Mutable singleton template URI | Endpoint allowlist, safe per-call URI handling |
| XML Signature error | SOAP Body/Header altered after signing | `ClientInterceptor` ordering, WS-Security policy |
| MTOM request blocked by gateway | Multipart `Content-Type` not allowlisted | MIME root part, content limits, and WSDL policy |

### 17.1. Debug Layer by Layer, Do Not Change Everything at Once

Recommended order:

1. **WSDL/XSD:** SOAP version, endpoint address, SOAPAction, request/response, and Faults.
2. **JAXB:** generated DTOs, root QName, namespace, schema validation.
3. **Message factory:** creates the right SOAP 1.1/1.2 Envelope and headers.
4. **Sender:** URI, connect/read timeouts, HTTP method, network behavior.
5. **TLS/proxy:** truststore, client certificate, gateway/auth/redirects.
6. **Response:** distinguish HTTP errors, SOAP Faults, and XML/contract errors.
7. **Resilience:** retries, idempotency, concurrency, and observability.

Logs should include a sanitized correlation ID, endpoint alias, SOAP operation QName, status, fault category, duration, and retry count; **never log** private keys, bearer tokens, `UsernameToken`/passwords, or full sensitive XML payloads.

## 18. When Should You Not Use the Basic Sender?

No single sender fits every scale. Selection must be grounded in operations and the contract:

| Requirement | `HttpUrlConnectionMessageSender` | Option to consider |
|---|---|---|
| A few synchronous SOAP calls, simple HTTPS | Usually sufficient | Keep JDK APIs and minimal dependencies |
| Basic connect/read timeouts | Supported | Design external deadlines and retries |
| Per-host/route pool and detailed metrics | No dedicated pool API | Compatible Apache HTTP client sender |
| Complex HTTP/HTTPS proxies, proxy auth | Relies on JDK mechanisms/custom config | HTTP client sender with explicit configuration |
| Per-partner certificates/trust | May require connection/TLS customization | Sender supporting explicit per-client `SSLContext` |
| WS-Security XML Signature | Not sender responsibility | Use WSS4J interceptors and policies |
| Very large SOAP messages/MTOM | Depends on whole pipeline; benchmark required | Design streaming/attachments/batching properly |
| Fully async/reactive API | Basic sender does not make `WebServiceTemplate` async | Evaluate another client/architecture; manage SOAP contract limits |

**Never assume "swapping the sender fixes every timeout."** If the ERP takes 30 seconds to process, a pool will not make the operation faster. Combine SLOs, API contract adjustments, caching/pagination, server capacity, and a sound integration architecture.

## 19. Practical Implementation Workflow

```mermaid
flowchart TD
    A["Receive WSDL/XSD and transport policy"] --> B["Finalize SOAP 1.1/1.2, endpoint, action"]
    B --> C["Generate JAXB and configure message factory"]
    C --> D["Create HttpUrlConnectionMessageSender"]
    D --> E["Set connect/read timeouts"]
    E --> F["Attach sender to WebServiceTemplate"]
    F --> G["SOAP gateway / domain mapper"]
    G --> H["MockWebServiceServer: XML/Fault"]
    H --> I["Local HTTP test: headers/status/timeout"]
    I --> J["HTTPS/mTLS, proxy, XML/WS-Security tests"]
    J --> K["Benchmark concurrency and retry/idempotency"]
    K --> L["Release and monitoring"]
```

Steps to apply:

1. **Lock down the contract**: WSDL binding, SOAPAction/action, SOAP 1.1/1.2, XSD, and fault details.
2. **Generate JAXB safely**: keep generated code out of business logic; check `ObjectFactory` and namespaces.
3. **Initialize `SaajSoapMessageFactory`**: ensure the correct SOAP version.
4. **Create the sender with finite timeouts**: check setters and units for your Spring-WS version.
5. **Wire explicitly into the template**: `setMessageSender`, marshaller, unmarshaller, and endpoint URI.
6. **Add security**: TLS/mTLS, truststore, WS-Security, and XML parser hardening per policy.
7. **Write the gateway**: build a fresh request per call, attach action/headers, map response to domain objects.
8. **Test across layers**: SOAP mocks, real HTTP, TLS/mTLS, timeouts, Faults, malformed XML, and proxies.
9. **Define retry/idempotency** per operation; never blindly retry write commands.
10. **Measure and operate**: latency, capacity, transport/Fault errors, certificate expiry; evaluate a pooling sender when genuinely needed.

### Pre-Production Checklist

- [ ] Official WSDL/XSD verified; SOAP action/endpoint/namespace are correct.
- [ ] `SaajSoapMessageFactory` matches SOAP version and is compatible with runtime SAAJ.
- [ ] `Jaxb2Marshaller` matches generated package, root elements, and XML schema.
- [ ] The `HttpUrlConnectionMessageSender` bean is actually attached to the `WebServiceTemplate` in use.
- [ ] Connect/read timeouts have sensible positive values with verified units.
- [ ] Overall deadlines and concurrency are controlled at the appropriate layer.
- [ ] HTTP `Content-Type`/`SOAPAction` match the binding and pass gateways unaltered.
- [ ] HTTPS hostname verification, trust chain, and mTLS (if required) are tested.
- [ ] No trust-all certificates used; no credentials written to logs.
- [ ] SOAP Faults, HTTP errors, TLS errors, timeouts, and JAXB errors are properly classified.
- [ ] Commands have an idempotency policy if retried after uncertain state.
- [ ] Mock tests and HTTP integration tests both pass, alongside security, proxy, and load tests as needed.
- [ ] Pooling sender evaluated if load is high or pool metrics/controls are required.

## 20. Hands-On Exercises

### Exercise 1 — Basic Sender Configuration

Create a Spring Boot application with a `GetOrder` SOAP client matching the XSD in section 5. Configure:

```text
SaajSoapMessageFactory -> SOAP 1.1
Jaxb2Marshaller        -> generated package for the XSD
HttpUrlConnectionMessageSender:
  connectionTimeout    -> 3000 ms
  readTimeout          -> 10000 ms
WebServiceTemplate:
  defaultUri           -> authorized test endpoint
  messageSender        -> sender above
  marshaller           -> Jaxb2Marshaller
```

Invoke `GetOrder("ORD-1001")` and verify the response maps to `OrderSnapshot`. Explain the role of each bean and why timeouts are not configured on `Jaxb2Marshaller`.

### Exercise 2 — Testing Real HTTP POST

Using a local HTTP server as in section 16:

1. Accept SOAP POST at `/soap`.
2. Capture request method, `Content-Type`, and `SOAPAction`.
3. Return a valid SOAP 1.1 `GetOrderResponse`.
4. Assert the client receives the expected payload.
5. Switch the response to a SOAP Fault (HTTP 500) and then to HTML (HTTP 500), classifying the two errors differently.

Explain why a `MockWebServiceServer` test cannot prove which HTTP headers actually reached a real server.

### Exercise 3 — Connect Timeout and Read Timeout

Create two test scenarios:

- An endpoint where a TCP connection cannot be established within the limit, verifying connect timeout.
- A local endpoint that accepts the request but delays its response, verifying read timeout.

Compare when each error occurs and what the caller knows or does not know about partner-side processing. Never run uncontrolled network tests and never target production hosts.

### Exercise 4 — SOAP 1.1, SOAP 1.2, and MTOM

A partner migrates its WSDL binding from SOAP 1.1 to SOAP 1.2. List the changes required across:

- `SaajSoapMessageFactory` and Envelope namespace.
- HTTP `Content-Type`/action.
- Fault code/detail and client parser.
- Header/WS-Security policies.
- Regression tests through `HttpUrlConnectionMessageSender`.

Then explain why an outer `Content-Type: multipart/related` in MTOM is not necessarily a media-type error.

### Exercise 5 — HTTPS/mTLS and Proxies

Design a test environment with an HTTPS server and a client truststore; then configure the server to require a client certificate. Verify:

1. Connections succeed with the right test certificate.
2. Connections fail when the client certificate is missing or invalid.
3. Hostname verification remains enabled.
4. Proxies/gateways do not strip `SOAPAction` or alter media types contrary to the binding.
5. Secrets are never logged and no trust-all manager is installed.

Use test-only certificates; never embed production private keys in exercises.

### Exercise 6 — Deciding on a Connection Pool

A partner has 800 ms p95 latency, and the application must serve 100–300 concurrent requests. Design a benchmark comparing:

- `HttpUrlConnectionMessageSender` with appropriate timeouts.
- An HTTP client sender with explicit per-host/route pooling.

Measure latency, throughput, error rate, TLS overhead, in-flight calls, and thread/heap pressure. Base the decision on SLOs and measured behavior rather than guessing from sender names.

### Exercise 7 — Retries and Idempotency

A `CreateOrder` SOAP request is processed by the server, but the connection drops before the response returns. Propose:

1. An idempotency key stable across all retries of the same logical command.
2. A table of retryable errors vs. stop-immediately errors.
3. Total deadline, max retry count, backoff, and jitter.
4. Status query/reconciliation after timeout.
5. Golden SOAP tests and HTTP failure-injection tests proving no duplicate orders are created.

## 21. Summary

**`HttpUrlConnectionMessageSender` is Spring-WS's basic HTTP(S) adapter built on JDK `HttpURLConnection`.** It fits well when a client needs synchronous SOAP send/receive with explicit connect/read timeouts and does not yet require dedicated connection-pool management.

In a **contract-first** architecture, the sender handles **transport** only: **XSD/WSDL** defines the payload and binding, **JAXB** maps the data, **SaajSoapMessageFactory** builds the SOAP Envelope, **WebServiceTemplate** coordinates the request–response lifecycle, and **ClientInterceptor/WS-Security** handles message-level policies. **HTTPS/mTLS** secures the channel, **SOAP Faults** represent protocol/business errors, and the application governs **retries/idempotency**.

Thoroughly test wire requests/responses, timeouts, non-Fault HTTP errors, certificates, proxies, and concurrency. When advanced connection pooling or observability is needed, intentionally swap to a pooling sender and keep contract tests intact instead of ad-hoc extending a simple transport adapter.
