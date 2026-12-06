# Operation, input, output, fault, and Relationship with XSD Elements

A WSDL file is only valuable when readers can answer practical questions: **what operations does the service have, what XML element does an operation receive, what XML element does it return, and how are errors described?** In SOAP systems built with **Spring Web Services (Spring-WS)**, this is the core step of **contract-first** development: defining XSD/WSDL first, then mapping JAXB, writing endpoints and SOAP clients, testing messages, and publishing the contract to partners.

This lesson focuses on **WSDL 1.1**, the common version in the Spring-WS ecosystem and many enterprise integrations. We will trace a sample contract from **global element declarations in XSD** through `wsdl:message`, `wsdl:portType`, `wsdl:binding`, and `wsdl:service` down to the SOAP Envelope on the wire. Through this, you will clearly understand the relationship between **operation, input, output, fault** and the QName of each business element, instead of confusing operation names with XML element names.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the functions of `wsdl:types`, `wsdl:message`, `wsdl:portType`, `wsdl:binding`, and `wsdl:service`.
- Read a `wsdl:operation` to determine whether it follows a **request–response** or **one-way** exchange pattern.
- Trace `input`, `output`, and `fault` references back to `wsdl:message`, `wsdl:part`, and the corresponding **global element** in XSD.
- Distinguish operation names, messages, parts, XML elements, XSD types, namespace URIs, and SOAPAction.
- Explain when a SOAP Fault corresponds to a `wsdl:fault`, and which errors fall outside the scope of business WSDL faults.
- Verify WSDL/XSD publication so that SOAP clients, JAXB, and Spring-WS endpoints use the exact same contract version.
- Build a traceability table of operation → message → element → SOAP Body for compatibility testing.

## 2. Distinguishing Service Interface from Data Structure

**XSD (XML Schema)** describes XML data: which elements exist, which namespace they belong to, what order child elements follow, and what data types and constraints apply. **WSDL (Web Services Description Language)** describes the message-exchange interface: which operation receives which message, returns which message, has which faults, uses which SOAP binding, and is accessed at which address.

For example, an order management system provides two operations:

1. `GetOrderStatus` takes an order ID and returns the status or an order-not-found error message.
2. `NotifyOrderStateChanged` receives a status change notification and declares no business output.

The XSD will define the elements:

- `GetOrderStatusRequest`
- `GetOrderStatusResponse`
- `OrderNotFoundFault`
- `NotifyOrderStateChangedRequest`

The WSDL will connect those elements to operations.

```mermaid
flowchart LR
    A["Global element in XSD"] --> B["wsdl:part (element=QName)"]
    B --> C["wsdl:message"]
    C --> D["wsdl:operation: input / output / fault"]
    D --> E["wsdl:portType"]
    E --> F["wsdl:binding (SOAP + transport)"]
    F --> G["wsdl:service / port / address"]
```

The arrows show the contract traceability path, not server execution order. At runtime, the client sends a SOAP message according to the binding and the endpoint inspects the SOAP Body by QName; XSD/WSDL files do not execute business logic by themselves.

### Terminology Table to Distinguish

| Component | Question It Answers | Example |
|---|---|---|
| `wsdl:operation/@name` | What is the service operation named? | `GetOrderStatus` |
| `wsdl:input/@message` | Which WSDL message does input reference? | `tns:GetOrderStatusInput` |
| `wsdl:output/@message` | Which WSDL message does output reference? | `tns:GetOrderStatusOutput` |
| `wsdl:fault/@message` | Which WSDL message declares the fault? | `tns:OrderNotFoundFaultMessage` |
| `wsdl:part/@element` | Which global XSD element is transmitted? | `ord:GetOrderStatusRequest` |
| `xs:element/@name` | Local name of the data element? | `GetOrderStatusRequest` |
| `xs:complexType/@name` | Named XSD type? | `OrderStatusType` |
| `soap:operation/@soapAction` | SOAPAction value in SOAP 1.1 binding? | `urn:order:GetOrderStatus` |
| `soap:address/@location` | HTTP endpoint of the service? | `https://api.example.org/ws/orders` |

These names may look similar for readability, but they are **not a single field** and cannot be substituted for one another.

## 3. XSD: Source of Input, Output, and Fault Element Definitions

Let us build a schema named `order-v1.xsd`. The business namespace is kept consistent throughout the example:

