# `marshalSendAndReceive` and Exchanging JAXB Objects

## 1. Role of `marshalSendAndReceive` in a SOAP client

In the **SPRING_WEB_SERVICES** module, we build SOAP services using a **contract-first** approach: XSD/WSDL defines the public contract; JAXB maps XML data to Java objects; Spring Web Services (Spring-WS) builds endpoints and SOAP clients, handles SOAP Faults, interceptors, XML/WS-Security, and cross-system interoperability testing.

On the client side, the most common operation is:

~~~java
Object response = webServiceTemplate.marshalSendAndReceive(request);
~~~

`WebServiceTemplate.marshalSendAndReceive` uses a `Marshaller` to convert the request object into an **XML payload**, sends the SOAP message over the configured transport, and then uses an `Unmarshaller` to convert the XML response back into a Java object.

It lets developers invoke SOAP much like a Java method call **without assembling XML tags by hand**. However, it does not remove the responsibility of understanding the contract: QName, namespace URI, JAXB root element, SOAPAction/action, SOAP 1.1/1.2, XSD constraints, and Fault handling must still be configured and tested properly.

Flow example:

~~~mermaid
flowchart LR
    A["OrderClient Java"] --> B["JAXB request / JAXBElement"]
    B --> C["WebServiceTemplate"]
    C --> D["Jaxb2Marshaller"]
    D --> E["SOAP Body XML"]
    E --> F["Message sender / HTTPS"]
    F --> G["SOAP server"]
    G --> H["SOAP response / Fault"]
    H --> I["Unmarshaller / Fault resolver"]
    I --> J["JAXB response or exception"]
~~~

**Learning objectives**

After this lesson, you will be able to:

1. Explain how `marshalSendAndReceive` operates across payload, SOAP message, and HTTP transport layers.
2. Distinguish `@XmlRootElement` from `JAXBElement<T>` when generating bindings with XJC.
3. Configure `Jaxb2Marshaller` and `WebServiceTemplate` with the right namespace/contract.
4. Write a Java client that builds requests using `ObjectFactory` and verifies the response QName before processing.
5. Pick the right `marshalSendAndReceive` overload and `SoapActionCallback`.
6. Clearly separate SOAP Faults, transport errors, XML/XSD errors, and JAXB errors.
7. Verify contracts with XSD validation and `MockWebServiceServer`.
8. Avoid interoperability pitfalls when integrating with enterprise SOAP services using JAXB, XML security, WS-Security, or certificates.

## 2. Components involved in a SOAP call

A typical Spring-WS SOAP client separates responsibilities across these layers:

| Component | Role | Does not guarantee by itself |
|---|---|---|
| `WebServiceTemplate` | Orchestrates send/receive and extension points | XML contract compatibility with the server |
| `Jaxb2Marshaller` | Marshals/unmarshals JAXB object ↔ XML | All XSD constraints unless schema validation is enabled |
| `WebServiceMessageFactory` | Creates/reads SOAP Envelopes and message representations | Matching the WSDL SOAP version if misconfigured |
| `WebServiceMessageSender` | Sends HTTP/HTTPS or corresponding transport | Correct truststore, timeouts, or proxies automatically |
| `WebServiceMessageCallback` | Modifies the request for a single call (SOAPAction/Headers...) | Response/Fault handling |
| `ClientInterceptor` | Handles request, response, Fault, and completion | Domain validation or full retry policies |
| `FaultMessageResolver` | Processes SOAP Faults | TCP/TLS/timeout errors |
| `JAXB generated classes` | Expresses XSD structures in Java | Automatic server/client version sync |
| `XSD/WSDL` | Authoritative source of QNames, elements/types, bindings | Runtime validation enabled |

A successful call typically proceeds as follows:

~~~text
Application creates JAXB request
    -> Marshaller writes XML into SOAP Body
    -> callback / client interceptors process message
    -> message sender sends request over HTTP(S)
    -> receives SOAP response
    -> client interceptors process response
    -> Unmarshaller reads response payload into Java
    -> application processes object
~~~

For errors:

~~~text
SOAP Fault -> fault handling / FaultMessageResolver
HTTP error without SOAP Fault -> transport/template exception
Malformed SOAP Envelope XML -> message factory/parse error
Valid Envelope XML but wrong JAXB mapping -> unmarshalling exception
XSD-valid XML but invalid business state -> domain/business handling
~~~

Never lump all of the above into a generic `RuntimeException` and blindly retry them the same way.

## 3. Sample XSD: the `GetOrder` contract as source of truth

Let us define an order-lookup SOAP operation in a fixed namespace:

~~~text
urn:example:orders:v1
~~~

