# Root Element Mapping, `JAXBElement`, and Namespaces

In **Spring Web Services (Spring-WS)**, a Java object only becomes a contract-compliant SOAP payload when JAXB knows **which XML root element** to produce: what its local name is, which namespace URI it belongs to, and what data type its content carries. If a JAXB class only models a `complexType` without being bound to a root element, direct marshalling can fail even when the class has all the right fields and annotations. `JAXBElement<T>` solves this by pairing the **element's QName** with the **Java value**.

This lesson belongs to the **Marshalling and OXM** chapter of the `SPRING_WEB_SERVICES` module. We use a **contract-first** design—starting from XSD/WSDL—to explain `@XmlRootElement`, `@XmlElementDecl`, `ObjectFactory`, `@XmlSchema`, and `Jaxb2Marshaller`, then apply them to endpoints, SOAP clients, schema validation, SOAP Faults, WS-Security, and compatibility testing.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **XML element**, an **XML schema type**, and a **Java object**, and explain why they do not always map one-to-one.
2. Identify the root element QName inside a SOAP Body, even when the XML uses a default namespace or different prefixes.
3. Distinguish marshalling an `@XmlRootElement`-annotated object directly from using `JAXBElement<T>`.
4. Read JAXB-generated code—`ObjectFactory`, `@XmlElementDecl`, and `package-info.java`—to determine element names and namespaces.
5. Configure `Jaxb2Marshaller` and use `JAXBElement` in Spring-WS endpoints and `WebServiceTemplate` clients.
6. Detect root/namespace bugs and verify them with actual XML, XSD validation, SOAP Faults, and integration tests.
7. Recognize security boundaries: JAXB mapping does not replace WS-Security checks, XML signatures, parser hardening, or TLS certificates.

## 1. Mental Model: A Type Is Not an Element

An XSD can declare a **type** and an **element** using that type:

~~~xml
<xs:complexType name="GetOrderRequestType">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>

<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
~~~

The two declarations have distinct responsibilities:

| Concept | Identity | Role |
| --- | --- | --- |
| XSD complex type | `{urn:example:orders:v1}GetOrderRequestType` | Describes the structure of the value: here containing `orderId` |
| XSD global element | `{urn:example:orders:v1}GetOrderRequest` | Names the **root XML node** and associates it with a type |
| Java JAXB class | e.g., `GetOrderRequestType` | Holds data in the JVM; may represent an XML type |
| `JAXBElement<GetOrderRequestType>` | Element name `GetOrderRequest` + value `GetOrderRequestType` | Supplies the QName for a type that does not declare its own root element |

Valid XML for this declaration:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

A partner might write:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1">
  <orderId>ORD-42</orderId>
</GetOrderRequest>
~~~

These two documents are **equivalent in element QNames**: the `ord` prefix is merely an alias for the URI, while the default namespace applies to unprefixed elements. Under a contract with `elementFormDefault="qualified"`, `orderId` also belongs to the orders namespace.

**Fundamental rule:** the Java class name does not determine the XML QName. A QName is the `{namespace URI}localPart` pair. WSDL, XSD, JAXB, and `@PayloadRoot` must agree on that pair.

## 2. Contract-First XSD Example for JAXB Codegen

