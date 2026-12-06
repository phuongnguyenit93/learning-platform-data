# @RequestPayload, @ResponsePayload, and Handler Method Signatures

In **Spring Web Services (Spring-WS)**, a SOAP endpoint does not operate like a typical REST controller. A handler method receives the **XML payload inside the SOAP Body**, is selected by the endpoint mapping mechanism, and is converted to and from Java by an endpoint adapter. The two annotations most commonly seen on the method signature are **`@RequestPayload`** and **`@ResponsePayload`**.

To build a reliable **contract-first** SOAP service, you need to distinguish three separate questions:

1. **Which method is invoked?** For example, `@PayloadRoot` routes based on the QName of the first element in the SOAP Body.
2. **Where does the method parameter come from?** `@RequestPayload` instructs Spring-WS to resolve the request's XML payload into a compatible Java parameter type.
3. **Where does the return value go?** `@ResponsePayload` indicates that the method's return value should be written as the XML payload inside the response's SOAP Body.

This **Endpoint Construction** lesson explains how to design **method signatures** based on XSD/WSDL, choose `JAXB` or XML APIs, handle SOAP Faults and interceptors, and verify interoperability with SOAP clients. The examples use **SOAP 1.1, Spring-WS annotated endpoints, and Jakarta JAXB**; exact class names and parameter support depend on your Spring-WS version, JAXB generator, and actual endpoint adapter.

## 1. Clarifying the Role of Each Annotation

Consider an endpoint signature:

~~~java
@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse createOrder(
            @RequestPayload CreateOrderRequest request) {

        // Translate the request to business logic and build the response.
        return new CreateOrderResponse();
    }
}
~~~

There are four distinct roles:

| Annotation / Component | Where Is It Placed? | Job | What It Does Not Do |
| --- | --- | --- | --- |
| `@Endpoint` | Class | Marks the bean as a SOAP endpoint for Spring-WS discovery. | Does not expose HTTP URLs or publish WSDL on its own. |
| `@PayloadRoot` | Method | Selects the handler via the request payload's **QName**: namespace URI + local name. | Does not serialize/unmarshal DTOs; is not synonymous with SOAPAction or URL. |
| `@RequestPayload` | Method parameter | Marks the parameter populated from the SOAP request's XML payload via a method argument resolver. | Does not read the entire HTTP body like Spring MVC's `@RequestBody`; does not enable XSD validation automatically. |
| `@ResponsePayload` | Method | Marks the return value to be processed into the SOAP response's XML payload. | Does not directly decide the HTTP status, SOAP Fault, or root XML namespace. |
| Endpoint adapter, converter/marshaller | Spring-WS runtime | Reads/writes XML or JAXB and invokes the method. | Does not guarantee all business constraints are checked. |

**Core principle:** `@PayloadRoot` is the criterion for **selecting the method**; `@RequestPayload` and `@ResponsePayload` are the criteria for **binding parameters and the return value**. Having the right annotations without an adapter/marshaller supporting the data types can still prevent the method from being invoked or the response from being marshalled.

### 1.1. Diagram from Request to Response

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as MessageDispatcherServlet
    participant M as EndpointMapping
    participant I as Interceptor/Validation
    participant A as MethodEndpointAdapter
    participant E as OrdersEndpoint
    C->>S: HTTP POST + SOAP Envelope
    S->>M: Find QName in SOAP Body
    M-->>S: Method with matching @PayloadRoot
    S->>I: Process security, validation, logging
    I->>A: Valid request payload
    A->>A: @RequestPayload → JAXB/XML argument
    A->>E: createOrder(request)
    E-->>A: CreateOrderResponse
    A->>A: @ResponsePayload → XML Body
    A-->>S: SOAP response or Fault
    S-->>C: HTTP + SOAP Envelope
~~~

The exact ordering among mapping, interceptors, security, and validation can depend on configuration/version. This diagram helps distinguish **routing**, **payload resolution**, **business logic**, and **writing the response**, rather than guaranteeing that every request always passes through the exact same interceptors.

## 2. What Does It Mean That the Contract-First XSD Determines the Signature?

A self-contained XSD 1.0 schema for order creation:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="OrderCodeType">
    <xs:restriction base="xs:token">
      <xs:pattern value="[A-Z]{3}-[0-9]{8}-[0-9]{4}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="CreateOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientOrderId"
                    type="ord:OrderCodeType"/>
        <xs:element name="amount"
                    type="xs:decimal"/>
        <xs:element name="currency"
                    type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CreateOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

In this example, `CreateOrderRequest` and `CreateOrderResponse` are **global elements**, each containing an **anonymous complex type**. A standard JAXB generator typically creates classes named after the global elements—such as `CreateOrderRequest` and `CreateOrderResponse`—with `@XmlRootElement` metadata. This design keeps the sample code below straightforward; if the XSD instead uses a *named complex type* referenced by an element, JAXB may generate `...Type` classes and an `ObjectFactory` returning `JAXBElement` instead of this exact shape.

**Do not guess Java classes from method names**: generate or verify classes from the **actual XSD**. The XSD defines XML QNames, element ordering, and data types; the WSDL defines operations, messages, bindings, and the SOAP address; and `@RequestPayload` only uses the mapping capabilities provided by the endpoint adapter.

### 2.1. The XML Payload Sent in the SOAP Body