```text
https://example.org/contracts/order/v1
```

Illustrative XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderState">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NEW"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="SHIPPED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="ord:OrderState"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="OrderNotFoundFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="xs:string"/>
                <xs:element name="message" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="NotifyOrderStateChangedRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="eventId" type="xs:string"/>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="ord:OrderState"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Here there are **four global elements** and one reusable data type `OrderState`.

Global element `GetOrderStatusRequest` has QName:

```text
{https://example.org/contracts/order/v1}GetOrderStatusRequest
```

Points to note:

- `targetNamespace` determines the namespace of global declarations in the schema.
- `elementFormDefault="qualified"` requires local elements in the payload, such as `orderId` and `status`, to appear in the same business namespace unless declared otherwise.
- `ord:OrderState` is the **QName of an XSD type**, whereas `ord:GetOrderStatusResponse` is the **QName of an XSD element**; they serve different reference positions.
- `xs:sequence` requires maintaining exact element order; you must not reorder `status` before `orderId` just because Java code has fields in a different order.
- The schema alone does not define operations, service addresses, SOAPAction, or how SOAP Faults are packaged.

In enterprise systems, more specific XSD types should be used for order IDs, event IDs, and length constraints. The example keeps the schema concise so learners can focus on its relationship with WSDL.

## 4. WSDL 1.1: Structural Layers and Identifiers

A WSDL 1.1 typically consists of these main sections:

```text
wsdl:definitions
├── wsdl:types
│   └── xs:schema / xs:import
├── wsdl:message
│   └── wsdl:part
├── wsdl:portType
│   └── wsdl:operation
│       ├── wsdl:input
│       ├── wsdl:output
│       └── wsdl:fault
├── wsdl:binding
│   └── wsdl:operation (+ SOAP binding details)
└── wsdl:service
    └── wsdl:port
        └── soap:address
```

Where:

- **`definitions`** is the root element of WSDL 1.1, containing namespaces and declarations.
- **`types`** declares or references schemas describing payloads.
- **`message`** defines an abstract message via one or more `part` elements.
- **`portType`** describes a set of operations independent of transport protocol (similar to an "interface"; WSDL 2.0 calls it `interface`, though its structure differs).
- **`binding`** attaches `portType` to a concrete protocol: SOAP 1.1, document style, literal body, and per-operation settings.
- **`service`** groups ports; each port points to a binding and a connection address.

### WSDL Namespace Differs from XSD Namespace

The example contract uses two URIs:

```text
WSDL targetNamespace:
https://example.org/wsdl/order-service/v1

XSD targetNamespace:
https://example.org/contracts/order/v1
```

Here, `tns:GetOrderStatusInput` is the **QName of a WSDL message**, while `ord:GetOrderStatusRequest` is the **QName of an XSD element**. The two QNames use two separate namespaces, which is completely valid.

The prefixes `tns` and `ord` are just shorthand. The actual name of an element or WSDL component is determined by the namespace URI and local name. Changing a prefix does not necessarily change the contract; changing a namespace URI can break compatibility.

## 5. WSDL 1.1 Example Connecting Operation, Input, Output, and Fault

Below is an illustrative WSDL 1.1 with all core components. The file is named `orders.wsdl`; the XSD file `order-v1.xsd` sits at the same published location so the relative reference can resolve.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="https://example.org/wsdl/order-service/v1"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/wsdl/order-service/v1"
    name="OrderService">

    <wsdl:types>
        <xs:schema
            targetNamespace="https://example.org/wsdl/order-service/v1">
            <xs:import
                namespace="https://example.org/contracts/order/v1"
                schemaLocation="order-v1.xsd"/>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetOrderStatusInput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderStatusOutput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusResponse"/>
    </wsdl:message>

    <wsdl:message name="OrderNotFoundFaultMessage">
        <wsdl:part name="detail"
                   element="ord:OrderNotFoundFault"/>
    </wsdl:message>

    <wsdl:message name="NotifyOrderStateChangedInput">
        <wsdl:part name="parameters"
                   element="ord:NotifyOrderStateChangedRequest"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="GetOrderStatus">
            <wsdl:input message="tns:GetOrderStatusInput"/>
            <wsdl:output message="tns:GetOrderStatusOutput"/>
            <wsdl:fault name="OrderNotFound"
                        message="tns:OrderNotFoundFaultMessage"/>
        </wsdl:operation>

        <wsdl:operation name="NotifyOrderStateChanged">
            <wsdl:input
                message="tns:NotifyOrderStateChangedInput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrderSoap11Binding"
                  type="tns:OrderPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="GetOrderStatus">
            <soap:operation soapAction="urn:order:GetOrderStatus"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
            <wsdl:fault name="OrderNotFound">
                <soap:fault name="OrderNotFound" use="literal"/>
            </wsdl:fault>
        </wsdl:operation>

        <wsdl:operation name="NotifyOrderStateChanged">
            <soap:operation
                soapAction="urn:order:NotifyOrderStateChanged"/>
            <wsdl:input>
                <soap:body use="literal"/>
            </wsdl:input>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrderService">
        <wsdl:port name="OrderPort"
                   binding="tns:OrderSoap11Binding">
            <soap:address
                location="https://api.example.org/ws/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

