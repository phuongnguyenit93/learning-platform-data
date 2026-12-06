# WSDL 1.1: types, message, portType, binding, and service

## Learning Objectives

By the end of this lesson in the **Reading and Publishing WSDL** chapter, you will be able to:

1. Explain what WSDL 1.1 is used for in **contract-first** SOAP services, and distinguish the WSDL contract from the XML data sent at runtime.
2. Accurately read the five core components: `types`, `message`, `portType`, `binding`, and `service`.
3. Trace an operation from the endpoint address to the SOAP binding, operation, message, and XSD; distinguish **QName** from display names.
4. Write and read a **document/literal** WSDL 1.1 containing request, response, SOAP Fault, and published address.
5. Distinguish `document`/`rpc`, `literal`/`encoded`, and the **document/literal bare** vs. **document/literal wrapped** conventions.
6. Understand how **Spring Web Services (Spring-WS)** publishes a WSDL from an XSD or uses a static WSDL, maps payloads to endpoints, and maps XML via JAXB.
7. Verify WSDL compatibility with SOAP clients, SOAP versions, endpoint URLs, namespaces, schemas, SOAP Faults, and security requirements.

## 1. What Is WSDL and Why Does It Matter for Contract-First SOAP?

**WSDL (Web Services Description Language)** is an XML document that describes the message-exchange interface of a web service. With **WSDL 1.1**, a client can read what operations a service provides, what XML data is exchanged, what SOAP protocol/binding is used, and what network address exposes the service.

In the `SPRING_WEB_SERVICES` module, we build SOAP services using a **contract-first** approach: defining data structures with XSD, describing the interface with WSDL, mapping XML with Java via JAXB, and then implementing the Spring-WS endpoint and SOAP client. Designing the contract first helps enterprise systems agree on data without depending on how each side writes its Java classes.

An important point is that WSDL 1.1 is **not a SOAP message**. It is a **contract description**; the runtime message is what contains `soap:Envelope`, `soap:Header`, `soap:Body`, and the business elements.

In short:

- **XSD**: What shape and types does valid XML data have?
- **WSDL 1.1**: What operations does the service have, what message types are exchanged, what binding/protocol is used, and where is it accessed?
- **Spring-WS runtime**: Receives the SOAP message, processes headers/security/validation, selects the endpoint, and returns a response or SOAP Fault.
- **JAXB**: Maps between Java objects and schema-compliant XML elements.

WSDL is widely used in SOAP integrations; in practice, many systems still use WSDL **1.1**. Note that **WSDL 1.1 and WSDL 2.0 have different terminology models**: WSDL 2.0 uses the `interface` concept, whereas this lesson uses `portType` from **WSDL 1.1**.

## 2. The Big Picture: Five Components of WSDL 1.1

WSDL 1.1 has the root element `wsdl:definitions` (namespace `http://schemas.xmlsoap.org/wsdl/`). Its key child components are:

| Component | Question Answered | Function |
| --- | --- | --- |
| **`types`** | What shape does the XML data have? | Contains or references data type schemas, most commonly XSD defining elements, types, and constraints. |
| **`message`** | What logical message does an operation send/receive? | Defines a message consisting of one or more `part`s, each referencing a defined element/type. |
| **`portType`** | What logical operations does the service expose? | Abstract interface: `operation` and its `input`/`output`/`fault`. |
| **`binding`** | Over what protocol and in what format is the logical interface transmitted? | Associates `portType` with a SOAP binding, style, transport, SOAPAction, and how body/fault are serialized. |
| **`service`** | Where does the client connect? | Groups one or more `port`s, each pointing to a binding and an endpoint address. |

**Reference model when reading a WSDL:**

```mermaid
flowchart LR
    T["types: XML Schema elements"] --> M["message: input/output/fault parts"]
    M --> P["portType: abstract operations"]
    P --> B["binding: SOAP + serialization"]
    B --> S["service: port + endpoint address"]
```

The arrows represent **semantic dependency relationships**, whereas in actual XML `message` points back to XSD elements, `operation` references messages, `binding` references `portType`, and `service/port` references `binding`. When inspecting a specific endpoint, readers typically trace in the **reverse direction**:

```text
service/port (URL)
   └─ binding (SOAP 1.1 or 1.2, document/rpc, literal/encoded)
      └─ portType (GetOrder operation)
         ├─ input → message → part → element in types
         ├─ output → message → part → element in types
         └─ fault → message → part → element in types
```

WSDL does not contain all operational conditions. Requirements such as maximum request size, concurrent connections, TLS/mTLS, certificates, WS-SecurityPolicy, rate limits, or replay handling may require separate policy documents and configurations supported by both sides.

## 3. Namespaces and QNames: Core Reading Principle Across WSDL

WSDL uses multiple XML namespaces simultaneously. If you only look at the name after the colon and ignore the namespace URI, you may misinterpret a reference.

For example:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:wsdl"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:wsdl">
    <!-- Contract components -->