Place the XSD at `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:complexType name="GetOrderRequestType">
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:simpleType name="OrderStateType">
    <xs:restriction base="xs:string">
      <xs:enumeration value="CREATED"/>
      <xs:enumeration value="SHIPPED"/>
      <xs:enumeration value="CANCELLED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="GetOrderResponseType">
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="state" type="tns:OrderStateType"/>
    </xs:sequence>
  </xs:complexType>

  <!-- Two global elements serving as SOAP operation payload roots. -->
  <xs:element name="GetOrderRequest"
              type="tns:GetOrderRequestType"/>
  <xs:element name="GetOrderResponse"
              type="tns:GetOrderResponseType"/>
</xs:schema>
~~~

Here:

- `GetOrderRequestType` and `GetOrderResponseType` are **named global complex types**.
- `GetOrderRequest` and `GetOrderResponse` are **named global elements** using those types.
- `OrderStateType` constrains the three enum values at the schema level.
- `elementFormDefault="qualified"` assigns namespaces to child elements such as `orderId` and `state`.

A document/literal WSDL can reference these global elements via `wsdl:part/@element`. For instance, the `GetOrder` operation uses input `tns:GetOrderRequest` and output `tns:GetOrderResponse`. In Spring-WS, `DefaultWsdl11Definition` can infer operations from `Request`/`Response` suffixes; if publishing a static WSDL, ensure it references those exact QNames.

### 2.1. Recognizing What Produces `JAXBElement`

Under standard XJC bindings, an XSD that **separates named types and global elements** as above typically generates:

~~~text
com.example.orders.contract/
├── GetOrderRequestType.java
├── GetOrderResponseType.java
├── OrderStateType.java
├── ObjectFactory.java
└── package-info.java
~~~

The `GetOrderRequestType` class represents the **type** and may **lack** `@XmlRootElement`. Inside `ObjectFactory`, there is typically a method creating `JAXBElement<GetOrderRequestType>` for the global element `GetOrderRequest`.

This is the **common shape**, not an absolute guarantee for every XJC version or external binding file. Inspect the annotations and `ObjectFactory` actually generated by your project's tooling, because `.xjb` customizations can alter Java naming and bindings.

## 3. First Mechanism: Classes with `@XmlRootElement`

A JAXB class can carry root metadata directly via annotation:

~~~java
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlRootElement;
import jakarta.xml.bind.annotation.XmlType;

@XmlRootElement(
    name = "GetOrderRequest",
    namespace = "urn:example:orders:v1")
@XmlAccessorType(XmlAccessType.FIELD)
@XmlType(propOrder = {"orderId"})
public class GetOrderRequest {

    @XmlElement(
        name = "orderId",
        namespace = "urn:example:orders:v1",
        required = true)
    private String orderId;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }
}
~~~

This is a **standalone handwritten example class** to illustrate root annotations. It is not a second class to add alongside the JAXB package generated from section 2's XSD; in a real application, pick a model and binding style consistent with the contract.

Once a `Marshaller` knows this class, you can marshal it directly:

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-42");

marshaller.marshal(request, result);
~~~

In Spring OXM, `result` is usually a `Result` such as `StreamResult` or `DOMResult`. Using `jakarta.xml.bind.Marshaller` directly involves different overloads and exception handling, yet the core idea remains: the class itself defines the root QName.

### 3.1. When Does XJC Emit `@XmlRootElement`?

For a **global element with an anonymous complex type** like:

~~~xml
<xs:element name="GetOrderRequest">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

XJC typically generates a `GetOrderRequest` class carrying `@XmlRootElement`, allowing direct object marshalling. With a **named complex type** shared across elements, leaving the type unpinned to a single root and using `JAXBElement` is more natural.

Even so, **never infer solely from filenames or class names**. Open the generated class/annotations and verify. JAXB binding customizations can cause two schemas to yield different Java APIs even when the wire XML has the exact same QName.

### 3.2. Implicit Root Names Are Easy to Get Wrong

If you write `@XmlRootElement` without `name` or `namespace`, JAXB infers the name from the class and the namespace from the package. For example, a Java class `GetOrderRequest` can be normalized to an XML element name differing from the intended PascalCase if you rely on annotation defaults.

In strict SOAP contracts, verify emitted XML QNames and avoid relying on implicit naming conventions. `GetOrderRequest` and `getOrderRequest` have **different local names**; a server using `@PayloadRoot(localPart="GetOrderRequest")` will not match a differently cased element.

## 4. Second Mechanism: `JAXBElement<T>` Pairing QName with Value

`JAXBElement<T>` is a wrapper carrying these primary fields:

| Member | Meaning |
| --- | --- |
| `name`: `QName` | XML element name, comprising **namespace URI** and **localPart** |
| `declaredType`: `Class<T>` | The type declared for the element |
| `scope` | Element declaration scope, global or within a specific enclosing class |
| `value`: `T` | The Java value holding the element's fields |
| `nil` | Represents XML nil state where allowed by the contract |

Mental model:

~~~text
GetOrderRequestType (Java)
      │ holds orderId = ORD-42
      ▼
JAXBElement<GetOrderRequestType>
      ├── QName = {urn:example:orders:v1}GetOrderRequest
      ├── declaredType = GetOrderRequestType.class
      └── value = requestObject
      │ marshal
      ▼
<ord:GetOrderRequest>
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

`GetOrderRequestType` describes the **content**, while `JAXBElement` specifies **which element name** wraps that content.

### 4.1. `ObjectFactory` and `@XmlElementDecl`

An `ObjectFactory` generated from section 2's schema typically looks like:

~~~java
package com.example.orders.contract;

import javax.xml.namespace.QName;
import jakarta.xml.bind.JAXBElement;
import jakarta.xml.bind.annotation.XmlElementDecl;
import jakarta.xml.bind.annotation.XmlRegistry;

@XmlRegistry
public class ObjectFactory {

    private static final QName GET_ORDER_REQUEST_QNAME =
        new QName("urn:example:orders:v1", "GetOrderRequest");

    private static final QName GET_ORDER_RESPONSE_QNAME =
        new QName("urn:example:orders:v1", "GetOrderResponse");

    public GetOrderRequestType createGetOrderRequestType() {
        return new GetOrderRequestType();
    }

    @XmlElementDecl(
        namespace = "urn:example:orders:v1",
        name = "GetOrderRequest")
    public JAXBElement<GetOrderRequestType> createGetOrderRequest(
            GetOrderRequestType value) {
        return new JAXBElement<>(
            GET_ORDER_REQUEST_QNAME,
            GetOrderRequestType.class,
            null,
            value);
    }

    @XmlElementDecl(
        namespace = "urn:example:orders:v1",
        name = "GetOrderResponse")
    public JAXBElement<GetOrderResponseType> createGetOrderResponse(
            GetOrderResponseType value) {
        return new JAXBElement<>(
            GET_ORDER_RESPONSE_QNAME,
            GetOrderResponseType.class,
            null,
            value);
    }
}
~~~

This snippet **illustrates the shape of an XJC-generated `ObjectFactory`**, omitting other methods; a real project should never overwrite generated files. `@XmlRegistry` registers the factory, while `@XmlElementDecl` supplies the element declarations and QNames for the JAXB context.

**An easy-to-misread Jakarta detail:** `JAXBElement` and JAXB annotations live in `jakarta.xml.bind` on Spring Boot 3+/Spring Framework 6+, yet `QName` still lives in **`javax.xml.namespace.QName`** in the Java XML API. That is the standard API package and is **not** a sign that the project is using legacy `javax.xml.bind`.

### 4.2. Creating the Wrapper Properly

~~~java
ObjectFactory factory = new ObjectFactory();

GetOrderRequestType value = factory.createGetOrderRequestType();
value.setOrderId("ORD-42");

JAXBElement<GetOrderRequestType> requestElement =
    factory.createGetOrderRequest(value);
~~~

A structurally equivalent manual construction is:

~~~java
QName name =
    new QName("urn:example:orders:v1", "GetOrderRequest");

JAXBElement<GetOrderRequestType> requestElement =
    new JAXBElement<>(
        name,
        GetOrderRequestType.class,
        value);
~~~

Here, the three-argument constructor uses global scope. Still, **prefer the XJC-generated factory** when available, since it stays aligned with the schema and reduces the risk of mistyped namespaces, local names, or declared types. Construct QNames manually only when there is a clear technical reason and test against the XSD/WSDL.

### 4.3. Why Not Marshal `value` Directly?

With `GetOrderRequestType` lacking `@XmlRootElement`:

~~~java
// May fail because JAXB does not know which root element to emit.
marshaller.marshal(value, result);

// Explicit root QName per the contract:
marshaller.marshal(factory.createGetOrderRequest(value), result);
~~~

Depending on the provider and context, marshalling directly can raise an error like “unable to marshal type ... because it is missing an @XmlRootElement annotation.” The issue is **not** that JAXB cannot serialize `orderId`; the issue is **no root element is identified** when marshalling the type as a standalone document.

### 4.4. One Type Can Appear Under Multiple Elements

Suppose the same `OrderIdentifierType` is declared for two global elements:

~~~xml
<xs:element name="FindOrderRequest" type="tns:OrderIdentifierType"/>
<xs:element name="CancelOrderRequest" type="tns:OrderIdentifierType"/>
~~~

The Java data carrying `orderId` is identical, yet the two operations require two distinct QNames:

~~~text
{urn:example:orders:v1}FindOrderRequest
{urn:example:orders:v1}CancelOrderRequest
~~~

This is a classic use case for `JAXBElement<OrderIdentifierType>`: having the same Java type **does not mean** having the same XML root. In Spring-WS, those two QNames can route to two different endpoint methods.

## 5. Namespaces in JAXB: Root, Child Elements, and Attributes

Namespaces can be declared in multiple places, each with a specific responsibility.

### 5.1. `package-info.java` with `@XmlSchema`

XJC typically generates package metadata like:

~~~java
@jakarta.xml.bind.annotation.XmlSchema(
    namespace = "urn:example:orders:v1",
    elementFormDefault =
        jakarta.xml.bind.annotation.XmlNsForm.QUALIFIED)
package com.example.orders.contract;
~~~

`@XmlSchema` tells JAXB the default namespace for **XML elements** in that package, along with the qualified/unqualified policy for local elements. Depending on the schema, bindings, and generator, classes or fields may still carry explicit namespace overrides.

Crucially: **a Java package is not an XML namespace**. Renaming a Java package for source organization does not change `urn:example:orders:v1`. Conversely, changing the XML namespace v1 → v2 changes the contract QName and can break older clients and `@PayloadRoot` matching.

### 5.2. `@XmlRootElement` vs. `@XmlType`

~~~java
@XmlType(
    name = "GetOrderRequestType",
    namespace = "urn:example:orders:v1")
public class GetOrderRequestType {
    // ...
}
~~~

`@XmlType` describes an **XML type** and its binding order/content; it **does not create a global root element**. A class with `@XmlType` but without `@XmlRootElement` generally needs a `JAXBElement` wrapper when marshalled as a payload root.

By contrast, `@XmlRootElement(name="GetOrderRequest", namespace=...)` identifies the **root XML element** for that class. This annotation does not replace defining valid types and fields in the XSD.

### 5.3. `@XmlElement` and Child Element Namespaces

With `elementFormDefault="qualified"`, the request XML must look like:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>
~~~

If the serializer produces:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <orderId>ORD-42</orderId>
</ord:GetOrderRequest>
~~~

then `orderId` has **no namespace**, because it carries no prefix and no default namespace is declared. Its QName differs from `{urn:example:orders:v1}orderId` and fails a schema declared as qualified.

Things to check: `@XmlSchema`, `@XmlElement`, binding files, whether the JAXB context loaded the wrong package, or whether a handwritten model drifted from the XSD.

### 5.4. Prefixes Are Representation; URIs Are Identity

These two outputs can satisfy the exact same contract:

~~~xml
<ns2:GetOrderResponse xmlns:ns2="urn:example:orders:v1">
  <ns2:orderId>ORD-42</ns2:orderId>
  <ns2:state>CREATED</ns2:state>
</ns2:GetOrderResponse>
~~~

~~~xml
<GetOrderResponse xmlns="urn:example:orders:v1">
  <orderId>ORD-42</orderId>
  <state>CREATED</state>
</GetOrderResponse>
~~~

Do not write byte-for-byte string comparisons demanding JAXB emit the `ord` prefix. Assert **namespace URI, localPart, structure, and values** using XML-aware assertions or schema validation. Element order per `xs:sequence` still matters; only prefix names may vary.

### 5.5. Attributes Do Not Automatically Inherit the Default Namespace

In XML:

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1"
                 version="1">
  <orderId>ORD-42</orderId>
</GetOrderRequest>
~~~

`version` is an **unqualified attribute (no namespace)** even though the root element declares a default namespace. In XSD, `attributeFormDefault` and attribute declarations govern namespace requirements for local attributes. JAXB maps these via `@XmlAttribute`; do not infer from `elementFormDefault="qualified"` that all attributes are qualified too.

## 6. How Spring OXM and `Jaxb2Marshaller` Load the Contract

Spring OXM provides the marshalling/unmarshalling abstraction; `org.springframework.oxm.jaxb.Jaxb2Marshaller` handles both roles:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrdersJaxbConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        // Package containing ObjectFactory / XJC-generated JAXB metadata.
        marshaller.setContextPath("com.example.orders.contract");

        // Optional when XSD validation is desired directly at the OXM layer.
        marshaller.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd"));

        return marshaller;
    }
}
~~~

Requirements for this example to work properly:

- Package `com.example.orders.contract` exists in the build artifact and contains the JAXB classes plus `ObjectFactory`/metadata.
- Spring Boot/Spring Framework and XJC target the same **Jakarta JAXB** generation.
- The XSD is on the classpath when `setSchema(...)` is enabled.
- Request/response payloads carry contract-compliant QNames and fields.
- The bean is wired into the SOAP client or endpoint adapter per application configuration.

`setContextPath` does not specify XML namespaces directly. **Namespaces come from annotations/schema bindings** on classes inside the JAXB context. If you rename the XJC output package without updating `contextPath`, errors typically surface during JAXB context creation or marshalling.

You can use `setClassesToBeBound(...)` or `setPackagesToScan(...)` in other setups, but avoid mixing types across versions or namespaces unintentionally. With multiple distinct SOAP contracts, consider isolating marshallers by namespace or boundary to avoid root-type confusion.

### 6.1. JAXB Marshals the Payload, Not the Full SOAP Envelope

In Spring-WS, `Jaxb2Marshaller` typically produces or consumes the **XML payload**:

~~~text
GetOrderRequestType
      │ ObjectFactory + JAXBElement
      ▼
<GetOrderRequest>...</GetOrderRequest>   ← XML payload
      │ WebServiceTemplate / Spring-WS infrastructure
      ▼
<soapenv:Envelope>
  <soapenv:Body>
    <GetOrderRequest>...</GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

The SOAP Envelope, Header, SOAP version, HTTP transport, and SOAP Faults belong to the SOAP infrastructure, message factory, transport, and configuration. JAXB does not supply TLS certificates or verify WS-Security. If you marshal a JAXB object into a `DOMResult`, the output is normally the **payload element**, not a complete SOAP Envelope.

### 6.2. Lifecycle and Performance

`JAXBContext` has initialization cost and is meant to be reused; in standard JAXB, `Marshaller` and `Unmarshaller` instances are not guaranteed thread-safe for concurrent sharing. Spring's `Jaxb2Marshaller` manages the context and handles per-call execution safely once the bean is configured.

Avoid creating `JAXBContext.newInstance(...)` per request unnecessarily, and never share a raw JAXB `Marshaller` across threads without synchronization. Validating large XML payloads or constructing DOM trees also has measurable overhead that should be benchmarked under realistic load.

## 7. Spring-WS Endpoints Accepting `JAXBElement`

Assuming `GetOrderRequestType`, `GetOrderResponseType`, and `ObjectFactory` are generated from section 2's XSD, an endpoint can accept the root element as a `JAXBElement`:

~~~java
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderService orderService;
    private final ObjectFactory factory = new ObjectFactory();

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public JAXBElement<GetOrderResponseType> getOrder(
            @RequestPayload JAXBElement<GetOrderRequestType> requestElement) {

        GetOrderRequestType request = requestElement.getValue();
        if (request == null) {
            throw new IllegalArgumentException("Missing request value");
        }

        OrderRecord record =
            orderService.requireOrder(request.getOrderId());

        GetOrderResponseType response =
            factory.createGetOrderResponseType();
        response.setOrderId(record.id());
        response.setState(record.state());

        return factory.createGetOrderResponse(response);
    }
}
~~~

`OrderService` and `OrderRecord` are illustrative business abstractions, not Spring-WS classes. You need an endpoint adapter configured to support JAXB/`JAXBElement` along with matching dependencies. Depending on bindings, endpoints may declare `@XmlRootElement` objects directly instead of `JAXBElement`; for pure type classes, the wrapper provides the QName.

Notable details:

- `@PayloadRoot(namespace, localPart)` routes by the **wire payload root QName**.
- `@RequestPayload` tells Spring-WS to extract and convert the payload into the parameter.
- `requestElement.getName()` exposes the actual QName attached to the incoming element.
- `requestElement.getValue()` extracts only the Java data; the value itself carries no guarantee of preserving the QName when marshalling back out.
- `@ResponsePayload` indicates the return value should become the response XML payload.
- `factory.createGetOrderResponse(response)` attaches the **response QName**, distinct from the request QName.

The endpoint must still handle XSD validation failures, business errors, and security through the appropriate components. Throwing `IllegalArgumentException` in this snippet is not a complete SOAP Fault policy; production systems need proper exception resolvers/validation and a consistent fault contract.

### 7.1. Checking the QName at the Boundary

If integration logic needs to verify the wrapper explicitly:

~~~java
private static final QName EXPECTED_REQUEST_QNAME =
    new QName("urn:example:orders:v1", "GetOrderRequest");

if (!EXPECTED_REQUEST_QNAME.equals(requestElement.getName())) {
    throw new IllegalArgumentException("Unexpected payload QName");
}
~~~

Remember to import `javax.xml.namespace.QName`. When standard `@PayloadRoot` and endpoint mapping are used, repeating this check in every method is unnecessary; it is helpful when a single method/factory handles multiple element names or when diagnosing schema mismatches.

## 8. SOAP Client Sending `JAXBElement` via `WebServiceTemplate`

Configure the template with the shared marshaller/unmarshaller:

~~~java
@Bean
public WebServiceTemplate ordersWebServiceTemplate(
        Jaxb2Marshaller ordersMarshaller) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(ordersMarshaller);
    template.setUnmarshaller(ordersMarshaller);
    template.setDefaultUri("http://localhost:8080/ws");

    return template;
}
~~~

The localhost URI is solely for illustration. In enterprise environments, URI, timeouts, HTTP transport, TLS, truststores, SOAP version, and WS-Security policies must match partner configuration.

Calling SOAP when the type is separate from the element:

~~~java
import jakarta.xml.bind.JAXBElement;
import javax.xml.namespace.QName;

public GetOrderResponseType getOrder(
        String orderId,
        WebServiceTemplate template) {

    ObjectFactory factory = new ObjectFactory();

    GetOrderRequestType request = factory.createGetOrderRequestType();
    request.setOrderId(orderId);

    JAXBElement<GetOrderRequestType> root =
        factory.createGetOrderRequest(request);

    Object rawResult = template.marshalSendAndReceive(root);

    if (!(rawResult instanceof JAXBElement<?> element)) {
        throw new IllegalStateException("Unexpected response shape");
    }

    QName expected = new QName(
        "urn:example:orders:v1", "GetOrderResponse");

    if (!expected.equals(element.getName())) {
        throw new IllegalStateException("Unexpected response QName");
    }

    if (!(element.getValue() instanceof GetOrderResponseType response)) {
        throw new IllegalStateException("Unexpected response type");
    }

    return response;
}
~~~

This example illustrates a client **using the corresponding XJC model and JAXB context**. In production code, manage `WebServiceTemplate` and `ObjectFactory` through dependency injection/lifecycle appropriately, and handle connection failures and SOAP Faults explicitly rather than assuming every call returns a valid response.

If a SOAP 1.1 service requires `SOAPAction`, `WebServiceTemplate` accepts a `SoapActionCallback`. However, `SOAPAction` belongs to HTTP/SOAP binding policy and **does not alter the QName inside `JAXBElement`**.

### 8.1. Why Check the Response QName?

The same Java type can be shared by multiple global elements. If a client blindly casts `element.getValue()` to the Java type while ignoring `element.getName()`, it could silently accept an unintended root element, especially as contracts add new operations or versions. Even where type and element have a strict one-to-one relation enforced by schema validation, **verifying the wire contract at the boundary** remains a valuable check.

### 8.2. What Does the Wire XML Look Like?

In SOAP 1.1, the request message looks like:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-42</o:orderId>
    </o:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Successful response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soapenv:Body>
    <o:GetOrderResponse>
      <o:orderId>ORD-42</o:orderId>
      <o:state>CREATED</o:state>
    </o:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

JAXB produces the business payload element; Spring-WS handles the Envelope. Even if a prefix other than `o` is used, the QName must match the XSD and WSDL.

## 9. `JAXBElement`, Absent Values, and `xsi:nil`

A subtle point: `JAXBElement<T>` can hold a `null` value or a nil flag, yet **that alone does not make every `xsi:nil="true"` XML valid against the XSD**.

Suppose the schema declares:

~~~xml
<xs:element name="optionalComment"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
~~~

Three states must be distinguished:

| XML State | Example | Meaning |
| --- | --- | --- |
| Absent element | No `optionalComment` | Field omitted |
| Present, empty element | `<optionalComment/>` | Element present with empty string value |
| Nil element | `<optionalComment xsi:nil="true"/>` | Element present and explicitly marked nil |

`minOccurs="0"` permits **omitting the element**; `nillable="true"` permits **a present element** to carry nil status. If the XSD sets `nillable="false"` (the default), nil XML is invalid.

Additionally, `JAXBElement` provides `isNil()` / `setNil(...)`; how wrappers and nullable properties are generated depends on bindings and scope. Never treat `null`, "missing," and nil as interchangeable when the business contract distinguishes them. In integrations, keep sample XML and dedicated tests for all three states.

**Do not confuse an empty collection with a nil element:** an `items` wrapper can hold zero `item` elements if the schema allows it, whereas an `<item xsi:nil="true"/>` still counts as one occurrence of `item`.

## 10. Diagnosing Marshal/Unmarshal and Namespace Errors

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Marshalling type fails with missing `@XmlRootElement` | Marshalling a class representing a named complex type without a root | Inspect `ObjectFactory`; wrap with `JAXBElement` carrying the right QName |
| XML root emits `getOrderRequest`, endpoint expects `GetOrderRequest` | Root name inferred from class/annotations mismatching contract | Check `@XmlRootElement(name=...)` and wire QName |
| Root local name matches, but namespace is empty | Omitted `namespace` or package metadata not loaded | Inspect `@XmlSchema` and `@XmlElementDecl` |
| Root namespace correct, `orderId` namespace wrong | Child element is unqualified | Compare `elementFormDefault` against `@XmlElement` |
| `setContextPath(...)` fails at startup | Wrong package, missing `ObjectFactory`/`jaxb.index` | Check built JAR/WAR artifact and classpath |
| `UnmarshalException: unexpected element` | Payload root QName differs from elements known to JAXB context | Print expected vs. actual QNames; check schema version |
| `JAXBElement` has right type, wrong response root | Wrapped via wrong `ObjectFactory` operation method | Compare `element.getName()` against WSDL/XSD |
| JAXB client sends valid XML, but server never enters endpoint | `@PayloadRoot` QName mismatch or servlet mapping issue | Compare Body root QName with endpoint annotation |
| XML prefix differs from test expectation | Test asserts hardcoded XML text rather than QName | Use XML-aware assertions/XSD validation |
| Element order differs from `xs:sequence` | Binding/order out of sync with contract | Check `@XmlType(propOrder=...)` and XSD validation |
| JAXB marshals fine, yet XML violates XSD | Validation not configured | Enable schema validation and test invalid payloads |
| Java 17+/Spring 6 fails on `javax.xml.bind` classes | Mixing legacy Java EE XJC/JAXB runtime with Jakarta | Align plugin, API, and runtime to the same generation |
| SOAP Fault gets cast as normal response | Fault path not handled separately | Configure SOAP fault handler/exception mapping |

### 10.1. Ordered Debugging Workflow

When diagnosing failures, check in this order:

~~~mermaid
flowchart TD
    A["Does XML Body root have the right QName per XSD/WSDL?"] --> B{"Matches?"}
    B -- "No" --> C["Fix namespace/local name or wrapper"]
    B -- "Yes" --> D["Does JAXB model have @XmlRootElement?"]
    D --> E{"Has root annotation?"}
    E -- "No" --> F["Use ObjectFactory + JAXBElement"]
    E -- "Yes" --> G["Check @XmlSchema and field bindings"]
    F --> G
    G --> H["Does JAXB context include all classes/ObjectFactory?"]
    H --> I["Run schema validation and wire XML tests"]
    I --> J["Check endpoint mapping / client / fault / security"]
~~~

Do not edit `@PayloadRoot` to match a Java class name just to "make it run" if that QName violates the contract agreed with partners. The first step is always checking the actual wire XML against the agreed XSD/WSDL.

## 11. Validation, SOAP Faults, and Security Must Not Be Skipped

Valid JAXB mapping does not guarantee all constraints are enforced. For instance, an XSD requiring `orderId` maps to a Java object whose setter still accepts `null`; without validation enabled, the serializer may drop the field silently. Therefore:

- **XSD validation** checks QNames, `xs:sequence` order, required fields, data types, enumerations, and cardinality.
- **Spring-WS `PayloadValidatingInterceptor`** validates XML request/response payloads against the XSD when configured; `Jaxb2Marshaller.setSchema(...)` provides schema validation at the OXM layer.
- **Business validation** verifies that `orderId` exists, the caller is authorized, the state is valid, and rules beyond XSD expressiveness hold.
- **SOAP Faults** must represent client/server errors and fault details per the contract; JAXB exceptions do not automatically turn into the fault codes and details partners expect.
- **WS-Security** uses dedicated interceptors/libraries to verify signatures, timestamps, tokens, and message encryption per policy; JAXB merely reads data and does not verify signatures.
- **HTTPS/TLS** requires verifying certificates, trust chains, and hostnames; with mTLS, client certificates are verified per configuration.

### 11.1. Validating the **Exact Element Being Processed**

A SOAP message can contain Headers, Body, multiple namespaces, and similarly named elements. A check searching `//*[local-name()='GetOrderRequest']` does not prove it is the authenticated or digitally signed payload. Ensure the security layer verifies the exact XML node passed to the endpoint, preventing discrepancies between "what was checked" and "what was processed."

