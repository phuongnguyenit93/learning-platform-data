# Mapping Headers to Method Parameters with @SoapHeader

## 1. Purpose and Context

In a SOAP service built with **Spring Web Services (Spring-WS)**, business data typically resides in the `SOAP Body` and is mapped from XML to Java objects via JAXB/OXM. However, enterprise integration requirements also carry **message-processing metadata**, such as correlation IDs for tracing, reconciled tenant codes, context versions, or policy-related metadata. This information can be published in the **SOAP Header** rather than crammed into business elements.

Spring-WS provides the **`@SoapHeader`** annotation to inject **a header element identified by QName** into an `@Endpoint` method parameter. As a result, the endpoint can receive both payload and header in the same call while keeping two responsibilities distinct:

- `@RequestPayload`: maps the **root element in the SOAP Body** to the business request.
- `@SoapHeader`: retrieves the **SOAP Header element** by QName so code can read or unmarshal it further.

This lesson belongs to the **Headers and Context** chapter of the **SPRING_WEB_SERVICES** module, connecting **contract-first** SOAP development, XSD/WSDL design, JAXB, and building endpoints and SOAP clients. It also clarifies boundaries with SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing.

After this lesson, you will be able to:

1. Distinguish SOAP Header, SOAP Body, and HTTP Header in terms of structure, scope, and processing rules.
2. Use `@SoapHeader("{namespace-uri}localName")` with a `SoapHeaderElement` parameter of the exact QName.
3. Convert XML headers into a JAXB object or application context using a dedicated adapter.
4. Publish and test header contracts in XSD/WSDL 1.1 document/literal.
5. Send SOAP Headers from `WebServiceTemplate` without mixing header data into the request body.
6. Design handling for missing, duplicate, and invalid headers, `mustUnderstand`, and SOAP Faults.
7. Distinguish client-declared metadata from identities/permissions **authenticated** by WS-Security or TLS.
8. Verify Java/.NET interoperability and the limits of propagating context across threads or external systems.

## 2. Placing SOAP Headers in the Right Protocol Layer

A SOAP 1.1 message looks like this:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:service:v1"
    xmlns:ctx="urn:example:order:context:v1">
  <soapenv:Header>
    <ctx:RequestContext>
      <ctx:CorrelationId>CORR-1042</ctx:CorrelationId>
      <ctx:TenantCode>TENANT-A</ctx:TenantCode>
    </ctx:RequestContext>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:OrderId>ORD-00042</ord:OrderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

In the example above:

- `Envelope` identifies the SOAP message and SOAP version via the namespace `http://schemas.xmlsoap.org/soap/envelope/`.
- `Header` contains the block `ctx:RequestContext`, a metadata contract with its own QName.
- `Body` contains `ord:GetOrderRequest`, the root element of the business operation.
- `CorrelationId` is used to link logs/traces across hops.
- `TenantCode` is merely **an accompanying value**; it is not yet proof that the caller has permission to access that tenant's data.

### 2.1. Three Easily Confused Types of Headers

| Type | Location | Example | Processing Component |
| --- | --- | --- | --- |
| **HTTP header** | Outside the XML, inside the HTTP request | `Content-Type`, `Authorization`, `SOAPAction` | HTTP client/server, reverse proxy, security filter, or transport adapter |
| **SOAP Header** | `Envelope/Header` | `RequestContext`, WS-Addressing, WS-Security | SOAP message stack, interceptor, and `@SoapHeader` |
| **Payload field** | `Envelope/Body/...` | `OrderId`, `Amount`, `CustomerId` | JAXB/OXM, `@RequestPayload`, domain mapper |

**`@SoapHeader` does not read HTTP `Authorization` or `SOAPAction`.** If you need HTTP headers, configure the corresponding transport/servlet/security boundary; do not turn an HTTP header into a SOAP header just because both are called "headers".

### 2.2. Choosing What Goes in the Header vs the Body

A practical rule of thumb:

- **Body**: data that defines the meaning of the operation — for example, which order to create, which items, quantities, and currency.
- **Header**: metadata related to processing, routing, tracing, or protocol — for example, correlation IDs, security tokens, or contract-defined context info.
- **Authentication/authorization context**: a trusted application object derived from authentication mechanisms; it may come from TLS/mTLS or WS-Security, **not merely by reading a string in a Header**.

This boundary is not absolute. A `requestId` used for business idempotency might belong in the Body if it is part of the command's semantics. If a contract places a request ID in the Header, all clients, interceptors, and use cases must agree that this value acts as the idempotency key, how it is protected/validated, and how long it is retained.

## 3. QName Is the Key to @SoapHeader

A header block is identified by a **QName** consisting of `namespace URI` and `localPart`. For example:

```text
{urn:example:order:context:v1}RequestContext
```

This notation is used in `@SoapHeader` via expanded QName syntax:

```java
@SoapHeader("{urn:example:order:context:v1}RequestContext")
SoapHeaderElement contextHeader
```

The following two XML snippets have the same QName:

```xml
<ctx:RequestContext
    xmlns:ctx="urn:example:order:context:v1"/>
```

```xml
<x:RequestContext
    xmlns:x="urn:example:order:context:v1"/>
```

Conversely, an un-namespaced element has a **different QName**:

```xml
<RequestContext/>
```

Common mistakes:

- Using a prefix like `ctx:RequestContext` in the annotation instead of the expanded QName.
- Comparing only the local name `RequestContext` while ignoring the namespace.
- Assuming that because the Body uses namespace v1, the Header automatically belongs to v1; the two namespaces can be independent.
- Changing the Header namespace in a deployment without bumping the contract and testing clients.
- Assuming `xsi:schemaLocation` or the service URL determines the QName.

Between SOAP 1.1 and 1.2, the Envelope namespace changes, but the QName of a **custom header contract** can remain identical if both bindings declare it.

## 4. What Does the @SoapHeader Annotation Support?

Key point in Spring-WS: **`@SoapHeader` selects a SOAP Header element by QName**, and one supported usage is binding that element to **`SoapHeaderElement`** in the handler method.

