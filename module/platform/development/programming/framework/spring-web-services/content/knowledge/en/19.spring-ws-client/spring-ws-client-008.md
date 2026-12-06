# `WebServiceMessageExtractor` and Reading Responses While the Connection Is Open

In Spring Web Services (Spring-WS), SOAP clients typically call `WebServiceTemplate.marshalSendAndReceive(...)` and receive a Java object. That is convenient when the entire response structure is mapped cleanly via JAXB. However, when you need to **read the payload directly**, inspect SOAP Headers, build domain DTOs decoupled from JAXB, or consume XML in a custom way, Spring-WS provides a key extension point: **`WebServiceMessageExtractor<T>`**.

What matters deeply is not only the syntax of `extractData(...)`, but also **the lifecycle of the response and connection**. `WebServiceTemplate` manages sending the request, receiving the response, handling SOAP Faults, and closing transport resources. The extractor runs synchronously while the response is still within the scope managed by the template. If an extractor returns a `Source`, `InputStream`, or lazily parsed XML object to be read **after the method returns**, the data may no longer be readable—or behavior may depend on whether the message factory buffered the entire message, causing bugs that only surface in a different environment.

This lesson belongs to the **Spring-WS Client** chapter in the **SPRING_WEB_SERVICES** module, in the context of **contract-first** SOAP development with XSD/WSDL, JAXB/OXM, endpoints, SOAP Faults, interceptors, XML security, WS-Security, TLS/certificates, and interoperability testing. The overarching rule is:

> **Inside `extractData(WebServiceMessage)`, read, validate, and convert the response into an independently usable value. Never pass ownership of streams or messages managed by `WebServiceTemplate` out of the callback.**

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `WebServiceMessageCallback` from `WebServiceMessageExtractor<T>` in `WebServiceTemplate.sendAndReceive(...)`.
2. Describe when a response is received, extracted, checked for Faults, and finalized in Spring-WS.
3. Implement an extractor using JAXB/OXM to return an immutable DTO or business result without retaining `Source` after the connection closes.
4. Explain why `getPayloadSource()`, `SoapMessage`, `InputStream`, or `Attachment` must not be returned for deferred reading.
5. Handle responses missing payloads, wrong QNames, XSD violations, abnormal SOAP Headers, and SOAP Faults at the right layer.
6. Choose among `marshalSendAndReceive(...)`, custom extractors, and streaming parsers across different response sizes.
7. Coordinate SOAPAction, HTTP/TLS, WS-Security, timeouts, and retries without introducing side effects or data leaks.
8. Write `MockWebServiceServer` tests and real transport tests verifying data is consumed within the valid lifecycle.

## 2. Where the extractor fits in a SOAP call's lifecycle

Normal flow:

```mermaid
sequenceDiagram
    participant App as Business code
    participant T as WebServiceTemplate
    participant C as Request callback
    participant S as SOAP service
    participant X as WebServiceMessageExtractor
    App->>T: sendAndReceive(uri, callback, extractor)
    T->>T: Create request WebServiceMessage
    T->>C: doWithMessage(request)
    C-->>T: SOAP Body/Header/Action written
    T->>S: Send SOAP over transport
    S-->>T: HTTP/SOAP response
    T->>T: Receive message, check errors/Fault per policy
    alt Response allowed to extract
        T->>X: extractData(response message)
        X->>X: Read Source/JAXB/Header while still valid
        X-->>T: Detached DTO or materialized value
        T-->>App: Return result T
    else SOAP Fault or transport error
        T-->>App: Exception / Fault handling
    end
    Note over T: Template finishes and cleans up owned resources
```

This diagram shows the **logical lifecycle**. With some message factories, the response may be buffered into DOM/SAAJ before the extractor runs; with streaming strategies, the XML source may tie directly to the open transport. Regardless of implementation details, application code **must never rely on streams staying alive after `sendAndReceive(...)` returns**.

### Who owns which resources?

| Resource | Typically managed by | Safe to return directly from extractor? |
|---|---|---|
| `WebServiceConnection`/HTTP response body | `WebServiceTemplate` and transport | **No** |
| Response `WebServiceMessage` | Template processing lifecycle | **No** |
| `Source` from `getPayloadSource()` | Message factory / XML reader | **No**, unless actively copied into an independent resource |
| Attachment stream | MIME message/transport or attachment provider | **No**; read/copy while valid |
| Fully unmarshalled JAXB response object | Application code once created by extractor | **Yes**, provided no lazy references to streams remain |
| Immutable value-only DTO | Application code | **Yes** |
| Bounded fully copied `byte[]`/`String` | Application code | Yes, if policy allows and size is bounded |

**"While the connection is open"** is a mnemonic meaning the extractor runs **before the template's completion/cleanup phase**—not a guarantee that a physical TCP socket stays open throughout the entire callback. What matters is that **the response/message ownership scope has not ended**.

## 3. Two symmetric interfaces

Spring-WS provides two key interfaces for custom send–receive calls:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.client.core.WebServiceMessageExtractor;

// Conceptual signatures from Spring-WS:
// Callback writes/configures the request before sending.
void doWithMessage(WebServiceMessage message)
    throws java.io.IOException,
           javax.xml.transform.TransformerException;

// Extractor reads the response during the call.
T extractData(WebServiceMessage message)
    throws java.io.IOException,
           javax.xml.transform.TransformerException;
```

These are **illustrative signatures**, not standalone compilable Java files because the methods sit outside an enclosing class/interface. Their roles:

- `WebServiceMessageCallback`: receives the **request message** before sending; writes the XML Body, sets `SOAPAction`, and adds contract headers.
- `WebServiceMessageExtractor<T>`: receives the **response message** once obtained by the template; converts the XML response into a lifecycle-independent type `T`.
- `T` can be a JAXB object, domain record, `Optional<DomainResult>`, aggregated summary, or copied data structure.
- The extractor does not open or close HTTP connections, nor does it own the raw response lifecycle.

Commonly used method:

```java
<T> T sendAndReceive(
    String uri,
    WebServiceMessageCallback requestCallback,
    WebServiceMessageExtractor<T> responseExtractor
);
```

This is a **generalized signature**; the real API has overloads with and without a URI and additional parameters depending on version. Here we use the explicit-URI overload.

### Comparison with `marshalSendAndReceive(...)`

| Call style | Request side | Response side | When to use |
|---|---|---|---|
| `marshalSendAndReceive(request)` | Configured marshaller | Configured unmarshaller | Standard JAXB SOAP request/response |
| `marshalSendAndReceive(uri, request, callback)` | JAXB + callback adding Headers/Action | JAXB | Need SOAP Headers or `SOAPAction`, output remains JAXB |
| `sendAndReceive(uri, callback, extractor)` | Callback builds request | Extractor reads response | Selective extraction, reading headers, custom XML parsing, or shaping output |
| Raw HTTP/stream SOAP code | Hand-built entirely | Hand-managed entirely | Only for special needs; you own all protocol/security/resource handling |

**Do not introduce an extractor solely to set `SOAPAction`.** When JAXB mapping suffices, `marshalSendAndReceive(...)` with a `WebServiceMessageCallback` is simpler and safer.

## 4. Contract-first: XSD/WSDL defines what must be read

Suppose a SOAP service publishes `GetOrderStatus`. Payload namespace:

```text
urn:example:orders:v1
```

Abbreviated `orders-v1.xsd` schema:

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
                <xs:element name="note" type="xs:string"
                            minOccurs="0"/>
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

A document/literal WSDL has input message `wsdl:part element="ord:GetOrderStatusRequest"`, output `element="ord:GetOrderStatusResponse"`, and may declare a `wsdl:fault` bound to `ord:OrderNotFoundFault`.

```text
Input QName:
{urn:example:orders:v1}GetOrderStatusRequest