A SOAP 1.1 request with the corresponding Body:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

The first element in the Body has QName:

~~~text
namespace URI = urn:example:orders:v1
local part    = CreateOrderRequest
QName         = {urn:example:orders:v1}CreateOrderRequest
~~~

Therefore, `@PayloadRoot(namespace="urn:example:orders:v1", localPart="CreateOrderRequest")` matches. The `ord` prefix is merely XML syntax; a client can replace `ord` with `o` or use a default namespace **without changing the QName**.

A valid response conforming to the sample schema looks like:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:CreateOrderResponse>
      <ord:orderId>ORD-000184</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:CreateOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

A method returning a Java object does not automatically set the SOAP Body element to `CreateOrderResponse`. **JAXB root metadata or the returned XML Source/Result** determines the payload's QName when serialized; `@ResponsePayload` marks that result to be written into the response.

## 3. Typical JAXB Signature: One Request, One Response

Once Java sources are generated from the schema in section 2 and placed in a package such as `com.example.orders.contract`, a structurally complete endpoint might look like:

~~~java
package com.example.orders.endpoint;

import com.example.orders.contract.CreateOrderRequest;
import com.example.orders.contract.CreateOrderResponse;
import com.example.orders.service.OrderApplicationService;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NAMESPACE =
            "urn:example:orders:v1";

    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "CreateOrderRequest"
    )
    @ResponsePayload
    public CreateOrderResponse createOrder(
            @RequestPayload CreateOrderRequest request) {

        String orderId = orderService.createOrder(
                request.getClientOrderId(),
                request.getAmount(),
                request.getCurrency());

        CreateOrderResponse response = new CreateOrderResponse();
        response.setOrderId(orderId);
        response.setStatus("ACCEPTED");
        return response;
    }
}
~~~

Assumptions: `OrderApplicationService` is a project-provided business bean (not a Spring-WS API) with a method returning `String`; the JAXB class getters/setters match the schema/generator; and the runtime has an appropriate endpoint adapter and JAXB converter. This is a **component-level contract-first example**, not a standalone runnable Spring Boot project.

In this code:

1. Spring creates the `OrdersEndpoint` bean via `@Endpoint` and corresponding component scan/registration.
2. Mapping selects `createOrder(...)` based on the payload QName.
3. `@RequestPayload` lets the adapter convert XML into `CreateOrderRequest`.
4. The method delegates to the business layer rather than embedding transactions, SQL, or HTTP logic.
5. It returns `CreateOrderResponse` with the contract-compliant JAXB root; `@ResponsePayload` places it into the SOAP Body.
6. `MessageDispatcherServlet` and the SOAP message factory handle the Envelope, HTTP, and transport.

### 3.1. Distinguishing JAXB Types from Element Names

The Java class `CreateOrderRequest` is a parameter type in source code, while the QName `{urn:example:orders:v1}CreateOrderRequest` belongs to the XML contract. The two names are often similar, though not strictly required to be identical.

If `package-info.java` or `@XmlRootElement(namespace=...)` has the wrong namespace, you can still instantiate the Java object, yet marshalling will produce an XML root with a different QName than the WSDL/XSD specifies. Typical symptoms include endpoint mapping failing to find a handler or the client failing to unmarshal the response.

### 3.2. What Should Not Appear in the Signature?

Do not use `@RequestBody` or `@RestController` on a standard Spring-WS SOAP endpoint, because they belong to Spring MVC's HTTP/JSON model. Spring-WS `@RequestPayload` is not a clone of `@RequestBody`; it operates at the **SOAP payload layer** and relies on the corresponding `MethodEndpointAdapter`.

Example to avoid:

~~~java
// Wrong expectation: @RequestBody is a Spring MVC annotation,
// not Spring-WS's JAXB payload binding mechanism.
@PayloadRoot(namespace = NAMESPACE, localPart = "CreateOrderRequest")
public CreateOrderResponse create(
        @RequestBody CreateOrderRequest request) {
    // ...
}
~~~

Even if the Java code compiles when Spring MVC is on the classpath, that does not prove the Spring-WS endpoint adapter can resolve the argument. For SOAP, use `@RequestPayload` alongside the proper mapping/adapter.

## 4. `@RequestPayload`: Choosing Parameter Types to Read the SOAP Body

`@RequestPayload` marks **the parameter carrying the payload**. Spring-WS does not pass the entire `soap:Envelope`, `soap:Header`, and HTTP headers into this parameter. It extracts the Body content that the endpoint adapter can convert into the declared Java type.

### 4.1. Common Parameter Types

| Sample Signature | When to Use | What to Verify |
| --- | --- | --- |
| `@RequestPayload CreateOrderRequest request` | JAXB DTO generated from XSD with appropriate root metadata. | JAXB adapter, `@XmlRootElement`/QName, schema mapping matches version. |
| `@RequestPayload JAXBElement<CreateOrderRequestType> root` | JAXB model separates named complexType and global element. | Method adapter in your Spring-WS version supports `JAXBElement`; `ObjectFactory` has the exact QName. |
| `@RequestPayload Source payload` | Need to process via XML transformer, XPath, or custom parser. | `Source` may not be re-readable if stream-backed; secure the parser and transform. |
| `@RequestPayload Element element` | Need to manipulate DOM by element. | Adapter supports DOM processing; heap cost of building the tree for large payloads. |
| `MessageContext context` (not a payload argument) | Need low-level access to the SOAP message, Headers, or response. | Do not confuse with JAXB Body; avoid altering signed security sections. |

