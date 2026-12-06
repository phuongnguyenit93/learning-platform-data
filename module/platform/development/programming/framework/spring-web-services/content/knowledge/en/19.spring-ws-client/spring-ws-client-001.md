# WebServiceTemplate and the Lifecycle of a Synchronous SOAP Call

## 1. Integration scenario: a Java application calling a partner SOAP system

Suppose an inventory management application written in Spring Boot must look up order status from a partner's ERP system. The ERP only exposes **SOAP/WSDL**, with no REST API. The partner provides:

- A WSDL describing the `GetOrder` operation and SOAP 1.1 binding over HTTPS.
- An XSD describing `GetOrderRequest`, `GetOrderResponse`, and several business error types.
- The service address, `SOAPAction` requirement, timeouts, and security policy.
- Possibly mTLS authentication, WS-Security UsernameToken, or XML Signature requirements.

The application needs to create a valid SOAP request, send it, wait for the response, convert the XML into a Java object, and return the result to the application service. One approach is concatenating XML manually and calling an HTTP client; however, that approach easily breaks namespaces, SOAP Envelopes, HTTP headers, Faults, certificates, and XML handling.

**`WebServiceTemplate`** in **Spring Web Services (Spring-WS)** handles most of that lifecycle. It is the synchronous client API that orchestrates **message factory, marshaller, transport, callback, interceptor, response extraction, and SOAP Fault handling**.

For example, a call at the application layer might look like:

```java
OrderSnapshot order = orderGateway.getOrder("ORD-1001");
```

Behind `orderGateway`, the SOAP client uses contract-generated JAXB request/response classes, so the domain service does not need to build `<soap:Envelope>` manually.

In the **SPRING_WEB_SERVICES** module, this lesson belongs to the **Spring-WS Client** chapter. Its focus is **`WebServiceTemplate` and the lifecycle of a synchronous SOAP call**, connecting directly to contract-first XSD/WSDL design, JAXB mapping, server-side endpoints, SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for reliable enterprise integration.

After this lesson, you will be able to:

1. Trace a `marshalSendAndReceive(...)` call from request creation to reading the response or error.
2. Configure `WebServiceTemplate` with a JAXB marshaller, `SaajSoapMessageFactory`, URI, and HTTP message sender.
3. Distinguish between callbacks, `ClientInterceptor`, transport, marshaller/unmarshaller, and fault resolver.
4. Configure SOAPAction/namespace/SOAP version to match the WSDL without ad-hoc XML concatenation.
5. Handle SOAP Faults, HTTP/TLS errors, timeouts, and retry/idempotency explicitly.
6. Test the client using `MockWebServiceServer` and supplement with real HTTP/WS-Security tests.

## 2. What `WebServiceTemplate` is and is not

`org.springframework.ws.client.core.WebServiceTemplate` is the client-side component of **Spring-WS**. It supports several SOAP invocation styles, most commonly:

- Sending a Java object using JAXB/OXM and receiving a Java object back with `marshalSendAndReceive(...)`.
- Sending an XML payload as a `Source` and receiving the result into a `Result` when direct XML control is needed.
- Using callbacks and response extractors to intervene at the SOAP message level.

It executes **a single synchronous message exchange on the calling thread**; it does not automatically become an asynchronous or reactive client just because the application uses Spring Boot.

| Component | Responsibility | Should not be misused for |
|---|---|---|
| `WebServiceTemplate` | Orchestrates client-side SOAP request–response | Does not define the XSD/WSDL contract itself |
| `WebServiceMessageFactory` | Creates and reads SOAP messages | Does not execute business logic or perform authorization checks |
| `SaajSoapMessageFactory` | Message factory implementation using SAAJ | Not a JAXB marshaller |
| `Jaxb2Marshaller` | Java object ↔ XML payload via JAXB | Does not create HTTP connections or perform mTLS authentication |
| `WebServiceMessageSender` | Connects/sends/receives messages over transport | Does not convert payload to domain objects |
| `WebServiceMessageCallback` | Modifies the request message before sending | Not a background callback running after the response |
| `ClientInterceptor` | Cross-cutting logic before/after the call and on Fault | Does not replace business validation |
| `FaultMessageResolver` | Interprets SOAP Faults on the client side | Does not handle all TCP/DNS/TLS errors |
| Mapper/domain gateway | Converts generated SOAP DTO ↔ application model | Should not depend on SOAP Envelope prefixes |

A `WebServiceTemplate` **does not generate Java classes from WSDL by itself**. For contract-first design, teams can use XJC/JAXB to generate classes from XSD, or use `Source` when JAXB is unnecessary. SOAP version, endpoint, and action details must come from the **partner's WSDL binding and policy**.

### 2.1. Why is it called a “Template”?

Following the *template* design pattern, the library owns the overall sequence:

1. Prepare the message.
2. Populate the payload and protocol details.
3. Let interceptors process it.
4. Open/use the connection to send.
5. Receive the response.
6. Classify the response, Fault, or error.
7. Read the content and release connection resources.

The application only supplies the parts that vary by use case, such as the JAXB object, URI, callback, or response extractor.

## 3. Sample contract: querying an order over SOAP 1.1

Before writing the client, you need to know the **exact XML payload** the partner accepts. Suppose an XSD has been reviewed:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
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
        <xs:element name="updatedAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Illustrative SOAP request:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

SOAP response:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-1001</ord:orderId>
      <ord:state>CONFIRMED</ord:state>
      <ord:updatedAt>2026-11-27T09:30:00+07:00</ord:updatedAt>
    </ord:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

For normal request–response exchanges, **the SOAP Body contains only the published business element** or a Fault on error. The application does not need to assemble the Envelope manually when using `Jaxb2Marshaller` and `WebServiceTemplate`.

### 3.1. Part of the WSDL binding directly relevant to the client

```xml
<!-- Illustrative snippet, not a complete WSDL. -->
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

This snippet assumes `wsdl` is `http://schemas.xmlsoap.org/wsdl/`, `soap` is `http://schemas.xmlsoap.org/wsdl/soap/`, and `tns` is the WSDL namespace. It indicates that **the operation is document/literal SOAP 1.1** with action `urn:example:orders:GetOrder`. This is an **illustrative URI**: a real client must use the published action.

**You must read both parts of the contract:** XSD determines the Body QName/data types, while the WSDL binding determines the protocol, SOAP action, endpoint, and Faults. Looking only at generated Java getters is not enough to configure a compatible client.

## 4. Full lifecycle of a `marshalSendAndReceive` call

Suppose the application calls:

```java
Object result = webServiceTemplate.marshalSendAndReceive(
        request,
        new SoapActionCallback("urn:example:orders:GetOrder"));
```

Conceptually, Spring-WS performs the following steps:

```mermaid
sequenceDiagram
    participant A as Application / SOAP gateway
    participant T as WebServiceTemplate
    participant J as JAXB marshaller
    participant M as SoapMessageFactory
    participant I as ClientInterceptor
    participant H as HTTP message sender
    participant S as Partner SOAP server
    A->>T: marshalSendAndReceive(request)
    T->>M: createWebServiceMessage()
    M-->>T: SOAP request message
    T->>J: marshal request into payload
    J-->>T: XML Body payload
    T->>T: WebServiceMessageCallback (SOAPAction/Header)
    T->>I: handleRequest(messageContext)
    I-->>T: continue or block per policy
    T->>H: send request to URI
    H->>S: HTTP/TLS + SOAP Envelope
    S-->>H: SOAP response / Fault / transport error
    H-->>T: response bytes
    T->>M: read response into SOAP message
    alt Successful SOAP response
        T->>I: handleResponse(...)
        T->>J: unmarshal response payload
        J-->>T: JAXB response object
        T-->>A: Java object
    else SOAP Fault
        T->>I: handleFault(...)
        T-->>A: fault resolver / exception
    else Transport error
        T-->>A: transport/IO exception
    end
```