</wsdl:definitions>
```

Each namespace serves a distinct role:

- `wsdl`: **WSDL 1.1** structural elements such as `definitions`, `types`, `message`, `portType`, `binding`, `service`.
- `soap`: **WSDL SOAP 1.1 binding extension** elements such as `soap:binding`, `soap:operation`, `soap:body`, `soap:address`. **Not** the Envelope namespace of a SOAP 1.1 message.
- `xs`: XML Schema used to define `xs:element`, `xs:complexType`, `xs:string`, etc.
- `tns`: Conventional prefix for the **WSDL target namespace**, here `urn:example:orders:wsdl`.
- `ord`: Namespace of **business elements in the XSD**, here `urn:example:orders:v1`.

These two URIs differ in meaning:

```text
WSDL SOAP 1.1 binding extension:
http://schemas.xmlsoap.org/wsdl/soap/

SOAP 1.1 Envelope when sending requests:
http://schemas.xmlsoap.org/soap/envelope/
```

A QName is understood as the pair **{namespace URI} + local name**. For instance, `tns:GetOrderPortType` references a `portType` in the WSDL namespace; `ord:GetOrderRequest` references a business XML element in the XSD namespace.

Different prefixes than `tns` or `ord` can be used as long as the corresponding URI declarations match. Conversely, the same name `GetOrderRequest` in a different namespace is a **different** element.

## 4. Complete WSDL 1.1 Example: Order Lookup Service

We build a contract for the **GetOrder** operation:

- Request: an `orderId` of type `xs:long`.
- Response: `orderId`, `status`, and `total`.
- Declared business error: `OrderNotFound` with a code and message.
- SOAP binding: **SOAP 1.1**, **document/literal** over HTTP.
- Illustrative address: `https://api.example.com/ws/orders`.

This is a complete example for learning how to trace WSDL components. The namespaces and `example.com` address are illustrative.

### 4.1. Full `orders.wsdl` File

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    name="OrderService"
    targetNamespace="urn:example:orders:wsdl"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:wsdl"
    xmlns:ord="urn:example:orders:v1">

    <!-- 1. types: XML data schema -->
    <wsdl:types>
        <xs:schema
            targetNamespace="urn:example:orders:v1"
            elementFormDefault="qualified">

            <xs:element name="GetOrderRequest">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:long"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>

            <xs:element name="GetOrderResponse">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="orderId" type="xs:long"/>
                        <xs:element name="status" type="xs:string"/>
                        <xs:element name="total" type="xs:decimal"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>

            <xs:element name="OrderNotFoundFault">
                <xs:complexType>
                    <xs:sequence>
                        <xs:element name="code" type="xs:string"/>
                        <xs:element name="message" type="xs:string"/>
                    </xs:sequence>
                </xs:complexType>
            </xs:element>

        </xs:schema>
    </wsdl:types>

    <!-- 2. message: XML element of each logical message -->
    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
    </wsdl:message>

    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
    </wsdl:message>

    <wsdl:message name="OrderNotFoundMessage">
        <wsdl:part name="fault" element="ord:OrderNotFoundFault"/>
    </wsdl:message>

    <!-- 3. portType: abstract interface and operations -->
    <wsdl:portType name="GetOrderPortType">
        <wsdl:operation name="GetOrder">
            <wsdl:input message="tns:GetOrderInput"/>
            <wsdl:output message="tns:GetOrderOutput"/>
            <wsdl:fault
                name="OrderNotFound"
                message="tns:OrderNotFoundMessage"/>
        </wsdl:operation>
    </wsdl:portType>

    <!-- 4. binding: interface implementation over SOAP 1.1/HTTP -->
    <wsdl:binding
        name="GetOrderSoapBinding"
        type="tns:GetOrderPortType">

        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="GetOrder">
            <soap:operation soapAction="urn:example:orders:v1/GetOrder"/>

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
    </wsdl:binding>

    <!-- 5. service: port and access address for the service -->
    <wsdl:service name="GetOrderService">
        <wsdl:port
            name="GetOrderPort"
            binding="tns:GetOrderSoapBinding">
            <soap:address
                location="https://api.example.com/ws/orders"/>
        </wsdl:port>
    </wsdl:service>

</wsdl:definitions>
```

### 4.2. Reading the Example in Dependency Order

| Location in WSDL | Value | Meaning |
| --- | --- | --- |
| `wsdl:types/xs:schema` | `urn:example:orders:v1` | Namespace of the business data. |
| `xs:element` | `GetOrderRequest` | Root element of the request payload. |
| `wsdl:message` | `GetOrderInput` | Logical message with part `parameters` pointing to `ord:GetOrderRequest`. |
| `wsdl:portType` | `GetOrderPortType` | Has operation `GetOrder` along with input, output, and fault. |
| `wsdl:binding` | `GetOrderSoapBinding` | Uses interface `tns:GetOrderPortType` and SOAP 1.1 document/literal. |
| `soap:operation` | `soapAction="urn:example:orders:v1/GetOrder"` | SOAPAction value of the binding operation for SOAP 1.1/HTTP. |
| `wsdl:service/wsdl:port` | `GetOrderPort` | Exposes binding `tns:GetOrderSoapBinding`. |
| `soap:address` | `https://api.example.com/ws/orders` | Runtime SOAP endpoint address. |