Never hand-roll signature verification by merely checking for a `<Signature>` tag. Use properly configured WS-Security/WSS4J and test tampered signatures, expired timestamps, swapped elements, and XML wrapping attacks.

### 11.2. XML Parsers and Resource Limits

For untrusted XML, harden parsers against XXE/external DTDs, and enforce bounds on request size, depth, processing time, and element counts. Never carry a debug configuration that disables validation or certificate checks into production. Logs should include only correlation IDs, root QNames, error codes, and sanitized essential data.

`JAXBElement` only expresses **element/type bindings**, not XML security guarantees. Raising integration quality requires testing contract compliance, security, and interoperability together.

## 12. Contract-Compliant Testing for Marshalling/Unmarshalling

### 12.1. Key Test Case Matrix

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Marshal class with valid `@XmlRootElement` | `GetOrderRequest` carrying QName | XML root matches namespace/local name |
| Marshal named type directly | rootless `GetOrderRequestType` | Rejected or requires wrapper, per configuration |
| Marshal via `ObjectFactory` | `createGetOrderRequest(value)` | XML root `{urn:example:orders:v1}GetOrderRequest` |
| Unmarshal XML with different prefix | `o:` changed to `ns3:` keeping URI | Recognized as the same QName/type |
| Unmarshal XML with changed namespace v1 → v2 | Same local root name | Not silently accepted as v1 when context/schema only supports v1 |
| Child element without namespace | Unqualified `orderId` | Rejected by schema validation |
| Wrong element order | Fields swapped relative to `xs:sequence` | Rejected by schema validation |
| Response `JAXBElement` wrapped with request QName | Value has response type | QName check catches mismatch |
| Non-existent `orderId` | XSD-valid XML for unknown order | Contract business SOAP Fault |
| SOAP Fault returned instead of response | Server emits fault | Client enters fault path instead of casting as normal response |
| Tampered signature header | Body looks valid | Rejected by WS-Security |
| Cross-platform client using WSDL | .NET/non-Spring Java stack | Generates stub and exchanges compatible SOAP XML |