This is a **responsibility diagram**, not a strict prescription of every internal call across all Spring-WS versions. The connection may be prepared earlier than marshalling, response/fault/error have distinct branches, and interceptors have completion hooks. When debugging, rely on the exact framework version in use.

### 4.1. Step 1 — Select the target URI

`WebServiceTemplate` can use:

- `setDefaultUri("https://partner.example.org/soap")` to provide a default address.
- A URI-parameterized overload such as `marshalSendAndReceive(String uri, Object request, WebServiceMessageCallback callback)` to select a specific target for that call.

`defaultUri` is the **destination address**, not a replacement for the XSD `targetNamespace`. The HTTP configuration URI and the XML namespace URI can be completely different.

Do not use a URI supplied directly by an end client to make arbitrary calls; doing so creates an **SSRF** risk. If multiple partners are needed, manage an allowlist of endpoints via configuration and verified identity.

### 4.2. Step 2 — Create the SOAP request message

`WebServiceTemplate` uses a `WebServiceMessageFactory` (for example `SaajSoapMessageFactory`) to obtain an empty message matching SOAP 1.1/1.2. The message factory determines the Envelope/Header/Body structure and supports SOAP-level operations.

Do not put `<soap:Envelope>` into a JAXB request DTO: JAXB marshals the DTO as the **payload**, while the message factory wraps it inside the Body.

### 4.3. Step 3 — Marshal the Java request to XML payload

`Jaxb2Marshaller` converts `GetOrderRequest` into XML with the exact QName, namespace, and element structure represented by the generated JAXB binding.

For example:

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1001");
```

Only when the JAXB class/binding matches will the XML look like:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
```

Successful marshalling **does not guarantee that XSD facets have been checked**, unless schema validation has been configured/applied. When integrating with external parties, validate against the contract or perform appropriate validation at the boundary.

### 4.4. Step 4 — Execute the request callback

`WebServiceMessageCallback` lets you modify the message **before sending**: set the SOAPAction, create a contract-defined SOAP Header, or attach a correlation ID. The callback does not send HTTP itself.

Common request callback tasks include:

- `new SoapActionCallback("...")`: sets the action using Spring-WS's mechanism.
- Writing SOAP Headers such as `CorrelationId` or WS-Addressing metadata.
- Attaching request-local information needed for the current message.

If the message uses XML Signature, the order **marshal → add Header → sign → send** must match the security policy. Do not alter signed content after the signing step.

### 4.5. Step 5 — `ClientInterceptor`s process the request

Interceptors can add safe logging, metrics, policy checks, or outbound WS-Security processing. Registration order matters, especially when one interceptor transforms the payload and another signs the XML.

Do not treat an interceptor merely as something "called before the API". It can have hooks for response, SOAP Fault, and cleanup; on the normal path, client-side interceptors are applied according to Spring-WS's chain rules.

### 4.6. Step 6 — Transport sends over HTTP/TLS

`WebServiceMessageSender` manages the connection to the server. For SOAP over HTTP, the sender determines how HTTP connections, timeouts, and TLS are handled depending on the implementation. `WebServiceTemplate` is not an HTTP connection pool.

Example SOAP 1.1 over HTTP:

```http
POST /soap HTTP/1.1
Host: partner.example.org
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

The actual HTTP metadata sent by the stack may differ in header ordering, prefixes, and charset. What matters is that **media type/Envelope/action match the binding**.

### 4.7. Step 7 — Receive and classify the response

The response can be:

1. A normal SOAP response containing `GetOrderResponse`.
2. A SOAP Fault containing `soap:Fault`.
3. A non-SOAP HTTP error, such as HTML from an API gateway or `415 Unsupported Media Type`.
4. No response received due to timeout, dropped connection, or TLS/DNS failure.

Not every HTTP 500 yields the same exception. SOAP over HTTP can return a Fault with HTTP 500, while a gateway can also return HTTP 500 without a SOAP Body. The client must distinguish **protocol-level Faults** from **transport errors**.

### 4.8. Step 8 — Unmarshal the response or throw an error

When the message is a normal response, the unmarshaller reads the XML payload and produces the JAXB result. If it is a SOAP Fault, the template's fault resolver typically handles it according to the configured policy—by default creating a `SoapFaultClientException`.

The **synchronous** call completes in one of the following ways:

- Returning a JAXB/domain object.
- Returning `null` in certain APIs/cases where the response has no payload.
- Throwing an exception handled by the caller.

The calling thread waits across the corresponding network/parse/unmarshal steps; with this request–response API, no `CompletableFuture` is returned automatically.

## 5. Installation and basic configuration in Spring Boot

For a modern Spring Boot stack, a project typically uses **`spring-boot-starter-web-services`**, a JAXB runtime/provider, and generated classes compatible with Spring-WS. Do not mix legacy `javax.xml.bind.*` JAXB APIs with Jakarta `jakarta.xml.bind.*` runtimes in newer versions.

One way to organize the project:

```text
src/main/
  java/com/example/orders/
    application/OrderQueryService.java
    domain/OrderSnapshot.java
    integration/soap/OrderSoapGateway.java
    integration/soap/OrderSoapConfiguration.java
    integration/soap/OrderSoapMapper.java
  resources/
    contracts/orders/v1/orders.xsd
    application.yml
target/generated-sources/jaxb/
  com/example/orders/soap/generated/v1/
    GetOrderRequest.java
    GetOrderResponse.java
    ObjectFactory.java
```

This is an illustrative layout. The generated sources folder is **build output**, not a place to manually edit setters or annotations. If you change the XSD or JAXB bindings, regenerate and run contract tests.

### 5.1. Configuring JAXB and the message factory

```java
package com.example.orders.integration.soap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class OrderSoapBindingConfiguration {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
                "com.example.orders.soap.generated.v1");
        // Enable only when schemas and imports/includes are packaged safely.
        marshaller.setSchema(new ClassPathResource(
                "contracts/orders/v1/orders.xsd"));
        return marshaller;
    }

    @Bean
    public SaajSoapMessageFactory ordersSoap11Factory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }
}
```

Beans have their initialization lifecycle managed by Spring. If you create a `SaajSoapMessageFactory` manually outside the container, you must ensure the factory's initialization step completes before use.

`Jaxb2Marshaller#setContextPath(...)` expects the generated package to contain the required JAXB metadata, usually `ObjectFactory` or `jaxb.index`. If the classpath or generator changes, inspect the actual generated output rather than just changing the package string.

**Note on XSD:** when enabling `marshaller.setSchema(...)`, the schema must be accessible and external schema/DTD resolution must be controlled. The runtime should not fetch `xs:import` from arbitrary URLs; if multiple XSDs exist, package them completely and configure resource resolution properly.

### 5.2. Creating `WebServiceTemplate`

```java
package com.example.orders.integration.soap;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class OrderSoapClientConfiguration {

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            @Qualifier("ordersSoap11Factory")
            SaajSoapMessageFactory messageFactory,
            @Qualifier("ordersMarshaller")
            Jaxb2Marshaller marshaller) {

        WebServiceTemplate template =
                new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setDefaultUri("https://partner.example.org/soap");
        return template;
    }
}
```