Reading from the top of the table downward shows the abstract-to-concrete relationship; reading from the address upward helps answer "Which operation does this URL handle and what shape must the request XML have?"

## 5. `types`: Describing XML Data with XSD

`wsdl:types` does not directly define business operations. It contains type or element definitions that `wsdl:message` will reference. **XML Schema (XSD)** is the most common mechanism.

Excerpt from the WSDL above:

```xml
<xs:element name="GetOrderRequest">
    <xs:complexType>
        <xs:sequence>
            <xs:element name="orderId" type="xs:long"/>
        </xs:sequence>
    </xs:complexType>
</xs:element>
```

Meaning:

- `GetOrderRequest` is a global XML element.
- `orderId` is a child element of 64-bit signed integer type according to the `xs:long` value space.
- `xs:sequence` specifies the order of child elements when multiple fields exist.
- `elementFormDefault="qualified"` in the example schema requires business child elements to belong to the target namespace `urn:example:orders:v1`.

Valid request payload matching the sample structure:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

A payload with `<orderId>abc</orderId>` may be **well-formed XML** but invalid against the schema because `abc` is not an `xs:long`. A payload using the right local name with the wrong namespace is also not the same element as the one declared in the schema.

### 5.1. Inline XSD vs. External XSD

A WSDL can **embed XSD** directly inside `wsdl:types` as in the example or reference standalone schemas:

```xml
<wsdl:types>
    <xs:schema
        xmlns:xs="http://www.w3.org/2001/XMLSchema"
        targetNamespace="urn:example:orders:wsdl">
        <xs:import
            namespace="urn:example:orders:v1"
            schemaLocation="orders-v1.xsd"/>
    </xs:schema>
</wsdl:types>
```

This is an example of referencing a schema in a **different namespace** using `xs:import`. If schema fragments share the same namespace, `xs:include` is the typical choice; both have their own rules for namespaces and path resolution. `schemaLocation` is only a location hint, and WSDL reading tools must be able to locate that document to resolve the elements.

In contract-first projects, keeping XSDs in separate files is often advantageous: easier versioning and reuse, independent schema validation, JAXB generation, and avoiding WSDL edits just to adjust Java code generation. However, when publishing the WSDL externally, ensure that the paths/imports are accessible or packaged according to the partner agreement.

### 5.2. When `xs:element` vs. `xs:type` Is Needed

`wsdl:message/wsdl:part` in WSDL 1.1 can reference either **`element`** or **`type`**, depending on the binding design. For **document/literal** aligned with SOAP interoperability practices, prefer parts referencing a **global element**:

```xml
<wsdl:part name="parameters" element="ord:GetOrderRequest"/>
```

Do not arbitrarily change this to `type="ord:GetOrderRequest"`: in the example, `GetOrderRequest` is an **element** name, not a global type name. If a part references a type, the QName must point to a correspondingly declared type and body mapping must also be evaluated against the binding.

## 6. `message`: Logical Input, Output, and Fault Data

`wsdl:message` defines a **logical message** with `wsdl:part` elements. It does not yet specify HTTP, SOAPAction, or network addresses.

In the example:

```xml
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>
```

Breakdown:

- `name="GetOrderInput"` identifies the message within the WSDL target namespace.
- `part name="parameters"` is the logical part name of the message.
- `element="ord:GetOrderRequest"` points to the XSD element whose content the body will carry under the corresponding document/literal binding.

Input, output, and fault can be **three distinct messages**. `wsdl:message` is neither a SOAP Envelope nor a Java parameter. How tools generate Java classes or parameters depends on binding conventions and the code generation tool.

In document/literal contracts, **one part referencing one global element** is commonly used for each request/response; that is a choice to reduce differences across SOAP stacks, not a constraint requiring every WSDL 1.1 message to have exactly one part.

## 7. `portType`: Abstract Interface and Operations

`wsdl:portType` groups `wsdl:operation` elements. Each operation describes input, output, and fault messages at an abstract level, **not yet bound** to a specific SOAP/HTTP transport.

```xml
<wsdl:portType name="GetOrderPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
        <wsdl:fault
            name="OrderNotFound"
            message="tns:OrderNotFoundMessage"/>
    </wsdl:operation>
</wsdl:portType>
```

This reads as: interface `GetOrderPortType` exposes operation `GetOrder`, accepts message `GetOrderInput`, returns `GetOrderOutput`, and declares fault `OrderNotFound`.

WSDL 1.1 describes several message exchange patterns such as **one-way**, **request-response**, **solicit-response**, and **notification** at the abstract interface level. In enterprise SOAP/HTTP applications, **request-response** is very common; however, you should not infer merely from seeing the word `operation` that every request has a business response.