Output QName:
{urn:example:orders:v1}GetOrderStatusResponse

Business fault detail QName:
{urn:example:orders:v1}OrderNotFoundFault
```

**The extractor must trust the agreed contract**, not arbitrary tag layouts sent by a random partner. If the response has a different QName, lacks required elements, or uses the wrong namespace, treat it as a contract/validation error rather than guessing.

### Sample SOAP 1.1 response

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:requestId>REQ-101</ord:requestId>
            <ord:orderId>ORD-200</ord:orderId>
            <ord:status>SHIPPED</ord:status>
            <ord:note>Delivered to carrier</ord:note>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

The prefix `ord` is merely an alias for the namespace. A response using `x:GetOrderStatusResponse` with `xmlns:x="urn:example:orders:v1"` carries the exact same QName and must be processed identically.

## 5. Configuring a SOAP client with JAXB/OXM

For Spring Boot 3 / Spring-WS 4 (Jakarta stack), configure `Jaxb2Marshaller` and `WebServiceTemplate` beans. Typical dependencies are the Spring Web Services starter and a BOM-managed compatible JAXB runtime.

```java
package org.example.orders.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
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

Assume `org.example.orders.contract` holds the XSD-generated JAXB model with matching `ObjectFactory`/`jaxb.index`. If using `setClassesToBeBound(...)` instead of `setContextPath(...)`, ensure all required global elements and bindings are registered. For JAXB types lacking `@XmlRootElement`, XJC generates `JAXBElement<T>` via `ObjectFactory`; the request callback must marshal the **root element with the right QName**, never inventing tag names from class names.

**Security and operations note:** this is a minimal configuration to illustrate JAXB. A production client also requires transport **connect/read timeouts**, TLS truststores/hostname verification, potentially mTLS client certificates, outbound/inbound WS-Security, and a retry policy. Never hardcode production URLs, secrets, or private-key paths in code.

### `@EnableWs` is unnecessary on a pure SOAP client

`@EnableWs` activates **server-side endpoint annotation** infrastructure. An application only calling SOAP via `WebServiceTemplate` does not need `@EnableWs` to use an extractor. Avoid mixing server SOAP configuration into a pure client application.

## 6. Complete example: sending a JAXB request, extracting an independent DTO

Suppose XJC generates `GetOrderStatusRequest` and `GetOrderStatusResponse` with proper JAXB root mappings. This example uses `Jaxb2Marshaller` to **write the request payload in the callback** and **read the response immediately inside the extractor**.

```java
package org.example.orders.client;

import java.io.IOException;
import javax.xml.transform.Source;

import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.client.core.WebServiceMessageExtractor;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class OrderStatusClient {

    private static final String SOAP_ACTION =
        "urn:example:orders:GetOrderStatus";

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller marshaller;
    private final String endpointUri;

    public OrderStatusClient(
            WebServiceTemplate template,
            Jaxb2Marshaller marshaller,
            String endpointUri) {

        this.template = template;
        this.marshaller = marshaller;
        this.endpointUri = endpointUri;
    }

    public OrderStatusSnapshot getStatus(
            GetOrderStatusRequest request) {

        WebServiceMessageCallback callback = message -> {
            marshaller.marshal(
                request,
                message.getPayloadResult()
            );

            if (message instanceof SoapMessage soap) {
                soap.setSoapAction(SOAP_ACTION);
            }
        };

        WebServiceMessageExtractor<OrderStatusSnapshot>
                extractor = message -> {

            Source payload = message.getPayloadSource();
            if (payload == null) {
                throw new IOException(
                    "Expected GetOrderStatusResponse payload"
                );
            }

            Object bound = marshaller.unmarshal(payload);

            // In JAXB generated code, global elements may
            // be represented as JAXBElement<T>.
            if (bound instanceof jakarta.xml.bind.JAXBElement<?> e) {
                bound = e.getValue();
            }

            if (!(bound instanceof GetOrderStatusResponse result)) {
                throw new IllegalStateException(
                    "Unexpected SOAP response type"
                );
            }

            // Return an independent snapshot; do not retain Source/message.
            return new OrderStatusSnapshot(
                result.getRequestId(),
                result.getOrderId(),
                result.getStatus()
            );
        };

        OrderStatusSnapshot snapshot = template.sendAndReceive(
            endpointUri,
            callback,
            extractor
        );

        if (snapshot == null) {
            throw new IllegalStateException(
                "Remote service returned no SOAP response"
            );
        }

        return snapshot;
    }

    public record OrderStatusSnapshot(
        String requestId,
        String orderId,
        String status
    ) {}
}
```

**Compilation assumptions:** `GetOrderStatusRequest` and `GetOrderStatusResponse` are imported from the generated contract package; `OrderStatusSnapshot` is a nested record; Spring-WS/OXM, Jakarta JAXB runtime, and package mappings are present. This snippet cannot run standalone without the XSD model, endpoint URI, and bean wiring.

### Key design highlights

1. `request` is per-call data—never reused or mutated concurrently across threads.
2. The callback marshals the request into `message.getPayloadResult()` while the template manages the message.
3. `SOAPAction` is set on `SoapMessage` per binding—never by adding `<SOAPAction>` inside the SOAP Body.
4. The extractor **reads `getPayloadSource()` immediately upon invocation**.
5. JAXB finishes unmarshalling before the lambda returns; `Source` never escapes.
6. `JAXBElement<?>` is unwrapped since XJC may generate global elements that way.
7. The record holds only materialized `String` values with zero references to the SOAP message/stream.
8. The code checks the response type instead of blindly casting and exposing a cryptic `ClassCastException`.
9. For contracts requiring a response, `null` from the template is treated as an error rather than masked as an empty result.