The address is just an example; a real application reads it from controlled configuration. With multiple partners, name/qualify the `WebServiceTemplate` and marshaller per contract to avoid injecting the wrong SOAP version, JAXB package, or URI.

In production, you also need to configure **HTTP sender, timeouts, TLS/mTLS, authentication, and interceptors**. Merely instantiating the template is enough to illustrate the flow, not a production-ready client configuration.

### 5.3. Do not let a configuration bean hold per-call data

A `WebServiceTemplate` can be shared across Java requests **after configuration is complete**, following normal Spring-WS usage. Settings such as the message factory, marshaller, URI, and interceptor list should remain stable after initialization.

Avoid:

```java
// ANTI-PATTERN: a shared template whose target is mutated per call.
webServiceTemplate.setDefaultUri(uriOfCurrentPartner);
Object reply = webServiceTemplate.marshalSendAndReceive(request);
```

When two threads change `defaultUri`, requests can be routed to the wrong system. If you must select a different target, use an overload taking an **allowlisted** URI per invocation or create dedicated partner-configured adapters/templates. Do not store headers or request-specific tokens in mutable fields of a singleton gateway or interceptor.

## 6. Writing a business-independent SOAP gateway and mapper

### 6.1. Domain model independent of JAXB

```java
package com.example.orders.domain;

import java.time.Instant;

public record OrderSnapshot(
        String orderId,
        String state,
        Instant updatedAt) {
}
```

The application only needs to know `OrderSnapshot`; it does not need to import `SoapMessage`, `JAXBElement`, or `XMLGregorianCalendar`.

### 6.2. Mapping the JAXB response to the domain

```java
package com.example.orders.integration.soap;

import com.example.orders.domain.OrderSnapshot;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import java.time.OffsetDateTime;
import javax.xml.datatype.DatatypeConstants;
import javax.xml.datatype.XMLGregorianCalendar;
import org.springframework.stereotype.Component;

@Component
public class OrderSoapMapper {

    public OrderSnapshot toDomain(GetOrderResponse response) {
        if (response == null || response.getOrderId() == null) {
            throw new IllegalArgumentException(
                    "Invalid partner response: missing order id");
        }
        XMLGregorianCalendar xml = response.getUpdatedAt();
        if (xml == null ||
                xml.getTimezone() == DatatypeConstants.FIELD_UNDEFINED) {
            throw new IllegalArgumentException(
                    "Partner updatedAt requires a UTC offset");
        }

        return new OrderSnapshot(
                response.getOrderId(),
                response.getState(),
                OffsetDateTime.parse(xml.toXMLFormat()).toInstant());
    }
}
```

The example contract assumes `updatedAt` must have an offset. In general, XSD 1.0 `xs:dateTime` **may omit a timezone**; if business policy requires an offset, document it explicitly and enforce it in the schema/rules or validator. Do not convert offset-less timestamps using `ZoneId.systemDefault()`.

`XMLGregorianCalendar` still belongs to the JDK `javax.xml.datatype` package even in a Jakarta JAXB stack. Its presence is not evidence that the project is mixing two JAXB systems.

### 6.3. Client adapter using the template

```java
package com.example.orders.integration.soap;

import com.example.orders.domain.OrderSnapshot;
import com.example.orders.soap.generated.v1.GetOrderRequest;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

@Component
public class OrderSoapGateway {
    private static final String GET_ORDER_ACTION =
            "urn:example:orders:GetOrder";

    private final WebServiceTemplate template;
    private final OrderSoapMapper mapper;

    public OrderSoapGateway(
            @Qualifier("ordersWebServiceTemplate") WebServiceTemplate template,
            OrderSoapMapper mapper) {
        this.template = template;
        this.mapper = mapper;
    }

    public OrderSnapshot getOrder(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        Object raw = template.marshalSendAndReceive(
                request,
                new SoapActionCallback(GET_ORDER_ACTION));

        if (!(raw instanceof GetOrderResponse response)) {
            throw new IllegalStateException(
                    "Unexpected SOAP payload type from partner");
        }
        return mapper.toDomain(response);
    }
}
```

In a real system, `GetOrderRequest` may be generated as a root class with `@XmlRootElement` or may require `ObjectFactory` wrapping in `JAXBElement<GetOrderRequest>`; the response may also require unwrapping. The illustrative signature assumes root classes generated from the XSD in section 3. **Read the XJC-generated code** rather than hand-editing generated Java files to force them to match the example.

The mapper and gateway are responsible for translation at the **SOAP boundary**, keeping the application/domain independent of the partner. Another gateway could use SOAP v2 with a different JAXB package while still returning the same `OrderSnapshot` when semantics are compatible.

### 6.4. Why not return JAXB DTOs directly to the application?

If the application depends on generated `GetOrderResponse`, XSD changes can ripple across many business services. Moreover, handling `XMLGregorianCalendar`, namespaces, optional/nil values, and Faults gets scattered.

Clean architecture:

```mermaid
flowchart LR
    A["Application service"] --> G["OrderSoapGateway"]
    G --> T["WebServiceTemplate"]
    T --> W["Partner SOAP service"]
    W --> T
    T --> M["OrderSoapMapper"]
    M --> D["OrderSnapshot / domain"]
    D --> A
```

## 7. `marshalSendAndReceive` and other send/receive APIs

`WebServiceTemplate` offers choices based on the level of abstraction needed.

| API/call style | Input | Output | When to use |
|---|---|---|---|
| `marshalSendAndReceive(request)` | JAXB/OXM object | Unmarshalled object | Clear contract, DTOs generated from XSD |
| `marshalSendAndReceive(request, callback)` | JAXB object + callback | Object | Need contract-defined SOAPAction or SOAP Header |
| `marshalSendAndReceive(uri, request, callback)` | JAXB object + per-call URI | Object | Multiple allowlisted endpoints |
| `sendSourceAndReceiveToResult(...)` | `Source` XML payload | Writes response to `Result` | Direct XML handling, XSLT, or gateway |
| `sendAndReceive(callback, extractor)` | Callback modifying SOAP message | Value returned by extractor | Need fine-grained control over SOAP Header/Body/Fault |

Depending on the specific overload and Spring-WS version, APIs differ in checked exceptions and generic types; rely on the exact Javadoc of your locked dependency. All of these call forms operate in the **synchronous** model when using `WebServiceTemplate`.

### 7.1. Using `Source` when direct XML handling is needed

For a legacy partner where you do not want to generate JAXB DTOs or where XSLT is required, you can send an XML payload as a `Source`:

```java
import org.springframework.xml.transform.StringResult;
import org.springframework.xml.transform.StringSource;

String requestXml = """
    <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
    """;

StringResult reply = new StringResult();
boolean received = template.sendSourceAndReceiveToResult(
        new StringSource(requestXml), reply);

if (received) {
    String responseXml = reply.toString();
    // Parse/validate response XML safely; do not use ad-hoc string processing.
}
```

`sendSourceAndReceiveToResult` operates on the **payload** and does not require `soap:Envelope` inside `StringSource`. This snippet represents code inside a class/method that already has `template`. With untrusted data, you must apply XML parser hardening and schema validation; constructing a `StringSource` does not by itself prove XXE safety.

If complex XML manipulation is needed, consider JAXB + mapper or a vetted transformer rather than concatenating XML strings from user input.

### 7.2. How do callbacks and extractors differ?