Suppose the XSD is at `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="30"/>
            <xs:pattern value="ORD-[0-9]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId"
                        type="ord:OrderIdType"/>
            <xs:element name="includeHistory"
                        type="xs:boolean"
                        minOccurs="0"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId"
                        type="ord:OrderIdType"/>
            <xs:element name="status"
                        type="ord:OrderStatusType"/>
            <xs:element name="note"
                        type="xs:string"
                        minOccurs="0"
                        nillable="true"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="ord:GetOrderRequestType"/>

    <xs:element name="GetOrderResponse"
                type="ord:GetOrderResponseType"/>
</xs:schema>
~~~

Key constraints:

- Global request element: `{urn:example:orders:v1}GetOrderRequest`.
- Global response element: `{urn:example:orders:v1}GetOrderResponse`.
- `orderId` starts with `ORD-` followed by at least one digit.
- `includeHistory` is optional and of type `xs:boolean`.
- `status` accepts only the three published enum values.
- `note` is optional and nillable.
- Child elements must follow `xs:sequence` order.
- Because `elementFormDefault="qualified"`, child elements also belong to the v1 namespace.

### 3.1. Request and response on the wire

A SOAP 1.1 request looks like:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:includeHistory>true</ord:includeHistory>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

SOAP 1.1 response:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
~~~

`Jaxb2Marshaller` writes and reads the **payload** `GetOrderRequest` or `GetOrderResponse`. `WebServiceTemplate` and the message factory wrap the payload inside the SOAP Body, handle transport, and classify SOAP Faults.

Avoid confusing:

~~~text
JAXB root:     {urn:example:orders:v1}GetOrderRequest
SOAP Envelope: {http://schemas.xmlsoap.org/soap/envelope/}Envelope
~~~

These two QNames belong to different layers. The JAXB request object does not represent the entire SOAP Envelope.

## 4. Which Java classes does XJC generate?

Use XJC/JAXB code generation during the build to generate Java bindings from the XSD. The Gradle/Maven tool and plugins must match your project's Java/Jakarta XML Bind runtime.

For an XSD with **named complex types** and global element declarations as in section 3, output typically includes:

~~~text
com.example.contract.orders.v1/
    GetOrderRequestType.java
    GetOrderResponseType.java
    OrderStatusType.java
    ObjectFactory.java
    package-info.java
~~~

A corresponding JAXB model class might look like:

~~~java
public class GetOrderRequestType {

    protected String orderId;
    protected Boolean includeHistory;

    public String getOrderId() { ... }
    public void setOrderId(String value) { ... }

    public Boolean isIncludeHistory() { ... }
    public void setIncludeHistory(Boolean value) { ... }
}
~~~

This is a **signature illustration**. Actual accessor names, nullable types, `JAXBElement` usage, and annotations depend on the XJC version and binding customizations. For an optional boolean, generated bindings typically emit `Boolean` instead of primitive `boolean` to represent absence; with different XSDs or customizations, types may differ.

### 4.1. Named complex types differ from global elements

In the XSD:

~~~xml
<xs:complexType name="GetOrderRequestType">...</xs:complexType>
<xs:element name="GetOrderRequest" type="ord:GetOrderRequestType"/>
~~~

`GetOrderRequestType` is the **type name**. `GetOrderRequest` is the **global element name** carrying the QName expected by the SOAP Body.

JAXB may generate a class for the type without annotating it with `@XmlRootElement`. Instead, `ObjectFactory` typically declares:

~~~java
@XmlElementDecl(
    namespace = "urn:example:orders:v1",
    name = "GetOrderRequest"
)
public JAXBElement<GetOrderRequestType> createGetOrderRequest(
        GetOrderRequestType value) {
    // Generated implementation.
}
~~~

In this situation, the request must be marshalled using **`JAXBElement<GetOrderRequestType>`** carrying the right QName. Never pass a bare `new GetOrderRequestType()` assuming JAXB automatically knows the root element name.

### 4.2. `@XmlRootElement` is the other case

If the XSD declares an anonymous complex type directly inside the global element:

~~~xml
<xs:element name="GetOrderRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
~~~

XJC will usually generate a `GetOrderRequest` class annotated with `@XmlRootElement(name="GetOrderRequest", namespace=...)`. In that case, you can pass the root object directly to the marshaller.

**Do not write documentation as if every XSD produces `@XmlRootElement`.** In contract-first schemas where global elements reference named types, `JAXBElement` is an important and very common case.

### 4.3. Namespace in `package-info.java`

XJC usually generates package metadata, for example:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED
)
package com.example.contract.orders.v1;
~~~

This metadata governs the XML namespaces of elements during marshalling and unmarshalling. Spring Framework 6 / Spring-WS 4 projects use Jakarta XML Bind (`jakarta.xml.bind`), whereas older stacks use `javax.xml.bind`. Never mix `javax`-generated classes with a `jakarta`-only runtime without a deliberate migration strategy and matching library versions.

### 4.4. Generated code represents contract data, not domain models

JAXB classes mirror the XSD and sometimes expose live-list getters, `XMLGregorianCalendar`, `BigDecimal`, or `JAXBElement`. Applications should place a mapper between JAXB DTOs and domain models:

~~~text
JAXB request
    -> Contract mapper
    -> Domain command/query
    -> Business service

Business result
    -> Contract mapper
    -> JAXB response
~~~

This keeps the domain decoupled from the partner's wire layout. A v2 contract change can generate a separate JAXB package without rewriting all business logic.

## 5. Building a JAXB request with the right root QName via `ObjectFactory`

For the XSD in section 3, we can construct the request as follows:

~~~java
import jakarta.xml.bind.JAXBElement;

import com.example.contract.orders.v1.GetOrderRequestType;
import com.example.contract.orders.v1.ObjectFactory;

ObjectFactory factory = new ObjectFactory();

GetOrderRequestType request = new GetOrderRequestType();
request.setOrderId("ORD-2048");
request.setIncludeHistory(Boolean.TRUE);

JAXBElement<GetOrderRequestType> root =
    factory.createGetOrderRequest(request);
~~~

Inside `root` are two key parts:

1. **Element name**: `root.getName()`, a `QName`.
2. **Element value**: `root.getValue()`, the `GetOrderRequestType` object.

Verifying the root:

~~~java
import javax.xml.namespace.QName;

QName expected = new QName(
    "urn:example:orders:v1",
    "GetOrderRequest"
);

assert expected.equals(root.getName());
~~~

In real unit tests, use JUnit Assertions rather than Java's `assert` keyword (since `assert` is disabled unless the JVM runs with `-ea`).

**Goal:** Send the exact `GetOrderRequest` element required by the WSDL. Never send `GetOrderRequestType` as the root element just because the Java class has that name.

### 5.1. What if no matching `ObjectFactory` method exists?

First check the XSD root elements and generated bindings. Do not immediately construct a `JAXBElement` with a guessed QName:

~~~java
// Only do this after verifying the QName and declared type:
new JAXBElement<>(
    new QName("urn:example:orders:v1", "GetOrderRequest"),
    GetOrderRequestType.class,
    request
);
~~~

That constructor can be used in intentionally designed cases, but an `ObjectFactory` generated from the XSD is safer because it encapsulates `@XmlElementDecl` annotations and the contract's element factory rules.

### 5.2. What does a wrong `JAXBElement` look like?

An object such as:

~~~java
new JAXBElement<>(
    new QName("urn:example:orders:v2", "GetOrderRequest"),
    GetOrderRequestType.class,
    request
);
~~~

carries a v2 QName even though the `GetOrderRequestType` Java class comes from v1 bindings. The marshaller will produce XML that a v1 server rejects. **The right Java class cannot rescue a wrong QName.**

## 6. Configuring `Jaxb2Marshaller`

Spring OXM's `Jaxb2Marshaller` serves as both `Marshaller` and `Unmarshaller` for JAXB. Java configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrdersBindingConfiguration {

    @Bean(name = "ordersMarshaller")
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller =
            new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.contract.orders.v1"
        );

        return marshaller;
    }
}
~~~

`setContextPath` takes the **JAXB binding package name**, not the file path to the XSD. The package must contain appropriate JAXB metadata—typically `ObjectFactory`/`jaxb.index` or another context initialization format supported by the JAXB runtime.

Another option, when the project has explicit generated root classes or JAXB-bound classes, is `setClassesToBeBound(...)`. `setPackagesToScan(...)` is also available in some scenarios. Choose the `JAXBContext` initialization style matching your binding structure; do not mix strategies arbitrarily so it stays clear which classes are loaded.

### 6.1. Enabling XSD validation when needed

You can configure:

~~~java
import org.springframework.core.io.ClassPathResource;

marshaller.setSchema(
    new ClassPathResource("xsd/orders-v1.xsd")
);
~~~

This enables JAXB marshalling/unmarshalling with schema validation as supported by the runtime. If the XSD uses `xs:include`/`xs:import`, supply the appropriate resources/resolver so the schema compiler resolves all dependencies.

**Important:** Omitting a schema **does not mean JAXB checks nothing**, yet it also **does not guarantee** facets like `pattern`, `minOccurs`, `enumeration`, and element ordering are enforced. For contract-first integration, write explicit validation tests.

### 6.2. Do not generate XJC classes dynamically at runtime startup

`Jaxb2Marshaller` does not generate code from XSD/WSDL when sending SOAP requests. Class generation happens at build time; runtime uses compiled classes and JAXB metadata to marshal and unmarshal.

Manage binding versions just like dependencies: when WSDL/XSD changes, evaluate breaking changes, deliberately regenerate code, run tests, and deploy the matching v1/v2 JAXB package.

### 6.3. Optimize with shared beans, but avoid mutating config at runtime

Defining `Jaxb2Marshaller` as a Spring bean is far better than recreating a `JAXBContext` on every SOAP call. Once configured and initialized, a Spring-managed marshaller can serve many calls per Spring OXM design; never mutate `setContextPath`/`setSchema` while threads are sending requests.

Dynamic values such as per-call URLs, correlation IDs, or SOAPActions should be passed through the call API or template callbacks—not by mutating shared bean configuration across threads.

## 7. Configuring `WebServiceTemplate` for JAXB

Wiring example:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean(name = "ordersTemplate")
    public WebServiceTemplate ordersTemplate(
            @Qualifier("ordersMarshaller")
            Jaxb2Marshaller marshaller) {

        WebServiceTemplate template =
            new WebServiceTemplate();

        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);

        template.setDefaultUri(
            "https://partner.example.test/ws"
        );

        return template;
    }
}
~~~

Responsibilities:

- `setMarshaller`: converts JAXB requests to XML.
- `setUnmarshaller`: converts response XML to JAXB objects.
- `setDefaultUri`: URI used when the call method omits an explicit URI.
- Message factory and message sender are configured/initialized per template/framework version; for SOAP 1.1/1.2 and enterprise TLS, explicitly select them according to the contract.

`WebServiceTemplate` can also be configured via `WebServiceGatewaySupport` or Spring XML. Either way, verify that **both marshaller and unmarshaller understand the exact contract version being called**.

### 7.1. Distinguishing URI and QName

Suppose the service has endpoint URL:

~~~text
https://partner.example.test/api/order/soap
~~~

and XSD namespace:

~~~text
urn:example:orders:v1
~~~

The transport URI and the XML namespace URI serve different purposes. Switching hosts/gateways does not require changing `targetNamespace`; conversely, upgrading the contract namespace cannot be solved merely by updating `setDefaultUri`.

### 7.2. Can one template call multiple URIs?

`WebServiceTemplate` provides overloads accepting an explicit per-request URI:

~~~java
Object result = template.marshalSendAndReceive(
    "https://staging.partner.example.test/ws",
    root
);
~~~

Keeping `defaultUri` stable fits a fixed partner endpoint. Per-call URIs can be useful across staging/production or sites, provided you maintain an allowlist of approved hosts and never accept arbitrary URLs from untrusted users (which risks SSRF or credential leaks).

### 7.3. Configuring multiple SOAP clients

An application may call both `OrdersService v1` and `BillingService v2`. Do not share one JAXB package, schema, or marshaller just because both use SOAP. Each client needs at least:

~~~text
Client identity / contract version
    -> JAXBContext with matching package
    -> Matching XSD version
    -> SOAP message factory / binding
    -> Endpoint URI
    -> Interceptors / WS-Security policy
    -> HTTP sender / TLS trust
~~~

When multiple beans share the same type, use bean names or `@Qualifier` to avoid injecting the wrong marshaller.

## 8. Common variants of `marshalSendAndReceive`

`WebServiceTemplate` exposes several overloads depending on whether you use the default URI or an explicit URI, with or without a callback.

| Call pattern | When to use |
|---|---|
| `marshalSendAndReceive(request)` | Uses configured `defaultUri` |
| `marshalSendAndReceive(uri, request)` | Selects an explicit endpoint URI |
| `marshalSendAndReceive(request, callback)` | Uses default URI and customizes the SOAP message |
| `marshalSendAndReceive(uri, request, callback)` | Specifies both URI and callback for that call |

Example:

~~~java
Object result = template.marshalSendAndReceive(
    root
);
~~~

With callback:

~~~java
Object result = template.marshalSendAndReceive(
    "https://partner.example.test/ws",
    root,
    callback
);
~~~

**Note:** `marshalSendAndReceive` accepts `Object` and returns `Object`, with no compile-time generic constraint on the response type. Always verify the actual runtime type, QName, and values upon receipt instead of blindly casting on the assumption that "the response must match the expected class".

### 8.1. When no marshaller is configured

Calling `marshalSendAndReceive` on a template without a configured marshaller/unmarshaller raises a configuration or mapping error. Do not attempt to pass an arbitrary Java object hoping the framework guesses a `JAXBContext`.

A unit test initializing the template/client adapter catches this before deployment.

### 8.2. When to use `sendSourceAndReceive`?

If you want to send an XML `Source` instead of a JAXB object, APIs such as `sendSourceAndReceiveToResult` are available. That works directly at the XML level, outside the main focus of this lesson. With contract-first schemas and generated JAXB classes, `marshalSendAndReceive` usually reduces boilerplate XML construction/parsing and preserves stronger Java types.

## 9. `SOAPAction` and `WebServiceMessageCallback`

Many SOAP 1.1 WSDL bindings specify a `soapAction` per operation. A client with the right payload QName but the wrong SOAPAction may be rejected or misrouted by the gateway or partner.

Spring-WS provides `SoapActionCallback`:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

Object result = template.marshalSendAndReceive(
    root,
    new SoapActionCallback(
        "urn:example:orders:action:GetOrder"
    )
);
~~~

The string `urn:example:orders:action:GetOrder` is purely **illustrative**; always copy the exact value from the real WSDL binding. Never guess SOAPAction from Java method names.

### 9.1. QName, operation, and SOAPAction are distinct

| Concept | Example | Purpose |
|---|---|---|
| Request root QName | `{urn:example:orders:v1}GetOrderRequest` | Identifies the XML payload |
| WSDL operation | `GetOrder` | Operation name in portType/binding |
| SOAPAction | `urn:example:orders:action:GetOrder` | Action metadata per SOAP binding |
| Endpoint address | `https://partner.example.test/ws` | Network URI |
| JAXB class | `GetOrderRequestType` | Java structure for the XSD type |