### 7.1. Operation Name Differs from Payload Root Name

A common mistake is thinking the request payload must always have a local name matching the operation name. In the sample WSDL:

- **operation** is named `GetOrder`;
- **request payload root** is named `GetOrderRequest`;
- **response payload root** is named `GetOrderResponse`.

These are related names with different roles. Spring-WS typically routes using the **QName of the payload element** via `@PayloadRoot` or other endpoint mapping mechanisms; it does not directly invoke a Java method based on the `operation name` string in the WSDL.

## 8. `binding`: Bringing portType onto SOAP/HTTP

`wsdl:binding` is the section that attaches the abstract `portType` interface to a **concrete transport mechanism**.

```xml
<wsdl:binding
    name="GetOrderSoapBinding"
    type="tns:GetOrderPortType">

    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:example:orders:v1/GetOrder"/>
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
</wsdl:binding>
```

Each attribute must be read accurately:

| Component | Meaning |
| --- | --- |
| `binding@type` | QName of the `portType` implemented by the binding. |
| `soap:binding@style="document"` | Models data in the SOAP Body in document style. |
| `soap:binding@transport="http://schemas.xmlsoap.org/soap/http"` | SOAP over HTTP transport binding, not the endpoint URL. |
| `soap:operation@soapAction` | Action value of the binding operation for SOAP 1.1/HTTP; clients must send it in accordance with the contract and stack. |
| `soap:body@use="literal"` | Body content conforms to the literal XSD definition, without SOAP encoding. |
| `soap:fault@use="literal"` | How SOAP Fault content is represented under literal binding. |

### 8.1. What Is SOAPAction?

In SOAP 1.1 over HTTP, `SOAPAction` is an HTTP header indicating the intent of the call; the binding declares a value associated with the operation.

Illustrative HTTP request example (Body abbreviated to focus on mapping):

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

SOAPAction is **neither an HTTP path** nor the QName of the request element. Some SOAP stacks may rely on SOAPAction to select the operation; Spring-WS also supports routing by payload root. Therefore, interoperability testing must verify that both **SOAPAction and payload QName** match the contract.

### 8.2. Document/literal, RPC/literal, and Encoded

WSDL 1.1 allows various style/use combinations. When designing new enterprise integrations, **document/literal** is typically the preferred choice.

| Term | Meaning | Recommendation |
| --- | --- | --- |
| `style="document"` | SOAP Body contains XML content according to a document definition. | Common for contract-first with XSD. |
| `style="rpc"` | SOAP Body models an RPC call and parameters per binding rules. | Found in legacy systems; read carefully before integrating. |
| `use="literal"` | Transmitted XML parts conform literally to the schema/definition. | Suitable for interoperable contract-first goals. |
| `use="encoded"` | Uses SOAP encoding rules. | Legacy; many modern tools restrict or discourage it. |

**Do not equate `document/literal` with `document/literal wrapped`.** Wrapped is a **design convention** on top of document/literal, not an XML value `style="wrapped"` in WSDL.

- **Document/literal bare:** Request/response bodies are described by the directly referenced XSD element; the element name does not have to match the operation name per wrapped conventions.
- **Document/literal wrapped:** Typically uses a global request element whose name **matches the operation**, a response element following the `Response` suffix convention, and a structure containing child elements corresponding to parameters. Tools may enforce stricter wrapped rules (number of parts, naming, structure, etc.).

**The sample WSDL in this lesson** uses `GetOrderRequest` for the `GetOrder` operation, so treat it as an example of **document/literal bare**, not wrapped under the operation-matching element name convention. When using automated code generation tools from WSDL, check how they infer Java signatures.

### 8.3. SOAP 1.1 Binding vs. SOAP 1.2 Binding

The sample WSDL 1.1 uses the binding extension namespace:

```xml
xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
```

That is the SOAP **1.1 binding extension** in WSDL. Some tools support the SOAP 1.2 binding extension with a different namespace (e.g., `http://schemas.xmlsoap.org/wsdl/soap12/`), though support depends on the SOAP stack and tooling.

At **runtime**:

- SOAP 1.1 Envelope: `http://schemas.xmlsoap.org/soap/envelope/`, typically uses HTTP `Content-Type: text/xml`.
- SOAP 1.2 Envelope: `http://www.w3.org/2003/05/soap-envelope`, typically uses `application/soap+xml`; action information may be represented according to the SOAP 1.2 binding.

You cannot switch from SOAP 1.1 to SOAP 1.2 merely by changing a prefix or a `Content-Type` string; compatible contract and client/server configuration are required.

## 9. `service`: Ports and Endpoint Addresses

`wsdl:service` links an existing binding to one or more **connection endpoints**.

```xml
<wsdl:service name="GetOrderService">
    <wsdl:port
        name="GetOrderPort"
        binding="tns:GetOrderSoapBinding">
        <soap:address
            location="https://api.example.com/ws/orders"/>
    </wsdl:port>
</wsdl:service>
```