**Intentionally omitted:** XSD validation, correlation ID verification, translating SOAP Faults to domain errors, TLS/WS-Security, and integration tests. Subsequent sections layer those on without breaking message lifecycles.

## 7. Why never return `Source` directly from an extractor?

A short bug that easily hides in test environments:

```java
Source leakedSource = template.sendAndReceive(
    endpointUri,
    requestCallback,
    response -> response.getPayloadSource()
);

// Dangerous: reading Source after the template
// has finished and closed the response/connection.
transformer.transform(leakedSource, result);
```

The issue is not that `Source` always invalidates immediately across every implementation. The issue is that **the API gives callers no ownership or lifetime guarantee for underlying response data sources**. If an implementation returns a pre-buffered `DOMSource`, tests might accidentally pass; when switched to a streaming parser or another attachment/transport layer, it fails with "stream closed", truncated data, or XML parse errors.

### Breakdown by `Source` type

| Source kind | Characteristics | Risk if read after callback |
|---|---|---|
| `StreamSource` wrapping `InputStream`/`Reader` | Single-pass, stream-backed | Stream closed or consumed, deferred failure |
| `SAXSource` | Backed by `XMLReader`/`InputSource` | Parser and underlying stream unavailable |
| `StAXSource` | Bound to cursor/event reader | Cursor closed/consumed, not replayable |
| `DOMSource` | Often pre-buffered XML tree | Appears to work, yet violates long-term ownership contract |
| Custom message factory `Source` | Implementation-dependent | Cannot safely assume lifetime from the interface |

**Never use "it worked with SAAJ" as proof it is safe for every message factory.** Write portable clients: consume and transform data *inside* the extractor.

### An asynchronous anti-pattern

```java
WebServiceMessageExtractor<java.util.concurrent.CompletableFuture<String>>
        badExtractor = message -> {

    Source source = message.getPayloadSource();

    return java.util.concurrent.CompletableFuture.supplyAsync(() -> {
        // No guarantee source remains valid on this worker thread.
        return parseLater(source);
    });
};
```

This is **anti-pattern code**; `parseLater` is intentionally undefined to highlight the lifetime flaw. The extractor returns a `CompletableFuture` immediately, allowing the template to close resources before the worker reads the XML.

If asynchronous processing is desired:

1. **Read completely or extract a minimal DTO** inside the extractor.
2. Return the message-independent DTO/snapshot.
3. Hand off that DTO to another executor or queue for downstream work.
4. For durable work, persist a snapshot/job record in an appropriate data store—never pass references to the SOAP response.

## 8. Three safe extraction strategies: typed objects, XML copy, streaming aggregation

Not every application needs the same output shape. Use **the lightest form that satisfies business needs**.

### 8.1. Approach A — Unmarshal via JAXB and return a domain snapshot

Preferred for clear XSD/WSDL contracts:

```java
WebServiceMessageExtractor<OrderStatusSnapshot> extractor =
    message -> {
        Object value = marshaller.unmarshal(
            message.getPayloadSource()
        );
        if (value instanceof jakarta.xml.bind.JAXBElement<?> e) {
            value = e.getValue();
        }
        GetOrderStatusResponse response =
            (GetOrderStatusResponse) value;

        return new OrderStatusSnapshot(
            response.getRequestId(),
            response.getOrderId(),
            response.getStatus()
        );
    };
```

Pros: data is converted into application-owned values, easy to test, holds no transport handles. Cons: JAXB can materialize large object trees; XSD validation is still required if the contract enforces constraints JAXB omits.

### 8.2. Approach B — Materialize XML into a String (only when genuinely needed)

```java
import java.io.StringWriter;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamResult;

WebServiceMessageExtractor<String> extractor = message -> {
    if (message.getPayloadSource() == null) {
        return "";
    }

    StringWriter writer = new StringWriter();

    TransformerFactory factory =
        TransformerFactory.newInstance();

    // Factory/parser must be hardened when handling
    // untrusted data per your actual implementation.
    factory.newTransformer().transform(
        message.getPayloadSource(),
        new StreamResult(writer)
    );

    return writer.toString();
};
```

Here `String` is detached from the stream. However, this approach **is not automatically safe**:

- It can allocate a huge XML copy on the heap, increasing GC and latency.
- The returned string may contain PII, payment data, or Body credentials.
- XML serialization may alter prefixes/whitespace while keeping QNames intact.
- `TransformerFactory` must be hardened against external resource access; never enable untrusted XSLT or arbitrary resolvers.
- Enforce size limits **before** copying and apply masking/retention rules if XML is persisted.

Use this only for approved purposes such as synthetic-payload interoperability tests. In production, prefer returning DTOs or selective metadata.

### 8.3. Approach C — Bounded streaming aggregation while the stream is valid

A report response with thousands of rows can be **stream-parsed** to compute totals/counts without materializing the entire object graph. Principle:

```text
extractData(response):
    source = response.getPayloadSource()
    create namespace-aware, hardened parser suited to source
    verify root QName and enforce node/depth limits
    within the same callback:
        read elements sequentially
        update local totals/counts
    close parser/reader owned by the callback
    return immutable Summary(count, total)
```

This is a **conceptual algorithm**, not complete StAX code: the `Source` type produced by the message factory dictates whether a StAX reader can wrap it directly or needs an adapter. Never pass a `StAXSource` to a second parser assuming the cursor can be re-read.

When data is signed or encrypted SOAP, let the framework/security policy verify/decrypt before trusting contents; custom streaming must stay compatible with security ordering and resource limits.

## 9. Working with `JAXBElement`, `@XmlRootElement`, and QNames

XJC can generate JAXB code in several shapes:

- Classes annotated with `@XmlRootElement`.
- Complex-type classes where the **global element** is represented via `ObjectFactory` and `JAXBElement<T>`.
- `package-info.java` carrying `@XmlSchema` defining the JAXB package's default namespace.
- Fields using `@XmlElement`, `@XmlElementRef`, or schema adapters.

An extractor should recognize that **the wire root QName** defines the payload, not the Java class name.

Example when a global element uses `JAXBElement`:

```java
Object bound = marshaller.unmarshal(
    message.getPayloadSource()
);

if (bound instanceof jakarta.xml.bind.JAXBElement<?> element) {
    javax.xml.namespace.QName name = element.getName();

    javax.xml.namespace.QName expected =
        new javax.xml.namespace.QName(
            "urn:example:orders:v1",
            "GetOrderStatusResponse"
        );

    if (!expected.equals(name)) {
        throw new IllegalStateException(
            "Unexpected SOAP payload QName"
        );
    }

    bound = element.getValue();
}
```