### 12.2. Unit Testing Focused on QName

When testing wrappers without running a server:

~~~java
ObjectFactory factory = new ObjectFactory();
GetOrderRequestType value = factory.createGetOrderRequestType();
value.setOrderId("ORD-42");

JAXBElement<GetOrderRequestType> element =
    factory.createGetOrderRequest(value);

QName expected = new QName(
    "urn:example:orders:v1", "GetOrderRequest");

assertEquals(expected, element.getName());
assertEquals("ORD-42", element.getValue().getOrderId());
~~~

This test confirms the factory attaches the expected QName and the value holds data; **it does not yet prove the marshalled XML passes the XSD**. Add wire XML tests with schema validation.

Illustrative round-trip test skeleton with Spring OXM:

~~~java
ObjectFactory factory = new ObjectFactory();
GetOrderRequestType value = factory.createGetOrderRequestType();
value.setOrderId("ORD-42");

StringWriter out = new StringWriter();

marshaller.marshal(
    factory.createGetOrderRequest(value),
    new StreamResult(out));

Object unmarshalled = marshaller.unmarshal(
    new StreamSource(new StringReader(out.toString())));

if (!(unmarshalled instanceof JAXBElement<?> root)) {
    throw new AssertionError("Expected JAXBElement root");
}

assertEquals(
    new QName("urn:example:orders:v1", "GetOrderRequest"),
    root.getName());