`WebServiceMessageCallback` receives the **request SOAP message** and can modify it before sending. `WebServiceMessageExtractor<T>` receives the **response message** after it arrives and produces a result value as needed.

For instance, a callback can attach a header, while an extractor reads a SOAP Header from the response. Do not treat a request callback as a mechanism for receiving a future result; request and response still occur within the same synchronous call.

### 7.3. Do you need `WebServiceGatewaySupport`?

Spring-WS also provides `WebServiceGatewaySupport` for writing clients that extend a support base class holding a `WebServiceTemplate`. Both approaches are valid:

- **Inject `WebServiceTemplate` directly:** easier to test, less inheritance, fits interface-based gateway design.
- **Extend `WebServiceGatewaySupport`:** convenient in codebases already following that convention.

They do not change protocol behavior or semantics: what still matters is the message factory, URI, marshaller, sender, interceptors, and error handling.

## 8. SOAPAction, SOAP Headers, and WS-Addressing

### 8.1. SOAPAction in SOAP 1.1

For a SOAP 1.1 WSDL specifying `soapAction="urn:example:orders:GetOrder"`, the callback:

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

new SoapActionCallback("urn:example:orders:GetOrder");
```

provides the way to set the action on `WebServiceTemplate`. Sending the proper action must be verified alongside the SOAP version and binding; **the Java method name `getOrder` does not automatically imply the action**.

### 8.2. How SOAP 1.2 differs from SOAP 1.1 on the transport

| Aspect | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP Content-Type | `text/xml` | `application/soap+xml` |
| Action | `SOAPAction` HTTP header per SOAP 1.1 binding | Usually via the `action` parameter of `application/soap+xml` per binding |
| Fault | `faultcode`, `faultstring` | `Code`, `Reason`, `Detail` |

Select SOAP 1.2 via the appropriate factory, for example:

```java
SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
factory.setSoapVersion(SoapVersion.SOAP_12);
```

In real source code, import `SaajSoapMessageFactory` and `SoapVersion`; the factory's initialization is managed by Spring. **Changing only the factory without updating the WSDL binding/client action/transport is not enough.** If the application calls multiple SOAP 1.1 and SOAP 1.2 partners, configure separate templates for each contract.

### 8.3. A SOAP Header is not an HTTP header

Suppose the partner requires a `CorrelationId` in the SOAP Header:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:ctx="urn:example:context:v1">
  <ctx:CorrelationId>req-20261127-001</ctx:CorrelationId>
</soap:Header>
```

A callback can write the header:

```java
import java.util.UUID;
import javax.xml.namespace.QName;
import org.springframework.ws.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapHeaderElement;

String correlationId = UUID.randomUUID().toString();

WebServiceMessageCallback callback = message -> {
    if (!(message instanceof SoapMessage soapMessage)) {
        throw new IllegalStateException("SOAP message required");
    }
    soapMessage.setSoapAction("urn:example:orders:GetOrder");
    QName name = new QName(
            "urn:example:context:v1", "CorrelationId", "ctx");
    SoapHeaderElement header = soapMessage.getSoapHeader()
            .addHeaderElement(name);
    header.setText(correlationId);
};

Object result = template.marshalSendAndReceive(request, callback);
```

This example assumes the code sits inside a method with `request` and `template` available. Generate a **fresh correlation ID per invocation**; do not store it in a singleton instance field. SOAP Headers may require `mustUnderstand` or role/actor attributes per the contract; do not add those attributes arbitrarily when the partner does not require them.

**Headers are not identity:** a `PartnerId` populated by the client must not be trusted as authentication unless signed/verified through a security policy. A Correlation ID is also not an idempotency key or a WS-Security timestamp.

### 8.4. `wsa:Action` differs from SOAPAction

If the partner uses WS-Addressing, they may require `wsa:Action` inside the SOAP Header. Its location differs from the HTTP `SOAPAction` header or the SOAP 1.2 media type `action` parameter. Many policies require their values to be compatible, but you cannot assume a callback that sets SOAPAction automatically generates full WS-Addressing headers.

When integrating WS-Addressing, explicitly configure `To`, `Action`, `MessageID`, and response references according to the WSDL/policy using the appropriate extension or client interceptor.

## 9. `ClientInterceptor` and pipeline extension points

`org.springframework.ws.client.support.interceptor.ClientInterceptor` provides hooks for handling requests, responses, and SOAP Faults on the **client** side. It differs from the server-side `EndpointInterceptor`.

An interceptor can:

- Attach or read correlation metadata or contract-defined fields.
- Record timing metrics and counters.
- Apply outbound/inbound WS-Security according to policy.
- Observe SOAP Faults and classify errors at the infrastructure level.

### 9.1. Interceptor lifecycle

```mermaid
flowchart TD
    A["Request marshalled"] --> B["ClientInterceptor.handleRequest"]
    B --> C{"Allow to proceed?"}
    C -->|Yes| D["Transport sends request"]
    C -->|No| E["Terminate/block per chain"]
    D --> F["Receive SOAP message"]
    F --> G{"Fault?"}
    G -->|No| H["ClientInterceptor.handleResponse"]
    G -->|Yes| I["ClientInterceptor.handleFault"]
    H --> J["Unmarshal/response extractor"]
    I --> K["FaultMessageResolver"]
    J --> L["Return result"]
    K --> M["Exception or configured handling"]
```

Note: transport error handling can happen before any SOAP message is received, so **do not assume `handleFault` always runs when an HTTP request fails**. The SOAP fault hook is distinct from failing to connect to the server.

### 9.2. Registering interceptors on the template

```java
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

template.setInterceptors(new ClientInterceptor[] {
    correlationInterceptor,
    securityInterceptor
});
```

The two variables above represent interceptors created for the project. `setInterceptors(...)` sets the template's interceptor list during configuration; do not mutate the array/list or shared interceptors between concurrent calls.

**Order affects both directions.** When one interceptor transforms the payload and another signs the SOAP message, make sure the body is marshalled/transformed before signing and the signature is verified at the right point on receipt. Response/fault hooks follow the chain's ordering rules; verify via integration tests on the Spring-WS version you run.

### 9.3. Singleton interceptors must be stateless per request

Incorrect example:

```java
@Component
class UnsafeClientInterceptor {
    private String currentCorrelationId; // WRONG: shared request data
}
```

If two concurrent requests share the same template, correlation IDs can get mixed up. Keep metadata in local variables, per-invocation callbacks, the invocation's `MessageContext`, or immutable objects passed through the adapter. With MDC/ThreadLocal for logging, ensure proper cleanup and context propagation if async work is involved.

## 10. Configuring HTTP connections, timeouts, and TLS

`WebServiceTemplate` orchestrates SOAP; the **message sender** determines how network connections are made. A stack may use a sender based on `HttpURLConnection`, Apache HttpClient, or another implementation depending on version and dependencies.

### 10.1. Two easily confused timeouts

| Timeout | Practical meaning |
|---|---|
| **Connect timeout** | Time limit to establish a connection to the endpoint, including related steps per sender |
| **Read/response timeout** | Time limit waiting for response data or reading from the connection |
| **Connection pool acquisition timeout** | May be needed if the sender uses an HTTP connection pool |
| **End-to-end deadline** | Total time limit for an operation per SLO, possibly spanning retries and multiple network calls |

**Connect timeout + read timeout does not automatically form a hard end-to-end deadline.** If the client performs retries, DNS lookups, TLS handshakes, redirects, or multiple reads, total elapsed time can exceed a simple sum.