If `bound` is an `@XmlRootElement` class and you need to verify the root QName **before** unmarshalling, read the root from an XML parser or message metadata without consuming the stream twice. Avoid calling `getPayloadSource()` to inspect it and then calling JAXB on **the same streaming `Source`** if the first parser already consumed the stream.

### `javax.xml.namespace.QName` differs from `jakarta.xml.bind`

On Java 17 / Spring Boot 3 / Spring-WS 4:

- JAXB annotations/runtime use `jakarta.xml.bind.*`.
- `QName` stays in `javax.xml.namespace.QName` because it is a core JDK XML API.
- `Source` and `Transformer` stay in `javax.xml.transform.*`.

Never blindly replace every `javax.xml` package with `jakarta.xml`. Manage library versions via your BOM and compatible generated code.

## 10. XSD validation inside or before the extractor

**Successful reading does not mean XSD-valid.** JAXB can unmarshal XML without enforcing every `minOccurs`, `maxOccurs`, `pattern`, or sequence rule unless schema validation is enabled.

In Spring OXM, configure `Jaxb2Marshaller` with a schema:

```java
@Bean
public Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("org.example.orders.contract");
    marshaller.setSchema(
        new org.springframework.core.io.ClassPathResource(
            "xsd/orders-v1.xsd"
        )
    );
    return marshaller;
}
```

`setSchema(...)` enables OXM schema validation on operations that support it. Test actual behavior with your JAXB provider, bindings, and configured error handler; never assume merely setting the property guarantees every SOAP response is validated as expected.

Another option is JAXP payload validation prior to unmarshalling, noting:

1. **Never consume a streaming `Source` twice.** If validating against XSD before JAXB reads it, use buffering/copying or a supporting pipeline.
2. A compiled `Schema` from a trusted XSD can be cached and reused; `Validator` is stateful, so obtain a fresh instance per validation.
3. Disable or strictly control external DTD/schema access and `xs:import` per policy.
4. Cap XML size and depth to prevent DoS.
5. XSD only checks structure and types—it **never authenticates callers** or replaces WS-Security Signatures.
6. When response schemas evolve across versions, select the version from a trusted contract and QName—never fetch schemas dynamically from `xsi:schemaLocation` supplied by a remote server.

### Return clear contract errors

If a provider sends `{urn:example:orders:v2}GetOrderStatusResponse` while the client supports only `v1`, treat it as a **contract mismatch** rather than rewriting the QName to continue. If required elements are missing, log category `INVALID_SOAP_RESPONSE`/`SCHEMA_MISMATCH` and emit safe metrics; never log raw XML containing partner data.

## 11. Reading SOAP Headers right inside the extractor

SOAP responses may carry `wsa:RelatesTo`, correlation IDs, or business headers. If you need to read those headers, process them **before the extractor returns**, just like the payload.

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <ctx:ServerContext>
            <ctx:correlationId>corr-101</ctx:correlationId>
        </ctx:ServerContext>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:requestId>REQ-101</ord:requestId>
            <ord:orderId>ORD-200</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

Helper example that **only locates the header block** without parsing children:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public static SoapHeaderElement findServerContext(
        WebServiceMessage message) {

    if (!(message instanceof SoapMessage soap)) {
        throw new IllegalStateException(
            "Expected SOAP response"
        );
    }

    SoapHeader header = soap.getSoapHeader();

    QName name = new QName(
        "urn:example:context:v1",
        "ServerContext"
    );

    Iterator<SoapHeaderElement> matches =
        header.examineHeaderElements(name);

    if (!matches.hasNext()) {
        return null;
    }

    SoapHeaderElement element = matches.next();

    if (matches.hasNext()) {
        throw new IllegalStateException(
            "Duplicate ServerContext header"
        );
    }

    return element;
}
```

**Warning:** this helper returns `SoapHeaderElement`, which is a view into the response message. **Call and read it strictly inside the extractor**, never returning the element to outer code. To return a correlation ID, parse the value into a bounded `String` and place it into the DTO snapshot.

Outline example:

```java
WebServiceMessageExtractor<OrderStatusWithContext> extractor =
    message -> {
        SoapHeaderElement contextHeader =
            findServerContext(message);

        String correlationId =
            parseAndValidateCorrelationId(contextHeader);

        GetOrderStatusResponse response =
            unmarshalExpectedResponse(message);

        return new OrderStatusWithContext(
            correlationId,
            response.getRequestId(),
            response.getOrderId(),
            response.getStatus()
        );
    };