~~~

Include JUnit, `StringWriter`, `StringReader`, `StreamResult`, and `StreamSource` imports, along with a `Jaxb2Marshaller` bean configured as in section 6. This skeleton assumes unmarshalling returns a `JAXBElement` because the global element binds to a named type; if your generator/binding differs, assert the actual returned type rather than forcing a single shape.

### 12.3. Testing in Spring-WS

With Spring-WS Test:

- `MockWebServiceClient` verifies that endpoints match the incoming payload QName, bind requests, emit XML responses, and handle SOAP Faults.
- `MockWebServiceServer` verifies that `WebServiceTemplate` sends contract-compliant JAXB payloads over SOAP and handles responses or Faults as expected.
- XSD validation confirms elements, namespaces, and element ordering adhere to the contract.
- Integration tests using the published WSDL and non-Java clients verify JAXB types and elements can be consumed outside Java.

Do not rely solely on object `toString()` or XML prefix checks. Assert namespace URI, localPart, structure, and values according to XML semantics.

## 13. Making Decisions in a New Project

~~~mermaid
flowchart TD
    A["Contract-first XSD/WSDL"] --> B["Generate JAXB with compatible XJC"]
    B --> C{"Class has @XmlRootElement?"}
    C -- "Yes" --> D["Marshal root object directly"]
    C -- "No" --> E["ObjectFactory creates JAXBElement<T>"]
    D --> F["Jaxb2Marshaller / WebServiceTemplate"]
    E --> F
    F --> G["Verify QName + XSD validation"]
    G --> H["SOAP endpoint/client + Fault tests"]
    H --> I["Security + interoperability tests"]