This list does not imply every variant works in every release or with every adapter. Check `DefaultMethodEndpointAdapter`, the `MethodArgumentResolver`s available in your Spring-WS version, and your JAXB or XML converter configuration, and write tests with real payloads before finalizing signatures.

**Do not place `@RequestPayload` twice on two child XML fields** expecting Spring-WS to bind each field individually:

~~~java
// Wrong binding expectation: @RequestPayload does not work
// like multiple Spring MVC query/form parameters.
public CreateOrderResponse create(
        @RequestPayload String clientOrderId,
        @RequestPayload BigDecimal amount) {
    // ...
}
~~~

For XML containing `clientOrderId` and `amount`, a JAXB signature should accept **a single root object** containing those fields. Alternatively, use `@XPathParam` with a namespace context and an adapter-supported method signature when extracting individual XML values; that is a different strategy from full-payload JAXB unmarshalling.

### 4.2. `Source`-Based Signatures: Processing XML Without JAXB DTOs

If the contract varies frequently or the endpoint needs low-level XML APIs, `javax.xml.transform.Source` can be used. An **illustrative** signature with an application-implemented XML helper:

~~~java
import javax.xml.transform.Source;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public Source createOrderXml(@RequestPayload Source requestXml) {
    // Helper must parse XML safely and produce a Source
    // whose root QName is CreateOrderResponse.
    return orderXmlProcessor.createResponse(requestXml);
}
~~~

This example assumes `orderXmlProcessor` exists and the method adapter supports `Source`. `Source` is a Java SE interface for an XML source that may wrap DOM, SAX, streams, or StAX depending on the runtime. It is **not an XML string** and does not perform XSD validation automatically. With `StreamSource`, reading once can consume the stream; with DOM, keeping the XML tree in heap can cost more memory.

Because `Source` does not yield domain-friendly Java DTOs, reserve it for genuinely specialized XML requirements. For enterprise contracts with clear XSDs, JAXB is usually easier to maintain, especially since schema changes are caught during regeneration and testing.

### 4.3. Signatures Using `JAXBElement` with Named `complexType`

Not every XSD produces classes with `@XmlRootElement`. Consider:

~~~xml
<xs:complexType name="CreateOrderRequestType">
  <xs:sequence>
    <xs:element name="clientOrderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>

<xs:element name="CreateOrderRequest"
            type="ord:CreateOrderRequestType"/>
~~~

XJC can generate `CreateOrderRequestType` and `ObjectFactory#createCreateOrderRequest(...)` returning `JAXBElement<CreateOrderRequestType>`. Reference endpoint signature:

~~~java
import jakarta.xml.bind.JAXBElement;

@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public JAXBElement<CreateOrderResponseType> createOrder(
        @RequestPayload JAXBElement<CreateOrderRequestType> root) {

    CreateOrderRequestType request = root.getValue();
    CreateOrderResponseType response =
            orderService.createTypedResponse(request);

    return objectFactory.createCreateOrderResponse(response);
}
~~~

This assumes the `...Type` classes, factory, `orderService`, and a JAXB adapter supporting `JAXBElement` in your version; it is a **signature example**, not a complete standalone Java file. In a real contract, you must have a global `CreateOrderResponse` element and corresponding `ObjectFactory`. **Do not force-remove `JAXBElement`** if it is the mechanism preserving the exact root QName.

Some generated models attach `@XmlRootElement` directly, allowing `CreateOrderResponse` to be returned instead of `JAXBElement`. The two representations differ in JAXB metadata, not in the underlying SOAP protocol.

## 5. `@ResponsePayload`: Turning Return Values into XML Body

Typically, `@ResponsePayload` is placed **on the method**, not on a parameter. It indicates that the handler's return value will be written to the SOAP Body through the corresponding `MethodReturnValueHandler`.

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public CreateOrderResponse createOrder(
        @RequestPayload CreateOrderRequest request) {
    // ...
    return response;
}
~~~

Spring-WS constructs/coordinates the SOAP response via the message factory; `@ResponsePayload` does not build `soap:Envelope` via string concatenation, nor does it infer the QName from the method name `createOrder`.

### 5.1. Return Types Must Match the Adapter and Contract

| Return Type | Serialization Mechanism | Common Pitfall |
| --- | --- | --- |
| JAXB root object | Marshaller uses `@XmlRootElement`/context to emit the XML root. | Wrong root namespace or localName. |
| `JAXBElement<T>` | Marshaller takes the QName from `JAXBElement`. | Factory from a different XSD version; wrong QName. |
| Supported `Source` or DOM element | XML adapter writes the XML source/node to payload. | Accidentally wrapping a full SOAP Envelope inside Body; invalid XML. |
| `void` | No payload object returned by the method to write. | Not necessarily valid for WSDL request-response; check one-way contract. |
| DTO unknown to JAXB | No matching handler/marshaller. | Returning an arbitrary POJO expecting Spring-WS to turn it into XML automatically. |

You cannot rely on a Java `String` return type and assume it acts as a contract XML document. In particular, a response like:

~~~java
@ResponsePayload
public String createOrder(@RequestPayload CreateOrderRequest request) {
    return "<CreateOrderResponse>OK</CreateOrderResponse>";
}
~~~