This is a **document/literal** example and every message has a single `part` referencing an XSD **global element**. Technically, this form does not automatically satisfy the *document/literal wrapped* convention of some code generation tools, because the input element is named `GetOrderStatusRequest` rather than matching the operation name `GetOrderStatus`. A document/literal binding can use either bare or wrapped style; follow the profile and conventions agreed upon by all parties.

In `wsdl:types`, `xs:import` provides the link to the business XSD. The value `schemaLocation="order-v1.xsd"` is a relative reference path from the published WSDL document; **not a namespace URI**. Ensure client applications can fetch both `orders.wsdl` and `order-v1.xsd` from the proper address. If only the WSDL is published while the imported XSD returns 404, SOAP client generation tools may still fail.

## 6. Tracing an Operation Across Contract Layers

Consider the operation:

```xml
<wsdl:operation name="GetOrderStatus">
    <wsdl:input message="tns:GetOrderStatusInput"/>
    <wsdl:output message="tns:GetOrderStatusOutput"/>
    <wsdl:fault name="OrderNotFound"
                message="tns:OrderNotFoundFaultMessage"/>
</wsdl:operation>
```

**Step 1 — Locate the referenced message.** `tns:GetOrderStatusInput` points to:

```xml
<wsdl:message name="GetOrderStatusInput">
    <wsdl:part name="parameters"
               element="ord:GetOrderStatusRequest"/>
</wsdl:message>
```

**Step 2 — Resolve the QName of the part.** `ord:GetOrderStatusRequest` uses the URI `https://example.org/contracts/order/v1`, so the expanded QName is:

```text
{https://example.org/contracts/order/v1}GetOrderStatusRequest
```

**Step 3 — Find the global element in XSD.** From the schema whose `targetNamespace` matches the URI above, locate:

```xml
<xs:element name="GetOrderStatusRequest">
    ...
</xs:element>
```

**Step 4 — Repeat for output and fault.** Trace `tns:GetOrderStatusOutput` → `ord:GetOrderStatusResponse`; trace `tns:OrderNotFoundFaultMessage` → `ord:OrderNotFoundFault`.

The result is a table usable as a baseline for integration testing:

| Role | WSDL message QName | Global XSD element QName |
|---|---|---|
| Input | `tns:GetOrderStatusInput` | `ord:GetOrderStatusRequest` |
| Output | `tns:GetOrderStatusOutput` | `ord:GetOrderStatusResponse` |
| Declared fault: `OrderNotFound` | `tns:OrderNotFoundFaultMessage` | `ord:OrderNotFoundFault` |
| Input of one-way `NotifyOrderStateChanged` | `tns:NotifyOrderStateChangedInput` | `ord:NotifyOrderStateChangedRequest` |

In the table above, `tns` = `https://example.org/wsdl/order-service/v1` and `ord` = `https://example.org/contracts/order/v1`.

### Why Does Operation Name Not Necessarily Match Payload Name?

An operation is the concept of an action on an interface. The XML element name resides in `wsdl:part/@element` and belongs to the XSD. In the example:

```text
Operation name:     GetOrderStatus
Input element name: GetOrderStatusRequest
Input element QName:
  {https://example.org/contracts/order/v1}GetOrderStatusRequest
```

A Spring-WS server may route by the **QName of the direct child element in the SOAP Body**, for example `@PayloadRoot(namespace=..., localPart="GetOrderStatusRequest")`. You cannot conclude the mapping is correct simply because the Java method name and the WSDL operation name are both `GetOrderStatus`.