Changing SOAPAction does not change the QName; changing the endpoint address does not change the namespace. Test each boundary separately.

### 9.2. SOAP 1.1 and SOAP 1.2

SOAP 1.1 typically uses HTTP media type `text/xml` and the `SOAPAction` HTTP header. SOAP 1.2 uses `application/soap+xml` and may carry an `action` media-type parameter per binding.

Do not assume that moving `SoapActionCallback` from SOAP 1.1 to SOAP 1.2 works identically for every partner. Pick the right `SoapVersion` on the message factory and verify the WSDL SOAP binding, Content-Type, and actual action requirements.

### 9.3. Callback adding a SOAP Header

For a contract-defined SOAP Header:

~~~java
import javax.xml.namespace.QName;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.SoapHeaderElement;

WebServiceMessageCallback correlationCallback =
    new WebServiceMessageCallback() {

        @Override
        public void doWithMessage(
                WebServiceMessage message) {

            SoapMessage soap = (SoapMessage) message;

            QName headerName = new QName(
                "urn:example:common:v1",
                "CorrelationId"
            );

            SoapHeaderElement element =
                soap.getSoapHeader()
                    .addHeaderElement(headerName);

            element.setText("REQ-2048");
        }
    };
~~~

This callback example **assumes the template uses a SOAP message factory**. If the message is not a `SoapMessage`, check/classify before casting. The header QName must be accepted by the partner and, under WS-Security, must be included in signed parts if policy requires it.

Callbacks differ from `ClientInterceptor`: a callback targets **the request of this specific call**, whereas an interceptor is registered on the template and provides hooks for request, response, Fault, and completion.

## 10. Writing a typed gateway instead of leaking `Object` into the domain

In business code, do not repeat `marshalSendAndReceive` calls and raw casts everywhere. Wrap them in a client adapter whose methods return domain types or explicitly verified response types.

Complete example using **named complex type + `JAXBElement`** bindings:

~~~java
package com.example.integration.orders;

import javax.xml.namespace.QName;

import jakarta.xml.bind.JAXBElement;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

import com.example.contract.orders.v1.GetOrderRequestType;
import com.example.contract.orders.v1.GetOrderResponseType;
import com.example.contract.orders.v1.ObjectFactory;