```

`parseAndValidateCorrelationId`, `unmarshalExpectedResponse`, and `OrderStatusWithContext` are application helpers/models; this snippet illustrates the pattern rather than a standalone Java file. The `ServerContext` header extends beyond section 4's Body XSD; in a real contract, define a header XSD element and matching WSDL `soap:header`/policy.

### Business headers are not authenticated identity

A `sourceSystem` or `tenantHint` field in a SOAP Header can be arbitrarily forged by a sender. Never rely on it for authorization or caller identity without verifying via TLS/mTLS, HTTP authentication, WS-Security, and authorization rules. An extractor is a **data-reading hook**, not proof that every header is trustworthy.

## 12. SOAP Fault handling: does the extractor get called?

This is a critical distinction when using `WebServiceTemplate`.

Under typical configuration with a SOAP message factory, the template **checks for SOAP Faults** and invokes `FaultMessageResolver` (commonly throwing `SoapFaultClientException`) **before treating the reply as a normal business response**. Therefore, an extractor written for `GetOrderStatusResponse` should not expect to be invoked with a `soap:Fault` payload.

Sample SOAP 1.1 Fault:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order was not found</faultstring>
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

If client code looks like:

```java
try {
    OrderStatusSnapshot snapshot =
        orderStatusClient.getStatus(request);
    return snapshot;
} catch (org.springframework.ws.soap.client.SoapFaultClientException ex) {
    // Handle SOAP Fault explicitly per contract.
    throw translateFault(ex);
}
```

then `translateFault(ex)` should be an application-defined domain error translator; never regex-parse `ex.getMessage()` or `faultstring` to infer business error codes.

### 12.1. SOAP Faults and HTTP errors differ

| Scenario | Layer checking it | Result |
|---|---|---|
| SOAP Fault from SOAP server | SOAP message / Fault resolver | Typically becomes `SoapFaultClientException` |
| HTTP 401/403 | HTTP security / gateway | May have no SOAP Envelope to extract |
| TCP timeout, TLS handshake failure | Transport | Connection exception, no valid SOAP response |
| HTTP 500 carrying a valid SOAP Fault | SOAP binding/transport + Fault handling | Must follow SOAP/HTTP rules, not status code alone |
| HTTP 200 response with wrong Body QName | Extractor / unmarshaller / contract | Content error despite HTTP success |
| Malformed XML | XML parser / message factory | Fails before extractor runs |

Never treat `HTTP status == 200` as proof of a valid SOAP response. Conversely, never assume every HTTP 500 contains a SOAP Fault; inspect the actual response body.

### 12.2. Can you use a custom `FaultMessageResolver`?

Yes. When typed business exceptions are needed, a custom `FaultMessageResolver` can inspect the SOAP Fault and map `detail` per the XSD. However, that resolver must also **read the detail within the current message lifecycle**, never retaining `SoapFaultDetail` or `Source` for deferred processing.

Do not move Fault detection into a normal extractor while disabling Fault handling just to avoid exceptions. Replacing the fault resolver is an architectural decision that must be tested across SOAP 1.1/1.2, fault codes/details, transport errors, and security.

## 13. Empty responses, one-way calls, and `null`

Depending on the WSDL, a SOAP operation may return a business response, an empty output, or be one-way. `WebServiceTemplate.sendAndReceive(...)` can return `null` when no response was extracted; client logic must never coerce every `null` into "success".

Distinguish:

1. **Mandatory request–response operation:** WSDL defines `GetOrderStatusResponse` output. If the template returns `null` or the extractor finds no payload, treat it as a protocol/contract error.
2. **Empty SOAP Body inside a valid SOAP Envelope:** the message exists yet `getPayloadSource()` lacks any business element; handle according to the contract.
3. **One-way operation:** do not force an extractor to read a non-existent response Body; use an appropriate one-way send API when no SOAP reply is expected.
4. **HTTP 202 Accepted:** transport acknowledgment does not guarantee background work succeeded; use status queries or callbacks if business logic requires confirmation.
5. **Timeout after server execution:** the client may miss the SOAP response even though the server processed the request; retries must consider idempotency.

Example guard:

```java
WebServiceMessageExtractor<OrderStatusSnapshot> extractor =
    message -> {
        if (message.getPayloadSource() == null) {
            throw new java.io.IOException(
                "Expected non-empty SOAP Body"
            );
        }
        // Proceed to unmarshal and build snapshot here.
        return extractOrderStatus(message);
    };
```

`extractOrderStatus` is an application helper to implement. The goal is **making contract expectations explicit**, never silently turning an empty reply into a misleading empty object.

## 14. Attachments, MTOM, and short-lived resources

Some SOAP contracts return files, images, reports, or documents over MTOM/SwA. The XML payload can reference MIME attachments. Attachment contents often expose their own streams or `DataHandler`, yet those sources can still depend on the template-managed message or transport.

Anti-pattern:

```java
WebServiceMessageExtractor<java.io.InputStream> extractor =
    message -> {
        // Suppose we grab a stream from a MIME attachment.
        return obtainAttachmentStream(message);
    };

// Reading the stream after sendAndReceive can fail.
java.io.InputStream stream =
    template.sendAndReceive(endpointUri, callback, extractor);
```

`obtainAttachmentStream` is a hypothetical helper illustrating the anti-pattern, not a `WebServiceMessage` API.

The right approach depends on size and requirements:

- For small attachments, perform a **bounded read** inside the extractor and return `byte[]`/DTO if policy allows.
- For large attachments, **stream-copy directly** inside the extractor to an application-owned destination (such as a protected temp file or storage stream), returning only the **path/ID/metadata** after copying and verification finish.
- Avoid loading huge files onto the heap out of convenience.
- Enforce limits on size, content type, checksums, duration, and attachment count.
- For sensitive data, encrypt at rest, enforce access controls, purge temp files, and scan for malware if required.
- Never expose internal file paths in SOAP Faults or logs.

With retries, never overwrite a destination file being read concurrently; use unique safe names/IDs and atomic operations. Closing streams **opened by the application** remains the application's responsibility; do not confuse that with the template closing transport connections.

## 15. Connections, timeouts, and resource cleanup timing

`WebServiceTemplate` typically uses a `WebServiceMessageSender` to communicate over HTTP or another transport. The sender opens connections, sends, and receives; the template orchestrates execution and then **cleans up resources it owns**.

```text
[Create SOAP request]
      ↓
[Callback writes request]
      ↓
[Sender opens/prepares transport, sends]
      ↓
[Receive response or Fault]
      ↓
[Extractor runs within message scope]
      ↓
[Template finishes, cleans up transport]
      ↓
[Business code receives snapshot]
```

**Never perform a new network call inside an extractor just to "keep the connection open".** That adds complexity, deadlock/timeout risks, and muddies resource ownership. Extractors should focus solely on converting the response into a result, not driving transport.

### Timeouts and response reading interact

| Timeout / limit | Purpose | If omitted |
|---|---|---|
| Connect timeout | Caps time to establish connection | Threads can hang waiting on network |
| Read/response timeout | Caps waiting/reading response data | Calls stall when remote stops sending |
| Total business deadline | End-to-end cap including parse/extract | Large XML still delays callers even after bytes arrive |
| Body/attachment size limit | Prevents unbounded heap/disk/CPU usage | DoS or runaway cost |
| Connection pool limits | Controls concurrency under load | Pool exhaustion, queued requests |
| Retry budget/backoff | Avoids amplifying remote failures | Retry storms and duplicate side effects |

Exact configuration depends on the sender: `HttpComponentsMessageSender`, Java HTTP stack senders, or other transports expose different timeout/pooling APIs across Spring-WS and HTTP client versions. Never copy legacy Apache HttpClient 4 sender config into an HttpClient 5 stack without checking versions.

### Cancellation does not imply server rollback

If the client times out while the extractor reads the response, the server **may already have committed** the business transaction. For write operations, retries are only safe with contract-defined idempotency keys, transactions, and deduplication. Never use a blanket `shouldRetry=true` across all SOAP Faults and timeouts.

## 16. Thread safety: shared template, per-request data

Spring applications commonly inject `WebServiceTemplate` as a long-lived bean. That works when the template and its dependencies are fully configured before serving concurrent traffic, yet **does not guarantee safety** if developers mutate template state or share mutable callbacks/extractors across threads.

Proper pattern:

```java
public final class OrderStatusClient {

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller marshaller;