**The `wsdl:message` name also does not automatically appear in the SOAP Body.** It is an identifier in the contract description layer, linked to the payload via `wsdl:part`.

## 7. Request–Response Input and Output on the SOAP Wire

Under the example's document/literal binding, the outgoing SOAP Body directly contains the input XSD element. Example SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

A SOAP 1.1 call over HTTP may look like:

```http
POST /ws/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:order:GetOrderStatus"

[SOAP 1.1 Envelope of GetOrderStatusRequest]
```

The `SOAPAction` value is specified in the binding's `soap:operation`; it is **not** the payload QName, nor does the operation name automatically become the SOAPAction value. SOAPAction is useful for middleware or endpoint mapping when configured, but it does not replace namespace resolution of the SOAP Body.

Successful response:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

This payload matches the `ord:GetOrderStatusResponse` element in the XSD; the value `SHIPPED` belongs to the `OrderState` enumeration.

At the WSDL 1.1 level, an operation with **both `input` and `output`** is request–response. Whether the application processes it internally quickly or slowly, synchronously or with background steps, does not change the MEP definition. An operation returning an output like `Accepted(jobId)` while work is still pending is still request–response.

### Do Not Confuse HTTP Response with SOAP Output

HTTP always has a transport-level response to an HTTP request, whereas **SOAP output** is the business message declared by WSDL. HTTP status `200` does not by itself prove the payload conforms to the XSD. To verify the contract, inspect the SOAP Body, the output element QName, and the data content against the XSD.

Similarly, when the server returns HTTP `500`, determine whether it is a SOAP Fault, a reverse proxy error, a TLS/transport error, or a non-standard response. Do not assume a SOAP Fault solely from the HTTP status.

## 8. Fault: Errors Declared in Operations and SOAP Fault Structure

In WSDL 1.1, `wsdl:fault` is a named error message attached to an operation. The excerpt:

```xml
<wsdl:fault name="OrderNotFound"
            message="tns:OrderNotFoundFaultMessage"/>
```

points to the message:

```xml
<wsdl:message name="OrderNotFoundFaultMessage">
    <wsdl:part name="detail"
               element="ord:OrderNotFoundFault"/>
</wsdl:message>
```

The SOAP binding has the same fault name:

```xml
<wsdl:fault name="OrderNotFound">
    <soap:fault name="OrderNotFound" use="literal"/>
</wsdl:fault>
```

The chain of links is:

```text
wsdl:operation / wsdl:fault name="OrderNotFound"
      ↓ message="tns:OrderNotFoundFaultMessage"
wsdl:message / wsdl:part
      ↓ element="ord:OrderNotFoundFault"
xs:element name="OrderNotFoundFault"
      ↓
soap:Fault / detail / ord:OrderNotFoundFault
```

**Common pitfall:** `OrderNotFoundFault` is a global element describing the **detail content** of a declared error, **not** the root element of the SOAP Body when an error occurs. The Body root of a SOAP 1.1 error message remains `soap:Fault`.

Example SOAP 1.1 Fault intentionally generated by the service per contract:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order does not exist</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:message>No matching order</ord:message>
                    <ord:orderId>ORD-9999</ord:orderId>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

With SOAP 1.1 over HTTP binding, Fault messages are typically sent with HTTP `500` per binding rules. `faultcode=soap:Client` indicates a sender-related error in SOAP 1.1 classification; `soap:Server` indicates a receiver-side error. In SOAP 1.2, the Fault structure changes to `Code`, `Reason`, and `Detail`, with general codes such as `Sender` and `Receiver`. Do not apply the SOAP 1.1 Fault format verbatim to a SOAP 1.2 binding.

### WSDL-Declared Faults and Actual Runtime Errors Are Not Identical

Three separate layers must be considered:

1. **Contract:** WSDL declares `OrderNotFound` and links it to element `ord:OrderNotFoundFault`.
2. **Implementation:** Spring-WS must catch the exception and produce a `soap:Fault` containing the exact detail element if required by the contract. Declaring `wsdl:fault` does not automatically generate runtime behavior.
3. **Other error scenarios:** Non-well-formed XML, missing WS-Security headers, invalid certificates, timeouts, endpoint not found, or system errors may be handled according to separate policies and do not necessarily use `OrderNotFoundFault`.