public final class PartnerOrderSoapClient {

    private static final String NS =
        "urn:example:orders:v1";

    private static final QName RESPONSE_QNAME =
        new QName(NS, "GetOrderResponse");

    private static final String GET_ORDER_ACTION =
        "urn:example:orders:action:GetOrder";

    private final WebServiceTemplate template;
    private final ObjectFactory factory = new ObjectFactory();

    public PartnerOrderSoapClient(
            WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponseType getOrder(String orderId) {
        GetOrderRequestType request =
            new GetOrderRequestType();

        request.setOrderId(orderId);
        request.setIncludeHistory(Boolean.FALSE);

        JAXBElement<GetOrderRequestType> requestRoot =
            factory.createGetOrderRequest(request);

        Object raw = template.marshalSendAndReceive(
            requestRoot,
            new SoapActionCallback(GET_ORDER_ACTION)
        );

        if (!(raw instanceof JAXBElement<?> responseRoot)) {
            throw new IllegalStateException(
                "SOAP response lacks a JAXB element root"
            );
        }

        if (!RESPONSE_QNAME.equals(responseRoot.getName())) {
            throw new IllegalStateException(
                "SOAP response root QName violates contract: "
                    + responseRoot.getName()
            );
        }

        Object value = responseRoot.getValue();

        if (!(value instanceof GetOrderResponseType response)) {
            throw new IllegalStateException(
                "SOAP response value has unexpected JAXB type"
            );
        }

        return response;
    }
}
~~~

Key takeaways:

1. The project uses XSD-generated bindings; `ObjectFactory` holds the root QName declaration.
2. The `getOrder(String)` client API hides `JAXBElement` and the template's `Object` return type from the business layer.
3. Verify the **QName** before trusting the wrapped value type.
4. Never cast straight to `(GetOrderResponseType) template.marshalSendAndReceive(...)` because in this binding style the returned object is typically a `JAXBElement<?>`.
5. `SoapActionCallback` uses the exact value from the real WSDL binding.
6. Production code can add `orderId` validation, a domain mapper, logging, security, and exception mapping per project architecture.

This example assumes generated APIs matching the XSD in section 3. When XJC customizations alter class, constructor, or method names, use the exact generated signatures—never rename by guessing.

### 10.1. If the root class has `@XmlRootElement`

In a different binding style:

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-2048");

Object raw = template.marshalSendAndReceive(request);

if (!(raw instanceof GetOrderResponse response)) {
    throw new IllegalStateException(
        "Response is not GetOrderResponse"
    );
}
~~~

Use this style only when XJC/JAXB classes genuinely carry the right root mapping. Good practice is writing a test that asserts the serialized XML QName, since matching Java class names alone is not enough.

### 10.2. Why not match class names to operation names?

Class `GetOrderRequestType` represents a reusable type that could be referenced by multiple global elements. The XML element QName is what identifies the contract element. Do not rename JAXB classes yourself expecting the SOAP Body or WSDL to follow automatically.

### 10.3. `null` or empty responses

Depending on the template operation, a call may produce no response payload—for example, a one-way contract or special configuration. For a request/response `GetOrder` operation, treat a `null`/missing response as a **contract violation** and handle it explicitly; never pass `null` silently into the domain.

Test normal responses, SOAP Faults, responses missing a root, responses with wrong namespaces, and unexpectedly empty responses.

## 11. Declaring the service adapter in Spring

To keep wiring separate from business classes:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersGatewayConfiguration {

    @Bean
    public PartnerOrderSoapClient partnerOrderSoapClient(
            @Qualifier("ordersTemplate")
            WebServiceTemplate template) {

        return new PartnerOrderSoapClient(template);
    }
}
~~~

Business layer usage:

~~~java
GetOrderResponseType response =
    partnerOrderSoapClient.getOrder("ORD-2048");

switch (response.getStatus()) {
    case PAID -> { /* ... */ }
    case PENDING -> { /* ... */ }
    case CANCELLED -> { /* ... */ }
}
~~~

The `switch` assumes XJC generated an `OrderStatusType` enum. With binding customizations or different schemas, accessors and types may vary. In larger systems, domain services typically consume an application-owned `OrderStatus` rather than depending on a generated XJC enum.

### 11.1. `WebServiceGatewaySupport` is an alternative

Spring-WS provides `WebServiceGatewaySupport` for writing client gateways using inheritance and calling `getWebServiceTemplate()`.

You may choose:

~~~java
public class OrderGateway extends WebServiceGatewaySupport {