Related classes/annotations:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;
```

These components live in different packages:

| Component | Meaning |
| --- | --- |
| `@Endpoint` | Marks a bean containing SOAP handler methods. |
| `@PayloadRoot` | Selects a method by the QName of the root element in the SOAP Body. |
| `@RequestPayload` | Binds the Body payload to a request parameter (e.g., a JAXB object). |
| **`@SoapHeader`** | Selects a header element by the QName specified in the annotation. |
| **`SoapHeaderElement`** | Object representing the selected header block, allowing access to XML content and SOAP attributes. |
| `@ResponsePayload` | Lets the method return the payload for the SOAP Body. |
| `Jaxb2Marshaller` | Spring OXM adapter using JAXB to convert Java objects ↔ XML. |

**Do not confuse these two points:**

1. Having `@SoapHeader` does not mean Spring-WS automatically unmarshals a custom header into an arbitrary Java business class.
2. `@SoapHeader` does not automatically verify signatures, certificates, tokens, tenant permissions, or schema validation.

Depending on the configured supported method argument types, your code may need to call `SoapHeaderElement.getSource()`, then use JAXB/OXM or a suitable parser to read the XML and transform it into the target data type.

### 4.1. Standard Syntax; Parameter Names Are Not Used for Routing

```java
@SoapHeader("{urn:example:order:context:v1}RequestContext")
SoapHeaderElement header
```

The variable name `header` affects only Java code. Spring-WS neither selects by Java variable name nor by XML prefix. During code reviews, compare the **QName written in the annotation** against the element in the published XSD/WSDL.

### 4.2. Header and Payload Are Bound Independently

A handler can simultaneously declare:

```java
@ResponsePayload
public GetOrderResponse getOrder(
    @RequestPayload GetOrderRequest request,
    @SoapHeader("{urn:example:order:context:v1}RequestContext")
    SoapHeaderElement contextHeader) {
    // ...
}
```

The Body QName is matched by `@PayloadRoot` on the method, while the custom Header QName is selected by `@SoapHeader` on the parameter. **Do not assume a malformed or missing header will route to another endpoint**; depending on the resolver and policy, the request may fail during argument resolution or validation. This behavior must be tested with the exact Spring-WS version used in your project.

## 5. Contract-First Example: Order Lookup with RequestContext

Let us build a `GetOrder` operation with two namespaces:

- Service payload: `urn:example:order:service:v1`.
- Context header: `urn:example:order:context:v1`.

Both XSDs are independent artifacts so Java/JAXB, .NET, or other SOAP stack clients can consume them via WSDL 1.1.

### 5.1. XSD for the Body

Example file `order-service-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:order:service:v1"
    targetNamespace="urn:example:order:service:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="OrderId"
                    type="ord:OrderIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="OrderId"
                    type="ord:OrderIdType"/>
        <xs:element name="Status"
                    type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Business data is concentrated in the Body. The schema defines the namespace and `xs:sequence`; there is no correlation ID because the example treats it as cross-hop processing metadata.

### 5.2. XSD for the Header

Example file `order-context-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ctx="urn:example:order:context:v1"
    targetNamespace="urn:example:order:context:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="CorrelationIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="RequestContext">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="CorrelationId"
                    type="ctx:CorrelationIdType"/>
        <xs:element name="TenantCode"
                    type="xs:token"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

The XSD publishes a **global element** `RequestContext` so WSDL `soap:header` can reference it, keeping JAXB header model generation and XML testing independent of Java implementation details.

**Limitation of this XSD:** `TenantCode` only has type `xs:token`; it cannot verify whether the tenant is permitted, which tenant the caller belongs to, or whether `CorrelationId` is truly unique. Those belong to application and security policies.

### 5.3. Complete SOAP 1.1 Request

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:service:v1"
    xmlns:ctx="urn:example:order:context:v1">
  <soapenv:Header>
    <ctx:RequestContext>
      <ctx:CorrelationId>CORR-1042</ctx:CorrelationId>
      <ctx:TenantCode>TENANT-A</ctx:TenantCode>
    </ctx:RequestContext>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:OrderId>ORD-00042</ord:OrderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

The **routing signal** is `{urn:example:order:service:v1}GetOrderRequest` in the Body. The **selected Header** is `{urn:example:order:context:v1}RequestContext`. They are two distinct QNames and their prefixes can be changed independently.

### 5.4. Example SOAP 1.1 Response

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:service:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:OrderId>ORD-00042</ord:OrderId>
      <ord:Status>SHIPPED</ord:Status>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

The response does not need to repeat the request header unless required by the contract. If a partner requires `CorrelationId` in the response header, publish the corresponding response header in WSDL/binding and produce it at the SOAP response boundary; do not add it unilaterally without documenting it.

## 6. How Does WSDL 1.1 Publish SOAP Headers?

XSD only defines elements; WSDL 1.1 can use **`soap:header` in the binding** to inform clients that a SOAP Header block belongs to an operation. A concise but structurally complete WSDL:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:order:service:v1"
    xmlns:ctx="urn:example:order:context:v1"
    targetNamespace="urn:example:order:service:v1"
    name="OrderService">

  <wsdl:types>
    <xs:schema>
      <xs:import namespace="urn:example:order:service:v1"
                 schemaLocation="order-service-v1.xsd"/>
      <xs:import namespace="urn:example:order:context:v1"
                 schemaLocation="order-context-v1.xsd"/>
    </xs:schema>
  </wsdl:types>

  <wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters"
               element="tns:GetOrderRequest"/>
  </wsdl:message>

  <wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters"
               element="tns:GetOrderResponse"/>
  </wsdl:message>

  <wsdl:message name="RequestContextHeaderMessage">
    <wsdl:part name="context"
               element="ctx:RequestContext"/>
  </wsdl:message>

  <wsdl:portType name="OrderPortType">
    <wsdl:operation name="GetOrder">
      <wsdl:input message="tns:GetOrderInput"/>
      <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="OrderSoap11Binding"
                type="tns:OrderPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
      <soap:operation
          soapAction="urn:example:order:service:v1/GetOrder"/>
      <wsdl:input>
        <soap:body use="literal"/>
        <soap:header
            message="tns:RequestContextHeaderMessage"
            part="context"
            use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="OrderService">
    <wsdl:port name="OrderSoap11Port"
               binding="tns:OrderSoap11Binding">
      <soap:address
          location="https://soap.example.invalid/ws/orders"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
```

The address `example.invalid` is illustrative only, not a callable endpoint.

Key points to recognize:

1. `wsdl:message` `GetOrderInput` describes the Body request, while `RequestContextHeaderMessage` describes the Header.
2. `soap:body use="literal"` and `soap:header use="literal"` make binding element references explicit.
3. `soap:header` references the `message` and `part` containing global element `ctx:RequestContext`; it does not use Java class names.
4. `@SoapHeader` in the endpoint matches the header by its **XSD QName**, not by the WSDL message name `RequestContextHeaderMessage`.
5. WSDL declarations and `@SoapHeader` do not automatically enable WS-Security, schema validation, or mandatory-header policies.
6. .NET/Java client tools may generate different header representations; verify over real HTTP/SOAP traffic.
7. Both imported XSD files must resolve in CI/client codegen; referenced `schemaLocation` paths must be distributed alongside the WSDL.

If the contract needs to mandate the Header at the application level, WSDL 1.1 `soap:header` alone does not replace runtime rules checking absence/duplicates and policy; publish clear requirements and test them.

## 7. Endpoint Receiving Payload and Header in the Same Method

Example of a Spring-WS endpoint receiving a JAXB request from the Body and a `SoapHeaderElement` from the Header:

```java
package com.example.orders.soap;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public final class OrderEndpoint {
    private static final String BODY_NS =
            "urn:example:order:service:v1";

    private final OrderQueryService queries;
    private final OrderContractMapper mapper;
    private final RequestContextDecoder contextDecoder;
    private final CallerIdentityProvider identities;

    public OrderEndpoint(OrderQueryService queries,
                         OrderContractMapper mapper,
                         RequestContextDecoder contextDecoder,
                         CallerIdentityProvider identities) {
        this.queries = queries;
        this.mapper = mapper;
        this.contextDecoder = contextDecoder;
        this.identities = identities;
    }

    @PayloadRoot(namespace = BODY_NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request,
        @SoapHeader("{urn:example:order:context:v1}RequestContext")
        SoapHeaderElement contextHeader) {

        RequestContextData context =
                contextDecoder.decode(contextHeader);

        AuthenticatedCaller caller =
                identities.requireAuthenticatedCaller();

        OrderSnapshot snapshot = queries.findAuthorized(
                caller, context.tenantCode(), request.getOrderId());

        return mapper.toResponse(snapshot);
    }
}
```

`OrderQueryService`, `OrderContractMapper`, `RequestContextDecoder`, `CallerIdentityProvider`, `AuthenticatedCaller`, and `OrderSnapshot` are hypothetical application components. `GetOrderRequest`/`GetOrderResponse` are JAXB models generated from the Body XSD; actual packages/imports depend on your code generation setup.

**The endpoint's sole job is coordination:**

- The framework routes via `@PayloadRoot` on the Body QName.
- The framework extracts the custom Header via `@SoapHeader`.
- The decoder converts Header XML into a structurally validated context.
- The security boundary supplies the authenticated identity.
- The application service **explicitly verifies caller permissions** on the tenant and order.
- The mapper creates the JAXB response conforming to WSDL/XSD.

Do not open HTTP connections, parse XML with regex, or query databases directly inside the endpoint.

### 7.1. Why Use `RequestContextDecoder`?

`SoapHeaderElement` is a Spring-WS XML object and should not leak into the domain. The decoder encapsulates reading `Source`, JAXB unmarshaling, structural checks, and error handling:

```text
SOAP Header element
       |
       v
RequestContextDecoder (SOAP/XML adapter)
       |
       v
RequestContextData (immutable application data)
       |
       v
Authorization + business use case
```

Consequently, if partners change JAXB packages or upgrade the header XSD to v2, changes stay primarily isolated in the decoder and contract adapter.

## 8. Decoding SoapHeaderElement with JAXB/OXM

With the XSD from section 5.2, XJC typically generates a `RequestContext` type with `@XmlRootElement` and getters `getCorrelationId()`/`getTenantCode()`. The exact generated shape depends on the JAXB generator; some schemas/bindings produce `JAXBElement<T>`.

An adapter reading XML headers can use Spring OXM `Unmarshaller`:

```java
import jakarta.xml.bind.JAXBElement;
import org.springframework.oxm.Unmarshaller;
import org.springframework.ws.soap.SoapHeaderElement;

public final class RequestContextDecoder {
    private final Unmarshaller headerUnmarshaller;

    public RequestContextDecoder(Unmarshaller headerUnmarshaller) {
        this.headerUnmarshaller = headerUnmarshaller;
    }

    public RequestContextData decode(SoapHeaderElement header) {
        if (header == null) {
            throw new InvalidRequestContextException(
                    "Missing RequestContext header");
        }

        Object decoded = headerUnmarshaller.unmarshal(
                header.getSource());

        if (decoded instanceof JAXBElement<?> element) {
            decoded = element.getValue();
        }

        if (!(decoded instanceof RequestContext context)) {
            throw new InvalidRequestContextException(
                    "Unexpected RequestContext XML type");
        }

        String correlationId = context.getCorrelationId();
        String tenantCode = context.getTenantCode();

        if (correlationId == null || correlationId.isBlank()
                || correlationId.length() > 64) {
            throw new InvalidRequestContextException(
                    "Invalid correlation identifier");
        }

        if (tenantCode == null || tenantCode.isBlank()) {
            throw new InvalidRequestContextException(
                    "Missing tenant code");
        }

        return new RequestContextData(
                correlationId.trim(), tenantCode.trim());
    }
}
```

This is illustrative adapter code; `RequestContext` is the generated JAXB type and `InvalidRequestContextException` is an application-defined exception. `RequestContextData` can be a Java record:

```java
public record RequestContextData(
        String correlationId,
        String tenantCode) {}
```

Ensure `RequestContextDecoder` receives the **marshaller for the Header JAXB package**, not mistakenly a context containing only Body classes. Even though `@SoapHeader` selects by QName, unmarshaling inside the decoder should double-check the JAXB type and (where necessary) the root QName to prevent confusion from custom bindings.

**Note:** XSD validators and authorization rules cannot be replaced by `String.trim()`. The snippet above only illustrates minimal checks when converting into application data; real systems need schema validation and length, character, and tenant ID policies per contract.