Some WSDL-based client generators map **declared faults** into typed exceptions. Even so, the contract should clearly state when a fault is raised and the structure of `detail`; the client must still handle generic SOAP faults and transport errors.

### Faults vs. Normal Business Results

An order in `NEW` or `SHIPPED` state is normal business data and should not be turned into a Fault. A missing order can be modeled as an `OrderNotFound` Fault as in the example, or as a response with status `NOT_FOUND` if designed that way. Both approaches can exist, but **must be agreed upon in the XSD/WSDL and business docs**, avoiding one side expecting a normal output while the other sends a Fault.

## 9. One-Way Operation: Input Only, No Declared Business Output/Fault

The second operation:

```xml
<wsdl:operation name="NotifyOrderStateChanged">
    <wsdl:input message="tns:NotifyOrderStateChangedInput"/>
</wsdl:operation>
```

declares an input and **declares no output**. This is the one-way pattern in WSDL 1.1, suited for order event notifications:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:NotifyOrderStateChangedRequest>
            <ord:eventId>EVT-3001</ord:eventId>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:NotifyOrderStateChangedRequest>
    </soap:Body>
</soap:Envelope>
```

One-way over SOAP/HTTP can still receive an HTTP acknowledgment, such as `202 Accepted`. That value is **not a business SOAP output**, and does not guarantee the event has finished processing. If the sender needs to track results, a separate callback, lookup operation, or correlation mechanism must be designed.

Do not add a `wsdl:output` just to "return errors" while still calling the operation one-way: if structured business feedback is needed in the same call, design a request–response operation. Transport or SOAP processing errors may be reported via the binding or separate handling mechanisms; a one-way contract does not turn those errors into a declared `wsdl:fault` like request–response.

### What Other MEPs Does WSDL 1.1 Have?

At the `portType` description level, WSDL 1.1 also has `solicit–response` and `notification`, though request–response and one-way are the two most common patterns when building SOAP/HTTP clients calling servers in Spring-WS. Carefully inspect `input` and `output` positions before concluding the operation pattern; do not guess from operation names containing `Notify`, `Send`, or `Get`.

## 10. `wsdl:part/@element` vs. `wsdl:part/@type`: Why Do They Differ?

WSDL 1.1 allows a part to link data through either an **`element`** or **`type`** declaration depending on the binding style:

```xml
<!-- Part referencing a global element -->
<wsdl:part name="parameters"
           element="ord:GetOrderStatusRequest"/>

<!-- Part referencing a data type -->
<wsdl:part name="status"
           type="ord:OrderState"/>
```

In the first example, `element` points to a specific **element declaration**, carrying a known QName. In the second example, `type` points to an **XSD type definition**, which does not by itself supply a root element name to place in the SOAP Body.

In **document/literal** style with explicit wrapper messages, referencing a global element makes the XML payload unambiguous and easy to validate with XSD. Do not arbitrarily switch from `element` to `type` just to make Java field names look shorter; it can alter how tools construct SOAP messages or violate interoperability profiles required by partners.

A WSDL 1.1 message can have multiple parts, but when designing document/literal contracts aligned with **WS-I Basic Profile** conventions, pay close attention to constraints on part count, elements, and body content. In this lesson's example, each message uses **one part referencing one global element**, a simple and interoperable form.

## 11. From WSDL to Spring Web Services Endpoints and JAXB

In Spring-WS, endpoints are commonly mapped based on the QName of the payload element in the SOAP Body using `@PayloadRoot`. Example implementation of `GetOrderStatus`:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS =
        "https://example.org/contracts/order/v1";

    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {
        return orderService.getStatus(request.getOrderId());
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "NotifyOrderStateChangedRequest")
    public void notifyStateChanged(
            @RequestPayload NotifyOrderStateChangedRequest request) {
        orderService.acceptEvent(request);
    }
}
```

The illustrative code assumes `OrderService` is the application's business service and the classes `GetOrderStatusRequest`, `GetOrderStatusResponse`, and `NotifyOrderStateChangedRequest` have appropriate XML mappings. In practice, JAXB generated from XSD may produce `JAXBElement<T>` and `ObjectFactory` instead of putting `@XmlRootElement` on every class; in that case, method signatures and marshalling must be adjusted to the generated types.

Key points when checking against the contract:

- `@PayloadRoot(namespace=NS, localPart="GetOrderStatusRequest")` matches the **input global element** in the XSD.
- The method returns a response with QName **`GetOrderStatusResponse`**, consistent with `wsdl:output` via `wsdl:part`.
- The one-way method returns `void` and does not require `@ResponsePayload` for business output.
- The `OrderNotFound` exception must be mapped to a SOAP Fault containing a detail matching `ord:OrderNotFoundFault` if required by the contract. Spring-WS exception resolvers and Fault detail customizers can be used; simply throwing a Java exception **does not guarantee** the detail matches the XSD.
- SOAPAction is handled by the binding and request metadata; it does not replace QName mapping.

In Jakarta migration environments, JAXB annotations may live under `jakarta.xml.bind.annotation` instead of `javax.xml.bind.annotation`; align with your Spring version, JAXB runtime, and code generation tools. `javax.xml.namespace.QName` belongs to the JDK and remains in that package.

### What Does a SOAP Client Extract from WSDL?

From WSDL/XSD, a client generation tool or developer can determine:

1. The endpoint in `soap:address`.
2. The protocol and SOAP version from `wsdl:binding`.
3. The SOAPAction of each operation (when using SOAP 1.1 HTTP).
4. The QNames, element ordering, and structure of input/output from `wsdl:message`, `wsdl:part`, and XSD.
5. Declared faults and their corresponding detail types.

With `WebServiceTemplate`, a client can marshal JAXB payloads using `marshalSendAndReceive` for request–response or use an appropriate send API for one-way. Having a WSDL declare an operation does not automatically configure the entire `WebServiceTemplate`: endpoint URI, marshaller, security interceptors, transport timeouts, and SOAP version still require proper configuration.

## 12. Publishing WSDL and XSD in Spring-WS

A good contract must be **consistently published** so clients retrieve both the WSDL and all imported XSDs accurately. Two common approaches exist:

- **Static WSDL:** Maintain the WSDL 1.1 file directly in source control, suitable when exact control over operations, faults, bindings, and contract names is needed. Spring-WS provides `SimpleWsdl11Definition` to expose this file.
- **WSDL generated from XSD:** Use `DefaultWsdl11Definition` with naming conventions and corresponding configuration. This is convenient for simple interfaces, though the generated WSDL must be carefully inspected—especially when complex faults, naming, or bindings are required.