### 10.2. Configuring the sender for your library version

Wiring concept example:

```java
@Bean
public WebServiceTemplate ordersTemplate(
        SaajSoapMessageFactory messageFactory,
        Jaxb2Marshaller marshaller,
        WebServiceMessageSender ordersSender) {

    WebServiceTemplate template =
            new WebServiceTemplate(messageFactory);
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setMessageSender(ordersSender);
    template.setDefaultUri("https://partner.example.org/soap");
    return template;
}
```

`ordersSender` is a bean configured specifically for the sender implementation in use. Exact setters for timeouts/proxy/SSL **vary across `HttpUrlConnectionMessageSender`, Apache HttpClient 4/5, and Spring-WS versions**. Do not copy setter names or millisecond units from another stack without checking the Javadoc; use the configuration supported in your locked version.

An illustrative configuration profile:

```yaml
partner:
  orders:
    uri: https://partner.example.org/soap
    connect-timeout: 3s
    read-timeout: 10s
    # Certificates/secrets are referenced via a secret manager;
    # do not commit passwords/private keys into this file.
```

The `partner.orders.*` property names **are custom application configuration**, not default Spring-WS auto-configuration keys. You need code to bind/read these properties and apply them to the appropriate sender.

### 10.3. HTTPS, truststores, and mTLS

For HTTPS:

1. The client must verify the **server certificate**, trust chain, and hostname.
2. If the partner requires **mTLS**, the client needs a valid certificate/private key and client authentication configured on the HTTP sender/TLS stack.
3. The X.509 certificate used for **signing SOAP XML** in WS-Security may be the same as or different from the mTLS certificate; these are two independent security layers.
4. Avoid using a trust-all certificate manager or disabling hostname verification "just to make it work"; doing so defeats server authentication guarantees.
5. Manage keystores/truststores via secure secret mechanisms, with rotation and expiry/revocation testing per policy.

The SOAP version is also independent of the TLS version: **SOAP 1.2 does not inherently provide more secure HTTPS than SOAP 1.1**.

### 10.4. HTTP connections do not provide idempotency

A response read timeout does not tell you whether the request was processed or not. The server may already have written the order to its database while the response was lost on the way back.

If the client retries an operation that creates or modifies data, you need:

- An idempotency key defined by the **business contract**.
- Server-side storage of processing results by key and consistent handling of duplicate requests.
- Error-aware retry policies—never retry unconditionally.
- Bounded timeouts/deadlines and attempt counts.
- A Correlation ID for tracing, not as a substitute for an idempotency key unless agreed upon.

For read-only queries like `GetOrder`, retrying carries lower risk of side effects, though you must still consider rate limits and consistency. `WebServiceTemplate` does not automatically guarantee that any SOAP operation is safe to retry.

## 11. SOAP Faults and client-side exceptions

When the server returns:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Unknown order</faultstring>
      <detail>
        <e:code xmlns:e="urn:example:errors:v1">
          ORDER_NOT_FOUND
        </e:code>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

that is a **SOAP Fault**, not a normal `GetOrderResponse`. `WebServiceTemplate` detects the Fault and uses a `FaultMessageResolver` to handle it.

### 11.1. Three error categories to separate

| Error category | Examples | Handling approach |
|---|---|---|
| **SOAP Fault** | `ORDER_NOT_FOUND`, invalid request, security fault | Inspect Fault code/reason/detail, map to an appropriate domain/integration exception |
| **Transport error** | DNS, TCP reset, timeout, TLS trust error, non-SOAP HTTP response | Monitor infrastructure, retry conditionally, do not treat as a business Fault |
| **Mapping/contract error** | Wrong XML response QName, missing field, unmarshalling failure | Stop/flag incompatibility, do not silently drop data |

`SoapFaultClientException` is the common exception thrown by Spring-WS's default fault resolver; transport failures can produce `WebServiceIOException` or other transport exceptions. Specific exception types and detection details depend on the API and version in use.

### 11.2. Controlled Fault handling example

```java
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.client.WebServiceIOException;

public OrderSnapshot getOrderSafely(String orderId) {
    try {
        return gateway.getOrder(orderId);
    } catch (SoapFaultClientException fault) {
        // Read code/reason and typed detail per WSDL, not just faultstring.
        throw new PartnerSoapFaultException(
                "Partner returned SOAP Fault", fault);
    } catch (WebServiceIOException transport) {
        // The request may already have been processed: evaluate retry/idempotency.
        throw new PartnerCommunicationException(
                "Partner SOAP transport failed", transport);
    }
}
```

`PartnerSoapFaultException` and `PartnerCommunicationException` are **application-defined** exceptions. This snippet is a classification skeleton, not a complete fault-detail parser implementation.

**Do not** turn every Fault into `OrderSnapshot(null, "FAILED", null)` or return a default object that looks like success. That hides errors and can cause the application to keep executing business actions on untrusted data.

### 11.3. When typed SOAP Faults are needed

A partner may publish a fault detail schema, such as error code `ORDER_NOT_FOUND` and `retryable=false`. The client should inspect QName/detail according to the WSDL/XSD rather than only searching text in `faultstring` or `Reason`.

You can configure a custom `FaultMessageResolver` or process `SoapFaultClientException` structurally. Either way, ensure you:

- Protect against XML parser/XXE risks when reading fault details.
- Never log raw tokens/headers.
- Classify business retryable vs. non-retryable faults based on the contract.
- Test both SOAP 1.1 and SOAP 1.2 Faults matching the actual binding.

## 12. HTTP status, Content-Type, and pre-SOAP errors

Do not treat the HTTP status code as the entire SOAP outcome.

| Observation | Possible meaning |
|---|---|
| HTTP 200 + normal SOAP response | Operation succeeded at the SOAP layer; business checks are still required |
| HTTP 500 + `soap:Fault` | Valid SOAP Fault per binding; the resolver can handle it |
| HTTP 400/415 + HTML or text | Gateway/servlet rejected the request before reaching the SOAP endpoint |
| HTTP 200 + wrong Envelope version | Transport succeeded, but protocol/contract is incompatible |
| HTTP 502/503/504 from proxy | Upstream/gateway failure, possibly without a SOAP Envelope |
| No response after send | Server processing state is **uncertain** |

### 12.1. Checking SOAP version on both request and response

For SOAP 1.1:

```text
Envelope:     http://schemas.xmlsoap.org/soap/envelope/
Content-Type: text/xml; charset=utf-8
SOAPAction:   "urn:example:orders:GetOrder"
```

For SOAP 1.2:

```text
Envelope:     http://www.w3.org/2003/05/soap-envelope
Content-Type: application/soap+xml; charset=utf-8; action="..."
```

Media types carry parameters; do not compare the raw string `Content-Type == "application/soap+xml"`. With MTOM/XOP, the outer Content-Type may be `multipart/related`, requiring inspection of the root MIME part and binding.

Switching from SOAP 1.1 to 1.2 is not just changing `SoapVersion` on the client; there must be a matching WSDL binding, and both responses and Faults must be tested with the partner.

## 13. XML security and WS-Security on the SOAP client

`WebServiceTemplate` is not a security appliance. It can integrate appropriate interceptors and transports, but **without configuration**, a SOAP client can still miss critical security controls.

### 13.1. Layers to distinguish