Distinctions:

- **Service**: Groups ports related to the service.
- **Port**: An endpoint described by a specific binding and address. This is a WSDL concept, not directly "TCP port 443".
- **Binding**: Defines how messages are transmitted.
- **`soap:address@location`**: The actual endpoint URL to **send SOAP requests to**.

A service can contain multiple ports, such as one port using a SOAP 1.1 binding and another using a SOAP 1.2 binding if the infrastructure and contract support it. Ports may share business logic while differing in binding/address.

### 9.1. The WSDL Publication URL Is Not Necessarily the SOAP Request URL

Example when deploying Spring-WS:

```text
Contract URL:     https://api.example.com/ws/orders.wsdl
SOAP Request URL: https://api.example.com/ws
```

These two URLs **can be different**. The exact URL that clients must call is found in `soap:address location` of the corresponding port (or a client endpoint override configuration), not deduced by arbitrarily stripping `.wsdl`.

When placed behind a reverse proxy or API gateway, verify that the published address is **HTTPS and has a host/path reachable from the client network**, rather than exposing an internal address like `http://localhost:8080/ws`. Being able to download `?wsdl` or `.wsdl` only shows that the contract document is readable; it **does not by itself prove** that binding, security, and the endpoint process requests successfully.

## 10. What Order Should You Follow When Reading a Partner's WSDL?

An effective reading workflow:

1. **Identify the WSDL version and namespaces:** Is the root element WSDL 1.1's `wsdl:definitions`? What is the `targetNamespace`?
2. **Locate `service/port`:** How many ports exist, which binding does each point to, and what is the `soap:address` URL?
3. **Go to `binding`:** Is it SOAP 1.1 or 1.2? What are `style` and `use`? Are there `SOAPAction` or fault bindings?
4. **Find the `portType` referenced by the binding:** Which operations are supported, request-response or another exchange pattern?
5. **Trace `message` input/output/fault:** What parts does each message have, does each part use `element` or `type`, and where does its QName point?
6. **Read `types` and imported XSDs:** Data types, namespaces, required elements, cardinalities, restrictions, and ordering.
7. **Read policies and operational docs:** TLS/mTLS, WS-Security, certificates, signatures, headers, message size limits, timeouts, versioning, and SOAP Faults.
8. **Send a test request:** Use an XSD-compliant payload with the matching SOAPAction/Content-Type/Envelope, and verify both response and error cases.

### 10.1. Tips for Tracing QNames

If you see:

```xml
<wsdl:port binding="tns:GetOrderSoapBinding" ... />
```

look for `<wsdl:binding name="GetOrderSoapBinding">` in the **corresponding WSDL namespace**, rather than matching by name string alone while ignoring namespaces. Similarly:

```xml
<wsdl:part name="parameters" element="ord:GetOrderRequest"/>
```

look for the **global element** `GetOrderRequest` in the XSD with `targetNamespace="urn:example:orders:v1"`. Many "element not found" errors come from wrong namespace URIs or broken imports, even when the local name matches.

### 10.2. When WSDL Spans Multiple Files

WSDL 1.1 uses `wsdl:import` to import other WSDL definitions; XSD uses `xs:import` / `xs:include` to import schemas:

```xml
<!-- Import WSDL definitions from another namespace -->
<wsdl:import
    namespace="urn:example:shared:wsdl"
    location="shared.wsdl"/>
```

```xml
<!-- Import a schema of another namespace into an appropriate xs:schema -->
<xs:import
    namespace="urn:example:orders:v1"
    schemaLocation="orders-v1.xsd"/>
```

Distinguish **WSDL import** from **XSD import**. Check relative paths, URL resolution upon deployment, client reachability, schema source trustworthiness, and versioned copies. Avoid configuring parsers to arbitrarily fetch external network resources from untrusted WSDL/XSD documents.

## 11. Spring Web Services: Publishing WSDL from XSD

Spring-WS supports contract-first development. A common approach is writing the **XSD first**, then using `DefaultWsdl11Definition` to publish a WSDL 1.1 based on the schema and element naming conventions.

Suppose `src/main/resources/xsd/orders.xsd` contains **global elements**:

```xml
<xs:element name="GetOrderRequest"> ... </xs:element>
<xs:element name="GetOrderResponse"> ... </xs:element>
```

The `...` here is shorthand notation for the example, **not parseable XSD**. A real XSD must have complete type definitions as in the `types` section earlier.