Spring-WS example using a **static WSDL**:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@EnableWs
@Configuration
public class SoapConfiguration {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean(name = "orders")
    public SimpleWsdl11Definition ordersWsdl() {
        return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/orders.wsdl")
        );
    }
}
```

This is an illustrative configuration per the corresponding Spring-WS/Spring Boot API; check project dependency versions before applying. A WSDL bean named `orders` may be published by the servlet at a path like `/ws/orders.wsdl` when servlet and application mappings align. The actual SOAP path in `soap:address` might be `/ws/orders`, separate from the WSDL download URL.

**Important:** `SimpleWsdl11Definition` publishes the WSDL, but you cannot assume every XSD file referenced via `schemaLocation` is already served at the right URL. The `order-v1.xsd` file in the example must be published as an accessible resource, embedded inline, or referenced by a URL/schema resolution mechanism usable by both sides.

`setTransformWsdlLocations(true)` can adjust published WSDL addresses based on the incoming request in supported scenarios, but it does not replace reverse proxy configuration, TLS, actual service addresses, or XSD publication mechanisms. In particular, when behind an ingress/proxy, inspect the WSDL downloaded from the **real public URL** to ensure `soap:address` does not leak an internal address or wrong hostname.

### Verification Steps When Publishing

1. Open the WSDL via the URL that partners will use.
2. Read `targetNamespace`, `wsdl:service`, `wsdl:port`, and `soap:address`.
3. Verify all `xs:import/@schemaLocation`, `xs:include/@schemaLocation`, and `wsdl:import/@location` paths resolve from the client environment.
4. Confirm imported QNames exist in their respective schemas without confusing types and elements.
5. Test with an independent client generator/validator; send a request matching the binding to verify the server actually implements the contract.
6. Check WSDL/XSD access policies: expose appropriately to partners without accidentally leaking internal documentation or private environment URLs.

A WSDL may be published cleanly as valid XML while having the wrong `soap:address`, or a `schemaLocation` pointing to a developer's local disk. That is a **contract deployment error**, not an XPath or JAXB bug.

## 13. Checklist and Common Integration Errors

| Symptom | Common Cause | What to Check |
|---|---|---|
| Client fails to generate code from WSDL | Imported XSD cannot be fetched or part QName is missing from schema. | `wsdl:types`, `xs:import`, `schemaLocation`, `targetNamespace`. |
| Client sends the right operation name but Spring-WS finds no endpoint | QName of the first element in SOAP Body differs from `@PayloadRoot`. | `wsdl:part/@element`, prefix→URI mapping, and actual local name. |
| Client fails to unmarshal response | SOAP Body lacks the right output element or has wrong order/type. | `wsdl:output` → `wsdl:message` → XSD response element. |
| Fault returned but cannot be mapped to fault class | `detail` lacks the declared global element or has wrong QName. | `wsdl:fault`, `soap:fault`, `wsdl:part`, `soap:Fault/detail`. |
| WSDL and SOAP HTTP use mismatched versions | Binding is SOAP 1.1 while client builds a SOAP 1.2 Envelope. | Binding namespace, Envelope, and content type. |
| SOAPAction is right but payload is still rejected | SOAPAction differs from QName and does not guarantee XML structure. | `soap:operation` together with `wsdl:part/@element`. |
| WSDL has only input, client still waits for business output | Operation is one-way while client uses a request–response pattern. | Presence of `wsdl:output` in `portType`. |
| Endpoint works internally but external clients fail | `soap:address` or XSD URL points to an internal address. | Actual WSDL fetched through proxy, DNS, TLS, and XSD imports. |
| After XSD changes, older clients start failing | Changed namespace, QName, ordering, required/optional flags, or enumeration. | Diff contract before and after along with compatibility test suite. |
| Security errors do not follow business Fault format | TLS, WS-Security, or policy blocks before reaching the business endpoint. | Security configuration, SOAP headers, and Fault rules per layer. |

An effective debugging practice is logging the **full expanded QName** at each step rather than just comparing plain name strings:

```text
Operation: GetOrderStatus
  input message:
    {https://example.org/wsdl/order-service/v1}GetOrderStatusInput
  input element:
    {https://example.org/contracts/order/v1}GetOrderStatusRequest

  output message:
    {https://example.org/wsdl/order-service/v1}GetOrderStatusOutput
  output element:
    {https://example.org/contracts/order/v1}GetOrderStatusResponse

  declared fault:
    OrderNotFound
  fault detail element:
    {https://example.org/contracts/order/v1}OrderNotFoundFault
```

This information is useful when comparing WSDL, JAXB annotations, `@PayloadRoot`, SOAP logs, and XML test cases.

## 14. Compatibility Testing Based on Operation, Input, Output, and Fault

For enterprise SOAP integration, build a **contract test matrix** derived from WSDL and XSD:

| ID | Scenario | Expected Result |
|---|---|---|
| C01 | `GetOrderStatusRequest` with valid `orderId`, order exists | SOAP output has QName `ord:GetOrderStatusResponse`; `status` belongs to the enumeration. |
| C02 | Request changes prefix `ord` to `x` while keeping the URI | Routed and processed as the same QName. |
| C03 | Request changes URI `.../v1` to `.../v2` | Not processed as `v1` input; error per endpoint/policy. |
| C04 | Missing `orderId` or extra unknown element | Rejected by XSD payload validation if enabled; no invalid business side effects. |
| C05 | Order does not exist | Per the illustrative policy: SOAP Fault has `detail/ord:OrderNotFoundFault` with code/message/orderId. |
| C06 | Server produces response with `status=CANCELLED` | Invalid response against the example XSD, since the enum only allows NEW/PAID/SHIPPED. |
| C07 | Valid `NotifyOrderStateChangedRequest` | One-way operation accepts input; does not demand a business SOAP output. |
| C08 | One-way times out after server received it | Client must not assume unprocessed; use `eventId` for deduplication. |
| C09 | SOAP 1.2 request sent to SOAP 1.1 binding | Rejected/receives error per configuration; must not count as valid communication. |
| C10 | WSDL is public while imported XSD returns 404 | Contract publication test fails even though the application may be running. |

### Testing at the Spring-WS Level

- Use `MockWebServiceClient` to send payloads to endpoints and inspect SOAP responses/Faults; verify QNames, data, required fields, and that the service is not invoked when validation blocks a request.
- Use `MockWebServiceServer` to simulate partners in SOAP client tests, verifying outgoing payloads, unmarshalling, SOAP Faults, and connection error handling.
- Use an XSD validator to check requests/responses independently of the server, remembering to validate **the payload element itself**, not applying the business schema directly to the SOAP Envelope.
- Add a real HTTP test that fetches the WSDL from the public URL, resolves XSD imports, sends SOAP over TLS, and receives the response/Fault. Mock tests do not replace testing publication, transport, and certificates.
- Test security policies and interceptors: WS-Security signatures, tokens, timestamps, truststore/keystore, or XML parser limits if required by the integration. A valid XSD does not mean a request is authenticated or authorized.

When asserting errors, prefer **stable error codes and Fault detail QNames** over exact parser wording. Validator messages can vary between JDKs and XML parsers; contracts should not depend on technical strings not guaranteed to be stable.

## 15. WSDL Reading Practice Exercise

Given the following excerpt (assuming messages are defined in the same WSDL):

```xml
<wsdl:portType name="InventoryPortType"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="urn:example:inventory-wsdl">
    <wsdl:operation name="CheckStock">
        <wsdl:input message="tns:CheckStockInput"/>
        <wsdl:output message="tns:CheckStockOutput"/>
        <wsdl:fault name="UnknownSku"
                    message="tns:UnknownSkuFaultMessage"/>
    </wsdl:operation>
    <wsdl:operation name="RecordStockEvent">
        <wsdl:input message="tns:RecordStockEventInput"/>
    </wsdl:operation>
</wsdl:portType>
```

Assume further there are three messages:

```xml
<wsdl:message name="CheckStockInput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:inv="urn:example:inventory-data">
    <wsdl:part name="parameters" element="inv:CheckStockRequest"/>
</wsdl:message>

<wsdl:message name="CheckStockOutput"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:inv="urn:example:inventory-data">
    <wsdl:part name="parameters" element="inv:CheckStockResponse"/>
</wsdl:message>

<wsdl:message name="UnknownSkuFaultMessage"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:inv="urn:example:inventory-data">
    <wsdl:part name="detail" element="inv:UnknownSkuFault"/>
</wsdl:message>
```

These snippets only illustrate `portType`/`message` and do not form a complete WSDL. Answer for yourself:

1. Is `CheckStock` request–response or one-way? Which MEP does `RecordStockEvent` belong to?
2. Which global element appears directly inside the SOAP Body when calling `CheckStock` with document/literal one-part?
3. What are the expanded QNames of the input and output elements?
4. When `CheckStock` returns the `UnknownSku` error per the declared fault, what is the root of the SOAP Body? Where does the `inv:UnknownSkuFault` element appear?
5. If the schema namespace of the global elements changes to `urn:example:inventory-data:v2` while the WSDL still references `inv:CheckStockRequest` with the old URI, why might clients generate code or send requests incorrectly?

**Reference Answers:**

- (1) `CheckStock` has both input and output, so it is request–response; `RecordStockEvent` has only input, so it is one-way.
- (2) The global element is `inv:CheckStockRequest`, assuming the document/literal binding uses part `parameters` as in the example.
- (3) `{urn:example:inventory-data}CheckStockRequest` and `{urn:example:inventory-data}CheckStockResponse`.
- (4) The root of the SOAP Body is `soap:Fault`; `inv:UnknownSkuFault` is the detail element when the service generates a Fault per contract.
- (5) The WSDL part references a QName in the old namespace. If the schema no longer declares an element with that QName, the contract reference cannot be resolved; clients may fail during parsing/generation or produce incompatible payloads.

## 16. Summary

In WSDL 1.1, an **operation** links **input**, **output**, and **faults** via references to `wsdl:message`. Each message has `wsdl:part` elements, typically pointing to a **global element** in XSD by QName. `portType` describes the abstract interface; `binding` specifies SOAP/transport and message representation; `service/port` provides the access address.

For **contract-first Spring Web Services**, always trace the chain **operation → input/output/fault message → part → XSD element → SOAP Body/Fault detail**. Then cross-check against JAXB, `@PayloadRoot`, SOAP clients, interceptors, WS-Security, and the actual published WSDL/XSD URLs. Reading this chain accurately helps catch namespace mismatches, missing schema imports, Fault declarations that diverge from runtime behavior, and subtle differences that can break compatibility in enterprise integrations.