| Layer | Responsibility |
|---|---|
| HTTPS/mTLS | Channel encryption, server certificate verification, and optional client certificate authentication |
| XML parser security | Blocking unnecessary external entities/DTDs, limiting XML size/depth and entity expansion |
| JAXB/XSD validation | Verifying payload conformance against XSD constraints |
| WS-Security | XML Signature, encryption, UsernameToken, timestamp, and anti-replay per policy |
| Authorization | Server decides which orders the client/partner is permitted to access |
| Application resilience | Timeouts, retry policies, idempotency, circuit breaking, and observability |

**`wsu:Timestamp`** in the SOAP Header serves security freshness; it is not synonymous with an order's `updatedAt`. **XML Signatures** can protect the body and selected headers per policy, but do not by themselves grant business authorization.

### 13.2. Processing order for signed messages

Outbound, the JAXB payload and relevant headers must be finalized **before signing**. Inbound, the signature must be verified before the client trusts the response content per policy.

```mermaid
flowchart LR
    A["JAXB request payload"] --> B["Callback adds SOAP Header"]
    B --> C["WS-Security sign/encrypt"]
    C --> D["Transport HTTPS/mTLS"]
    D --> E["Partner"]
    E --> F["SOAP response"]
    F --> G["WS-Security verify/decrypt"]
    G --> H["JAXB unmarshal / domain mapper"]
```

This is a **desired security order**, not a guarantee that every interceptor performs these steps out of the box. You must configure WSS4J/interceptors, certificates/truststores, policy, and ordering, then test actual signatures and timestamps.

If a request callback modifies the SOAP Body after the security interceptor signs it, signature verification can fail. Inspect the actual pipeline rather than mutating XML nodes after signing to "patch" namespace mismatches.

### 13.3. XML parsers and XXE

When reading a SOAP response from a partner, XML data is still **external data**. Ensure you:

- Keep Spring-WS, JAXB, SAAJ, and XML parser dependencies up to date.
- Disable DTDs/external entities at the parser/provider layer actually in use.
- Never enable `ACCESS_EXTERNAL_DTD` or external schema resolution just "to make parsing pass".
- Limit response sizes, attachment sizes, and timeouts.
- Validate against XSD and business rules after unmarshalling.
- Do not pass unverified XML into XPath/XSLT code that permits arbitrary `document()` or external URIs.

No single property on `WebServiceTemplate` guarantees full protection against XXE/DoS. You must inspect the provider, HTTP ingress/egress, and test malicious payloads in an isolated environment.

## 14. Synchronicity, thread safety, and per-call state management

A `marshalSendAndReceive` call typically **blocks the calling thread** while waiting for the network response. If the application runs on servlet worker threads, slow SOAP calls can tie up threads and hurt throughput.

### 14.1. Safe practices for sharing a template

1. Configure `WebServiceTemplate`, the message factory, marshaller, and interceptors before serving requests; avoid mutating setters at runtime.
2. Create a fresh JAXB request object per call; do not reuse a mutable object across threads.
3. Do not store `currentOrderId`, `currentPartner`, or `currentCorrelationId` in singleton client fields.
4. Use per-invocation callbacks to write required SOAP Headers.
5. If using pooled HTTP sender instances, size the pool and max concurrent connections appropriately; do not assume pooling solely from the template's name.
6. Distinguish the application request deadline from individual read/connect timeouts.

Spring's `Jaxb2Marshaller` is designed to be used as a shared bean after configuration; during marshal/unmarshal, the implementation manages underlying JAXB marshaller/unmarshaller instances safely. However, any custom JAXB adapter, listener, or interceptor you write must still maintain thread safety.

### 14.2. Synchronous calls in the application flow

```mermaid
flowchart TD
    A["Incoming REST/SOAP request"] --> B["Application service"]
    B --> C["OrderSoapGateway.getOrder()"]
    C --> D["WebServiceTemplate: synchronous send/receive"]
    D --> E["Partner SOAP call over network"]
    E --> D
    D --> F["OrderSnapshot / error"]
    F --> B
    B --> G["Return response to original caller"]
```

If the ERP takes 8 seconds to respond, the application thread may wait nearly 8 seconds plus overhead. Measure end-to-end latency and size thread pools accordingly. Consider bulkheads, circuit breakers, or queues when the architecture genuinely needs them, but **do not turn a non-idempotent SOAP command into uncontrolled background retries**.

### 14.3. A timeout does not prove the server did not process the request

Suppose the client sends `SubmitOrderRequest` and times out waiting for the response. The server may have successfully created the order. If the caller resends another request without an idempotency key, duplicates may be created.

Distinguish:

- `correlationId`: identifies a flow for logs/tracing.
- `clientRequestId`/idempotency key: identifies one logical command across retries.
- `orderId`: identifies the business entity.
- `wsu:Timestamp`: security metadata in the message.

Network error handling policies must come from operation semantics, not solely from exception classes.

## 15. Testing the client with `MockWebServiceServer`

Spring-WS provides **`MockWebServiceServer`** in `spring-ws-test` to simulate a partner SOAP server without sending real HTTP traffic. It attaches to the client's `WebServiceTemplate` and verifies:

- Whether the outgoing XML payload matches the expected QName/content.
- Whether the SOAP action/headers are set as expected (when supported/configured matchers are used).
- Whether the client unmarshals the response and returns the domain object properly.
- Whether the client classifies errors properly when the partner returns a Fault.

**Distinction:** `MockWebServiceClient` tests **inbound Spring-WS `@Endpoint`s**, whereas `MockWebServiceServer` tests **outbound `WebServiceTemplate`s**. Use the right tool for the layer under test.

### 15.1. Happy-path test with request/response payloads

Example test assuming `OrderSoapGateway`, `ordersWebServiceTemplate`, and the JAXB classes from section 3 exist:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import com.example.orders.domain.OrderSnapshot;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

@SpringBootTest
class OrderSoapGatewayTest {

    @Autowired
    private OrderSoapGateway gateway;

    @Autowired
    @Qualifier("ordersWebServiceTemplate")
    private WebServiceTemplate template;

    @Test
    void sendsContractPayloadAndMapsResponse() {
        String expectedRequest = """
            <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
            </o:GetOrderRequest>
            """;

        String partnerResponse = """
            <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
              <o:state>CONFIRMED</o:state>
              <o:updatedAt>2026-11-27T09:30:00+07:00</o:updatedAt>
            </o:GetOrderResponse>
            """;

        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);
        server.expect(payload(new StringSource(expectedRequest)))
              .andRespond(withPayload(new StringSource(partnerResponse)));

        OrderSnapshot result = gateway.getOrder("ORD-1001");

        assertEquals("ORD-1001", result.orderId());
        assertEquals("CONFIRMED", result.state());
        assertEquals(
                Instant.parse("2026-11-27T02:30:00Z"),
                result.updatedAt());
        server.verify();
    }
}
```

Key points to note:

1. `MockWebServiceServer` inspects the **SOAP payload** and does not require the full Envelope in `StringSource`.
2. JAXB XML prefixes may differ from `o`; XML-aware matchers account for this as supported by the library, so do not write assertions relying on exact byte prefixes.
3. The sample XSD defines `updatedAt` as required and the mapper requires an offset; the test uses matching data.
4. This is an integration test with a Spring context assuming full beans/fixtures; it will not run standalone without generated sources.
5. `MockWebServiceServer` does not verify TLS, HTTP Content-Type, or real timeouts because **there is no actual network round-trip**.

### 15.2. Fault test

The client must have tests for SOAP Faults, not just successful responses.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;
import java.util.Locale;
import org.springframework.ws.soap.client.SoapFaultClientException;

@Test
void propagatesPartnerFault() {
    MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

    String expectedRequest = """
        <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
          <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
        """;

    server.expect(payload(new StringSource(expectedRequest)))
          .andRespond(withServerOrReceiverFault(
                  "ERP unavailable", Locale.ENGLISH));

    assertThrows(
            SoapFaultClientException.class,
            () -> gateway.getOrder("ORD-1001"));
    server.verify();
}
```