is **not a standard contract-first design you can assume will work**: `String` may not be handled as an XML payload, and even with custom transformation there are risks around namespaces, escaping, and schema compliance. Return a JAXB class or an intentional `Source` instead of assembling XML strings.

### 5.2. Methods Returning No Payload: When to Use `void`?

A one-way signature can look like:

~~~java
@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "NotifyOrderRequest"
)
public void notifyOrder(@RequestPayload NotifyOrderRequest request) {
    notificationService.accept(request);
}
~~~

This case is **only appropriate if the contract and request/response mechanism align**. A WSDL one-way operation declares no `wsdl:output`; over HTTP transport, protocol/transport-level responses still occur depending on SOAP version, runtime, and binding. Do not assume returning `void` guarantees clients receive HTTP `202`, no Envelope, or that the server will never return a SOAP Fault.

Conversely, when a WSDL defines a **request-response** `CreateOrder` operation with output element `CreateOrderResponse`, a `void` method causes runtime execution to diverge from client expectations. Depending on the adapter and framework, Spring-WS may send a payload-less response or error; keep the return type aligned with the contract.

### 5.3. Do Not Use `@ResponsePayload` Instead of a SOAP Fault

A business method encountering an error should not fabricate:

~~~xml
<ord:CreateOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:status>ERROR</ord:status>
</ord:CreateOrderResponse>
~~~

when the XSD requires `orderId` or the contract represents protocol errors as SOAP Faults. Distinguish two categories of failure:

- **Valid business outcome:** the response schema explicitly permits a rejection status such as `REJECTED` alongside all required elements.
- **SOAP protocol/validation/security failure or mapped exception:** use a SOAP Fault per the binding and exception resolver, rather than treating all errors as success responses.

`@ResponsePayload` only applies to **successful return values** serialized by the adapter; SOAP Faults are normally handled by exception mappings and the SOAP runtime.

## 6. Handler Routing Is `@PayloadRoot`'s Job, Not the WSDL URL

With a WSDL bean named `orders` and servlet mapping `/ws/*`, clients may do:

~~~text
GET  /ws/orders.wsdl   → fetch contract
POST /ws               → send SOAP Envelope
~~~

On POST, Spring-WS can have multiple endpoints sharing the `/ws` path, for instance:

~~~java
@PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
public CreateOrderResponse createOrder(...)

@PayloadRoot(namespace = NS, localPart = "CancelOrderRequest")
public CancelOrderResponse cancelOrder(...)

@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
public GetOrderResponse getOrder(...)
~~~

These examples are abbreviated to show routing; runnable code also needs `@ResponsePayload`, parameter types, imports, and JAXB/XML annotations. **The HTTP URL is a single entry point**, while the payload QName selects the method. The Java method name `createOrder` may differ from the WSDL operation name; what is mandatory is that XML inputs/outputs and contract bindings remain consistent.

### 6.1. QName Consists of Namespace URI and `localPart`

If a client sends:

~~~xml
<x:CreateOrderRequest xmlns:x="urn:example:orders:v1">
  ...
</x:CreateOrderRequest>
~~~

then using prefix `x` instead of `ord` **does not affect mapping**. However:

~~~xml
<x:CreateOrderRequest xmlns:x="urn:example:orders:v2">
  ...
</x:CreateOrderRequest>
~~~

has a different QName from the v1 contract and will not match a method expecting `urn:example:orders:v1`. Likewise, `createOrderRequest` differs from `CreateOrderRequest` because local names are case-sensitive.

Watch out for `elementFormDefault="qualified"`: a payload with the right root QName whose child elements have the wrong namespace can still be rejected by XSD validation, even though routing matched the method.

### 6.2. One QName Should Not Be Registered to Two Handlers Under the Same Conditions

If two beans or two methods declare the exact same `@PayloadRoot(namespace, localPart)` with the same mapping precedence, the system can conflict or choose an unexpected handler. Do not treat renaming the Java method as a way to distinguish operations with identical QNames.

When parallel versions are needed, use distinct namespaces or an explicit contract versioning strategy; when routing by `SOAPAction` instead of the Body, Spring-WS also provides `@SoapAction` and corresponding mappings, provided `SOAPAction` is present/matches the WSDL and your version supports it. Do not mix two routing strategies arbitrarily without checking endpoint mapping order and precedence.

## 7. A Method May Need Data Outside the Payload

Not all information lives inside `soap:Body`. Enterprise systems frequently carry correlation IDs, timestamps, signatures, authentication tokens, or WS-Addressing metadata in `soap:Header`. When designing signatures, separate **business parameters** from **protocol metadata**.

### 7.1. Reading a SOAP Header via `@SoapHeader` When Needed

Spring-WS provides `@SoapHeader` to bind a header element to a handler parameter. **Signature** example:

~~~java
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@PayloadRoot(
    namespace = "urn:example:orders:v1",
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public CreateOrderResponse createOrder(
        @RequestPayload CreateOrderRequest request,
        @SoapHeader("{urn:example:headers:v1}CorrelationId")
        SoapHeaderElement correlationHeader) {

    // Process request, extract metadata if needed.
    return orderService.createResponse(request);
}
~~~

This snippet assumes the SOAP request contains a `CorrelationId` header in namespace `urn:example:headers:v1` and that your Spring-WS version's adapter supports this parameter signature. Missing, empty, or duplicate headers need an explicit handling policy. Never treat `correlationHeader` as authentication proof just because the client sent it; correlation IDs are for tracing, whereas identity and integrity must be verified by the security layer.

Sample SOAP request:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:meta="urn:example:headers:v1">
  <soap:Header>
    <meta:CorrelationId>9a7d58b4-2d0d-4adb-9568-abc123def456</meta:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
      <ord:currency>VND</ord:currency>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

`@RequestPayload` in the same method only processes `ord:CreateOrderRequest` in the Body; `@SoapHeader` does not turn `CorrelationId` into a field on the JAXB request.

### 7.2. Using `MessageContext` for Low-Level SOAP Operations

Some endpoints need access to the message context, headers, attachments, or other low-level details. Spring-WS provides `org.springframework.ws.context.MessageContext`, which endpoint adapters can pass as a parameter without `@RequestPayload`:

~~~java
@PayloadRoot(
    namespace = NAMESPACE,
    localPart = "CreateOrderRequest"
)
@ResponsePayload
public CreateOrderResponse createOrder(
        @RequestPayload CreateOrderRequest request,
        MessageContext messageContext) {

    // Access request/response messages if needed.
    return orderService.createResponse(request);
}
~~~

Abbreviated example, assuming imports and `orderService` are present. Avoid using `MessageContext` to re-parse the Body manually when JAXB already handles it: doing so can add overhead, break streaming, or inadvertently bypass validation/interceptors. For MTOM/attachments, inspect the corresponding SOAP message/attachment APIs—**do not assume `@RequestPayload` automatically binds every MIME attachment into a `byte[]` field in all cases**.

## 8. Role of the Endpoint Adapter and JAXB Configuration

An `@Endpoint` bean can be discovered via component scanning, but the handler also requires endpoint mappings and endpoint adapters. In typical Spring-WS setups, `DefaultMethodEndpointAdapter` along with method argument resolvers/return value handlers supports specific JAXB and XML types.

### 8.1. Valid Method Signatures Depend on More Than Java Syntax

Example with identical annotations but different types:

~~~java
@PayloadRoot(namespace = NS, localPart = "CreateOrderRequest")
@ResponsePayload
public UnknownResponse create(
        @RequestPayload UnknownRequest request) {
    // ...
}
~~~

The Java compiler accepts this if `UnknownRequest`/`UnknownResponse` exist, yet Spring-WS can only execute it if the endpoint adapter has compatible converters/resolvers. A POJO without JAXB metadata and without a custom marshaller **does not become a SOAP payload on its own**. Ask yourself:

1. Which XSD was used by XJC/JAXB to generate these Java objects?
2. Does the class have `@XmlRootElement`, or is `JAXBElement` required?
3. Does the JAXB context know about this package/class?
4. Does the endpoint adapter support the parameter and return types on the active version?
5. Does the serializer produce the exact namespace, localName, and element order specified by the XSD?

### 8.2. `Jaxb2Marshaller`: Configuring Explicit Marshalling When Needed

In Spring-WS, a client or custom adapter configuration may use `Jaxb2Marshaller`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Bean
public Jaxb2Marshaller orderMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.contract");
    return marshaller;
}
~~~

`setContextPath` takes the **package name containing JAXB metadata/factories**, not a WSDL URL and not `src/main/resources/xsd/orders.xsd`. Simply declaring this bean **does not guarantee** every endpoint adapter will automatically pick it up; depending on the Spring-WS version, you may need to register converters/adapters or rely on the default JAXB2 payload processor configured by the framework. For simple endpoints using annotated JAXB root classes, Spring-WS can use its built-in JAXB processor without requiring a separate `Jaxb2Marshaller` bean wired manually.

When changing an XSD, regenerate the JAXB model rather than editing generated code. In particular, when upgrading from `javax.xml.bind.*` to `jakarta.xml.bind.*`, ensure the framework, generator, JAXB runtime, and generated classes all match the same generation. Note that `javax.xml.namespace.QName` remains in the `javax` Java SE API.

### 8.3. Why `@RequestPayload` Does Not Automatically Validate Every XSD Facet

JAXB unmarshalling converts XML into objects, but **does not by default mean full XSD validation is performed**. For instance:

~~~xml
<ord:clientOrderId>abc</ord:clientOrderId>
~~~

may deserialize into a `String`, even though `OrderCodeType` in the XSD requires three uppercase letters, a hyphen, eight digits, a hyphen, and four digits. To reject contract-invalid input, configure genuine schema validation.

In Spring-WS, `PayloadValidatingInterceptor` is a server-side option to validate request payloads against an XSD, regardless of whether the endpoint method accepts a JAXB object or a `Source`.

~~~java
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

PayloadValidatingInterceptor validating =
        new PayloadValidatingInterceptor();

validating.setXsdSchema(
        new ClassPathResource("xsd/orders.xsd"));
validating.setValidateRequest(true);
validating.setValidateResponse(true);
~~~

This snippet creates the interceptor; **it must be registered in the Spring-WS interceptor chain** (for example via `WsConfigurer#addInterceptors`) to take effect. Enabling `setValidateResponse(true)` is useful in tests and environments requiring strict response checks; weigh its overhead and Fault behavior per environment. Do not confuse this with Java Bean Validation `@Valid`/`@NotNull`: those constraints do not automatically align with XSD validation, and `@RequestPayload` has no `required=false` mechanism like Spring MVC's `@RequestBody`.