### 11.1. Java Configuration Example

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class WebServiceConfig {

    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        definition.setCreateSoap11Binding(true);
        return definition;
    }
}
```

In a compatible Spring Boot application, a bean named `orders` is typically published at **`/ws/orders.wsdl`** (plus any context path). `MessageDispatcherServlet` handles URLs under `/ws/*`. Configuring `setTransformWsdlLocations(true)` helps transform published `soap:address` locations to match the request URL when accessed, but must be **verified in practice when using reverse proxies, Forwarded/X-Forwarded headers, and TLS termination**.

This is a standalone conceptual configuration example, not a guarantee that one snippet fits every Spring-WS/Spring Boot version. Some projects already have a custom servlet registration or message factory; in that case, integrate into the existing configuration. Bean names, schema paths, portType, location, and namespace must be verified against the real application.

### 11.2. How Does Spring-WS Infer Operations from XSD Elements?

`DefaultWsdl11Definition` typically uses suffix conventions such as `Request` and `Response` to recognize input/output messages and create operations:

```text
XSD global element GetOrderRequest
            └─ input message for operation GetOrder

XSD global element GetOrderResponse
            └─ output message for operation GetOrder
```

This is a **convention-based contract generation** mechanism, not a statement that all WSDL 1.1 files must use Request/Response suffixes. To customize generation behavior, use the generator API and configuration appropriate for the running version.

**Note:** A WSDL auto-generated from XSD and the hand-written WSDL in section 4 may **not match in every QName, portType name, message/binding/service name, SOAPAction, or fault**. Those are **two examples illustrating contract publication**, so do not assume the auto-generated WSDL is identical verbatim to the manually authored `orders.wsdl`. If you need a partner-approved contract with fixed names and bindings, consider publishing a **static WSDL** instead of letting the generator alter structure by convention.

### 11.3. Publishing a Static WSDL

If you already have a complete, version-controlled WSDL 1.1 file, you can use a `SimpleWsdl11Definition` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.wsdl.wsdl11.SimpleWsdl11Definition;

@Bean(name = "orders")
public SimpleWsdl11Definition ordersWsdl() {
    return new SimpleWsdl11Definition(
            new ClassPathResource("wsdl/orders.wsdl"));
}
```

This is an **alternative** to the `DefaultWsdl11Definition` bean named `orders` above—do not declare both with the same name in the same application. The classpath location must contain the real WSDL file, and accompanying schemas/imports must be properly published/resolved.

Comparison of the two options:

| Option | Best When | Key Considerations |
| --- | --- | --- |
| `DefaultWsdl11Definition` | You have a standard XSD and want to generate WSDL from Spring-WS conventions. | Operation/message/binding names and output depend on conventions/configuration; inspect the generated WSDL after startup. |
| `SimpleWsdl11Definition` | You have an approved WSDL or need fixed names/namespaces/metadata. | Manage the static file, imports, endpoint URL, versioning, and runtime compatibility. |

Changing an XSD does not mean every client upgrades safely on its own. A client that generated code from an older WSDL may need to regenerate, recompile, redeploy, and retest.

## 12. WSDL and Spring-WS Endpoints: Connecting the Contract to Java

When a WSDL has `GetOrderInput` referencing `ord:GetOrderRequest`, the endpoint can map by **payload root**:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String NAMESPACE_URI = "urn:example:orders:v1";

    @PayloadRoot(namespace = NAMESPACE_URI, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("CONFIRMED");
        response.setTotal(new java.math.BigDecimal("125.50"));
        return response;
    }
}
```

This snippet assumes `GetOrderRequest` and `GetOrderResponse` classes have been generated from XSD or configured equivalently with JAXB. This is an **endpoint illustration**; a complete project requires JAXB marshalling/unmarshalling configuration, dependencies, and real business logic.

Notes:

- `@PayloadRoot(namespace, localPart)` uses the **QName of the request element** in the SOAP Body, not the `wsdl:message` name.
- `@RequestPayload` and `@ResponsePayload` represent business content; Java classes alone do not prove that all SOAP Headers were safely processed.
- `wsdl:portType` does not automatically bind a Java class/interface on the server the way Java RMI does; Spring-WS processes SOAP messages and maps endpoints according to configuration.
- XSD constraints must be validated at the appropriate layer if non-conforming payloads are to be rejected. Successful JAXB unmarshalling **does not mean** all XSD facets are enforced.
- If the WSDL declares an `OrderNotFound` fault, the application must map the business error to the appropriate SOAP Fault; Spring-WS does not automatically turn every exception into a contract-compliant fault detail just by reading the WSDL.

### 12.1. How Does a WSDL Fault Differ from a SOAP Fault?

WSDL `wsdl:fault` is an **error declaration** at the operation level; when an error occurs at runtime, the SOAP response contains `soap:Fault` according to the respective SOAP version. Example of a SOAP 1.1 Fault:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Order not found</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:message>Order 42 does not exist</ord:message>
                </ord:OrderNotFoundFault>
            </detail>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
```

The `detail` structure carries the XSD element declared by the fault message; the error code and message are illustrative. In Spring-WS, an exception/Fault resolver or dedicated logic is usually needed to produce schema-compliant `detail`. Not every SOAP Fault has `detail` or appears in `wsdl:fault` declarations (for instance, SOAP version, mustUnderstand, parsing, or security errors may occur at the protocol layer).

## 13. Testing WSDL Reading and Publishing

A downloadable and well-formed XML WSDL is not necessarily a **complete, consistent, or callable contract**. Test across the following layers.

### 13.1. Structural and Reference Checks

- Does `wsdl:definitions` have the correct WSDL 1.1 namespace; are `targetNamespace` and QNames declared accurately?
- Are `types` or referenced schemas complete, and can clients access the imports?
- Does `message/part@element` point to a **global element** that actually exists in an XSD with the right namespace?
- Do `portType/operation/input/output/fault` reference the right `message`?
- Does `binding@type` point to the right `portType`, and are binding operations compatible with abstract operations?
- Does `service/port@binding` point to the right binding, and does `soap:address@location` have the correct external address?

### 13.2. Testing Actual Transmitted XML

Send a SOAP 1.1 message matching the sample WSDL binding:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

Expect a business response of the form:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:orderId>42</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
            <ord:total>125.50</ord:total>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

This is an illustrative exchange description and does not include real authentication/signature policies. Integration tests must go through a **real SOAP client and endpoint URL**, not just call Java methods directly.

### 13.3. Integration Scenario Matrix

| Scenario | Expected Verification |
| --- | --- |
| WSDL loads successfully | Returns the WSDL 1.1 document and resolves all XSDs/imports; no internal URLs exposed externally. |
| Request matches XSD and SOAP binding | Endpoint receives the right payload and returns a valid response. |
| Wrong payload namespace | Does not misroute to an endpoint; returns an error appropriate to the SOAP stack/contract. |
| Wrong SOAP version/Content-Type | Client/server reports an appropriate version/binding error. |
| Missing `orderId` or `orderId=abc` | If schema validation is enabled, payload is rejected per XSD. |
| SOAPAction mismatches binding | Observe whether server/gateway validates SOAPAction and how it responds; fix client per contract. |
| Order not found | SOAP Fault has a structure matching the `OrderNotFoundFault` convention when mapping is implemented. |
| WSDL published behind reverse proxy | `soap:address` and imports point to the public URL with the right scheme/host/path. |
| Missing required WS-Security header | Rejected per policy; valid WSDL/XSD does not bypass security checks. |
| Untrusted TLS certificate | Client rejects connection per TLS mechanism; this is not an XSD error. |
| Client generated code from WSDL | QNames, operations, wrapper/bare mapping, data types, and Faults are generated/interpreted as expected. |
| WSDL/XSD updated | Legacy clients are compatibility-tested or use separate endpoint/contract versions. |

### 13.4. Tools for Testing and Generating SOAP Clients

Tools such as **SoapUI**, **Apache CXF wsdl2java**, **JAX-WS wsimport** in environments providing those tools, or other SOAP client libraries can help read WSDLs, generate proxies/clients, build messages, and test. Availability and WSDL/WS-Security support depend on tool versions.

For example, in an environment with Apache CXF tools installed providing `wsdl2java`:

```bash
wsdl2java -d generated-src https://api.example.com/ws/orders.wsdl
```

This command only illustrates **how to use the tool when installed and configured for access**. The URL is illustrative, not a live endpoint. Successful code generation is not sufficient to prove that permissions, TLS, WS-Security, fault mapping, and runtime data work correctly.

## 14. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "WSDL is a SOAP request." | WSDL describes the contract; actual requests are SOAP Envelopes. |
| "`types` and `message` are the same." | `types` describes data structures; `message` names a logical message and points to that data via parts. |
| "`portType` contains the endpoint URL." | `portType` is a logical interface; the URL lives in `service/port/soap:address`. |
| "`binding` is a Java interface." | Binding is the protocol/serialization binding of a portType. |
| "`soap:binding transport` is the service address." | `transport` specifies the transport mechanism; `soap:address location` is the endpoint URL. |
| "The name `GetOrder` must equal the XML root name." | Operation name and payload QName are two distinct concepts. |
| "All document/literal contracts are wrapped." | Wrapped is a specific structural convention; the sample WSDL is document/literal bare. |
| "Valid XSD guarantees a secure request." | XSD only describes/validates data structure; TLS, WS-Security, authentication, and authorization are still required. |
| "Publishing a WSDL means the endpoint works." | You must still test SOAP binding, URL, headers, security, and actual responses. |
| "Changing a WSDL won't affect existing clients." | Changing QNames, parts, bindings, ports, data types, or Faults can break generated clients. |

## 15. Practice Exercises and Solutions

### Exercise 1: Tracing WSDL Components

Given:

```xml
<wsdl:port name="OrderPort" binding="tns:OrderSoapBinding"/>
<wsdl:binding name="OrderSoapBinding" type="tns:OrderPortType"/>
<wsdl:portType name="OrderPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
</wsdl:portType>
<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>
```

This excerpt assumes namespaces and XSD elements are properly declared. State the path from the port to the XML request.

**Answer:** `OrderPort` → `tns:OrderSoapBinding` → `tns:OrderPortType` → operation `GetOrder` → input message `tns:GetOrderInput` → part `parameters` → global element `ord:GetOrderRequest` in the XSD.

### Exercise 2: Distinguishing Endpoint and WSDL

A service publishes its WSDL at `https://gateway.example.com/services/orders.wsdl`, while `soap:address` in the WSDL is `https://gateway.example.com/api/orders`. Where should the client send SOAP requests?

**Answer:** Per the contract, the SOAP endpoint is `https://gateway.example.com/api/orders`; `/services/orders.wsdl` is the URL for retrieving the contract description. If an application intentionally overrides the endpoint, the override must match operational configuration rather than assuming the two URLs are identical.

### Exercise 3: Different Namespaces

There is a `wsdl:message` in namespace `urn:example:orders:wsdl`, while its part references `ord:GetOrderRequest` in namespace `urn:example:orders:v1`. Is this a contradiction?

**Answer:** No. WSDL has a target namespace to identify contract components; XSD has a target namespace to identify XML data. A WSDL can completely point to global elements in a different namespace with proper imports/definitions.

### Exercise 4: Is It Document/Literal Wrapped?

An operation is named `GetOrder`, the input message has a single part referencing `ord:GetOrderRequest`, and the binding has `style="document"`, `use="literal"`. Should you automatically assume it is "wrapped"?

**Answer:** No. Under the common wrapped convention, the request wrapper element usually matches the operation name `GetOrder`. This lesson treats it as **document/literal bare**. For exact codegen signatures, check the rule set of the specific tool being used.

### Exercise 5: Generating WSDL with Spring-WS

An XSD defines `CreateOrderRequest` and `CreateOrderResponse`. When using `DefaultWsdl11Definition` with the `Request/Response` convention, what operation is likely inferred? Why should you still inspect the published WSDL?

**Answer:** The inferred operation is usually `CreateOrder`. You still need to inspect the actual published WSDL because message, portType, binding, and service names, namespaces, location, and SOAP version options also depend on generator configuration and tool version.

### Exercise 6: Fault When Data Is Not Found

The contract already defines `OrderNotFoundMessage` and the corresponding `wsdl:fault`. The server throws a `RuntimeException` that is not configured to convert into a business SOAP Fault. Can you assume the response complies with the contract?

**Answer:** No. The `wsdl:fault` declaration describes expected error data; at runtime you need a mechanism to translate exceptions into a SOAP Fault with schema-compliant `OrderNotFoundFault` detail. Without mapping, the client may receive a different Fault or an internal error.

### Exercise 7: WSDL Behind a Reverse Proxy

A server runs internally at `http://localhost:8080/ws`, clients access it via `https://partner.example.com/ws`, yet the WSDL still publishes `soap:address location="http://localhost:8080/ws"`. Where is the configuration/design issue?

**Answer:** `service/port/soap:address` does not reflect the address reachable by clients. You must fix/configure WSDL publication and proxy header handling/rewriting so clients receive the accurate address; also verify TLS, security, and import paths.

## 16. Checklist When Delivering a WSDL 1.1 Contract

- [ ] Has `wsdl:definitions` with the correct WSDL 1.1 namespace and a version-controlled target namespace.
- [ ] `types` declares/imports complete XSDs; schema imports are resolvable from the client side.
- [ ] Input/output/fault `message` definitions point to elements or types that actually exist with accurate QNames.
- [ ] `portType` lists operations, message exchange patterns, and faults aligned with business requirements.
- [ ] `binding` uses the right SOAP version, `document/rpc`, `literal/encoded`, SOAPAction, and SOAP Body/Fault.
- [ ] `service/port` references the right binding and publishes a reachable endpoint address.
- [ ] Document/literal bare vs. wrapped convention has been verified with client generation tools.
- [ ] JAXB/Spring-WS endpoints map the right **payload QName** and return XSD-compliant responses.
- [ ] Business SOAP Faults have appropriate mapping; infrastructure/security errors are not confused with business errors.
- [ ] WSDL and XSD are verified with at least one independent SOAP client.
- [ ] TLS/mTLS, WS-Security, certificates, headers, request limits, and XML security have enforced and tested policies.
- [ ] When changing schemas or bindings, a versioning plan and compatibility testing with deployed clients are in place.

## Key Takeaways

In **WSDL 1.1**, `types` describes **XML data**, `message` describes **logical messages**, `portType` describes **abstract operations**, `binding` defines **SOAP transmission details**, and `service` publishes the **port and endpoint address**. To accurately understand a client call, trace the chain **`service → binding → portType → message → types`**, always checking QNames against their namespaces.

In Spring Web Services, WSDL/XSD is the foundation for **contract-first**, though it does not replace runtime implementation. Publishing the WSDL, routing payloads to endpoints, JAXB conversion, XML validation, SOAP Fault handling, and applying WS-Security/certificates must all be configured and tested together to ensure enterprise interoperability.