### 8.1. Configuring OXM Separately for Headers

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderHeaderOxmConfig {

    @Bean("requestContextMarshaller")
    public Jaxb2Marshaller requestContextMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.header.v1");
        return marshaller;
    }
}
```

`Jaxb2Marshaller` implements both `Marshaller` and `Unmarshaller`, so it can be injected into both the decoder and client callbacks. If the application context contains multiple `Marshaller`/`Unmarshaller` beans, use `@Qualifier("requestContextMarshaller")` or explicit wiring to avoid injection ambiguity.

This example uses Jakarta JAXB for modern Spring Framework/Spring-WS; generated classes must use `jakarta.xml.bind.annotation.*`. For older Spring-WS/Java EE stacks based on `javax.xml.bind.*`, choose the matching generator/runtime and never mix the two annotation ecosystems.

### 8.2. When Schema Generation Produces `JAXBElement<RequestContext>`

If the generated class lacks `@XmlRootElement`, `ObjectFactory` may provide a factory method creating `JAXBElement<RequestContext>`. The decoder above already unwraps it; the sender must **marshal the `JAXBElement` root** with the exact QName instead of marshaling the raw class alone.

Never use string prefix replacement or XML string substitution to convert v1↔v2; doing so easily breaks namespaces, data, and XML signatures.

## 9. Required, Optional, or Duplicate Headers

`@SoapHeader` works by **QName**, but the contract must address imperfect inputs. Never assume a header is always present just because sample test requests include it.

| Scenario | Risk | Policy to Define |
| --- | --- | --- |
| `RequestContext` present once, schema-valid | Normal case | Unmarshal, validate, attach to use case context. |
| Header absent | Missing required metadata | Reject with structured error if required; apply default only if published. |
| Same QName appears multiple times | May pick the wrong element or miss conflicting elements | Define cardinality; for singleton headers, reject duplicates. |
| Valid QName but missing/invalid fields | Could slip through if validation is off | XSD/schema validation or decoder checks. |
| Header namespace v2 sent to v1 | Does not match `@SoapHeader` v1 | Reject or handle per explicit version contract. |
| Header with wrong `actor/role` | May be targeted at another node | Respect SOAP targeting rules. |
| `mustUnderstand` yet unhandled | Violates sender requirement | SOAP `MustUnderstand` Fault matching version and node role. |
| Oversized XML or external references in Header | Memory/XXE/DoS risk | Limit size, depth, and harden XML parser. |

### 9.1. Why You Must Not Assume `@SoapHeader` Rejects Duplicates Automatically

The annotation only specifies the header QName. How the framework picks or exposes elements when duplicates exist depends on the resolver/stack, and **receiving a single `SoapHeaderElement` must not be taken as proof that no duplicate Headers exist**.

If the policy mandates a singleton, count matching header elements in an interceptor or an adapter inspecting the full `SoapHeader`; explicitly test duplicate cases to avoid "header confusion". Depending on the API, access the request `SoapMessage` via `MessageContext`, iterate `SoapHeader.examineAllHeaderElements()`, and compare exact QNames.

### 9.2. Optional Headers: Do Not Depend on Missing-Parameter Behavior

If an optional header is required by design, verify how your Spring-WS resolver handles a missing header rather than guessing it always passes `null`. For flexible header inspection, explicitly read `SoapMessage` from `MessageContext` at the boundary:

```java
public void inspectRequestHeader(MessageContext messageContext) {
    SoapMessage message =
            (SoapMessage) messageContext.getRequest();
    SoapHeader header = message.getSoapHeader();

    java.util.Iterator<SoapHeaderElement> blocks =
            header.examineAllHeaderElements();

    while (blocks.hasNext()) {
        SoapHeaderElement block = blocks.next();
        // Process only QNames permitted by the contract.
        // Detect missing/duplicate/mustUnderstand as needed.
    }
}
```

This is an illustrative method inside a SOAP adapter/interceptor, not a complete endpoint; add the appropriate Spring-WS imports. If using a different SOAP message factory library, check its API/behavior. For straightforward required headers, `@SoapHeader` remains the more readable choice.

### 9.3. Where Should Headers Be Validated?

- **SOAP interceptor/adapter**: presence, QName, duplicates, mustUnderstand/actor/role, and schema.
- **Decoder**: converting XML to Java context and verifying basic data shape.
- **Security interceptor**: signatures, tokens, timestamps, certificates, and authenticity.
- **Application service**: whether the caller is authorized for the requested tenant and order ID.

Avoid cramming all these checks into controller-like endpoints when multiple operations share the same header contract.

## 10. Client Sending SOAP Headers with WebServiceTemplate

On the client side, create the `RequestContext` JAXB object from the generated Header XSD and marshal it into the **SOAP Header**, while marshaling `GetOrderRequest` into the **SOAP Body**.

`WebServiceTemplate.marshalSendAndReceive(...)` supports a `WebServiceMessageCallback` to add Headers and set SOAPAction after the framework constructs the request message.

```java
import org.springframework.oxm.Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class OrderSoapClient {
    private final WebServiceTemplate template;
    private final Marshaller headerMarshaller;

    public OrderSoapClient(WebServiceTemplate template,
                           Marshaller headerMarshaller) {
        this.template = template;
        this.headerMarshaller = headerMarshaller;
    }

    public Object getOrder(GetOrderRequest request,
                           RequestContext context) {

        return template.marshalSendAndReceive(
            "https://soap.example.invalid/ws/orders",
            request,
            message -> {
                SoapMessage soap = (SoapMessage) message;
                soap.setSoapAction(
                    "urn:example:order:service:v1/GetOrder");

                // Header XML is separate from the Body marshaled by template.
                headerMarshaller.marshal(
                    context,
                    soap.getSoapHeader().getResult());
            }
        );
    }
}
```

This is a guided integration snippet, not a full runnable client: `template` must have the **Body** marshaller/unmarshaller, message factory, transport, timeouts, and Fault handling configured. `RequestContext` is the JAXB root class generated from the header XSD; if JAXB uses `JAXBElement`, the caller must wrap it in `JAXBElement` before calling `marshal`. The URI `example.invalid` is a placeholder.

### 10.1. Why Marshal into `SoapHeader.getResult()`?

- The template has already marshaled `request` into the Body payload.
- The callback operates on `WebServiceMessage` to append the Header.
- `SoapHeader.getResult()` targets XML output in the Header region, marshaling a **global root header element** with the proper QName.
- If you first create a `SoapHeaderElement` externally and then marshal the **entire root** into that element's result, you risk producing **double-nested headers** depending on the API. Use one clear strategy and inspect the serialized outbound XML.

The output must contain exactly **one** `ctx:RequestContext` directly under `soapenv:Header`, not:

```xml
<!-- Invalid structure caused by double-nesting the root: -->
<soapenv:Header xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <ctx:RequestContext xmlns:ctx="urn:example:order:context:v1">
    <ctx:RequestContext>
      ...
    </ctx:RequestContext>
  </ctx:RequestContext>