    // Both dependencies configured once.
    // Every getStatus(request) creates fresh callback and extractor.
}
```

Avoid:

```java
private WebServiceMessage lastResponseMessage;
private javax.xml.transform.Source currentSource;
private StringWriter sharedWriter;
private GetOrderStatusResponse currentResponse;
```

inside a singleton SOAP client. Those fields hold **per-request state** and are easily overwritten by concurrent threads. Adding `volatile`, `AtomicReference`, or `synchronized` around the whole client is rarely the right fix for a response-lifecycle bug.

### Objects requiring care under concurrency

- `WebServiceTemplate`: safe to reuse once configured; **never mutate** URI, marshaller, interceptors, or message sender mid-flight without explicit change management.
- `Jaxb2Marshaller`: safe as an initialized singleton bean; evaluate any stateful custom adapters, listeners, or marshaller properties.
- Raw JAXB `Marshaller`/`Unmarshaller`: never share one instance across threads; obtain one per operation.
- `Transformer`, `Validator`, `XMLStreamReader`, `StringWriter`, mutable `DOM`: per-call only; never share mutable instances.
- Message/Source/attachment: scoped to the current response; never cache references for later reading.
- Library-managed HTTP clients/pools: follow the sender's thread-safety contract and size pools/timeouts properly.
- Custom fault resolvers / client interceptors: never store `currentRequestId` or tokens in singleton fields.

A classic pitfall: using a singleton callback and setting `callback.currentOrderId` before each call. Thread A can end up marshalling Thread B's order ID. **Instantiate callbacks and extractors per invocation** or pass immutable state via constructors.

## 17. WS-Security, TLS, and response integrity

Successfully extracting a SOAP response does not prove its contents are **trustworthy**. Separate these layers:

1. **TLS/HTTPS:** protects the channel and verifies server certificate/hostname; mTLS can authenticate client certificates.
2. **HTTP authentication:** tokens or credentials per endpoint policy, possibly enforced at a gateway.
3. **WS-Security:** validates XML Signatures, Timestamps, Tokens, Encryption, and signed parts on the SOAP message.
4. **XSD contract validation:** checks XML structure and data types against the schema.
5. **Authorization / business semantics:** confirms the caller is permitted to act and the result makes business sense.

`WebServiceMessageExtractor` **does not verify** certificates, signatures, or replay protection by itself. When the partner requires WS-Security, configure client-side interceptors/crypto so messages are verified **before** business code trusts extracted data.

### 17.1. Reading SOAP Headers properly

A response may contain `wsse:Security`, `wsa:RelatesTo`, or `ctx:ServerContext`. Never treat arbitrary header text as authenticated identity. For signed messages, check policy requirements on **which parts must be signed**. A valid signature on one element does not guarantee integrity for unrelated fields.

Never rewrite prefixes, namespaces, or whitespace on signed XML assuming the signature stays valid. XML Signature canonicalization can break on altered namespace declarations even when business QNames match.

### 17.2. XML parsers and transformers must be hardened

If an extractor uses custom DOM/SAX/StAX/JAXP instead of preconfigured JAXB:

- Reject disallowed DTDs and external entities.
- Bound size, depth, node count, entity expansion, and processing time.
- Never fetch XSDs from arbitrary remote `xsi:schemaLocation` attributes.
- Verify the actual `TransformerFactory`, `XMLInputFactory`, `DocumentBuilderFactory`, and resolvers in use.
- Never log full SOAP Bodies/Envelopes, Headers holding tokens, or sensitive Fault details.
- Create parsers/transformers per use unless thread-safety is guaranteed by the API.
- Use synthetic test data; never copy production credentials into fixtures.

Being inside an "extractor" never exempts code from the SOAP client's overall security policy.

## 18. Combining callbacks and extractors with `SOAPAction`/Headers

For SOAP 1.1 HTTP bindings, `SOAPAction` is usually an HTTP header. Spring-WS lets you set it via `SoapMessage` in the callback:

```java
WebServiceMessageCallback callback = message -> {
    if (!(message instanceof SoapMessage soap)) {
        throw new IllegalStateException(
            "SOAP message required"
        );
    }

    soap.setSoapAction(
        "urn:example:orders:GetOrderStatus"
    );

    marshaller.marshal(
        request,
        soap.getPayloadResult()
    );
};
```

If the contract uses SOAP 1.2, encode the action according to the SOAP 1.2 binding/content type rather than merely changing the `SOAPAction` string while keeping a 1.1 Envelope.

### Creating SOAP Headers

```text
Callback:
    marshal JAXB request into SOAP Body
    write ClientContext into SOAP Header via JAXB/XML API
    set SOAPAction / addressing action per binding
    never modify content after an interceptor signs the message

Extractor:
    read response Body and needed headers immediately
    never store SoapMessage/SoapHeaderElement/Source
    return typed domain snapshot
```

When an outbound WS-Security interceptor is active, callback and interceptor must follow the expected message-creation/signing/verification order. Never place passwords, tokens, or private keys in unprotected custom SOAP Headers just because callbacks can write XML.

## 19. Testing extractors with `MockWebServiceServer`

For **SOAP clients**, Spring-WS supplies `MockWebServiceServer` to mock responses received by `WebServiceTemplate`. Unlike `MockWebServiceClient` (which tests **server endpoints**), this tool tests the **outbound SOAP client**.

Structural example:

```java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.Test;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;

class OrderStatusClientTest {