~~~

Recommended steps before promoting an endpoint to an integration environment:

1. Finalize global elements for requests/responses and namespaces in the XSD/WSDL.
2. Generate Jakarta-compatible JAXB code; inspect `@XmlRootElement`, `@XmlElementDecl`, `@XmlSchema`, `ObjectFactory`, and actual packages.
3. If the model carries root annotations, marshal objects directly. If it emits pure types, use `ObjectFactory` to build a `JAXBElement` with the right global element.
4. Configure `Jaxb2Marshaller` with the appropriate JAXB context path or classes/packages; enable schema validation when required.
5. Use `@PayloadRoot` matching the request QName, and return responses with their own QName.
6. Verify real XML on the wire rather than relying on Java class names or XML prefixes.
7. Test SOAP Faults, XML security/WS-Security, TLS certificates, namespace versioning, and cross-platform clients.

### Self-Check Exercises

**Exercise 1.** An XSD defines `<xs:complexType name="CreateInvoiceType">` and `<xs:element name="CreateInvoiceRequest" type="tns:CreateInvoiceType">`. Why might `CreateInvoiceType` fail to marshal directly? Write the `ObjectFactory` call you would look for.

**Exercise 2.** Compare `@XmlType(name="GetOrderRequestType")` with `@XmlRootElement(name="GetOrderRequest")`. Do these two annotations describe the same concept or two different concepts?