This is an **excerpt of a test method** placed inside the `OrderSoapGatewayTest` class from the previous section, which already provides the `template` and `gateway` fields. Imports for `MockWebServiceServer`, `StringSource`, `RequestMatchers.payload`, and `@Test` are reused from that class. Depending on the SOAP version, the Fault code varies: SOAP 1.1 uses `Server`, while SOAP 1.2 uses `Receiver`.

### 15.3. Testing the SOAPAction callback

Verify the action using `spring-ws-test`'s `soapAction(...)` matcher when provided by your version, or via message-level callback verification. Intent example:

```text
Expected SOAPAction: urn:example:orders:GetOrder
Expected payload QName: {urn:example:orders:v1}GetOrderRequest
Expected response QName: {urn:example:orders:v1}GetOrderResponse
```

**Do not infer the action from the payload QName.** The two values are defined in separate parts of the WSDL binding. If the partner requires an empty action value, tests should reflect the real contract rather than an example action.

## 16. Testing HTTP/TLS/interoperability beyond mocks

A mock server is great for JAXB/gateway logic, but cannot replace network testing against a real system or partner environment.

### 16.1. Layered testing matrix

| Test level | What to verify |
|---|---|
| Mapper unit test | `XMLGregorianCalendar` → `Instant` with valid offset; missing data is rejected |
| JAXB schema test | Request/response match QName and XSD; not merely well-formed |
| `MockWebServiceServer` | Payload, SOAPAction, normal response, SOAP Fault, and client adapter |
| Local HTTP test | `Content-Type`, SOAP version, HTTP headers, error statuses, timeouts |
| TLS/mTLS test | Truststore, hostname verification, client certificate, rotation/expiry |
| WS-Security test | Signature, timestamp, encryption, UsernameToken per policy |
| WSDL interop | Java/.NET clients on different stacks reading the WSDL and exchanging payloads/Faults |
| Load test | Throughput, pool exhaustion, heap, GC, p95/p99 latency, retry load |
| Negative XML test | XXE/external entities, wrong namespaces, oversized payloads, invalid schemas |

### 16.2. Using curl to inspect a SOAP request over HTTP in a test environment

Save the SOAP 1.1 payload to `get-order-soap11.xml`, then run:

```bash
curl -i --request POST "http://localhost:8080/ws" \
  --header 'Content-Type: text/xml; charset=utf-8' \
  --header 'SOAPAction: "urn:example:orders:GetOrder"' \
  --data-binary @get-order-soap11.xml
```

This command observes **raw HTTP** against a test endpoint; it does not run `WebServiceTemplate`. You can compare its headers/body with the requests produced by the Java client. With HTTPS/mTLS, use valid test certificates and do not disable server certificate verification.

`curl -i` prints status, headers, and body. If the HTTP response is HTML from a gateway, do not attempt to JAXB-unmarshal it as a SOAP response.

### 16.3. WSDL exposed behind a proxy

The backend's internal address may differ from the partner's public URL. Read the WSDL at the exact public URL and verify `soap:address`, bindings, actions, XSD imports, and certificate trust. The client's `setDefaultUri` must point to the actual reachable address, not default to an illustrative URL from documentation.

## 17. Troubleshooting by lifecycle stage

| Symptom | Typically affected stage | What to check |
|---|---|---|
| `No SAAJ provider` | Message factory creation | Check Jakarta SAAJ API/provider and runtime dependencies |
| `JAXBException`: class not recognized | Request marshalling | Check context path, `ObjectFactory`, JAXB runtime/generator |
| Request XML has wrong namespace | JAXB/XML payload | Compare generated binding against XSD `targetNamespace` |
| Partner returns 415 | HTTP transport | SOAP 1.1/1.2, `Content-Type`, MTOM root MIME |
| Partner endpoint rejects operation | WSDL action/QName | Compare `SOAPAction`, WSDL binding, and payload QName |
| TLS handshake fails | HTTP sender/TLS | Trust chain, hostname, cipher/protocol, mTLS cert |
| Timeout yet ERP may have updated | Network/read timeout | Check idempotency, server state, and retry policy |
| HTTP 500 without a SOAP Fault | Gateway or parser | Distinguish raw HTTP error from SOAP Fault envelope |
| `SoapFaultClientException` | SOAP Fault resolver | Parse fault code/reason/detail and map per contract |
| Unmarshal returns wrong type | JAXB response | Check `JAXBElement`, context package, and response QName |
| Response timestamps are shifted | Domain mapper | Offset/timezone, `xs:dateTime` semantics |
| Request B goes to A's URI | Shared template mutated | Never call `setDefaultUri` per call; select from an allowlist |
| A's Correlation Header appears on B | Stateful singleton callback/interceptor | Per-call context, immutable values, no shared mutable fields |
| Signature mismatch | Security pipeline | Payload/header mutated after signing, wrong canonicalization/policy |
| Sudden heap/latency spike | SOAP/JAXB/HTTP | SAAJ DOM, attachments, HTTP connection pool, validation/logging |
| Mock tests pass, production fails | Network/security beyond mocks | Test TLS, HTTP headers, proxies, WSDL, and real provider |

### 17.1. An effective debugging workflow

Proceed in order rather than randomly changing code:

1. **Check the contract:** WSDL binding, XSD, action, and SOAP version.
2. **Check the Java payload:** generated request type, JAXB context, root QName.
3. **Check the outbound message:** SOAPAction, Headers, Envelope namespace, XML validation.
4. **Check HTTP/TLS:** Content-Type, URI, certificates, timeouts, proxy/gateway.
5. **Check the inbound response:** HTTP status, SOAP Envelope/Fault, security verification.
6. **Check unmarshalling and domain mapping:** null/nil, offset, enums, schema version.
7. **Check retry/concurrency:** idempotency key, pooled connections, shared mutable state.

Log **metadata** such as operation, correlation ID, SOAP version, endpoint alias, status, latency, and fault category. Never log raw UsernameTokens, private keys, HTTP Authorization headers, WS-Security signatures, or personal data inside payloads.

## 18. Common design mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Building SOAP Envelopes via string concatenation | Wrong namespaces, escaping, headers, Faults | JAXB `marshalSendAndReceive` or appropriate Source API |
| Using JAXB DTOs as domain models | XSD changes leak into business code | Use a gateway/mapper to a domain model |
| Editing generated JAXB files to add setters | Edits lost on regeneration | Use XJB/XmlAdapter/mapper at the proper layer |
| Calling SOAP 1.2 with a SOAP 1.1 factory | VersionMismatch/415 | Align factory, WSDL, Envelope, and media type |
| Omitting SOAPAction from WSDL | Partner rejects the operation | Use a callback with the published action |
| Configuring template without sender/timeouts | Hanging requests or broken TLS | Configure dedicated transport and end-to-end deadlines |
| Trusting XML response just because unmarshal succeeded | Facets/security may remain unchecked | Enable XSD validation, verify WS-Security and domain rules |
| Retrying every exception | Creates duplicate commands | Idempotency keys, bounded retries, and error classification |
| Masking Faults with a default object | Business logic acts on fake state | Map Faults to explicit errors |
| Logging tokens or raw SOAP messages | Leaks sensitive data | Redaction and metadata observability |
| Storing current URI/partner/correlation in a singleton | Requests mix under concurrency | Per-invocation callbacks and data |
| Testing only with a mock server | Misses TLS, HTTP headers, proxies | Add live HTTP/security/interop tests |
| Ignoring the SOAP Fault schema | Older client fails to parse typed faults | Contract-test both responses and Faults |
| Overlooking `JAXBElement` | `ClassCastException` / unexpected response | Rely on actual generated bindings |