</soapenv:Header>
```

### 10.2. SOAPAction Is Not a SOAP Header

Inside the callback:

```java
soap.setSoapAction(
    "urn:example:order:service:v1/GetOrder");
```

`SOAPAction` in the SOAP 1.1 example is binding/action metadata transported over HTTP by the stack, not a `<SOAPAction>` element stuffed into `soapenv:Header`. It must match the WSDL. In SOAP 1.2, media types and Action semantics differ; do not copy SOAP 1.1 behavior blindly.

### 10.3. SOAP Headers in the Response

If the WSDL publishes a response Header, it can be read via a response callback or client message-handling layer; `marshalSendAndReceive` returning the JAXB Body object does not mean custom SOAP response Headers are automatically mapped into business DTOs. Design client APIs to return accompanying context/metadata if callers need it.

## 11. `mustUnderstand`: Headers Are Not Merely Optional Metadata

SOAP lets the sender mark a header block as **mandatory to understand/process** by the targeted node. In SOAP 1.1:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:order:context:v1">
  <soapenv:Header>
    <ctx:RequestContext soapenv:mustUnderstand="1">
      <ctx:CorrelationId>CORR-1042</ctx:CorrelationId>
      <ctx:TenantCode>TENANT-A</ctx:TenantCode>
    </ctx:RequestContext>
  </soapenv:Header>
  <soapenv:Body>
    <!-- Contract-compliant payload -->
  </soapenv:Body>
</soapenv:Envelope>
```

`mustUnderstand="1"` indicates that the targeted SOAP node must understand and process the header per protocol rules, or emit an appropriate Fault (if that node is responsible for processing that header). It does not mean "authentication succeeded" or "privileged header".

In SOAP 1.2, `mustUnderstand` syntax/values, role/relay mechanics, and Fault shape differ. Do not assume every header block sent is processed directly by the ultimate endpoint: some may target intermediaries.

### 11.1. Header Targeting: `actor` and `role`

- SOAP 1.1 uses the `actor` attribute to indicate the node responsible for processing the header.
- SOAP 1.2 uses `role` and adds the `relay` concept.
- A header not targeted at the current node does not necessarily have to be processed as mandatory by that node.
- Setting `mustUnderstand` does not automatically mean the runtime truly "understands" the header; test with your configured message factory, interceptors, and receiver.

In Spring-WS, `SoapHeaderElement` lets you inspect/set certain SOAP attributes of a header block (depending on API/version). If a custom Header requires `mustUnderstand`, the sender must set the right attribute value and the receiver must have corresponding handling/policy. **Injecting a parameter with `@SoapHeader` alone does not mean all mustUnderstand rules are enforced.**

### 11.2. When Is `mustUnderstand` Unnecessary?

For an optional correlation ID used for tracing, a non-critical header can be ignored without affecting business logic. However, if a Header dictates tenant routing or mandatory security policy, document that constraint clearly in WSDL/policy and test rejecting incompatible messages.

Never use `mustUnderstand` as a substitute for schema validation, WS-Security signature validation, or authorization.

## 12. SOAP Headers Differ from WS-Security Headers

A SOAP message can carry both a custom context Header and the standard `wsse:Security` Header:

```xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:order:context:v1"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">

  <ctx:RequestContext>
    <ctx:CorrelationId>CORR-1042</ctx:CorrelationId>
    <ctx:TenantCode>TENANT-A</ctx:TenantCode>
  </ctx:RequestContext>

  <wsse:Security>
    <!-- Token/signature/encryption per agreed policy -->
  </wsse:Security>
</soapenv:Header>
```

This is a structural outline of the Header; a real WS-Security header needs complete token, signature, timestamp, and key reference structures per profile and must not be hand-crafted from minimal snippets.

**Do not use `@SoapHeader` to verify XML Signatures yourself by reading `wsse:Security` as a string.** Use a dedicated security stack and compatible interceptor (e.g., WSS4J integrated in Spring-WS configuration), checking cryptographic signatures, replay/timestamps, certificate trust, and which references are actually signed.

### 12.1. TenantCode Is Client-Declared Data

Suppose user A is authorized only for `TENANT-A` but sends the Header:

```xml
<ctx:TenantCode>TENANT-B</ctx:TenantCode>
```

If the endpoint simply reads the field and queries the repository for tenant B, the system faces **cross-tenant data exposure**.

Correct flow:

1. The transport/security boundary authenticates the caller (TLS/mTLS, tokens, or WS-Security per policy).
2. Caller identity is placed into a trusted security/application context.
3. The decoder reads `TenantCode` as a **requested tenant selection**, never as a permission.
4. Application authorization checks whether the caller has access to the requested tenant and specific resource.
5. Only when authorized does it query/return data.

Setting `mustUnderstand` does not perform step 4 automatically; even a validly signed Header does not prove the caller is allowed to access every tenant.

### 12.2. Do Signatures Protect Custom Headers?

A WS-Security policy might require signing the SOAP Body without signing `RequestContext`, or require signing both. If `TenantCode` affects permissions or routing, specify **which elements are signed and verified** per policy and threat model so intermediaries cannot tamper with the header.

Do not unnecessarily parse and re-serialize signed SOAP messages; XML canonicalization, signature references, and processing order can break signatures or create element-confusion risks.

### 12.3. XML Parsers Must Also Be Hardened

Configure JAXB/XML parsers/schema loaders to disable external entities, unneeded DTD/entity expansion, enforce XML depth/size limits, and control external imports. A valid WS-Security signature does not replace XML parser hardening or input validation.

## 13. Propagating Correlation ID and Application Context

### 13.1. What Is a Correlation ID Used For?

A correlation ID can be recorded in:

- Logs of the SOAP client, reverse proxy, Spring-WS endpoint, and downstream adapters.
- Trace context when the application integrates a tracing framework.
- Audit events for a business command.
- SOAP Fault details if allowed by the contract and non-sensitive.

When receiving a request:

1. Check that the correlation ID has a valid format/length.
2. If absent and the contract permits, generate an internal ID using the application's standard mechanism.
3. Never use a correlation ID as an authentication token, secret, or idempotency key unless explicitly governed by business rules.
4. When logging/instrumenting, never use it as a high-cardinality metric label that inflates cost.
5. If echoed in responses, publish the header/Body contract explicitly rather than adding it unexpectedly.

### 13.2. Do Not Rely on ThreadLocal as the Sole Context Source

An application may attach MDC or a security context to the request thread. However, if the endpoint invokes `@Async`, `CompletableFuture`, broker workers, or reactive processing, **ThreadLocal does not automatically propagate across all threads or processes**.

Clearer approach:

```java
public record RequestExecutionContext(
        String correlationId,
        String authenticatedCallerId,
        String authorizedTenantId) {}

public interface OrderQueryService {
    OrderSnapshot findOrder(
        RequestExecutionContext context,
        String orderId);
}
```

The endpoint builds `RequestExecutionContext` from the **validated correlation ID**, **authenticated caller**, and **authorized tenant**, passing it explicitly as needed. The domain still knows nothing about `SoapHeaderElement` or XML namespaces.

Never pass raw SOAP Headers down into the domain or serialize an object containing certificates/private keys onto a queue just to preserve context.

### 13.3. A Correlation ID Is Not a Trace ID by Default

Distributed tracing standards define trace/span IDs with specific rules and formats. A custom `CorrelationId` can be linked to tracing by design, but do not assume they are equivalent or let senders dictate arbitrary trace metadata unchecked.

## 14. Versioned Headers and Multi-Platform Interoperability

A SOAP Header is a **public contract** if clients are required to send it.

Example v1:

```text
{urn:example:order:context:v1}RequestContext
```

When adding mandatory attributes or changing the semantics of `TenantCode`, you may need to release v2:

```text
{urn:example:order:context:v2}RequestContext
```

With `@SoapHeader`, the QName in the annotation is **exact**; if a caller sends v2 while the endpoint selects v1, code cannot rely on prefix ordering to convert automatically.

### 14.1. Two Organizational Approaches

- **Versioned headers**: separate v1/v2 endpoints or QName-specific interceptors/decoders with corresponding WSDLs/bindings.
- **Stable shared header**: one context header keeping core fields unchanged across multiple Body versions, requiring strict backward-compatibility governance when extended.

You do not necessarily have to bump the Header namespace every time the Body version increases. Decide based on the semantics and independent lifecycle of the Header contract.

### 14.2. Changes That Must Be Tested

| Header Change | Risk |
| --- | --- |
| Changing root Header QName | `@SoapHeader` v1 stops matching. |
| Adding a required field | Older clients omit it; newer servers may reject. |
| Adding an optional field | Older JAXB/validators may reject newer headers/responses. |
| Changing `xs:sequence` order | Previously valid XML becomes XSD-invalid. |
| Switching SOAP 1.1 to SOAP 1.2 | SOAP Envelope and mustUnderstand/role semantics differ. |
| Marking mustUnderstand mandatory | Clients/intermediaries not understanding the Header may Fault. |
| Changing WS-Security signing scope | Header may lack policy protection or break signature verification. |

### 14.3. Testing Java/JAXB, .NET, and Other SOAP Stacks

- All target toolchains must be able to read the same WSDL, especially `soap:header` and `wsdl:part`.
- JAXB may generate `JAXBElement<T>`; .NET may generate header properties/classes or different proxy configurations.
- Headers do not live in the Body: inspect the actual XML on the wire rather than asserting client objects alone.
- Prefixes may vary, but QNames must match.
- Test how receivers handle `mustUnderstand`, duplicate headers, v1/v2 namespaces, and SOAPAction per contract.
- If WS-Security is used, test with **actually signed messages** from cross-platform clients.

## 15. SOAP Faults and Header Error Handling

Certain situations require a Fault or rejection per policy:

| Scenario | Classification | Required Behavior |
| --- | --- | --- |
| `RequestContext` missing when contract requires it | Contract/validation error | Do not invoke business logic; return error per WSDL/SOAP policy. |
| Wrong root Header QName | Header mapping/contract error | Do not treat as a valid Header; log metadata safely. |
| Duplicate Header QName | Header ambiguity | Reject singleton duplicates if policy mandates. |
| Targeted `mustUnderstand` cannot be processed | SOAP protocol error | MustUnderstand Fault matching SOAP version. |
| Schema-invalid XML | Schema validation error | Block before business use case when configured. |
| Invalid token/signature/certificate | Security error | Reject without leaking secret details. |
| Caller unauthorized for `TenantCode` | Authorization/business security | Deny access to tenant data; return public error code per policy. |
| Database timeout after Header is read | Application/infrastructure error | Distinguish Fault from timeouts producing no SOAP response. |

### 15.1. Illustrative SOAP 1.1 Fault for Un-Understood Header

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:MustUnderstand</faultcode>
      <faultstring>Required SOAP header was not understood</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