## 9. What Do Valid Requests vs. Contract-Invalid Requests Go Through?

Suppose a request has Body:

~~~xml
<ord:CreateOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
  <ord:amount>1250000.00</ord:amount>
  <ord:currency>VND</ord:currency>
</ord:CreateOrderRequest>
~~~

Logical flow:

1. The SOAP parser verifies the Envelope/Body are well-formed and match the SOAP version.
2. Endpoint mapping finds the `@PayloadRoot` matching the request QName.
3. Configured interceptors perform security/validation/logging in order.
4. The adapter converts the payload into a `CreateOrderRequest` parameter (if supported).
5. The method calls the business service and returns `CreateOrderResponse`.
6. The return value handler writes the XML payload into the SOAP response.
7. The HTTP sender returns the data to the client per binding and actual status.

If `clientOrderId` is changed to `bad`, the root QName **is still right**: endpoint mapping may still pick the correct method. However, `PayloadValidatingInterceptor` should reject it for violating the XSD pattern if the interceptor is registered and active. Hence **successful mapping does not imply a valid payload**.

### 9.1. Data Type Errors vs. Business Errors

| Example Error | Typical Detection Layer | Desired Handling |
| --- | --- | --- |
| SOAP Envelope has wrong namespace | SOAP parser/message factory | SOAP protocol error/Fault depending on stack. |
| Root payload has wrong namespace | EndpointMapping | No matching handler found; response depends on resolver. |
| `amount=ABC` | Schema validator or JAXB unmarshaller | Contract/type error; reject request appropriately. |
| `clientOrderId=bad` | Schema validator when pattern validation is enabled | XSD facet error, not necessarily blocked by JAXB alone. |
| `orderId` already exists | Business service | Business error/response or Fault per contract. |
| WS-Security Header has invalid signature | Security interceptor/runtime | Reject before business logic; SOAP Fault/security failure. |
| DB timeout error | Business/infrastructure | Exception mapped to Fault or handled by business logic. |
| JAXB response missing required element | Response validator/client validation | Detects server emitting XSD-noncompliant payload. |

There is no universal rule that every schema error produces the exact same `faultcode`, HTTP status, or message. **The exception resolver and SOAP version** determine Fault mapping; avoid writing clients that depend on default error strings from one specific Spring-WS release.

### 9.2. A SOAP Fault Is Not `@ResponsePayload`

In SOAP 1.1, an error response might look like:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid request payload</faultstring>
      <detail>
        <errorCode>INVALID_ORDER_REQUEST</errorCode>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

This example only illustrates a Fault when the server maps an error to a SOAP 1.1 Client Fault; exact `detail` formatting and namespaces depend on your contract and resolver. SOAP 1.2 uses a different Code/Reason/Detail structure. Do not use a JAXB `CreateOrderResponse` to assemble a manual `soap:Fault` return value when exception resolvers and the SOAP runtime are responsible for that.

Spring-WS provides mechanisms such as `SoapFaultMappingExceptionResolver` and `SoapFaultAnnotationExceptionResolver` (depending on version/configuration) to map business/technical exceptions to Faults. Never expose raw stack traces, tokens, SQL, or private keys in `faultstring`/`detail`.

## 10. Writing Safe Endpoints: Security, State, and Resilience

A simple `@RequestPayload`/`@ResponsePayload` signature does not mean production SOAP handling is just deserializing and calling a service. Enterprise integrations also require authentication, authorization, replay protection, size limits, and standardized error responses.

### 10.1. Do Not Treat WS-Security as Business Fields in the Body

WS-Security normally resides in the **SOAP Header**, potentially containing a UsernameToken, timestamp, XML Signature, encryption, and certificate details. Those are not JAXB fields on `CreateOrderRequest` unless a business contract defines a separate field for a different purpose.

~~~text
HTTP + TLS / client certificate
  → SOAP MessageFactory / parser
  → WS-Security interceptor: token, signature, timestamp
  → EndpointMapping / XSD validation / other interceptors
  → @RequestPayload JAXB object
  → business service, authorization, transaction
  → @ResponsePayload JAXB response or SOAP Fault
~~~

The relative order of mapping, validation, and security depends on actual configuration; the security requirement is verifying permissions and trusted data **before sensitive business actions**. `@RequestPayload` alone does not cause Spring-WS to verify XML Signatures or certificates.

Many projects use `Wss4jSecurityInterceptor` to validate security headers. Never trust a client-supplied `username` or correlation ID unless verified. Once a signature is verified, avoid arbitrarily mutating signed XML nodes, as that can alter protected data.

### 10.2. XML Security and Resource Limits

Untrusted XML input can exploit parsers if external entities/DTDs, entity expansion, or schema resolution are left unconstrained. Configure secure parser/transformer settings, control schema imports, and enforce HTTP request size limits, timeouts, and concurrency bounds.

A large SOAP Body can spike heap usage due to parsing, JAXB models, DOM trees, logging, or validation. `Source` can support streaming processing, though **streams are not guaranteed to be re-readable**. With Apache Axiom and `payloadCaching=false` in supported versions, mappings or interceptors that read the Body before the adapter can consume the stream, leaving `@RequestPayload` with no payload to process. Test compatibility across the entire pipeline before enabling it.