    @Test
    void extractsResponseBeforeTemplateReturns() {
        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource expectedRequest = new StringSource("""
            <o:GetOrderStatusRequest xmlns:o="urn:example:orders:v1">
                <o:requestId>REQ-101</o:requestId>
                <o:orderId>ORD-200</o:orderId>
            </o:GetOrderStatusRequest>
            """);

        StringSource response = new StringSource("""
            <x:GetOrderStatusResponse xmlns:x="urn:example:orders:v1">
                <x:requestId>REQ-101</x:requestId>
                <x:orderId>ORD-200</x:orderId>
                <x:status>SHIPPED</x:status>
            </x:GetOrderStatusResponse>
            """);

        server.expect(payload(expectedRequest))
              .andRespond(withPayload(response));

        OrderStatusSnapshot result = client.getStatus(request);

        org.junit.jupiter.api.Assertions.assertEquals(
            "REQ-101", result.requestId()
        );
        org.junit.jupiter.api.Assertions.assertEquals(
            "ORD-200", result.orderId()
        );
        org.junit.jupiter.api.Assertions.assertEquals(
            "SHIPPED", result.status()
        );

        server.verify();
    }
}
```

This is an **illustrative test method**, not a standalone JUnit class: `template`, `client`, and `request` must be wired in the fixture with appropriate beans/mocks; `OrderStatusSnapshot` may reference the nested record from section 6; XSD/JAXB classes and dependencies must be present.

What to verify:

- Request XML carries the right QName per XSD/WSDL.
- Response changing prefix `ord` → `x` while preserving namespace URI still parses.
- Extractor returns a snapshot holding **actual materialized data**.
- After `client.getStatus` returns, code reads record fields cleanly without any SOAP message.
- Tests never hardcode expectations on fixed XML prefixes.

**Note:** this test alone does not prove real sockets/response streams close at the right time; mock messages are typically in-memory objects. Proving lifetime/streaming issues requires integration tests with the real transport and message factory.

## 20. Test matrix: success, Faults, connection errors, and large payloads

| ID | Scenario | Expected outcome |
|---|---|---|
| P01 | SOAP response with valid QName/XSD | Extractor returns immutable snapshot |
| P02 | Response uses different prefix with same namespace | Identical outcome to P01 |
| P03 | SOAP Header contains valid correlation ID | Read inside callback, returns validated String |
| P04 | JAXB response wrapped in `JAXBElement<T>` | Unwrapped with verified type/root QName |
| P05 | Concurrent requests | Snapshots never mix requestId/orderId |
| N01 | Empty response Body on mandatory operation | Reports contract/protocol error; never returns "success" null |
| N02 | Response namespace `v2` while client supports `v1` | Contract mismatch; never coerced to v1 |
| N03 | Response missing required XSD field | XSD validation/contract test fails |
| N04 | SOAP Fault `OrderNotFoundFault` | Handled by Fault resolver; not treated as normal response |
| N05 | HTTP 401/403 | Transport/security error, possibly without SOAP message |
| N06 | TLS handshake/certificate failure | Business response extractor is never invoked |
| N07 | Reading `Source` after `sendAndReceive` | Integration test catches lifetime bug when stream-backed |
| N08 | Extractor returns `CompletableFuture` reading `Source` later | Design rejected; snapshot before returning |
| N09 | 500 MB attachment | Never buffered fully in heap; bounded stream copy to storage |
| N10 | Deeply nested XML | Parser enforces depth/size limits; no DoS |
| N11 | SOAP version mismatch | Protocol/binding error; never returns typed response |
| N12 | Invalid WS-Security Signature/Timestamp | Security layer rejects; data not trusted |
| N13 | Provider timeout after writing data | Retries use idempotency; no duplicate side effects |
| N14 | Response contains secrets/PII | Never logs raw payload or Fault |
| N15 | Extractor invoked with non-SOAP message | Type-checked; no unguarded cast |
| N16 | Template returns null due to missing response | Explicit policy per WSDL; never treated as success |

Good tests assert **the exact failure layer**, not merely "an exception was thrown". `SoapFaultClientException` means something entirely different from a timeout `WebServiceIOException`, and both differ from an `IllegalStateException` due to a wrong response QName.

## 21. Integration tests over real connections

`MockWebServiceServer` verifies marshalling/extraction logic, yet does not prove resource ownership on a **real network stack**. For "stream closed" bugs that only surface in production, test close to your deployment setup.

### Designing lifetime tests

1. Stand up a test SOAP server that returns an HTTP/SOAP response and deliberately closes the connection.
2. Use the same message factory and sender as production as closely as possible.
3. **Good case:** the extractor consumes the payload completely inside the callback and returns a record; after the server closes the connection, the record remains usable.
4. **Bad case to demonstrate risk:** attempt returning a `Source` or attachment stream and reading it afterward; keep strictly inside isolated tests and never deploy such code.
5. Test slow responses and large payloads against heap limits and read timeouts.
6. Test truncated responses, premature server closes, and broken chunked transfers: must raise transport/XML errors rather than returning partial data as valid.
7. Test SOAP Faults delivered over HTTP 500 per real SOAP binding.
8. Test TLS/mTLS, server certificates, hostname verification, and proxy forwarding.
9. Test connection pooling: after parse or timeout errors, connections are released and subsequent calls succeed.
10. Test concurrent clients to expose accidental shared mutable buffers in callbacks/extractors.

If a `DOMSource` happens to stay readable after the method returns, **do not conclude returning `Source` is valid design**. The goal is removing implementation coupling and always returning detached results.

### Latency diagnostics

Measure separately:

```text
request preparation / marshal
transport connect + send
remote processing + waiting
response receive
extractor unmarshal / parse / copy
business post-processing
```

A slow extractor (for example converting 50 MB of XML to a String and re-parsing it) holds transport resources longer than necessary. Emit per-stage metrics rather than logging whole SOAP Envelopes for timing.

## 22. Common mistakes when using `WebServiceMessageExtractor`

| Symptom | Possible cause | Fix |
|---|---|---|
| "Stream closed" after method returns | Returned `InputStream`/`Source` from extractor | Read/copy/unmarshal **inside the callback** |
| Mock tests pass, live HTTP fails | Mocks buffer DOM; production is stream-backed | Integration-test with real sender/message factory |
| `ClassCastException` on unmarshal | JAXB returned `JAXBElement<T>` or wrong type | Unwrap and verify type/QName |
| "Unexpected element" from JAXB | Namespace/root differs from XSD/JAXB metadata | Compare expanded QName and package `@XmlSchema` |
| Null response | Missing reply, one-way operation, transport/policy error | Check WSDL output; handle explicitly |
| Extractor not called when server returns Fault | `WebServiceTemplate` handles Faults first | Use `FaultMessageResolver`/`SoapFaultClientException` |
| HTTP 500 not parsed as Fault | Body is not SOAP or binding/transport mismatch | Check content type, version, error handling |
| Reading SOAP Header after callback fails | Retained `SoapHeaderElement`/`SoapMessage` outside | Extract metadata to String/record inside callback |
| XML consumed twice | Validated then unmarshalled on a streaming `Source` | Single pipeline or bounded buffer |
| Heap spikes on large responses | Converted XML to String/DOM/JAXB graph | Streaming aggregation or copy to storage |
| Fails only under high load | Shared mutable `StringWriter`/`Unmarshaller` | Per-call instances; immutable template config |
| Certificates/Signatures appear unchecked | Only unmarshalling; missing security config | Configure TLS/WS-Security interceptor per policy |
| Timeouts leak resources | Misconfigured sender/pool/timeouts/custom streams | Check transport, close ownership, deadlines |
| Retries duplicate transactions | Non-idempotent write operation | Idempotency key + DB transaction/dedup |
| `SOAPAction` matches, QName fails | Confused HTTP header with payload QName | Compare XSD/WSDL `wsdl:part/@element` |
| Logs contain PII | Raw XML logging in extractor/interceptor | Metadata-only logs, masking, retention |

### Sequential debugging workflow

1. Confirm URI, HTTP method, TLS/certificates, proxy, and authentication.
2. Inspect WSDL binding: SOAP 1.1 or 1.2, `SOAPAction`, and output QName.
3. Verify the callback marshalled the request properly without consuming the message prematurely.
4. Check whether the server returned an HTTP/SOAP message or a Fault/transport error.
5. Verify whether the extractor ran on the normal response path.
6. If JAXB fails, compare the response QName against JAXB context metadata.
7. If a stream fails after the method returns, immediately check whether the extractor leaked a `Source`/`InputStream`.
8. For large responses, profile parsing/copying/GC; never enable raw logging in production.
9. On security failures, inspect truststore/mTLS/WS-Security policies before "fixing" the XML Body.
10. Reproduce using an integration test with the real transport and message factory.

## 23. Hands-on lab: building a lifecycle-safe response-reading client

**Problem:** a partner exposes SOAP operation `GetOrderStatus`, taking `requestId` + `orderId` and returning `status`. It returns a SOAP Fault if the order does not exist. The client must read `status`, any correlation ID in the SOAP Header, verify the QName, never retain streams after returning, and support TLS/WS-Security per policy.

### Tasks

1. Generate JAXB classes from the `v1` XSD/WSDL and identify request/response root QNames.
2. Configure `Jaxb2Marshaller` matching the generated package.
3. Configure `WebServiceTemplate`, message factory, and sender per the SOAP binding.
4. Write `WebServiceMessageCallback` to marshal the request and set `SOAPAction`.
5. Write `WebServiceMessageExtractor<OrderStatusSnapshot>` to unmarshal inside the callback.
6. If the JAXB root is `JAXBElement`, verify `QName` and unwrap.
7. Detach the response into an immutable record; never return `WebServiceMessage`/`Source`/`SoapHeaderElement`.
8. Optional: read the `ctx:ServerContext` header in the extractor and return a validated correlation ID.
9. For responses lacking a payload, raise an error per WSDL instead of accepting `null` as success.
10. Handle `SoapFaultClientException` separately, mapping typed Fault details per XSD when present.
11. Write unit/integration tests with `MockWebServiceServer` and a real HTTP server.
12. Enable TLS certificate verification and security interceptors if required by the contract.
13. Test timeouts, truncated responses, large attachments, concurrency, and resource cleanup.
14. Log only operation codes, outcomes, durations, and sanitized correlation IDs—never raw Bodies.

### Evaluation scenarios

| Scenario | Situation | Verdict |
|---|---|---|
| A | Extractor returns `message.getPayloadSource()` and unmarshals outside | **Wrong lifecycle/ownership** |
| B | Extractor unmarshals and returns `OrderStatusSnapshot` | **Proper** |
| C | Extractor returns `CompletableFuture` so a worker reads `Source` later | **Unsafe** |
| D | Extractor copies a large attachment to bounded storage inside callback | **Proper with resource and security checks** |
| E | SOAP Fault handled via `SoapFaultClientException` | **Right direction**, map per contract |
| F | Client treats HTTP 200 as valid data without checking QName | **Insufficient** |
| G | JAXB returns `JAXBElement`, client checks QName and extracts value | **Proper** |
| H | Mock DOM tests pass so developer concludes leaking `Source` is always safe | **False inference** |
| I | Response uses a different prefix with the same namespace | **Still the same QName** |
| J | Request times out after server may have created order; client retries blindly | **Risk of duplicate side effects** |

### Self-check questions

1. Why does `WebServiceMessageExtractor<T>` take `WebServiceMessage` instead of just a Java DTO?
2. How do the responsibilities of `WebServiceMessageCallback` and `WebServiceMessageExtractor` differ?
3. Why might a `StreamSource` from `getPayloadSource()` be unreadable after `sendAndReceive`?
4. If a `DOMSource` still reads cleanly after the method returns, does that mean you are guaranteed ownership of `Source`?
5. On a SOAP Fault, does the extractor typically receive a normal response or does Fault handling run first?
6. When XJC generates `JAXBElement<T>`, what must be checked besides the Java class type?
7. When is `marshalSendAndReceive(...)` sufficient without a custom extractor?
8. Should you spawn a new thread from inside an extractor to keep parsing the old `Source`?
9. If the response SOAP Body is empty, did the operation necessarily succeed?
10. If a SOAP Header carries `tenantHint`, is that an authenticated caller identity?
11. For large/MTOM responses, how should attachments be transferred out safely?
12. Why do retries after read timeouts require idempotency?
13. Does a valid WS-Security signature guarantee every SOAP Header was signed?
14. What tests beyond `MockWebServiceServer` are needed to verify connection/stream behavior?
15. Should you log raw SOAP Bodies in production to debug "unexpected element" errors?

### Reference answers

1. So the application can read payloads, headers, and metadata directly from the managed response message.
2. Callback **writes the outgoing request**, whereas extractor **reads the incoming response**.
3. `Source` may back onto message/connection streams or readers that the template closes after the call.
4. No; that is an implementation detail, not an ownership contract.
5. The Fault resolver typically runs before the normal extractor under default configuration.
6. Check the global element QName (`namespaceURI + localName`) before unwrapping the value.
7. When JAXB request/response mapping suffices and only headers/actions need callback customization.
8. No; materialize the snapshot inside the callback first, then hand it to another thread.
9. No; base handling on WSDL output / one-way semantics and transport policies.
10. No; verify security and authorization separately.
11. Perform a bounded stream copy to safe storage inside the callback, returning an independent path/ID/metadata.
12. The server may have committed side effects before the client timed out; deduplication keys/transactions are needed.
13. No; verify signed parts against the policy.
14. HTTP/TLS integration tests using the real sender/message factory, stream-backed responses, and concurrency.
15. Not by default; prefer sanitized QName/correlation/error categories and synthetic-data tests.

## 24. Summary

**`WebServiceMessageExtractor<T>`** is the Spring Web Services extension point that lets clients read responses in a custom way **within `WebServiceTemplate`'s processing lifecycle**. Because `WebServiceMessage`, `Source`, streams, and attachments can be tied to transport or message-factory resources, **never retain them to read after the method returns**. Unmarshal JAXB, parse XML, perform bounded copies, or aggregate metrics **right inside the extractor**, then return an independently usable DTO or snapshot.

In **contract-first** SOAP development, the extractor must honor output QNames and XSD/WSDL; SOAP Faults go through dedicated fault handling; SOAP Headers, `SOAPAction`, SOAP versions, and JAXB mappings each have distinct responsibilities. Combined with TLS/certificates, WS-Security, parser hardening, timeouts, retry/idempotency, and both mock and live HTTP tests, this structure lets SOAP clients read responses reliably, avoid closed-stream bugs, and maintain crisp resource ownership boundaries.