    public Object getOrder(Object request) {
        return getWebServiceTemplate()
            .marshalSendAndReceive(request);
    }
}
~~~

Inheritance is optional, however. Constructor injection of `WebServiceTemplate` as shown in section 10 is usually clearer, easier to test, and cleaner when managing multiple clients. Regardless of style, JAXB contracts, namespaces, message factories, and Fault handling work identically.

## 12. When are JAXB objects created on the client?

From the XSD, XJC generates types/classes at build time; at runtime the application creates instances to send. Sequence:

~~~text
XSD/WSDL contract
     |
     +-- Build-time JAXB code generation
              |
              v
        ObjectFactory / JAXB classes
              |
              v
        Build request from domain data
              |
              v
        marshalSendAndReceive
              |
              v
        JAXB response / JAXBElement
              |
              v
        Map to domain response
~~~

`Jaxb2Marshaller` does not invoke XJC dynamically at runtime. Changing an XSD does not auto-update running client classes. You must release new code with regenerated bindings and verify compatibility across service versions.

### 12.1. A domain mapper avoids direct JAXB coupling

Example:

~~~java
public record OrderQuery(
    String orderId,
    boolean includeHistory
) {}

public record OrderSummary(
    String orderId,
    String status
) {}
~~~

Mapper:

~~~java
GetOrderRequestType toJaxb(OrderQuery query) {
    GetOrderRequestType request = new GetOrderRequestType();
    request.setOrderId(query.orderId());
    request.setIncludeHistory(query.includeHistory());
    return request;
}

OrderSummary fromJaxb(GetOrderResponseType response) {
    return new OrderSummary(
        response.getOrderId(),
        response.getStatus().value()
    );
}
~~~

`response.getStatus().value()` is common for XJC-generated enums, depending on the actual binding. When the domain enum differs from the contract enum, map explicitly and throw an error on unknown statuses—never coerce unknown values to a default like `"SUCCESS"`.

For services with many fields, a dedicated mapper lets you unit-test optional/nil handling, monetary amounts, and timestamps independently of the network.

## 13. Cases where semantics are easily lost during a JAXB round-trip

### 13.1. Optional is not the same as `false`

`includeHistory` is an optional `xs:boolean`. A request omitting the element can mean something different from `<includeHistory>false</includeHistory>`.

JAXB may generate `Boolean`, allowing `null` to represent omission:

~~~java
request.setIncludeHistory(null);          // May omit the element.
request.setIncludeHistory(Boolean.FALSE); // Sends false.
~~~

Exact behavior depends on the generated binding and mapper. Never silently convert `null` to `false` if the business contract distinguishes "partner omitted" from "partner explicitly excluded".

### 13.2. `note` absent vs. nil vs. empty

`note` is both optional and nillable. Three XML forms can carry distinct meanings:

~~~xml
<!-- note absent -->
~~~

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<ord:note
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

Depending on binding rules, XJC may use `JAXBElement<String>` to preserve presence/nil state, or generate a nullable getter that collapses some states. If your business logic distinguishes all three cases, inspect the generated code and write dedicated round-trip tests.

### 13.3. `BigDecimal` instead of `double`

When an XSD uses `xs:decimal` for monetary amounts, prefer `BigDecimal`; avoid constructing money from binary `double`:

~~~java
BigDecimal amount = new BigDecimal("125000.50");
~~~

When comparing numeric values:

~~~java
boolean sameValue =
    new BigDecimal("1.0").compareTo(
        new BigDecimal("1.00")
    ) == 0;
~~~

`BigDecimal.equals()` checks scale as well, whereas XSD decimal value-space treats those two lexical forms as numerically equal. If the application must preserve exact scale, enforce it explicitly rather than assuming marshalling preserves character-for-character formatting.

### 13.4. `XMLGregorianCalendar` and timezones

`xs:dateTime` is typically mapped by XJC to `XMLGregorianCalendar`. Values may carry an offset such as:

~~~xml
<ord:createdAt>2026-11-27T09:30:00+07:00</ord:createdAt>
~~~

or have no timezone (if allowed by the contract). Converting to `Instant` or `OffsetDateTime` requires an explicit policy; never assume offset-less timestamps are UTC.

## 14. What happens when the response does not match the expected JAXB type?

Possible cases:

| Scenario | Consequence |
|---|---|
| Response root QName matches and type fits binding | Unmarshalling succeeds |
| Prefix differs, namespace URI matches | Usually still valid |
| Root namespace is v2 instead of v1 | Global element unrecognized; mapping fails |
| Root local name differs | JAXB reports unexpected element |
| Server adds a new enum value | Older binding may fail or behave unexpectedly |
| Missing required child | Caught by XSD validation if enabled; default JAXB does not always enforce |
| SOAP Body is a Fault | Enters Fault path, not normal JAXB response |
| SOAP 1.2 Envelope hits a SOAP 1.1-only factory | Fails at message factory before JAXB |
| Malformed XML or unsafe entities | Parser/security exception |
| Empty response when output is required | Violates business/contract expectation |

A client may receive a `GetOrderResponse` with the right QName yet `status=DELIVERED`, outside the v1 enum. Never work around it by catching the exception and returning `PAID` by default; determine whether the server changed the contract or emitted corrupt data.

### 14.1. Unmarshalling is not full schema validation

If the marshaller does not enable `setSchema(...)` or separate validation is absent, some structural errors will still pass the JAXB runtime. In enterprise messaging, maintain regression tests with independent XML fixtures derived from the XSD so both sides do not silently tolerate drift.

### 14.2. Avoid accidentally sharing a `JAXBContext` across v1/v2

When running versions side by side, isolate contexts/packages and QNames:

~~~text
com.example.contract.orders.v1 -> urn:example:orders:v1
com.example.contract.orders.v2 -> urn:example:orders:v2
~~~

Never simply swap the endpoint URI while using v1 bindings to send v2 QNames. If an adapter bridges two versions, it must translate fields deliberately and be thoroughly tested for breaking changes.

## 15. Distinguishing SOAP Faults, transport errors, and JAXB errors

A `marshalSendAndReceive` call can fail at several layers. Identify whether the failure occurred **before sending**, **during transport**, **in the SOAP response**, or **during JAXB decoding**.

| Error layer | Examples | Handling approach |
|---|---|---|
| Marshal request | JAXB lacks root element; Java object violates XSD | Fix binding/schema; never retry the same request |
| HTTP transport | 404, misrouted proxy, 503 with no SOAP body | Inspect endpoint/gateway |
| I/O / TLS | Timeouts, certificate trust error, connection reset | Check transport/TLS; retry conditionally |
| SOAP protocol | Envelope/Content-Type mismatch for SOAP 1.1/1.2 | Align SOAP factory and binding |
| SOAP Fault | Server returned `soap:Fault` | Fault resolver and business policy |
| Unmarshal response | Wrong root QName, response type incompatible with binding | Evaluate contract/version mismatch |
| XSD validation | `status` outside enum, missing required element | Contract-invalid data |
| Business response | XSD-valid `status=CANCELLED` | Handle in business logic, not as a SOAP Fault |

### 15.1. A SOAP Fault is not `GetOrderResponse`

Sample SOAP 1.1 Fault:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

When `WebServiceTemplate` receives a SOAP Fault, it invokes `FaultMessageResolver` rather than unmarshalling the Fault as `GetOrderResponseType`. Spring-WS provides `SoapFaultMessageResolver` and `SoapFaultClientException` for this.

SOAP 1.2 Faults use `Code`/`Reason`. Never write logic reading only 1.1 `faultcode`/`faultstring` and assume it covers all SOAP versions.

### 15.2. Classifying errors in the client adapter

Illustrative code example:

~~~java
import org.springframework.ws.client.WebServiceIOException;
import org.springframework.ws.client.WebServiceTransportException;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.oxm.XmlMappingException;

public GetOrderResponseType lookup(String orderId) {
    try {
        return partnerClient.getOrder(orderId);

    } catch (SoapFaultClientException fault) {
        throw new PartnerRejectedRequestException(
            "Partner returned SOAP Fault", fault
        );

    } catch (WebServiceTransportException transport) {
        throw new PartnerUnavailableException(
            "HTTP transport error", transport
        );

    } catch (WebServiceIOException io) {
        throw new PartnerUnavailableException(
            "Connection or I/O error", io
        );

    } catch (XmlMappingException xml) {
        throw new PartnerContractException(
            "SOAP XML incompatible with JAXB binding", xml
        );
    }
}
~~~

`PartnerRejectedRequestException`, `PartnerUnavailableException`, and `PartnerContractException` are **application-defined exceptions**, not Spring-WS classes. The snippet illustrates an adapter method signature; add enclosing class/fields and review the exact exception hierarchy of your framework version in production.

Never catch every exception and return `null` or a fake `GetOrderResponse` with `status=PAID`. Callers must know whether the server returned a Fault, failed to reply, or broke the contract.

### 15.3. Never retry blindly

- SOAP 1.1 `Client` / SOAP 1.2 `Sender` usually signals a request defect; retrying the exact payload rarely helps.
- SOAP 1.1 `Server` / SOAP 1.2 `Receiver` may be transient, but check fault details and partner policies.
- A timeout after the server already executed a side-effecting operation can cause duplicate transactions if retried blindly.

Retries belong in the client adapter layer with an **idempotency key**, timeout budget, backoff, and retry cap. Never perform unbounded recursive retries inside `ClientInterceptor.handleFault`.

### 15.4. Do not leak sensitive data when logging Faults

Never log raw SOAP Bodies, tokens, private keys, passwords, certificate secrets, or Fault Details carrying customer data. Log safe correlation IDs, operation names, fault codes, and normalized error categories per security policy.

## 16. `ClientInterceptor` in `WebServiceTemplate`

`WebServiceTemplate` lets you register `ClientInterceptor`s to add SOAP Headers, WS-Security, tracing, and metrics:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

template.setInterceptors(new ClientInterceptor[] {
    observationInterceptor,
    correlationInterceptor,
    securityInterceptor
});
~~~

Order matters. In a typical setup:

~~~text
Outbound request:
    Observation -> Correlation -> Security -> HTTP

Inbound response / SOAP Fault:
    HTTP -> Security -> Correlation -> Observation
~~~

In branches that return `false` or throw exceptions, not every interceptor executes every lifecycle method. Test callback ordering on your exact Spring-WS version.

### 16.1. Four callbacks of `ClientInterceptor`

| Callback | Typical responsibility |
|---|---|
| `handleRequest` | Attach SOAP Headers, start tracing, sign/encrypt per policy |
| `handleResponse` | Handle normal response, observability, metadata |
| `handleFault` | Observe SOAP Fault without swallowing the Fault resolver |
| `afterCompletion` | Close spans/timers, perform lifecycle cleanup |

Do not treat `handleResponse` as proof of business success. A normal SOAP response can carry `CANCELLED` or a business rejection. Likewise, HTTP/TLS errors may never construct a `SoapFault` object, so you cannot rely solely on `handleFault` to count all failures.

### 16.2. Correlation ID must be per-call state

A singleton interceptor must never hold a `currentCorrelationId` field, as concurrent threads will hit race conditions. Store metadata on `MessageContext` or a properly scoped tracing context:

~~~java
@Override
public boolean handleRequest(MessageContext context) {
    String id = UUID.randomUUID().toString();
    context.setProperty("partner.orders.correlation", id);

    SoapMessage soap = (SoapMessage) context.getRequest();
    SoapHeaderElement header = soap.getSoapHeader()
        .addHeaderElement(
            new QName("urn:example:common:v1", "CorrelationId")
        );

    header.setText(id);
    return true;
}
~~~

This is an illustrative snippet assuming a SOAP message factory and a partner accepting that header QName. Adding a header before signing does not automatically include that header in the signature; configure signed parts explicitly.

### 16.3. Per-operation callbacks vs. shared interceptors

Use `SoapActionCallback` or `WebServiceMessageCallback` for actions/headers specific to one call. Use `ClientInterceptor` for cross-cutting concerns across calls. Avoid having both add `CorrelationId` or overwrite SOAPAction, which can produce conflicting metadata.

## 17. SOAP version, message factory, and Content-Type

One JAXB object can travel inside either a SOAP 1.1 or a SOAP 1.2 Envelope; **the SOAP version is not decided by JAXB classes**.

| Attribute | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Media type | `text/xml` | `application/soap+xml` |
| Action | HTTP header `SOAPAction` | Media-type `action` parameter per binding |
| Fault group | `Client` / `Server` | `Sender` / `Receiver` |

If the server requires SOAP 1.1, example message factory configuration:

~~~java
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

SaajSoapMessageFactory factory =
    new SaajSoapMessageFactory();

factory.setSoapVersion(SoapVersion.SOAP_11);

template.setMessageFactory(factory);
~~~

This illustrates **selected APIs**; in production, let Spring manage the bean initialization/lifecycle of the SOAP message factory. For SOAP 1.2, verify that the WSDL binding/partner supports it and configure `SOAP_12` on the factory accordingly.

A right SOAPAction does not fix a wrong Body QName; conversely, a right Body QName does not rescue an incompatible SOAPAction. Test both.

### 17.1. A WSDL can declare multiple SOAP ports

If a WSDL defines multiple bindings/ports, pick the port matching both the SOAP version and the endpoint. Never take a SOAP 1.2 `soap:address` and call it with a SOAP 1.1-only factory.

## 18. HTTP/HTTPS transport and certificates

`WebServiceTemplate` uses a `WebServiceMessageSender` to connect to the service. Typical settings needed:

- Connect timeout and response/read timeout.
- HTTP proxy, connection pooling, and keep-alive.
- Policy-compliant TLS protocols and cipher suites.
- Truststore/certificate validation.
- Client certificate when the partner uses mutual TLS.
- HTTP authentication if required.
- DNS and endpoint network routing.

Never embed passwords, private keys, keystore passwords, or access tokens in source code. Use a secret manager and key-rotation procedures.

### 18.1. Timeouts belong to the message sender

API names and parameter types vary across message sender / HTTP client implementations and Spring-WS versions. Never copy `setReadTimeout(int)` from an older sender into a newer library expecting `Duration` or a distinct request config without checking. Swapping `Jaxb2Marshaller` does not configure timeouts.

### 18.2. HTTP 200 is not enough

A proxy may return HTTP 200 with an HTML login page; a server may return an Envelope with the wrong SOAP version. JAXB will fail despite the network status succeeding. Verify Content-Type, SOAP Envelope, payload QName, and schema rather than status code alone.

### 18.3. Never accept arbitrary endpoint URIs from users

`marshalSendAndReceive(uri, request)` allows selecting a URL per call. Taking that URI straight from external input exposes the application to SSRF or leaking credentials to unintended hosts. Pick hosts from a trusted partner registry and maintain separate staging/production configurations.

## 19. WS-Security and signing/encryption policies

An enterprise SOAP service may require:

- UsernameToken.
- Timestamp, clock skew, and replay protection.
- XML Signature over the SOAP Body and selected Headers.
- XML Encryption over sensitive content.
- Certificate trust, compliant algorithms, and key rotation.

Spring-WS integrates Apache WSS4J in supported versions. Conceptual sketch:

~~~java
// Pseudocode, not a complete production configuration:
//
// Wss4jSecurityInterceptor security = new Wss4jSecurityInterceptor();
// security.setSecurementActions("Timestamp Signature");
// security.setValidationActions("Timestamp Signature");
//
// Requires crypto configuration, aliases, keystore,
// truststore, password callbacks, signed parts,
// timestamp policy, replay protection, and algorithms.
~~~

Do not treat this sketch as complete security configuration. APIs, modules, and configuration details vary by Spring-WS/WSS4J version.

### 19.1. Ordering Header creation and signing

If a partner requires `CorrelationId` to be signed, create the Header before signing and configure the **Header QName as a signed part**. Simply adding the header prior to signing does not protect it if the policy only signs the SOAP Body.

### 19.2. Avoid mutating signed XML

Changing namespace declarations, text content, element order, or serialization can break XML signatures under canonicalization/reference verification. A logging interceptor must never re-marshal signed payloads just to prettify prefixes.

### 19.3. XML security is distinct from WS-Security

Even with TLS and signatures, clients must still guard against XXE, external entities, external schema fetches, and XML resource exhaustion across the SOAP parser, JAXB, and validators. WS-Security enforces message integrity/authentication per policy; it does not replace parser hardening.

## 20. `MockWebServiceServer`: testing the client without a live partner

`spring-ws-test` provides `MockWebServiceServer` to simulate a partner SOAP service and assert outgoing requests from `WebServiceTemplate`.

| Tool | Purpose |
|---|---|
| `MockWebServiceServer` | Tests the **client** and `WebServiceTemplate` |
| `MockWebServiceClient` | Tests the **server** and `@Endpoint` |

### 20.1. Testing a JAXB round-trip

JUnit 5 example using the binding package from earlier sections and `PartnerOrderSoapClient`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import com.example.contract.orders.v1.GetOrderResponseType;
import com.example.contract.orders.v1.OrderStatusType;

class PartnerOrderSoapClientTest {