Do not optimize performance by disabling mandatory validation, digital signatures, or auditing. Measure real workloads, choose sensible buffering, and consider MTOM for binary data if permitted by the contract.

### 10.3. Endpoints Are Normally Singleton Beans

A typical Spring endpoint serves **many concurrent SOAP requests**. Therefore, use fields for long-lived dependencies and local variables for per-request data:

~~~java
@Endpoint
public class OrdersEndpoint {

    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    // Request/response are held in method local variables.
}
~~~

Never store `CreateOrderRequest currentRequest` or `CreateOrderResponse lastResponse` in shared mutable fields; doing so can mix data across requests. Injected business services must also have appropriate thread-safety and transaction strategies.

## 11. Contract Testing: Calling the Java Method Directly Is Not Enough

A unit test calling `endpoint.createOrder(new CreateOrderRequest())` directly can verify business mapping, but **does not prove** `@PayloadRoot` routes properly, XML unmarshals, or `@ResponsePayload` serializes to the right QName. You must test from XML payloads.

### 11.1. Essential Test Case Matrix

| Test Case | What to Verify | Layer |
| --- | --- | --- |
| Valid request, correct QName | Correct handler, XSD-valid response. | Mapping/adapter/JAXB. |
| XML prefix changed from `ord` to `x` | Still selects handler if namespace URI is unchanged. | QName mapping. |
| Namespace changed from v1 to v2 | Not mistakenly handled by v1 endpoint. | Routing/versioning. |
| Root localName has wrong casing | Does not accidentally match handler. | Routing. |
| Wrong element order or missing required element | Rejected by schema validation when enabled. | XSD validation. |
| `amount=abc` | Does not execute business logic successfully. | JAXB/type validation. |
| `clientOrderId=bad` | Rejected by XSD pattern if validator is enabled. | Facet validation. |
| Response lacks JAXB root metadata | Marshalling error is caught. | Return value handler. |
| Business service encounters duplicate order ID | Contract-compliant response/Fault. | Business/exception resolver. |
| WS-Security missing signature or token | Rejected before sensitive processing. | Security. |
| SOAP version mismatches binding | Not accepted as a valid request. | Protocol. |
| Java/.NET client calls and reads response/Fault | Compatible schemas/bindings/headers. | Interoperability. |

### 11.2. Testing with `MockWebServiceClient`

Spring-WS Test provides `MockWebServiceClient` to dispatch XML payloads through server configuration in tests without running a full HTTP server:

~~~java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

// applicationContext contains endpoint, mapping, adapter, and test service.
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

String requestXml =
        "<ord:CreateOrderRequest " +
        "xmlns:ord=\"urn:example:orders:v1\">" +
        "<ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>" +
        "<ord:amount>1250000.00</ord:amount>" +
        "<ord:currency>VND</ord:currency>" +
        "</ord:CreateOrderRequest>";

client.sendRequest(withPayload(new StringSource(requestXml)))
      .andExpect(noFault());
~~~

This code assumes Spring-WS Test dependencies and an appropriate test context. `noFault()` only confirms no SOAP Fault occurred; you still need assertions on the response payload and business outcome, as well as invalid-XML tests for schema/security checks. When the service returns randomized order IDs, use stubs or flexible assertions for stable tests.

### 11.3. Testing Real HTTP SOAP Calls

When the test app runs on `localhost:8080` with servlet mapping `/ws/*` and `soap:address` `http://localhost:8080/ws`, save the SOAP Envelope from section 2 as UTF-8 in `request.xml` and send:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --data-binary '@request.xml' "http://localhost:8080/ws"
~~~

`SOAPAction` here is an **assumed value** from an illustrative WSDL contract; check the actual `soap:operation` before using it. `@PayloadRoot` routes by Body QName and does not automatically set `SOAPAction`. The WSDL URL may be `/ws/orders.wsdl` **if** the server defines a WSDL bean named `orders` under `/ws/*`; the WSDL download URL and SOAP POST URL are not identical.

After sending, inspect HTTP status, SOAP Envelope, response QName, any SOAP Fault, XSD validity, TLS/auth, and correlation logs. **HTTP 200 alone does not prove the response matches the contract**; HTTP error statuses may carry a standard SOAP Fault or be proxy/transport errors without SOAP XML.

## 12. Common Pitfalls When Designing Endpoint Signatures

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `@Endpoint` is not invoked | Bean not scanned, wrong servlet mapping, or QName mismatch. | Bean registration, `MessageDispatcherServlet`, `@PayloadRoot`. |
| Method reported as unsupported | Adapter lacks argument resolver/return handler for the Java type. | `DefaultMethodEndpointAdapter` and parameter/return types. |
| Fails to unmarshal request | JAXB context missing class, element name differs from XSD. | Generated classes, `@XmlRootElement`/`JAXBElement`. |
| Mapping succeeds but validation fails | Child element wrong namespace, `xs:sequence` order, enum/pattern. | Validate payload directly against XSD. |
| Response emits wrong root | JAXB class/factory carries a QName other than `CreateOrderResponse`. | Inspect wire XML and JAXB metadata. |
| Returning `String` produces malformed XML | Improper return handler, XML lacks namespace. | Use JAXB root/`JAXBElement` or a supported `Source`. |
| `@RequestBody` does not work | Confusing Spring MVC annotation with Spring-WS. | Check imports and endpoint framework. |
| Client reports missing response | Method returns `void` despite required WSDL output. | Compare method with `wsdl:operation`. |
| SOAP Fault breaks contract | Missing exception resolver/fault mapping. | Check Fault mapping for your SOAP version. |
| Header is ignored | Only reading Body via `@RequestPayload`. | `@SoapHeader`/`MessageContext` and security interceptors. |
| Mixing `javax`/`jakarta` | JAXB classes generated for a different runtime generation. | Check imports, generator, dependency tree. |
| Fails under non-caching Axiom | Stream read multiple times by mapping/validation/logging. | Check `payloadCaching` and interceptor chain. |