**Exercise 3.** A partner sends XML using `xmlns:o="urn:example:orders:v1"` instead of `xmlns:ord`, while the QName stays unchanged. Should you modify `@PayloadRoot` or the JAXB class? Why or why not?

**Exercise 4.** An endpoint receives `JAXBElement<GetOrderRequestType>`, while a client sets the root element to `CancelOrderRequest` using that same type. What lets you distinguish the two operations? Why is inspecting `getValue()` alone insufficient?

**Exercise 5.** A Java class marshals to `<GetOrderRequest>` with no namespace. List the annotations/configuration settings to inspect, and how to verify the fixed XML is correct.

**Exercise 6.** In a Jakarta JAXB project, why is `javax.xml.namespace.QName` still the right import? Why shouldn't you use `javax.xml.bind.JAXBElement`?

**Exercise 7.** If a request is valid for JAXB unmarshalling yet omits a required `orderId` or carries a forged XML signature, which validation layers must reject the request?

**Exercise 8.** Two contract versions share the same Java type `GetOrderRequestType` while global elements belong to v1 and v2 namespaces. How would you isolate JAXB contexts, endpoint mappings, and compatibility tests?

**Key takeaway:** JAXB must know **both the value structure and the root element QName**. `@XmlRootElement` attaches the root to the class; `JAXBElement<T>` attaches the root QName to a value, typically via `ObjectFactory`/`@XmlElementDecl`. With Spring-WS, keep QNames consistent across XSD/WSDL, JAXB, `@PayloadRoot`, and SOAP clients while testing real XML, SOAP Faults, and security policies.