## 19. Workflow for implementing a synchronous SOAP client in a project

```mermaid
flowchart TD
    A["Receive partner WSDL/XSD and policies"] --> B["Confirm SOAP version, operation, action, Faults"]
    B --> C["Generate JAXB classes / choose XML Source"]
    C --> D["Configure SoapMessageFactory + Jaxb2Marshaller"]
    D --> E["Configure WebServiceTemplate + HTTP sender / URI"]
    E --> F["Add callbacks, ClientInterceptor, WS-Security as needed"]
    F --> G["Build SOAP gateway and domain mapper"]
    G --> H["MockWebServiceServer: request/response/Fault"]
    H --> I["HTTP/TLS/interop tests with partner"]
    I --> J["Timeouts, idempotency, metrics, release"]
```

A pragmatic workflow:

1. **Obtain official WSDL/XSD:** record version, operation, action, fault details, and security policy.
2. **Determine application needs:** read-only query or side-effecting command, acceptable synchronous duration, timeout budgets.
3. **Generate JAXB** using a compatible toolchain; never edit generated classes.
4. **Configure the message factory** for SOAP 1.1/1.2 and the JAXB marshaller with the right package/schema.
5. **Configure template/sender:** environment-specific endpoint URI, timeouts, TLS/mTLS, proxy/pool as required.
6. **Add callbacks/interceptors:** SOAPAction, headers, WS-Security per policy; keep data per-call.
7. **Write the SOAP gateway:** clear operations, fresh requests, domain response mapping, and error classification.
8. **Mock tests:** payload, header/action, SOAP Fault, invalid XML, unexpected JAXB type.
9. **Real integration tests:** HTTPS, WSDL binding, certificates, interop, timeout/partial failure, and load.
10. **Operate safely:** safe correlation/metrics, timeout/fault alerts, certificate rotation, and retry/idempotency reviews.

### Pre-production connection checklist

- [ ] WSDL/XSD and SOAP action come from an approved contract, never guessed.
- [ ] Generated JAXB package, root elements, `ObjectFactory`, and namespaces match the XSD.
- [ ] `SaajSoapMessageFactory` matches the partner's SOAP 1.1/1.2 version.
- [ ] `Jaxb2Marshaller`/unmarshaller is configured properly with policy-aligned validation.
- [ ] `WebServiceTemplate` has a valid URI, appropriate sender, and timeouts.
- [ ] Per-call URIs never come from untrusted input; singleton template is never mutated.
- [ ] SOAP Headers, correlation, and SOAPAction match the binding.
- [ ] TLS/mTLS, truststore, hostname verification, and WS-Security follow policy.
- [ ] SOAP Faults, HTTP errors, timeouts, and JAXB errors are cleanly separated.
- [ ] Retries occur only when safe; commands carry contract-defined idempotency keys.
- [ ] Both `MockWebServiceServer` tests and HTTP/security/interoperability tests exist.
- [ ] Logs never expose tokens, private certificates, or sensitive payloads.

## 20. Hands-on exercises

### Exercise 1 — Diagram the call lifecycle

Given the call:

```java
GetOrderResponse reply = (GetOrderResponse)
        template.marshalSendAndReceive(
                request,
                new SoapActionCallback("urn:example:orders:GetOrder"));
```

Draw a diagram from the Java `GetOrderRequest` to the Java `GetOrderResponse`, marking:

- SOAP message creation by the factory.
- JAXB request marshalling.
- Request callback and client interceptors.
- HTTP sender/TLS.
- Reading the response, Fault classification, unmarshalling, and returning the result.

Explain why the call is **synchronous**, and why a timeout does not tell you for certain whether the server executed the command.

### Exercise 2 — Write a SOAP gateway without leaking JAXB into the domain

Based on the XSD in section 3, build `OrderSoapGateway` and `OrderSoapMapper`:

1. Return `OrderSnapshot` instead of JAXB `GetOrderResponse`.
2. Verify `updatedAt` has an offset before converting to `Instant`.
3. Reject responses missing `orderId`.
4. Handle cases where XJC uses `JAXBElement`.
5. Never store `currentOrderId` or `currentPartner` in singleton fields.

### Exercise 3 — Test with `MockWebServiceServer`

Create three scenarios:

- Happy path: send `GetOrderRequest` and receive `GetOrderResponse`, asserting domain values.
- SOAP Fault: ERP returns `ORDER_NOT_FOUND` or a `Server` Fault; assert errors are properly classified.
- Incompatible response: wrong QName or missing `updatedAt`; assert the gateway never returns a fake success object.

Add a SOAPAction test using the matcher API suited to your chosen version. Explain why mock tests alone cannot prove Content-Type/mTLS/HTTPS behavior.

### Exercise 4 — Configure two partners with different SOAP versions

Partner A uses SOAP 1.1, Partner B uses SOAP 1.2. Design two setups covering:

- Message factory.
- JAXB context/schema.
- Template + HTTP sender.
- SOAPAction/action policy.
- Gateway/domain mapper.

Verify that `setSoapVersion` or `setDefaultUri` is never mutated on a singleton template while concurrent requests run.

### Exercise 5 — Timeouts, retries, and idempotency

A partner accepts a `CreateOrder` operation, yet the response can be lost after commit. Design:

1. A durable `clientRequestId` for the same logical command.
2. Bounded timeouts and retries with correlation logging.
3. Handling rules for successful responses, retryable SOAP Faults, and non-retryable SOAP Faults.
4. How to query status after a timeout to prevent creating duplicate orders.
5. Testing two concurrent retry requests sharing the same idempotency key.

### Exercise 6 — Security and interoperability

Set up a test environment with HTTPS/mTLS and WS-Security per policy, and verify:

- Clients with valid vs. invalid certificates.
- SOAP Header/WS-Security with valid vs. invalid signatures.
- Expired timestamps or replayed messages per policy.
- SOAP requests violating XSD or namespaces.
- SOAP Faults with contract-compliant details.
- Ensuring no passwords, tokens, private keys, or personal data appear in logs.

## 21. Summary

**`WebServiceTemplate` is at the heart of synchronous SOAP clients in Spring-WS:** it creates messages through a factory, marshals payloads, runs callbacks/interceptors, sends requests over a transport, receives responses, handles Faults, and unmarshals results. A `marshalSendAndReceive` call looks concise, yet actually traverses multiple layers with clear responsibilities.

With a **contract-first** approach, treat **XSD/WSDL as the source of the contract**, use **JAXB** for XML payloads, properly configure **SOAP version, action, sender, HTTPS, and WS-Security**, and translate results through a **gateway/mapper** into the domain. Test normal responses, SOAP Faults, network failures, timeouts, and concurrency; never assume passing mocks alone guarantees cross-system interoperability.

When the request–response lifecycle is clearly understood and every error is properly classified, a Java SOAP client can integrate reliably with ERPs, banks, or other enterprise systems without leaking SOAP details into business logic.