**Debugging workflow:** start with raw HTTP/SOAP → confirm SOAP version → compare root QName → check endpoint mapping → inspect interceptors/validation → test JAXB argument → run method → inspect JAXB return → read response/Fault. Note the last successful layer instead of tweaking annotations at random.

## 13. Practice Exercises: Choosing the Right Signature

### Scenario A — Right Class Name, Wrong Namespace

The handler expects QName `{urn:example:orders:v1}CreateOrderRequest`, but the client sends:

~~~xml
<x:CreateOrderRequest xmlns:x="urn:example:orders:v2">
  <x:clientOrderId>WEB-20261127-0042</x:clientOrderId>
  <x:amount>1250000.00</x:amount>
  <x:currency>VND</x:currency>
</x:CreateOrderRequest>
~~~

**Question:** does the error occur at mapping or business logic? **Answer:** first at QName mapping. Namespace v2 differs from v1; do not arbitrarily change Java class names or `localPart` to mask a namespace mismatch.

### Scenario B — JAXB Uses a Named `complexType`

The XSD has `xs:element name="CreateOrderRequest" type="ord:CreateOrderRequestType"`. XJC generates `ObjectFactory#createCreateOrderRequest(...)` returning `JAXBElement<CreateOrderRequestType>`. The method accepts `CreateOrderRequestType` directly, and the adapter cannot handle it.

**Answer:** inspect JAXB root metadata, the generator, and your Spring-WS version's resolvers. You may need `@RequestPayload JAXBElement<CreateOrderRequestType>` and return `JAXBElement<CreateOrderResponseType>` accordingly. Do not manually add an incorrect `@XmlRootElement` to generated files.

### Scenario C — Missing Return Value

The WSDL declares input `CreateOrderRequest` and output `CreateOrderResponse`, yet the method is `public void createOrder(...)`.

**Answer:** the signature fails to reflect the output required by the contract. Return the proper response object with `@ResponsePayload`, or redesign the WSDL as a one-way operation if business requirements and partners permit; do not use `void` to hide marshalling issues.

### Scenario D — Syntactically Valid XML Violating a Pattern

A client sends `clientOrderId=bad`. JAXB reads it as a `String`, while the schema requires `[A-Z]{3}-[0-9]{8}-[0-9]{4}`.

**Answer:** enable and register XSD validation, and verify invalid requests are rejected. `@RequestPayload` does not enforce patterns/facets on its own.

### Scenario E — WS-Security Signature in the SOAP Header

A developer wants to add a `signature` field inside `CreateOrderRequest` to verify WS-Security directly inside the endpoint.

**Answer:** WS-Security XML Signatures belong to the SOAP Header/security policy, not the business payload. Configure security interceptors/runtime and trust per the contract; execute business logic only after successful verification.

## 14. Checklist and Key Takeaways

| Question | Passing Condition |
| --- | --- |
| Is the handler discovered? | Class has `@Endpoint`, bean is scanned/registered properly. |
| Is the request root QName right? | `@PayloadRoot` matches namespace URI + localPart in XSD/WSDL. |
| Is the payload parameter type right? | `@RequestPayload` and adapter support the JAXB/Source/DOM type. |
| Is JAXB root metadata valid? | `@XmlRootElement` or `JAXBElement` carries the exact QName. |
| Does the operation produce output? | `@ResponsePayload` and return type fit the request-response contract. |
| Is response XML XSD-valid? | Namespace, order, required elements, types, and values comply. |
| Are headers/security handled separately? | SOAP Headers, TLS, and WS-Security sit in their proper layers. |
| Is XSD validation active? | Interceptor/schema validator is registered when required. |
| Is business logic separated from the endpoint? | Endpoint translates data, calls service, returns clear response/Fault. |
| Is Fault mapping consistent? | Exception resolver configured without exposing sensitive info. |
| Are SOAP XML tests in place? | Routing, marshalling, validation, WSDL, and client interoperability tested. |
| Are dependencies compatible? | Spring-WS, JAXB, JDK, and `javax`/`jakarta` versions aligned. |

**Key takeaway:** `@PayloadRoot` **selects the method** by SOAP Body QName; `@RequestPayload` **binds XML input** to a Java parameter; `@ResponsePayload` **writes the return value** as the SOAP response payload. These three annotations work together, but none replaces the others.

**Getting the signature right is not enough if you ignore the contract.** Always verify XSD/WSDL, JAXB root QNames, endpoint adapters, interceptors/WS-Security, and SOAP Faults against actual XML messages. That is the foundation for reliable contract-first Spring-WS services and early detection of client-server mismatches.