    @Test
    void marshalsRequestAndUnmarshalsResponse() throws Exception {
        Jaxb2Marshaller jaxb = new Jaxb2Marshaller();
        jaxb.setContextPath("com.example.contract.orders.v1");
        jaxb.afterPropertiesSet();

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(jaxb);
        template.setUnmarshaller(jaxb);
        template.setDefaultUri("https://partner.example.test/ws");

        MockWebServiceServer mock =
            MockWebServiceServer.createServer(template);

        String expectedRequest = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
                <ord:includeHistory>false</ord:includeHistory>
            </ord:GetOrderRequest>
            """;

        String responseXml = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
                <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """;

        mock.expect(payload(new StringSource(expectedRequest)))
            .andRespond(withPayload(new StringSource(responseXml)));

        PartnerOrderSoapClient gateway =
            new PartnerOrderSoapClient(template);

        GetOrderResponseType response =
            gateway.getOrder("ORD-2048");

        assertEquals("ORD-2048", response.getOrderId());
        assertEquals(OrderStatusType.PAID, response.getStatus());

        mock.verify();
    }
}
~~~

This example requires generated JAXB classes and Spring-WS test/JUnit dependencies. If XJC generates different accessors or enums, adapt the code to the real bindings. `MockWebServiceServer` replaces transport and does not test real TLS or proxies.

`mock.expect(payload(...))` verifies the request XML produced by JAXB. XML matchers should compare QNames and structure rather than enforcing byte-identical prefixes. `mock.verify()` asserts that all expectations were met.

### 20.2. Testing `SOAPAction` and SOAP Headers

`spring-ws-test` matchers can assert both action and payload:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.soapAction;

// Suggested expectation using the matcher API of your version:
soapAction("urn:example:orders:action:GetOrder");
~~~

In a complete test, attach the matcher to `mock.expect(...)` alongside the response creator rather than invoking a matcher standalone. To verify custom Headers, write a `RequestMatcher` reading `SoapMessage#getSoapHeader()` and comparing QNames rather than raw prefixes.

### 20.3. Testing a response with the wrong QName

A mock response containing:

~~~xml
<x:GetOrderResponse xmlns:x="urn:example:orders:v2">
    <x:orderId>ORD-2048</x:orderId>
    <x:status>PAID</x:status>
</x:GetOrderResponse>
~~~

has a v2 root QName, incompatible with the v1 contract. The client must reject it or report a contract mismatch per JAXB/schema settings, never forcing it into the v1 type merely because the local name matches.

### 20.4. Testing SOAP Faults separately

Use the SOAP Fault response creator provided by your Spring-WS test version to simulate remote Faults. Assert that:

1. `handleFault` is invoked if an interceptor is registered and the Fault is recognized.
2. Fault responses are never unmarshalled into `GetOrderResponseType`.
3. Callers receive `SoapFaultClientException` (under default resolver) or an explicit application exception.
4. Fault Details are not logged raw.
5. Non-SOAP HTTP errors and transport timeouts are tested separately.

Do not treat every HTTP 500 as a SOAP Fault; a valid SOAP Envelope/Fault must actually be present.

## 21. XSD testing before and after JAXB

A thorough test suite should cover these boundaries:

~~~text
Java request -> marshal -> XML -> XSD validate
XML fixture -> unmarshal -> Java -> marshal -> XSD validate
SOAP client -> MockWebServiceServer -> SOAP response -> JAXB
SOAP Fault -> Fault resolver / client exception
Transport failure -> transport exception / retry policy
~~~

**Do not generate all XML fixtures using the very marshaller under test.** If both marshaller and unmarshaller share the same QName/namespace bug, a self-generated round-trip can still pass. Keep independent XML fixtures derived from the published XSD/WSDL.

### 21.1. Boundary data matrix

| Case | Input or response | Expected result |
|---|---|---|
| B1 | `orderId=ORD-1` | XSD valid |
| B2 | `orderId=ORD-2048` | XSD valid |
| B3 | `orderId=ABC` | Fails `pattern` |
| B4 | `orderId=""` | Fails `minLength` and pattern |
| B5 | Missing `orderId` | Fails required field |
| B6 | `includeHistory` omitted | Satisfies `minOccurs=0` |
| B7 | `includeHistory=false` | Valid |
| B8 | `includeHistory=0` | Valid lexical form for `xs:boolean` |
| B9 | `includeHistory=maybe` | Invalid `xs:boolean` |
| B10 | `status=PAID` | Valid response enum |
| B11 | `status=DELIVERED` | Invalid response enum |
| B12 | Response changes prefix, keeps v1 namespace URI | Valid |
| B13 | Response changes namespace to v2 | Incompatible with v1 |
| B14 | `note` absent/empty/nil | Tests contract semantics |
| B15 | `status` precedes `orderId` | Violates `xs:sequence` |
| B16 | SOAP 1.2 Envelope hits SOAP 1.1 factory | Protocol error |
| B17 | SOAP Fault from server | Fault path, not JAXB response |

### 21.2. Compare XML semantically, not byte-for-byte

When marshalling, JAXB may emit prefix `ns2` instead of `ord`, vary indentation, or escape XML entities differently while keeping QNames and values identical. Tests should parse XML in a namespace-aware way comparing QNames, types/values, and element order, then validate against the XSD.

For `BigDecimal` currency values, comparing numeric value via `compareTo()==0` is usually more appropriate than `equals()` unless scale must be preserved; for timestamps, know whether the contract compares instants or preserves offsets. Avoid flattening every data type into strings for comparison.

### 21.3. Test optional, nil, and empty independently

In SOAP exchanges, an element may be:

- Absent.
- Present and empty.
- Present with `xsi:nil="true"`.

JAXB bindings may distinguish these via `JAXBElement<T>` or class metadata depending on the schema. If the domain treats absent as "unchanged", nil as "clear", and empty as "set empty string", test both XML→Java and Java→XML directions to prevent collapsing distinct states.

## 22. Common errors and diagnostics

| Symptom | Common cause | Troubleshooting step |
|---|---|---|
| JAXB reports missing `@XmlRootElement` | Passing a named complex type directly | Use `ObjectFactory` / `JAXBElement` |
| `Unexpected element` | Wrong root QName; client/server namespace mismatch | Compare URI + local name and XSD/WSDL versions |
| New enum causes unmarshal error | Response outside client binding/XSD | Evaluate breaking change |
| Class not known to `JAXBContext` | Missing package/classes in context | Check `setContextPath` or bound classes |
| Response object has unexpected type | Root binding may be `JAXBElement` | Inspect QName and wrapped value before casting |
| SOAP client receives HTTP 415 | Content-Type/SOAP version mismatch | Align message factory and WSDL binding |
| SOAP Fault regarding action | `SOAPAction` mismatch | Check `soapAction` in WSDL |
| TLS handshake error | Certificate/trust/protocol mismatch | Inspect message sender and TLS configuration |
| Timeout without a Fault | No SOAP message returned | Apply transport policy |
| Server rejects Header | Wrong QName, `mustUnderstand`, or WS-Security policy | Verify SOAP header/trust/signature |
| Enabling XSD validation breaks existing calls | Requests/responses were already schema-invalid | Test against independent XML fixtures |
| Partner B fails while Partner A works | Shared/wrong JAXB, template, or security policy | Isolate client per partner |
| Correlation logs mix across calls | Stateful singleton interceptor holding request ID | Store per-call in `MessageContext` |
| WSDL loads, XSD import fails | Bad schema location/resolver | Fetch/bundle all imports and includes |

### 22.1. Debugging an unexpected element error

Proceed in order:

1. Determine whether the response is a SOAP success reply or a SOAP Fault.
2. Check SOAP version, HTTP Content-Type, and Endpoint URI.
3. Inspect the actual root payload QName (URI + local name), not just its prefix.
4. Compare that QName with the WSDL/XSD the client targets.
5. Check `package-info.java`, `ObjectFactory`, `@XmlElementDecl`, and `@XmlRootElement`.
6. Check the `JAXBContext` package/version and how the template is wired.
7. Check `SOAPAction` and SOAP Header/WS-Security policies.
8. Run the response fixture through the JAXB unmarshaller with schema validation enabled.
9. Reproduce the failure using `MockWebServiceServer`.
10. If the server changed the contract, version explicitly rather than silently forcing the v1 client to ignore namespaces.

Never "fix" it by disabling schema validation or matching everything by `local-name()`. The XML QName is part of the public contract.

## 23. Releases and change control

Changes that require running regression tests:

- Modifications to XSD/WSDL or SOAP bindings.
- Upgrades to XJC plugins, generated JAXB classes, or JAXB runtime.
- Changes to Spring-WS / `WebServiceTemplate` / SOAP factory / message sender.
- Changes to `XmlAdapter` or money/date-time/enum mappers.
- Changes to SOAPAction, WS-Addressing, `ClientInterceptor`, or WS-Security policy.
- Reconfiguration of endpoint URLs, TLS certificates/truststores, reverse proxies, or timeouts.

An effective pipeline:

~~~mermaid
flowchart TD
    A["WSDL/XSD contract"] --> B["XJC generates JAXB binding"]
    B --> C["Compile client / mapper"]
    C --> D["JAXB unit tests + XSD fixtures"]
    D --> E["MockWebServiceServer tests"]
    E --> F["SOAP Fault + transport tests"]
    F --> G["Interop tests with independent stack"]
    G --> H["Deploy + monitoring + rollback"]
~~~

Archive published WSDL/XSD versions to detect breaking changes early. If v2 alters QNames or enum semantics, generate a separate v2 JAXB package, maintain translation adapters, and run side by side as needed.

### 23.1. Post-release monitoring

Track:

- Request rate and p50/p95/p99 latency.
- SOAP Faults by operation/fault code.
- HTTP/TLS/timeout errors.
- JAXB/contract mismatches.
- Certificate expiration and key rotation.
- Retry rates and idempotency conflicts.
- Sanitized logs and correlation/tracing metadata.

Avoid using `orderId`, `userId`, tokens, per-request UUIDs, or verbatim fault reasons as metric labels due to high cardinality and sensitive data exposure.

## 24. Hands-on lab: building a contract-first Order SOAP client

Problem: a system must call a partner's `GetOrder` operation with domain input `OrderQuery` and output `OrderSummary`.

Complete the following steps:

1. Store the agreed v1 XSD/WSDL and identify `targetNamespace`, global elements, and SOAP binding.
2. Configure XJC to generate JAXB classes in package `com.example.contract.orders.v1`.
3. Inspect `ObjectFactory` and `package-info.java`, distinguishing named types from global element declarations.
4. Write the mapper `OrderQuery` → `GetOrderRequestType`.
5. Use `ObjectFactory.createGetOrderRequest(...)` to build a `JAXBElement` with the right QName.
6. Configure `Jaxb2Marshaller` with the v1 `contextPath` and schema validation if required by policy.
7. Create `WebServiceTemplate` with marshaller/unmarshaller, default URI, and a SOAP message factory matching the binding.
8. Implement `PartnerOrderSoapClient.getOrder(...)` using `marshalSendAndReceive`.
9. Verify the response QName before extracting the `JAXBElement` value.
10. Attach `SoapActionCallback` using the real action from the WSDL.
11. Add a `ClientInterceptor` attaching a per-call `CorrelationId`, avoiding mutable singleton state.
12. If WS-Security is required, configure Body/Header signing per policy with the proper truststore and certificate.
13. Use `MockWebServiceServer` to assert the request payload, SOAPAction, and SOAP Header.
14. Return a normal response and verify both the JAXB response and domain mapper.
15. Return a SOAP Fault and verify exception/fault-resolver behavior.
16. Return a v2-namespace response, unknown enum, and malformed XML; confirm mismatches are never masked.
17. Simulate timeouts/transport errors and separate them from SOAP Faults.
18. Test different XML prefixes / default namespaces sharing the same QName.
19. Run HTTPS tests against an authorized partner environment, verifying certificate trust and latency.
20. Prepare a rollback plan in case a new binding or policy breaks client compatibility.

**Completion criteria:** The client sends requests with the right QName/XSD/SOAPAction, decodes typed JAXB responses properly, classifies errors cleanly, leaks no secrets, and passes independent verification against a real server.

## 25. Checklist before promoting `marshalSendAndReceive` to production

- [ ] Exact WSDL/XSD contract and version identified.
- [ ] Generated JAXB classes match package and namespace.
- [ ] Checked whether `@XmlRootElement` or `ObjectFactory`/`JAXBElement` is required.
- [ ] Request/response root QNames tested independently of XML prefixes.
- [ ] `Jaxb2Marshaller` configured with matching `contextPath`/classes.
- [ ] `WebServiceTemplate` wired with both marshaller and unmarshaller.
- [ ] SOAP message factory matches the SOAP 1.1/1.2 binding.
- [ ] Endpoint URI comes from trusted configuration.
- [ ] SOAPAction/action aligns with WSDL where required.
- [ ] SOAP Headers, `mustUnderstand`, and WS-Security satisfy partner requirements.
- [ ] TLS/truststore/client certificates and timeouts verified.
- [ ] SOAP Faults cleanly separated from transport/JAXB/schema errors.
- [ ] Retries are bounded with timeout budgets and idempotency policies.
- [ ] Optional/nil/empty, decimal, dateTime, and enum edge cases tested.
- [ ] Outbound/inbound XSD validation enabled where appropriate.
- [ ] `MockWebServiceServer` tests cover payloads, actions, and Faults.
- [ ] HTTP/TLS integration tests and interoperability tests added as needed.
- [ ] No raw SOAP Bodies, tokens, passwords, private keys, or sensitive data logged.
- [ ] Monitoring, correlation IDs, and rollback plan in place.

## 26. Key takeaways

- **`marshalSendAndReceive`** bridges Java ↔ SOAP XML inside `WebServiceTemplate` via marshaller and unmarshaller.
- **A JAXB type is not a JAXB root element**: named complex types typically require a `JAXBElement` from `ObjectFactory` to carry the right QName.
- **Having the right Java class is not enough**: requests and responses must use the exact global element QNames from the XSD/WSDL.
- **SOAPAction, endpoint URI, and QName are distinct concepts**; verify each independently.
- **A SOAP Fault is not a successful JAXB response**, and an HTTP/transport error is not automatically a SOAP Fault.
- **XSD validation, WS-Security, TLS, and domain authorization are distinct layers** that JAXB cannot enforce on its own.
- **`MockWebServiceServer` tests the client** without calling a real partner; pair it with independent XML fixtures to guard the contract.
- **Controlled versioning** prevents regenerating JAXB code in ways that silently break integrated systems.

**Self-check question:** An XSD declares a global element `GetOrderRequest` of type `GetOrderRequestType` in namespace `urn:example:orders:v1`. XJC generates `GetOrderRequestType` without `@XmlRootElement`, yet you pass an instance of that class directly to `marshalSendAndReceive`. Why can marshalling fail? Show how to use `ObjectFactory`/`JAXBElement`, how to verify the response QName, and outline three `MockWebServiceServer` tests distinguishing a normal response, a SOAP Fault, and a wrong-namespace response.