```

This illustrates a **SOAP 1.1 Fault structure**. It does not mean every missing header must emit `MustUnderstand`: a missing custom Header per contract can be a validation/Client Fault, whereas `MustUnderstand` applies when a header *was sent*, targeted the node, was marked mandatory, and was not understood/processed.

SOAP 1.2 has a different Fault format. Spring-WS provides endpoint exception resolvers and security interceptors, but mapping exceptions to WSDL-compliant fault codes/reasons/details must be configured and tested; never throw an internal Java exception and assume the exact XML detail appears automatically.

### 15.2. Do Not Promise Reading Headers Means Handling All Faults

`@SoapHeader` supplies a selected header object; it does not register all fault mappings or control HTTP status codes. Fault logic belongs to message protocol/exception resolution; HTTP timeouts, TLS handshake failures, or proxy rejections may yield no SOAP Fault for the client to parse.

### 15.3. When a Header Fails Post-Authentication Checks

If `TenantCode` is rejected because the caller lacks permission, avoid revealing "this tenant exists/does not exist" or unnecessary authorization details in the Fault. Return a generic public error code, a correlation ID, and log details internally in a protected store.

## 16. How to Test @SoapHeader

A solid test suite covers at least three layers: **decoder**, **Spring-WS endpoint mapping**, and **HTTP/SOAP interoperability**.

### 16.1. Unit Testing the Decoder

Use a stubbed `SoapHeaderElement` whose `Source` contains valid and invalid `RequestContext` XML, then assert:

- `CorrelationId` and `TenantCode` map accurately.
- When JAXB returns `JAXBElement<T>`, the decoder unwraps it properly.
- Unexpected root types are rejected.
- Blank/oversized fields are rejected per policy.
- Full XML or credentials do not leak in error messages.

For decoders built on Spring OXM, write integration tests with a real `Jaxb2Marshaller` and real XSD to verify QNames, schema validation, and JAXB annotations.

### 16.2. Endpoint Tests with Real SOAP Headers

Boot the Spring-WS application context, send SOAP XML containing both Header and Body, and verify:

1. Requests route via the Body's `@PayloadRoot`.
2. `@SoapHeader` receives the **exact** `RequestContext` QName.
3. The decoder converts the Header into context and invokes the application service exactly once.
4. Absent/duplicate/wrong-namespace Headers are not silently ignored when the contract requires them.
5. Identity/tenant authorization runs prior to data queries.
6. Response Bodies remain XSD-compliant even when XML prefixes vary.
7. WS-Security interceptors reject invalid signatures/timestamps/tokens per policy.

Spring-WS provides test utilities such as `MockWebServiceClient` to test endpoints at the application context level, but **never assume a payload-only matcher automatically validates SOAP Headers**. Create request messages with Headers via the corresponding test API or run HTTP/transport integration tests to inspect the complete Envelope.

### 16.3. Testing SOAP Client Headers

For `WebServiceTemplate` client callbacks:

- Mock or capture the outbound SOAP message after the callback runs.
- Verify exactly one `ctx:RequestContext` sits directly inside `Header`.
- Verify the Body still holds only `ord:GetOrderRequest`, unmixed with Header content.
- Check SOAPAction and Content-Type/Envelope version match the WSDL.
- Verify the Header QName remains valid when prefixes change.
- If the contract requires `mustUnderstand`, confirm it uses the SOAP version-appropriate attribute and is accepted by the receiver.
- If signed, verify protected Header elements are signed per policy and unaltered by middleware after signing.

### 16.4. Boundary Test Matrix

| Case | Expected Outcome |
| --- | --- |
| Valid Header QName, valid payload QName | Endpoint receives both parameters properly. |
| Header prefix changed, namespace preserved | `@SoapHeader` still matches. |
| Un-namespaced Header | Not mistaken for valid context. |
| Header v1 sent to endpoint requiring v2 | Version/error behavior matches contract. |
| Missing required Header | Blocked before use case per published policy. |
| Duplicate Header QName | Rejected if contract mandates singleton. |
| `CorrelationId` exceeds max length | Blocked by validation/decoder. |
| Unauthorized `TenantCode` | Does not read another tenant's data. |
| Unsatisfied SOAP mustUnderstand | Fault matches SOAP version/targeting rules. |
| Invalid WS-Security signature | Rejected by security interceptor. |
| HTTP/TLS failure | Client distinguishes transport errors from SOAP Faults. |
| Java/JAXB and .NET sending against same WSDL | XML Headers/Body interoperate cleanly. |

### 16.5. Do Not Test Only In-Memory Objects

A JAXB object with `TenantCode="TENANT-A"` does not prove the client emits the right XML QName, namespace, or `Header` placement. Interoperability proof comes from **real SOAP messages marshaled, transmitted, verified, and processed** against the corresponding WSDL/XSD/policy.

## 17. Choosing @SoapHeader vs an Interceptor?

The two mechanisms serve different goals:

| Scenario | Consider Using |
| --- | --- |
| A single endpoint needs one custom Header with a clear QName | `@SoapHeader` + `SoapHeaderElement`, readable and close to handler logic. |
| Multiple endpoints share a correlation ID | An interceptor/adapter builds shared context; endpoints accept only needed application data. |
| Checking duplicate Headers and global cardinality rules | An interceptor or boundary validator inspecting the entire SOAP Header. |
| WS-Security signatures/tokens/timestamps | Standard security interceptor/stack; never parse signatures manually in endpoints. |
| Authorization by tenant and order | Application/security service after identity authentication. |
| HTTP Authorization, TLS certificate identity | Transport/security boundary, not `@SoapHeader`. |
| Complex optional Headers | Custom resolver/adapter or explicit `MessageContext` inspection. |

**Not every endpoint needs to parse every Header itself.** If multiple operations share a context contract, moving shared parsing/validation into an adapter prevents duplication and ensures consistent security checks.

At the same time, never write an interceptor that persists business data or runs transactions just because it can inspect requests earlier than the endpoint.

## 18. Performance, Logging, and Context Lifecycle

### 18.1. Reusing JAXB/OXM Configuration

Creating a JAXB context per request adds unnecessary overhead. Reuse a `Jaxb2Marshaller` bean. Never retain `SoapHeaderElement`/`WebServiceMessage` beyond the request lifecycle or pass those raw objects into background threads; they are tied to message processing.

When a header contains large data, building an in-memory DOM every time can increase GC/memory pressure. Measure before optimizing, enforce message size limits, and keep XML parser configurations hardened.

### 18.2. Safe Logging

An appropriate log entry may contain:

```text
operation=GetOrder
contractVersion=v1
correlationId=CORR-1042
result=SUCCESS
durationMs=84
```

Avoid logging by default:

- The entire SOAP Header if it carries WS-Security tokens or signatures.
- The full SOAP Body containing personal/financial data.
- Private keys, certificate secrets, or passwords.
- Specified tenant values if policy restricts exposing customer identifiers.

For metrics, never use correlation IDs as labels because of high cardinality; use operation, contract version, and stable error codes.

### 18.3. Async and Message Brokers

If an endpoint dispatches a task to a queue, do not assume MDC/SecurityContext ThreadLocals transfer automatically to workers. Pass only explicitly selected, validated, and business-necessary context fields; the worker must re-establish trust boundaries per design. Never forward raw tokens/certificates from SOAP Headers into queues unless strictly required and governed by protection policies.

## 19. Common Anti-Patterns

### 19.1. Treating a SOAP Header as "Logged-In User"

`<ctx:TenantCode>TENANT-A</ctx:TenantCode>` is just client-sent XML. Using it directly for authorization allows callers to swap in another tenant.

**Fix:** authenticate the caller via a verified policy and check permissions against the requested tenant inside the application service.

### 19.2. Finding Headers by Prefix

A regex `<ctx:RequestContext>` breaks whenever a client switches prefixes or uses a default namespace.

**Fix:** `@SoapHeader` with an expanded QName or a namespace-aware parser.

### 19.3. Putting RequestContext into the Body Just for JAXB Convenience

If the Header is part of the SOAP contract, moving it into the Body breaks the WSDL and cross-platform clients.

**Fix:** keep it in the Header section, using `SoapHeaderElement` and a dedicated JAXB decoder.

### 19.4. Assuming JAXB Automatically Maps Every SOAP Header

`@RequestPayload` only binds the Body; a `Jaxb2Marshaller` bean does not automatically unmarshal custom headers into arbitrary DTO parameters.

**Fix:** use `@SoapHeader` and decode via `getSource()`, or implement a custom argument resolver if explicitly required.

### 19.5. Creating a Header Element and Also Marshaling the Root Inside It

This can produce double-nested `RequestContext` XML elements.

**Fix:** marshal the root directly into `SoapHeader.getResult()`, or create the element via API and write only its **inner content** consistently; verify the real outbound XML.

### 19.6. Using `mustUnderstand` Instead of Authorization

A header being "understood" under the SOAP protocol does not guarantee honesty or tenant access rights.

**Fix:** separate protocol processing, signature validation, and authorization.

### 19.7. Reading Headers in Ways That Break Signatures

Middleware that re-parses/re-serializes signed messages without respecting canonicalization/references can invalidate XML signatures or create security ambiguity.

**Fix:** let the WS-Security stack handle validation per profile; avoid modifying signed parts and test end-to-end.

### 19.8. Omitting Headers from the WSDL

Internal Java clients work because they inject the Header manually, while partners generating proxies from the WSDL have no idea what to send.

**Fix:** document custom Headers in XSD/WSDL bindings and contract guides, and run codegen plus interoperability tests.

## 20. Hands-On Exercises

### Exercise 1 — Selecting SOAP Headers by Exact QName

Use two SOAP requests: one with prefix `ctx` and one with prefix `x`, both sharing namespace `urn:example:order:context:v1`. Build an `@SoapHeader` handler and prove both select the same header block. Test an un-namespaced Header and observe the error behavior.

### Exercise 2 — JAXB Decoding Headers

Generate the `RequestContext` JAXB class from the XSD in section 5.2. Implement `RequestContextDecoder` using Spring OXM `Unmarshaller`, testing direct JAXB objects, `JAXBElement`, blank correlation IDs, and mismatched types. Capture real XML to verify QNames.

### Exercise 3 — Producing Outbound Headers

Use `WebServiceTemplate.marshalSendAndReceive` to send `GetOrderRequest` and attach `RequestContext` in the callback. Confirm the outbound SOAP Envelope has Body and Header in proper order/namespaces without double-nested `RequestContext` elements.

### Exercise 4 — Missing, Duplicate, and mustUnderstand Headers

Write integration tests sending an absent Header, two Headers with the same QName, and an unhandled `soapenv:mustUnderstand="1"` Header per config. Analyze which cases must be rejected, which may be ignored, and whether Fault codes belong to SOAP 1.1 or SOAP 1.2.

### Exercise 5 — Tenant Spoofing

An authenticated caller is authorized only for `TENANT-A`. Send `RequestContext` with `TenantCode=TENANT-B`. Design an authorization check that distrusts client Headers and prove the application does not query tenant B data even when the XML is valid.

### Exercise 6 — Interoperability

Generate a Java/JAXB client and a .NET or other SOAP stack client from the WSDL in section 6. Check operations, `soap:header`, QNames, SOAPAction, timezone handling if context expands, mustUnderstand, and WS-Security policies. Evaluate what to do when a client does not generate a Header property as expected: adjust proxy configuration or send callback XML per contract?

## 21. Pre-Release Checklist

- [ ] SOAP Header and Body have clear XSD namespaces/QNames independent of prefixes.
- [ ] `@PayloadRoot` matches the right Body operation; `@SoapHeader` matches the right Header QName.
- [ ] Handler parameters use `SoapHeaderElement`/adapter-supported types without assuming arbitrary auto-mapping.
- [ ] Decoder converts Header XML to application data without leaking SOAP types into the domain.
- [ ] JAXB classes/`Jaxb2Marshaller` match the actual Jakarta or `javax` stack version.
- [ ] WSDL 1.1 defines matching `soap:header` and `wsdl:message/part`; XSD imports resolve cleanly.
- [ ] Client callbacks insert Headers properly, without double-nested roots or putting SOAPAction into a custom SOAP element.
- [ ] Clear policies exist for required/optional, singleton/duplicate, and absent/invalid Headers.
- [ ] `mustUnderstand`, actor/role, and SOAP 1.1/1.2 are tested against a real stack.
- [ ] Tenant identity/authorization is never derived solely from an unauthenticated Header string.
- [ ] WS-Security signatures, timestamps, certificate trust, and XML parser hardening are configured if policy requires them.
- [ ] Correlation ID length/format is constrained and not conflated with secrets or idempotency keys unless published.
- [ ] SOAP Faults and transport errors are distinguished; no security internals leak.
- [ ] Tests cover Header QNames, wrong namespaces, missing/duplicate cases, v1/v2 SOAP Headers, and outbound Envelopes.
- [ ] Client interoperability tests run with Java/JAXB and partner platforms.
- [ ] Logging/tracing avoids storing full sensitive payloads or using correlation IDs as metric labels.

## 22. Summary

**`@SoapHeader` in Spring Web Services maps a custom SOAP Header element identified by QName to a handler parameter**, typically `SoapHeaderElement`. An endpoint can simultaneously receive a JAXB Body via `@RequestPayload` and a Header via `@SoapHeader`, then use OXM/JAXB to transform Header XML into a structurally validated Java context.

The core principle is **respecting boundaries**: SOAP Headers differ from HTTP Headers and SOAP Bodies; client-declared Headers differ from authenticated identities/permissions; `mustUnderstand` differs from authorization; JAXB parsing differs from WS-Security validation. By publishing Headers in XSD/WSDL, checking namespaces and cardinality, enforcing certificate/signature policies, keeping application context decoupled from the SOAP runtime, and testing with real messages from diverse clients, Spring-WS services integrate reliably and remain maintainable in enterprise environments.
