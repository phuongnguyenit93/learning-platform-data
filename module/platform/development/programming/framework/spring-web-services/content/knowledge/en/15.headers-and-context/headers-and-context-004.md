# Header QName, Namespaces, and Rules for Locating the Right Element

## 1. Why Is Locating the Right SOAP Header Important?

In an order integration system, a client sends a `GetOrderRequest` SOAP request and attaches a `CorrelationId` tracking identifier. The business payload sits inside `soap:Body`, while the tracking identifier sits inside `soap:Header`. The server must find the **exact header block** to log it, link processing steps, and potentially echo the corresponding tracking identifier in the response.

At first glance, locating an element named `CorrelationId` seems trivial. Yet in XML, **the full name of an element is not just its local name string**. Two elements named `CorrelationId` in two different namespaces are **two completely different elements**. Conversely, the exact same element can be written with different prefixes while still carrying the same QName.

In **contract-first** **Spring Web Services (Spring-WS)**, misreading headers can cause:

- Broken trace correlation between client, server, and partners.
- Confusing a business header with WS-Addressing or vice versa.
- Ignoring a `mustUnderstand` header that was mandatory to process.
- Accepting a spoofed header sharing the local name under a different namespace.
- Routing, authentication, or interoperability failures even when the SOAP Body conforms to XSD/WSDL.

This lesson belongs to the **Headers and Context** chapter of the `SPRING_WEB_SERVICES` module. It ties into XSD/WSDL design, JAXB, Spring-WS endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration testing. The focus is on **header block QNames, namespaces, and accurately identifying the target element to read**, rather than full WS-Security configuration.

### Objectives

After this lesson, you will be able to:

1. Distinguish HTTP headers, SOAP Headers, SOAP Bodies, and header blocks.
2. Analyze a QName by `namespace URI` and `local part`; understand that prefixes are merely notation.
3. Identify direct child elements of SOAP Header and distinguish them from nested inner elements.
4. Look up headers by `QName` using Spring-WS `SoapHeader`/`SoapHeaderElement`, not by matching local names alone.
5. Handle missing headers, duplicates, wrong namespaces, and `mustUnderstand`, `actor`/`role` attributes.
6. Read/write headers safely across interceptors, endpoints, and `WebServiceTemplate`.
7. Distinguish business headers from WS-Addressing Action and WS-Security.
8. Test interoperability, validation, and security when receiving XML from partners.

## 2. Distinguishing Three Easily Confused Types of "Headers"

An HTTP POST containing SOAP 1.1 may look like:

```http
POST /ws HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"
X-Request-ID: http-req-42

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Several distinct concepts appear here:

| Component | Location | Which Layer? | Appropriate Way to Read |
| --- | --- | --- | --- |
| `Content-Type` | HTTP headers | Transport | HTTP request / message sender / proxy |
| `SOAPAction` | HTTP header in SOAP 1.1 HTTP binding | Transport/SOAP binding | HTTP/SOAP metadata per supported API |
| `X-Request-ID` | HTTP headers | Transport/tracing | Servlet/filter or HTTP callback |
| `soap:Header` | Inside SOAP Envelope | SOAP message | `SoapMessage.getSoapHeader()` |
| `meta:CorrelationId` | Direct child element of SOAP Header | Business SOAP header block | `QName`/`SoapHeaderElement` |
| `ord:GetOrderRequest` | Business child element of SOAP Body | SOAP payload | `@PayloadRoot`, JAXB, XSD |

**SOAP Header is not an HTTP header.** Just because both HTTP and SOAP use the word "header" does not mean `X-Request-ID`, `SOAPAction`, and `meta:CorrelationId` are interchangeable fields.

### 2.1. Message Layer Diagram

```mermaid
flowchart TD
    R["HTTP POST /ws"] --> HT["HTTP headers: Content-Type, SOAPAction"]
    R --> X["HTTP body: SOAP XML"]
    X --> EN["soap:Envelope"]
    EN --> HE["soap:Header"]
    EN --> BO["soap:Body"]
    HE --> HB["meta:CorrelationId - header block"]
    BO --> PL["ord:GetOrderRequest - payload root"]
    HB --> QH["QName {urn:example:meta:v1}CorrelationId"]
    PL --> QP["QName {urn:example:orders:v1}GetOrderRequest"]
```

In the SOAP model, `soap:Header` is a **container**. Its direct child elements are **header blocks** that a SOAP node can process according to its role, `mustUnderstand` rules, and bilateral contract.

Do not specify `@PayloadRoot(localPart="CorrelationId")` to read a SOAP Header: `@PayloadRoot` normally uses the QName of the payload inside the **SOAP Body** to select a Spring-WS endpoint.

## 3. QName: Namespace URI + Local Name

The full name of an XML element is commonly represented as:

```text
QName = {namespace URI}localPart
```

With:

```xml
<meta:CorrelationId
    xmlns:meta="urn:example:meta:v1">corr-42</meta:CorrelationId>
```

we have:

```text
namespaceURI = urn:example:meta:v1
localPart    = CorrelationId
expandedName = {urn:example:meta:v1}CorrelationId
prefix       = meta  (merely the notation used in this document)
```

In Java:

```java
import javax.xml.namespace.QName;

QName expected = new QName(
    "urn:example:meta:v1",
    "CorrelationId"
);
```

Java's `QName` lives in the `javax.xml.namespace` package, even when generated JAXB classes use `jakarta.xml.bind`. These two Java API namespaces serve different roles; do not change `QName` to a nonexistent `jakarta.xml.namespace` import just because the project uses Jakarta JAXB.

### 3.1. Different Prefixes, Same QName

The following three forms share the exact same expanded name:

```xml
<meta:CorrelationId
    xmlns:meta="urn:example:meta:v1">corr-42</meta:CorrelationId>
```

```xml
<x:CorrelationId
    xmlns:x="urn:example:meta:v1">corr-42</x:CorrelationId>
```

```xml
<CorrelationId xmlns="urn:example:meta:v1">
    corr-42
</CorrelationId>
```

All three represent `{urn:example:meta:v1}CorrelationId`. A client, server, JAXB runtime, or XML serializer may change prefixes **without changing QName semantics**.

Therefore, the following checks are **insufficient**:

```java
// Incorrect ways to verify the right header:
element.getPrefix().equals("meta");
element.getLocalName().equals("CorrelationId");
element.getTagName().equals("meta:CorrelationId");
```

This illustrates DOM `Element`-style APIs. Comparing prefixes can reject a valid header; comparing only local names can accept a header from the wrong namespace.

### 3.2. Same Local Name, Different Namespace Means Different Header

```xml
<h1:CorrelationId xmlns:h1="urn:example:meta:v1">corr-42</h1:CorrelationId>
```

```xml
<h2:CorrelationId xmlns:h2="urn:vendor:legacy:meta">corr-42</h2:CorrelationId>
```

The two QNames:

```text
{urn:example:meta:v1}CorrelationId
{urn:vendor:legacy:meta}CorrelationId
```

are **not equal** despite having identical content and local name. A server expecting the first QName must reject or ignore the second per contract; do not "fall back" to local name matching when the expected header is missing.

### 3.3. Un-Namespaced Headers Are Also Different

```xml
<CorrelationId>corr-42</CorrelationId>
```

If there is no default namespace in scope, the expanded name is:

```text
{}CorrelationId
```

It **does not** match `{urn:example:meta:v1}CorrelationId`. Do not assume missing prefix means missing namespace: check whether an active `xmlns="..."` applies at that position.

### 3.4. Namespace URIs Are Compared Exactly

The following URIs are **distinct namespace strings**:

```text
urn:example:meta:v1
urn:example:meta:v2
urn:example:meta:v1/
URN:example:meta:v1
```

Never strip trailing `/`, lowercase URIs, or rewrite versions before comparing QNames. The namespace is a contract identifier; arbitrary "normalization" can cause incompatible messages to be accepted.

## 4. Namespace Scoping and Pitfalls When Reading SOAP Headers

### 4.1. Prefix Declarations Can Live on an Ancestor

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <soap:Header>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </soap:Header>
    <soap:Body/>
</soap:Envelope>
```

The header block does not declare `xmlns:meta` itself, yet the `meta` prefix remains valid because it is inherited from `Envelope`. When using a namespace-aware XML parser, read the node's expanded QName rather than expecting an `xmlns:meta` attribute directly on the header block.

### 4.2. Default Namespaces Affect Elements, Not Unprefixed Attributes by Default

```xml
<CorrelationId xmlns="urn:example:meta:v1"
               version="1">corr-42</CorrelationId>
```

The element has QName `{urn:example:meta:v1}CorrelationId`, but the unprefixed `version` attribute belongs to the empty namespace. If the schema requires a **qualified attribute** `{urn:example:meta:v1}version`, this XML does not automatically satisfy it.

To place the attribute in `urn:example:meta:v1`, write an explicit prefix:

```xml
<CorrelationId
    xmlns="urn:example:meta:v1"
    xmlns:meta="urn:example:meta:v1"
    meta:version="1">corr-42</CorrelationId>
```

The rule that unprefixed attributes do not inherit the default namespace is critical when designing XSDs for headers with control attributes.

### 4.3. Prefixes Rebound on Child Elements

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <meta:Context>
        <meta:CorrelationId
            xmlns:meta="urn:vendor:other">wrong</meta:CorrelationId>
    </meta:Context>
</soap:Header>
```

The `meta` prefix on `CorrelationId` was **rebound to a different namespace** on that node. Never infer namespaces merely from matching prefix names on ancestors. A namespace-aware parser will report the exact QName.

Moreover, `CorrelationId` in this example is a **child of `meta:Context`**, not a direct header block under `soap:Header`.

### 4.4. Search Only Direct Children of SOAP Header When Looking for a Header Block

The two messages:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:meta="urn:example:meta:v1">
    <meta:CorrelationId>corr-42</meta:CorrelationId>
</soap:Header>
```

and:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:meta="urn:example:meta:v1">
    <meta:Tracing>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </meta:Tracing>
</soap:Header>
```

**do not contain the same set of header blocks**. The first has header block `meta:CorrelationId`. The second has header block `meta:Tracing` with a nested `CorrelationId` inside. If the contract expects the `CorrelationId` header block, never use a tree-wide search like `getElementsByTagNameNS("*", "CorrelationId")` that accidentally grabs nested elements.

The proper search rule is:

1. Locate the exact `soap:Envelope/soap:Header` for the SOAP version.
2. Iterate over **direct child elements** of `soap:Header`.
3. Compare the **full QName** against the contract QName.
4. Check occurrence count, role/actor, mustUnderstand, and content against XSD/business rules.

## 5. SOAP Header Block: Element Name and Special SOAP Attributes

Example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <meta:CorrelationId soap:mustUnderstand="0">
            corr-42
        </meta:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

`meta:CorrelationId` is the header block. `soap:mustUnderstand` is an **attribute in the SOAP Envelope namespace** on the header block — it is neither part of `CorrelationId`'s QName nor `meta:mustUnderstand`.

| Field | Role |
| --- | --- |
| Header block QName | Identifies the type of metadata/protocol block to process |
| `soap:mustUnderstand` | Requires the targeted SOAP node to understand/process the block per SOAP rules |
| SOAP 1.1 `soap:actor` | Specifies the targeted SOAP node/actor in SOAP processing |
| SOAP 1.2 `env:role` | Specifies the role processing the header block in SOAP 1.2 |
| SOAP 1.2 `env:relay` | Governs forwarding an unprocessed block at an intermediary |
| Child elements / text | Internal header data governed by its own namespace/XSD |

### 5.1. `mustUnderstand` Does Not Mean "Must Be Present"

Two concepts are frequently conflated:

- **Mandatory-presence header**: an application contract rule checking element count and content.
- **Header with `mustUnderstand`**: a SOAP processing rule applying to a header block targeted at a corresponding SOAP node.

If the contract requires `CorrelationId` to appear exactly once, yet the client sends no block, the application must handle the missing header per policy. `mustUnderstand="1"` **does not conjure a missing block**.

Conversely, a header block **that is present** with `mustUnderstand="1"` targeting a node that does not understand it may require emitting a SOAP `MustUnderstand` Fault per protocol version.

### 5.2. SOAP 1.1 actor and SOAP 1.2 role

In SOAP 1.1, the `actor` attribute can specify the target node:

```xml
<meta:RoutingHint
    xmlns:meta="urn:example:meta:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:actor="http://schemas.xmlsoap.org/soap/actor/next"
    soap:mustUnderstand="1">east</meta:RoutingHint>
```

In SOAP 1.2, a header can use `role` and `mustUnderstand` in the SOAP 1.2 namespace:

```xml
<meta:RoutingHint
    xmlns:meta="urn:example:meta:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="http://www.w3.org/2003/05/soap-envelope/role/next"
    env:mustUnderstand="true">east</meta:RoutingHint>
```

These examples only show attribute syntax. Whether a header is processed, ignored, or relayed depends on node roles, SOAP version, and actual processing mechanisms.

**Do not mix SOAP 1.1 and SOAP 1.2**: Envelope namespaces, HTTP media types, Fault structures, and certain attributes/header processing rules differ. An XPath hardcoded to the SOAP 1.1 namespace will fail to locate Headers in a SOAP 1.2 message.

### 5.3. Header Block Identity Differs from Endpoint Identity

`@PayloadRoot` selects the endpoint by the Body's payload root QName. `SoapHeader`/header processing reads blocks inside Header. `@SoapAction` or WS-Addressing Action serves routing metadata if configured by the application.

A single request can have:

```text
Body root     = {urn:example:orders:v1}GetOrderRequest
Header block  = {urn:example:meta:v1}CorrelationId
WS-A Action   = {http://www.w3.org/2005/08/addressing}Action
SOAPAction    = "urn:example:orders:v1:GetOrder" (HTTP header)
```

These are **different kinds of identifiers**; they cannot substitute for one another merely because they appear on the same request.

## 6. How Can WSDL and XSD Declare SOAP Headers?

A partner-facing SOAP contract should clearly describe important business headers, especially when generating client code from WSDL or enforcing compatibility constraints.

### 6.1. XSD Declaring a Global Element for the Header

Suppose `meta.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:meta:v1"
    xmlns:meta="urn:example:meta:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="CorrelationIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:maxLength value="64"/>
            <xs:pattern value="[A-Za-z0-9._:-]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="CorrelationId"
                type="meta:CorrelationIdType"/>
</xs:schema>
```

This is a **global element** with QName `{urn:example:meta:v1}CorrelationId`. Rules like `minLength`/`maxLength`/`pattern` constrain values when XSD validation actually runs; merely generating JAXB classes does not automatically make Java setters reject invalid values.

### 6.2. WSDL 1.1 `soap:header` in SOAP Binding

In a document/literal WSDL 1.1, a header can be described using a dedicated message part:

```xml
<!-- Assume wsdl, soap, tns, ord, meta prefixes are properly declared
     in wsdl:definitions and the schemas are imported. -->

<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters"
               element="ord:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderHeader">
    <wsdl:part name="correlation"
               element="meta:CorrelationId"/>
</wsdl:message>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal" parts="parameters"/>
            <soap:header
                message="tns:GetOrderHeader"
                part="correlation"
                use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

The snippet above is an **illustrative excerpt**, not a standalone WSDL with `definitions`, `types`, `portType`, and `service`. A real WSDL must declare schema namespaces, import XSDs with valid URIs/paths, and define the related messages/operations.

Meaning:

- `wsdl:part element="meta:CorrelationId"` points to the **header's global element**.
- `soap:header` specifies how the SOAP binding places that part into the Header.
- `soap:body` references the appropriate body part; the header does not become a child of `GetOrderRequest`.
- WSDL defines the contract, but does not automatically enable header validation, security, or server-side header reading logic.

Not every WSDL describes all custom headers completely; standards like WS-Security also have dedicated policies/profiles. Therefore, beyond the WSDL, partners must agree explicitly on which headers are required, their QNames, roles, mustUnderstand settings, and missing/invalid handling criteria.

### 6.3. Header Schema and JAXB

XJC can generate bindings for `meta:CorrelationId`; if the element is represented as `JAXBElement<String>`, the factory method on `ObjectFactory` carries the QName of the **header global element**. Marshaling a bare `String` cannot automatically establish that the root must be `{urn:example:meta:v1}CorrelationId`.

If one Java class is reused for two global elements with identical structure, their **QNames remain distinct identifiers**. Use the factory/root binding matching the header contract.

## 7. Spring-WS APIs to Traverse and Identify Headers

On the server side, Spring-WS provides `MessageContext` containing the request/response `WebServiceMessage`. For a SOAP request, the message can be a `SoapMessage`, exposing `getSoapHeader()`. `SoapHeader` allows iterating over `SoapHeaderElement` instances — each representing one header block.

Common classes/APIs:

| API | Role |
| --- | --- |
| `org.springframework.ws.context.MessageContext` | Accesses request/response and stores invocation-scoped properties |
| `org.springframework.ws.WebServiceMessage` | Message abstraction in Spring-WS |
| `org.springframework.ws.soap.SoapMessage` | Accesses SOAP Envelope, Header, Body, and SOAPAction |
| `org.springframework.ws.soap.SoapHeader` | Interacts with the SOAP Header container |
| `org.springframework.ws.soap.SoapHeaderElement` | Represents a single header block |
| `SoapHeader.examineAllHeaderElements()` | Iterates over header blocks exposed by the implementation |
| `SoapHeaderElement.getName()` | Retrieves the `QName` of the header block |
| `SoapHeaderElement.getSource()` | Retrieves the block's XML representation to decode/read content |
| `SoapHeader.addHeaderElement(QName)` | Creates a new header block with the given QName |

Exact APIs and behavior for roles/actors can vary by version and SOAP implementation. When targeting a specific Spring-WS version, consult the Javadoc for that exact version.

### 7.1. Iterating Header Blocks and Comparing Full QNames

Java example using Spring-WS SOAP types:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public class HeaderLookup {

    private static final QName CORRELATION =
        new QName("urn:example:meta:v1", "CorrelationId");

    public static SoapHeaderElement findExactlyOne(
            SoapMessage message) {

        SoapHeader header = message.getSoapHeader();
        if (header == null) {
            throw new IllegalArgumentException(
                "SOAP Header is missing"
            );
        }

        SoapHeaderElement found = null;
        Iterator<SoapHeaderElement> blocks =
            header.examineAllHeaderElements();

        while (blocks.hasNext()) {
            SoapHeaderElement element = blocks.next();
            if (!CORRELATION.equals(element.getName())) {
                continue;
            }
            if (found != null) {
                throw new IllegalArgumentException(
                    "Duplicate CorrelationId header"
                );
            }
            found = element;
        }

        if (found == null) {
            throw new IllegalArgumentException(
                "Required CorrelationId header is missing"
            );
        }
        return found;
    }
}
```

This function returns **exactly one block with QName `{urn:example:meta:v1}CorrelationId`** and rejects missing or duplicate headers. This is a **lookup example** and does not implement SOAP Fault mapping or content validation. In a service with specific roles/actors, add checks verifying that the header block targets the current SOAP node rather than assuming every header in any role is processed identically.

### 7.2. Why Not Just Take the First Header?

A request may contain:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:other="urn:vendor:legacy"
    xmlns:meta="urn:example:meta:v1">
    <other:CorrelationId>legacy-1</other:CorrelationId>
    <meta:CorrelationId>corr-42</meta:CorrelationId>
</soap:Header>
```

If you simply grab the first header or match `localPart="CorrelationId"`, the server might mistakenly read `legacy-1`. Comparing full QNames skips `{urn:vendor:legacy}CorrelationId` and selects `{urn:example:meta:v1}CorrelationId`.

Header block order can matter for certain SOAP processing rules, but **a contract singleton header must never be identified solely by position**.

### 7.3. Cases Where the Header Is Not Found

There are three distinct kinds of absence:

1. **No SOAP Header container**: the message sent no header at all (depending on the SOAP implementation, an empty header object may still be returned).
2. **SOAP Header present, but no block matches the QName**: there may be headers in other namespaces or with other local names.
3. **Matching QName block present, but invalid content or role**: the element was found, yet fails the contract.

Define a policy for each case. For instance, `CorrelationId` may be optional and auto-generated by the server when absent; conversely, a `TenantId` used for authorization may need to be present and cross-checked with a trusted identity.

**Never treat the absence of a required header as a reason to accept another header sharing the same local name.**

## 8. Reading Header Content After Finding the Exact QName

QName comparison only identifies the **header type**, not its **value**. A properly named block can still contain an empty string, illegal characters, nested structures differing from the XSD, or untrusted caller data.

### 8.1. Example of a Simple Text SOAP Header

```xml
<meta:CorrelationId
    xmlns:meta="urn:example:meta:v1">corr-42</meta:CorrelationId>
```

If the contract defines `CorrelationId` as a restricted `xs:string` simpleType as in section 6, the server can read its text, validate regex/length, and attach the verified value to the log/tracing context.

However, if in practice the header carries nested XML:

```xml
<meta:CorrelationId xmlns:meta="urn:example:meta:v1">
    <meta:Value>corr-42</meta:Value>
</meta:CorrelationId>
```

this **no longer matches the simple-content form** allowed by the XSD in section 6. Never simply call `getTextContent()` on the whole subtree and consider it valid; that can mask structural violations.

### 8.2. Using JAXB to Unmarshal Structured Headers

For structured headers such as:

```xml
<meta:RequestContext xmlns:meta="urn:example:meta:v1">
    <meta:CorrelationId>corr-42</meta:CorrelationId>
    <meta:ClientCode>PARTNER-A</meta:ClientCode>
</meta:RequestContext>
```

design an XSD for `RequestContext`, generate a JAXB model, and unmarshal `SoapHeaderElement.getSource()` using an appropriate JAXB binding. If the root element generates as `JAXBElement<RequestContextType>`, verify the root QName before calling `getValue()`.

Benefit: schema rules become more explicit, yet you still need to **enable XSD validation or business validation** to enforce `minOccurs`, `maxLength`, `xs:pattern`, `xs:choice`, etc.

### 8.3. Avoid Whole-Envelope DOM Searches

This is a flawed approach:

```java
// Anti-pattern illustration; do not search for headers this way.
document.getElementsByTagName("CorrelationId").item(0);
```

Problems:

- Depends on the XML source's prefix/default namespace.
- May return an element inside the SOAP Body or another block.
- Does not check the full QName.
- Does not check duplicates, roles, or `mustUnderstand`.

If using DOM, iterate **strictly over direct element children of SOAP Header** and check `Element.getNamespaceURI()` + `Element.getLocalName()`, or use Spring-WS's namespace-aware APIs.

## 9. Using `EndpointInterceptor` to Read Headers and Store in `MessageContext`

In a system that must verify headers before invoking business logic, a **server-side `EndpointInterceptor`** is a useful extension point. The interceptor can read the SOAP request, locate the block by exact QName, validate content, and store a normalized value in `MessageContext` for downstream components.

### 9.1. Activity Flow

```mermaid
flowchart TD
    A["HTTP POST + SOAP Envelope"] --> B["MessageDispatcherServlet"]
    B --> C["MessageDispatcher / EndpointMapping"]
    C --> D["EndpointInterceptor.handleRequest"]
    D --> E{"Exactly 1 meta:CorrelationId?"}
    E -->|"No"| F["Contract error -> SOAP Fault per config"]
    E -->|"Yes"| G{"Content matches XSD/policy?"}
    G -->|"No"| F
    G -->|"Yes"| H["messageContext.setProperty"]
    H --> I["EndpointAdapter / @Endpoint"]
    I --> J["Response + interceptor.handleResponse"]
```

Remember that **endpoint interceptors typically run after endpoint mapping succeeds**. If the SOAP XML fails to parse or no endpoint matches, interceptors attached to that mapping might never run. For security headers that must be enforced prior to dispatch, design an appropriate security pipeline and verify interceptor coverage across all routing paths.

### 9.2. Example Checking Header by QName and Text Content

The following example focuses on finding a header and using `MessageContext`. It uses DOM transformation to extract text from a **simple-content header**; for complex headers, prefer JAXB/XSD validation over manual parsing.

```java
import java.util.Iterator;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public class CorrelationHeaderInterceptor
        implements EndpointInterceptor {

    public static final String PROPERTY =
        "orders.correlationId";

    private static final QName NAME = new QName(
        "urn:example:meta:v1", "CorrelationId"
    );

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint)
            throws Exception {

        if (!(context.getRequest() instanceof SoapMessage soap)) {
            throw new IllegalArgumentException(
                "SOAP request is required"
            );
        }

        SoapHeader header = soap.getSoapHeader();
        if (header == null) {
            throw new IllegalArgumentException(
                "CorrelationId is required"
            );
        }

        SoapHeaderElement match = null;
        Iterator<SoapHeaderElement> it =
            header.examineAllHeaderElements();

        while (it.hasNext()) {
            SoapHeaderElement element = it.next();
            if (!NAME.equals(element.getName())) {
                continue;
            }
            if (match != null) {
                throw new IllegalArgumentException(
                    "Duplicate CorrelationId header"
                );
            }
            match = element;
        }

        if (match == null) {
            throw new IllegalArgumentException(
                "Missing CorrelationId header"
            );
        }

        String id = textOfSimpleElement(match);
        if (!id.matches("[A-Za-z0-9._:-]{1,64}")) {
            throw new IllegalArgumentException(
                "Invalid CorrelationId value"
            );
        }

        context.setProperty(PROPERTY, id);
        return true;
    }

    private static String textOfSimpleElement(
            SoapHeaderElement element) throws Exception {

        TransformerFactory factory =
            TransformerFactory.newInstance();
        factory.setFeature(
            XMLConstants.FEATURE_SECURE_PROCESSING, true
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_DTD, ""
        );
        factory.setAttribute(
            XMLConstants.ACCESS_EXTERNAL_STYLESHEET, ""
        );

        Transformer transformer = factory.newTransformer();
        DOMResult dom = new DOMResult();
        transformer.transform(element.getSource(), dom);

        Node node = dom.getNode();
        Element root;
        if (node instanceof Document document) {
            root = document.getDocumentElement();
        } else if (node instanceof Element domElement) {
            root = domElement;
        } else {
            throw new IllegalArgumentException(
                "Unexpected header XML representation"
            );
        }

        if (root == null ||
                !NAME.getNamespaceURI().equals(
                    root.getNamespaceURI()) ||
                !NAME.getLocalPart().equals(root.getLocalName())) {
            throw new IllegalArgumentException(
                "Unexpected header QName"
            );
        }

        for (Node child = root.getFirstChild();
                child != null; child = child.getNextSibling()) {
            if (child.getNodeType() == Node.ELEMENT_NODE) {
                throw new IllegalArgumentException(
                    "Nested XML is not allowed in CorrelationId"
                );
            }
        }

        return root.getTextContent().trim();
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint)
            throws Exception {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint)
            throws Exception {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex)
            throws Exception {
        // Close span / clean up MDC if created per request.
    }
}
```

**Limitations of this example:**

- This only demonstrates **finding the QName and checking text**; it omits Spring bean registration, exception-to-Fault configuration, role/actor detection, and client/server authentication.
- `IllegalArgumentException` does not guarantee a contract-compliant SOAP Fault; an appropriate exception resolver/response interceptor is needed. Never expose raw sensitive internal error messages to partners.
- XML parser/transformer implementations have their own constraints; production deployments must harden everything from the message factory to JAXB/XML parsers, schema validation, and external resource access checks.
- Regex text validation is an illustrative policy for `CorrelationId`, **not a check of signatures, tokens, or identity authentication**.
- The code uses Java with `instanceof` pattern matching and a compatible Jakarta/Spring-WS stack. It only runs once the application has a SOAP context and the interceptor is registered.

### 9.3. Why Store It in `MessageContext`?

`MessageContext` holds the context for **one message-processing cycle**. Once validated, `CorrelationId` can be attached via:

```java
messageContext.setProperty(
    "orders.correlationId", "corr-42"
);
```

Another component in the same processing cycle can read it via:

```java
Object value = messageContext.getProperty(
    "orders.correlationId"
);
```

This is an **application property inside Spring-WS MessageContext**, neither a new XML header nor an HTTP header. For the client to see `CorrelationId` in the response, the server must **explicitly write the header block to the SOAP response** or publish another transport channel mechanism.

A value in `MessageContext` is not automatically persisted to a database or propagated to asynchronous threads. If using MDC/thread-local tracing, ensure cleanup at the end of every request, including SOAP Fault branches, to avoid leaking data across requests in a thread pool.

## 10. Reading a Specific Header in `@Endpoint`

Spring-WS also supports binding a SOAP header by QName in an endpoint method when compatible configuration/argument resolvers are active. A common form is the `@SoapHeader` annotation:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrderEndpoint {

    @PayloadRoot(
        namespace = "urn:example:orders:v1",
        localPart = "GetOrderRequest"
    )
    public void getOrder(
            @RequestPayload javax.xml.transform.Source request,
            @SoapHeader("{urn:example:meta:v1}CorrelationId")
                SoapHeaderElement correlationHeader) {

        // correlationHeader represents the header block
        // matching the declared contract QName.
        // Read/validate the block's Source before trusting data.
    }
}
```

This snippet only illustrates **header-parameter binding** without implementing a response; missing-header behavior and supported argument types must be verified against the Spring-WS version and endpoint adapter in use.

**When to choose which approach?**

| Approach | Best When | Notes |
| --- | --- | --- |
| `@SoapHeader` directly on endpoint | A method needs one specific header | Depends on argument resolver; validation and duplicate policy still need design |
| `EndpointInterceptor` | Multiple endpoints share header/correlation rules | Must be registered on the chain properly and cover every mapping |
| Dedicated WS-Security interceptor | Tokens, XML signatures, encryption, policies | Never manually parse `wsse:Security` via local-name search |
| HTTP filter | Handling HTTP headers/authentication before the servlet | Cannot treat HTTP headers as SOAP Header blocks |
| JAXB header model | Multi-field headers with clear schemas | Requires right global element QName, schema validation, and root binding |

Do not decide solely based on fewer lines of code. For security metadata or authorization-sensitive fields, favor dedicated mechanisms with full coverage and thorough tests.

## 11. Sending SOAP Headers from `WebServiceTemplate` on the Client

A Spring-WS client typically uses `WebServiceTemplate` to marshal the payload, build the SOAP Envelope, and transmit over HTTP(S). To add a custom SOAP Header, use a `WebServiceMessageCallback` before sending the message.

### 11.1. Keeping Payload Separate from Header

In a JAXB model generated from a business XSD:

```text
GetOrderRequestType
    -> ObjectFactory.createGetOrderRequest(...)
    -> SOAP Body root {urn:example:orders:v1}GetOrderRequest

CorrelationId
    -> SOAP Header block {urn:example:meta:v1}CorrelationId
```

Never add `CorrelationId` as a field on `GetOrderRequestType` just because adding an XML Header seems harder. Doing so alters the Body XSD contract and is not equivalent to a SOAP Header.

### 11.2. Example Callback Writing Validated Header XML

The snippet below uses `SoapHeader.getResult()` as the target for writing **one complete child header block**. To prevent XML injection, the input value is validated against `CorrelationIdType` rules before embedding in XML. When a JAXB model exists for the header, replace XML string construction with JAXB marshaling.

```java
import jakarta.xml.bind.JAXBElement;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.stream.StreamSource;
import java.io.StringReader;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

public class OrdersSoapClient {

    private final WebServiceTemplate template;
    private final ObjectFactory factory = new ObjectFactory();

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(String orderId, String correlationId) {
        if (correlationId == null ||
                !correlationId.matches("[A-Za-z0-9._:-]{1,64}")) {
            throw new IllegalArgumentException(
                "Invalid correlation ID"
            );
        }

        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId(orderId);
        JAXBElement<GetOrderRequestType> payload =
            factory.createGetOrderRequest(request);

        WebServiceMessageCallback callback = message -> {
            if (!(message instanceof SoapMessage soap)) {
                throw new IllegalStateException(
                    "SOAP message required"
                );
            }

            String headerXml =
                "<meta:CorrelationId " +
                "xmlns:meta=\"urn:example:meta:v1\">" +
                correlationId +
                "</meta:CorrelationId>";

            Transformer transformer =
                TransformerFactory.newInstance()
                    .newTransformer();

            transformer.transform(
                new StreamSource(new StringReader(headerXml)),
                soap.getSoapHeader().getResult()
            );

            // Set only per the SOAPAction published in the WSDL.
            soap.setSoapAction(
                "urn:example:orders:v1:GetOrder"
            );
        };

        return template.marshalSendAndReceive(
            "https://api.example.org/ws",
            payload,
            callback
        );
    }
}
```

**Conditions for this example:**

- `ObjectFactory` and `GetOrderRequestType` are hypothetical JAXB classes generated from the contract schema. `WebServiceTemplate` already has a compatible JAXB marshaller/unmarshaller, message factory, and sender for the SOAP version.
- `https://api.example.org/ws` and SOAPAction are illustrative endpoint/action values; check against the actual published WSDL.
- `correlationId` is strictly constrained to prevent markup injection. For complex or untrusted data, **never** concatenate XML strings; use JAXB or a safe XML writer.
- `TransformerFactory`/XML parser configuration and data processing limits must be hardened per production library/stack standards; this snippet demonstrates header-writing flow rather than a security implementation.
- SOAP Header API behavior across implementations can vary in detail when other header blocks already exist. Run integration tests with WS-Security/WS-Addressing if they are also added to the header.

A SOAP request after the callback may look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Prefix ordering or namespace declarations may vary depending on the XML serializer. What you must verify is the **QName of the header block and Body root**, along with contract content and attributes.

### 11.3. `SoapActionCallback` Only Sets Action, Not a Business SOAP Header

Spring-WS provides `SoapActionCallback` to set SOAPAction per binding. For example:

```java
new SoapActionCallback("urn:example:orders:v1:GetOrder");
```

This call **does not add** `meta:CorrelationId` to `soap:Header`. If you need to set both the action and an XML header, combine operations using a callback like section 11.2 or a tested client abstraction.

An HTTP `X-Correlation-ID` header also does not turn into a SOAP Header automatically. Bridging the two values is an application/gateway decision requiring precedence rules, trust controls, and validation.

## 12. Returning CorrelationId in SOAP Responses

Some protocols require the server to **echo** the client's correlation ID, or generate its own response tracking ID. This is not default JAXB endpoint behavior: the server must explicitly write the SOAP Header into the response.

### 12.1. Flow via `MessageContext`

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as Spring-WS server
    participant I as CorrelationHeaderInterceptor
    participant E as OrdersEndpoint

    C->>S: SOAP request + meta:CorrelationId=corr-42
    S->>I: handleRequest
    I->>I: Match QName, validate content
    I-->>S: MessageContext property=corr-42
    S->>E: @Endpoint executes GetOrder
    E-->>S: GetOrderResponse payload
    S->>I: handleResponse
    I->>I: Read property, create response header
    S-->>C: SOAP response + meta:CorrelationId=corr-42
```

If the response contract does not specify a `CorrelationId` header, unilaterally adding a new mandatory block (especially `mustUnderstand="1"`) can break older clients. When adding a response header, publish the rule clearly in WSDL/policy and test clients.

### 12.2. Response Header Example in an Interceptor

A `handleResponse` method can read the value stored in `MessageContext`:

```java
@Override
public boolean handleResponse(
        MessageContext context, Object endpoint) throws Exception {

    Object value = context.getProperty(
        CorrelationHeaderInterceptor.PROPERTY
    );

    if (!(value instanceof String id)) {
        return true; // Example policy: do not echo if no ID exists.
    }

    if (!(context.getResponse() instanceof SoapMessage response)) {
        return true;
    }

    String xml =
        "<meta:CorrelationId " +
        "xmlns:meta=\"urn:example:meta:v1\">" +
        id +
        "</meta:CorrelationId>";

    TransformerFactory.newInstance()
        .newTransformer()
        .transform(
            new StreamSource(new StringReader(xml)),
            response.getSoapHeader().getResult()
        );

    return true;
}
```

This is a **snippet meant to fit inside a properly imported and configured interceptor**, not a standalone Java class. It assumes `id` was already validated in `handleRequest` and the response is SOAP. To echo on **SOAP Faults**, add handling in `handleFault`/Fault responses per policy; do not assume `handleResponse` always runs for Faults.

### 12.3. Correlation IDs Must Be Treated as External Data

Even if a client sends a validly formatted `corr-42`, it carries no authentication or authorization meaning. When using the ID to correlate logs:

- Restrict length and characters to prevent log injection and resource exhaustion.
- Never use it directly as a security primary key or authorization check.
- Generate an internal ID when the header is missing/invalid per policy, while recording the link between client and server IDs.
- Never allow callers to spoof an ID to access someone else's logs or data using that ID alone.

## 13. Finding Headers via XPath or DOM: Always Use Namespace-Aware Matching

Sometimes you do not use Spring-WS `SoapHeaderElement` directly, needing XML XPath/DOM for validation or testing instead. The QName rules remain unchanged.

### 13.1. Correct XPath Must Bind Namespaces

Example expression:

```xpath
/soap:Envelope/soap:Header/meta:CorrelationId
```

In XPath 1.0, `soap` and `meta` are **expression prefixes**, mapped via the XPath engine's `NamespaceContext`:

```text
soap -> http://schemas.xmlsoap.org/soap/envelope/
meta -> urn:example:meta:v1
```

The source XML does not have to use these exact `soap`/`meta` prefixes. If the XML uses `s:Envelope` and `x:CorrelationId` with the same bound URIs, the XPath will still match.

### 13.2. Why Is XPath `//*[local-name()='CorrelationId']` Dangerous?

The expression:

```xpath
//*[local-name()='CorrelationId']
```

matches any element with local name `CorrelationId` in any namespace, position, and depth. It can capture:

- A header from another partner's namespace.
- A child nested inside `meta:Tracing`.
- A field coincidentally named `CorrelationId` in the SOAP Body.
- A spoofed element injected into a non-contract location.

To extract a header block, use **the path through SOAP Header + full QName**, then check cardinality.

### 13.3. Corresponding DOM API

A namespace-aware XML DOM parser provides:

```java
String namespace = element.getNamespaceURI();
String localPart = element.getLocalName();

boolean sameName =
    "urn:example:meta:v1".equals(namespace)
    && "CorrelationId".equals(localPart);
```

When traversing DOM, start at the exact `soap:Header` and inspect only **direct `Node.ELEMENT_NODE` children**, rather than searching at arbitrary depths. If `getLocalName()` returns `null`, verify that `namespaceAware` is enabled on the parser.

With SOAP 1.2 messages, `soap:Envelope` and `soap:Header` use a different namespace than SOAP 1.1; XPath/DOM code must be version-aware or rely on an appropriate SOAP abstraction.

## 14. Handling Header Cardinality and Ambiguity

Not every header is a singleton; however, when a contract requires **exactly one** `CorrelationId`, check for both absence and multiple copies.

### 14.1. Two Blocks with the Same QName

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <meta:CorrelationId>corr-42</meta:CorrelationId>
    <meta:CorrelationId>corr-999</meta:CorrelationId>
</soap:Header>
```

The safe handling for a singleton is to **reject ambiguity**. Never arbitrarily pick the first/last element or concatenate both values. That choice can be exploited if a proxy, security layer, and business service pick different copies.

### 14.2. Two Blocks with the Same Local Name but Different QNames

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1"
    xmlns:legacy="urn:vendor:legacy">
    <legacy:CorrelationId>legacy-1</legacy:CorrelationId>
    <meta:CorrelationId>corr-42</meta:CorrelationId>
</soap:Header>
```

For the contract QName `{urn:example:meta:v1}CorrelationId`, the message has **only one matching block**. Allowing another header with the same local name may be permitted by the SOAP service's extensibility policy; do not count it as a duplicate of the target QName.

### 14.3. Headers with Different role/actor

A SOAP intermediary and ultimate receiver can receive header blocks with different roles/actors. For an ultimate-destination business header:

- Check whether the block **targets the current node**.
- Understand default actor/role semantics for the SOAP version.
- Do not arbitrarily process or strip headers meant for another node.
- Enforce `mustUnderstand` on blocks targeting your node per protocol rules.

`findExactlyOne` in section 7 intentionally illustrates **QName matching + cardinality**; it does not yet inspect role/actor. In a system acting as a SOAP intermediary, extend checks for role targeting before accepting a block.

### 14.4. Missing Header vs Empty Value

```xml
<!-- No header block present -->
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"/>
```

```xml
<!-- Block present but empty text -->
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:meta="urn:example:meta:v1">
    <meta:CorrelationId/>
</soap:Header>
```

The first case does not match the QName; the second matches the QName yet violates `xs:minLength=1`/pattern if validation is enforced. Logs and SOAP Faults should distinguish **missing** from **invalid value**, though clients may receive a unified public error code to avoid leaking details.

## 15. WS-Addressing and WS-Security: Headers with Their Own Rules

### 15.1. WS-Addressing Action Has Its Own Standard QName

A SOAP Header may contain:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</wsa:Action>
```

The QName of this block is:

```text
{http://www.w3.org/2005/08/addressing}Action
```

The text content `urn:example:orders:v1:GetOrder` **is not the block's QName**; it is the WS-Addressing Action URI value.

If the client sends:

```http
SOAPAction: "urn:example:orders:v1:GetOrder"
```

then **HTTP SOAPAction** and **SOAP Header `wsa:Action`** are two separate data locations. If a binding/profile requires the two values to agree, validate per that profile; do not assume string equality is automatically checked by the framework in every configuration.

### 15.2. WS-Security Blocks Should Not Be Handled by Manual Text Search

A SOAP Header may contain:

```xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
    <!-- SecurityTokenReference, Signature, Timestamp... -->
</wsse:Security>
```

The outer QName of this block is:

```text
{http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd}Security
```

Yet finding `wsse:Security` **does not prove tokens or signatures are valid**. Use a WS-Security library such as WSS4J integrated with Spring-WS (when supported by the stack) to:

- Verify XML Signatures, references, canonicalization, and trust.
- Check timestamps/replay protection per policy.
- Apply encryption/decryption when required by contract.
- Manage credentials, certificates, keystores/truststores, and algorithms.
- Verify which SOAP Header/Body parts are required to be signed.

Never call `getElementsByTagNameNS("*", "Security")` and trust client-provided contents; that is a severe authentication flaw.

### 15.3. Right QName Alone Is Not Enough to Trust a Header

An unauthenticated client can still send:

```xml
<meta:TenantId xmlns:meta="urn:example:meta:v1">TENANT-ADMIN</meta:TenantId>
```

The Header has the right QName, yet **does not prove the caller belongs to that tenant**. Bind information to an authenticated identity or data protected by appropriate mechanisms. Correlation ID, TenantId, and business control headers **do not become true** simply by matching a namespace.

### 15.4. XML Signatures Can Break When Modifying Headers

If a header is signed, changing its contents, certain attributes, namespace contexts, or XML structure can invalidate the signature. Logging or correlation interceptors must not arbitrarily alter blocks covered by a signature.

Routing based on WS-Addressing Action or SOAPAction must also consider whether that metadata is authenticated/protected. A routing layer that selects the right QName while ignoring signature and authorization rules remains insecure.

## 16. Diagnosing Common Header and Namespace Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| XML has `<CorrelationId>` yet lookup misses it | Element is not in namespace `urn:example:meta:v1` | Print/compare full `QName` (namespace URI + local part) |
| Header uses prefix `x` instead of `meta`, string test fails | Test checks literal prefix instead of QName | Use namespace-aware matching |
| Server reads wrong ID from legacy header | Matching only local name or grabbing first element | Iterate direct header blocks, filter exact QName |
| Header has right QName yet treated as missing | Element actually sits under `meta:Tracing`, not a direct SOAP Header child | Inspect node position in the XML tree |
| XML parser reports unbound prefix | Missing `xmlns:meta` on element or ancestor | Confirm active namespace declarations in scope |
| Header found but data is schema-invalid | Empty, malformed nested XML, too long, or pattern mismatch | Validate XML content against XSD/header policy |
| Outcome depends on header order | Duplicate blocks share QName; code picks first/last | Count blocks per QName and reject ambiguity |
| Server receives right header name yet ignores it | Header targets a different SOAP role/actor | Check SOAP version, role/actor, and mustUnderstand |
| `MustUnderstand` Fault received | Mandatory header not processed by targeted node | Check header QName, role, `mustUnderstand`, and support policy |
| SOAP 1.2 header not found by XPath | XPath hardcodes SOAP 1.1 namespace | Bind exact SOAP 1.2 Envelope namespace |
| HTTP `SOAPAction` valid yet `wsa:Action` wrong | Two action signals in two distinct locations | Check binding/WS-Addressing profile and invariants |
| `wsse:Security` present yet authentication fails | Finding QName does not mean token/signature is valid | Check WSS4J processing, trust, and policy |
| JAXB fails to marshal header root | Model is a named type without root element binding | Use global element `JAXBElement`/`ObjectFactory` or proper binding |
| Client misses CorrelationId in response | Server only saved in `MessageContext`, never wrote SOAP response header | Check `handleResponse`/`handleFault` and WSDL response header |
| Another request's CorrelationId appears in logs | Missing MDC/thread-local cleanup or broken context propagation | Check request scope, `afterCompletion`, and concurrent tests |
| SOAP endpoint not called on header error | Interceptor/WS-Security rejected before adapter | Inspect layered logs, Faults, and interceptor ordering |
| HTTP 403/401 without SOAP Fault | HTTP filter/proxy blocked before SOAP processing | Check HTTP auth, CSRF, and gateway |
| HTTP 500 is HTML without SOAP Envelope | Servlet/proxy/server error | Check Content-Type/body and access logs; do not assume SOAP Fault |

### 16.1. First Three Questions When Lookup Fails

1. **Are we reading SOAP Header, HTTP header, or Body?** Confirm the data layer and Envelope position.
2. **What are the expected QName and actual QName?** Record exact `{namespaceURI}localPart`, not just prefixed names.
3. **Are we searching direct header blocks or all descendants?** Confirm the contract structure and block count.

Only then inspect roles, `mustUnderstand`, schema validation, security, and business logic.

### 16.2. Error Handling Rules Should Be Specified

For a required `CorrelationId`, an example policy could be:

| Scenario | Suggested Application Reaction |
| --- | --- |
| Missing block with right QName | Reject with documented SOAP Fault, or generate internal ID if contract allows |
| Exactly one block with valid value | Proceed; put value into tracing context |
| Multiple blocks with same QName | Reject; avoid first/last-wins |
| Block with same local name, different namespace | Do not treat as contract header; if contract QName is missing, apply "missing" policy |
| Empty or out-of-bounds value | Reject or handle per validation policy |
| Header targeting another role | Follow SOAP processing model; do not consume arbitrarily |
| Mandatory header left unhandled | SOAP MustUnderstand semantics matching SOAP version |
| Header carries invalid auth credentials | Security Fault/transport rejection per policy; never ignore and execute |

This table describes **design policies**, not automatic behavior of every Spring-WS installation. SOAP Faults, HTTP status codes, and content must be tested against your real SOAP version and resolver configuration.

## 17. Testing SOAP Headers over HTTP

### 17.1. Sending a Full SOAP 1.1 Envelope

Save to an illustrative file `get-order-with-header.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Assuming the Spring-WS server is running locally at `http://localhost:8080/ws` with a `GetOrder` endpoint handling headers per contract, send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order-with-header.xml
```

The command uses Bash syntax. On Windows PowerShell, use `curl.exe` and adjust quoting/line continuation. Hosts, WSDL/XSD, and services in this example must already be deployed before running; they do not exist automatically from this guide.

**Contract expectation:** the service receives the `{urn:example:meta:v1}CorrelationId` header and `{urn:example:orders:v1}GetOrderRequest` payload. If echoing correlation headers in responses, confirm the response contract publishes that mechanism. SOAPAction must match the actual WSDL; a WSDL generated from XSD may not share the exact action shown here.

### 17.2. QName and Structural Test Suite

| Case | SOAP Header Input | What to Verify |
| --- | --- | --- |
| H01 | `<meta:CorrelationId>corr-42</meta:CorrelationId>` with valid URI | Succeeds, extracts `corr-42` |
| H02 | Prefix changed to `x`, URI preserved | Still succeeds |
| H03 | Default namespace with valid URI | Still succeeds |
| H04 | Right local name, wrong namespace | Not treated as contract CorrelationId |
| H05 | Un-namespaced | Does not match required QName |
| H06 | No SOAP Header block | Applies missing-header policy |
| H07 | Two header blocks with same QName | Rejects duplicate when contract requires singleton |
| H08 | `CorrelationId` only under `meta:Tracing` | Not mistaken for a direct header block |
| H09 | Empty value | Rejected by validation if `minLength=1` required |
| H10 | Value over 64 characters | Rejected by validation |
| H11 | `mustUnderstand="1"` header targeting unsupported receiver | Verifies MustUnderstand Fault |
| H12 | Header targeting another SOAP actor/role | Handled per SOAP role model |
| H13 | Valid SOAP 1.2 Envelope | Uses matching media type, namespace, and role semantics |
| H14 | Only HTTP `X-Correlation-ID`, no SOAP Header | HTTP header not treated as SOAP block |
| H15 | Right QName but nested XML violating XSD | Rejected by schema/structure validation |
| H16 | Request with invalid WS-Security token | Rejected by security policy despite valid CorrelationId |

A test should verify **not just the response code**, but also:

- Was the business method actually invoked?
- Which header was selected (QName and role)?
- Was the correlation ID placed in the right request's logging context?
- Do error cases emit SOAP Faults matching version/policy?
- Was data from another namespace's header mistakenly read or logged?

### 17.3. SOAP Message-Level Testing with `MockWebServiceClient`

Spring-WS provides `MockWebServiceClient` to test endpoints at the message level without opening HTTP sockets. For headers, send the **complete SOAP Envelope**, rather than just the Body payload as in simpler tests.

Illustrative test scaffold:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withSoapEnvelope;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class OrderHeaderTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void acceptsCorrectCorrelationHeader() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(applicationContext);

        StringSource requestEnvelope = new StringSource("""
            <soap:Envelope
                xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
                xmlns:meta="urn:example:meta:v1"
                xmlns:ord="urn:example:orders:v1">
                <soap:Header>
                    <meta:CorrelationId>corr-42</meta:CorrelationId>
                </soap:Header>
                <soap:Body>
                    <ord:GetOrderRequest>
                        <ord:orderId>ORD-100</ord:orderId>
                    </ord:GetOrderRequest>
                </soap:Body>
            </soap:Envelope>
            """);

        StringSource expectedPayload = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        client.sendRequest(withSoapEnvelope(requestEnvelope))
              .andExpect(payload(expectedPayload));
    }
}
```

This is an **illustrative test fixture**, not runnable standalone: it requires `spring-ws-test`, JUnit, Spring test context, endpoints/mappings/interceptors, a business service with stubbed data, and a matching SOAP/JAXB stack. If your version of Spring-WS test provides a different API to build a full Envelope, use that version's request creator API.

**What the test above verifies:** for the sent message, the response Body matches the expected payload. It does **not** automatically prove header requirements such as duplicate policies or response header echoing are tested. Add assertions on interceptors/services, or a custom matcher reading the response header by QName.

### 17.4. Invariant Test: "Invalid Header Means Business Logic Does Not Run"

For a mandatory or security-relevant header, tests must check more than an exception:

```text
Given:
  Body root = GetOrderRequest with valid namespace
  Header = legacy:CorrelationId, missing meta:CorrelationId

When:
  Send SOAP request to endpoint

Then:
  Do not accept legacy header in place of meta header
  Do not invoke OrderService.getOrder(...)
  Return error per agreed contract
```

Similarly, for duplicate headers, verify **no side effects occur** if the contract rejects ambiguity. Use a business mock to assert the method was invoked 0 times.

### 17.5. Testing via Public URLs and Diverse Client Versions

Message-level tests cannot substitute for:

- TLS handshake / mTLS certificates.
- Reverse proxies, HTTP auth, forwarded headers, and servlet mappings.
- Different `Content-Type` headers between SOAP 1.1/1.2.
- Actual HTTP `SOAPAction`.
- Partner clients using different serializers/prefixes.
- WS-Security Signature/Encryption and header roles across multiple hops.

Therefore, add end-to-end tests using an independent client consuming the **actual published WSDL/XSD**. Never declare a service interoperable merely because internal Spring-WS mocks pass.

## 18. Hands-On Exercises with Answers

### Exercise 1. Two Prefixes, One QName

Given:

```xml
<m:CorrelationId xmlns:m="urn:example:meta:v1">corr-42</m:CorrelationId>
```

and:

```xml
<a:CorrelationId xmlns:a="urn:example:meta:v1">corr-42</a:CorrelationId>
```

**Question:** Do both elements have the same QName? Should you compare `m`/`a` or the namespace URI?

**Answer:** Yes. Both are `{urn:example:meta:v1}CorrelationId`. When looking up headers, compare the `QName` (namespace URI + local part); prefixes `m`/`a` are not contract identifiers.

### Exercise 2. Same Local Name, Different QName

Given:

```xml
<x:CorrelationId xmlns:x="urn:vendor:legacy">legacy-1</x:CorrelationId>
```

The contract requires `{urn:example:meta:v1}CorrelationId`.

**Answer:** Does not match. The element has QName `{urn:vendor:legacy}CorrelationId`. Do not fall back on `localPart` to read `legacy-1`.

### Exercise 3. Prefix Declared on Envelope

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <soap:Header>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </soap:Header>
    <soap:Body/>
</soap:Envelope>
```

**Question:** Does `xmlns:meta` need to appear directly on `CorrelationId`?

**Answer:** No. A namespace prefix declared on an ancestor remains in scope on descendants unless overridden. A namespace-aware parser resolves `{urn:example:meta:v1}CorrelationId` accurately.

### Exercise 4. Default Namespace and Attributes

```xml
<CorrelationId xmlns="urn:example:meta:v1"
               version="1">corr-42</CorrelationId>
```

**Question:** What are the QNames of the element and the `version` attribute?

**Answer:** The element is `{urn:example:meta:v1}CorrelationId`. The unprefixed `version` attribute belongs to the empty namespace (it does not inherit the default namespace). If the contract requires a qualified attribute, write it with an explicit prefix/namespace.

### Exercise 5. Is a Nested Header Considered a Header Block?

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:meta:v1">
    <meta:Tracing>
        <meta:CorrelationId>corr-42</meta:CorrelationId>
    </meta:Tracing>
</soap:Header>
```

**Answer:** The direct header block is `{urn:example:meta:v1}Tracing`; `CorrelationId` is a child inside it. If the contract requires a direct `CorrelationId` header block under SOAP Header, never use a descendant XPath search that conflates the two structures.

### Exercise 6. Duplicate Same QName

SOAP Header contains two `meta:CorrelationId` elements with `corr-42` and `corr-99`. The contract specifies exactly one block.

**Answer:** Reject due to ambiguity; never use first-wins/last-wins. Check QName cardinality and emit a SOAP Fault/application error per agreed policy.

### Exercise 7. Does `mustUnderstand` Replace Mandatory Header Checks?

Client omits `CorrelationId`. The WSDL/application contract requires the header.

**Answer:** No. `mustUnderstand` governs processing of a header block **that is present** and targeted at a SOAP node per protocol; it does not force clients to create a missing block. The server must check presence per the application contract.

### Exercise 8. Right QName, Empty Value

```xml
<meta:CorrelationId
    xmlns:meta="urn:example:meta:v1"/>
```

The XSD defines a type with `xs:minLength value="1"` and a pattern permitting only letters, digits, and specific punctuation.

**Answer:** The header QName is valid, yet the value fails XSD when validation runs. Lookup success **is not synonymous** with content validation success.

### Exercise 9. HTTP SOAPAction and XML WS-Addressing

```http
SOAPAction: "urn:example:orders:v1:GetOrder"
```

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:CancelOrder
</wsa:Action>
```

**Answer:** HTTP SOAPAction and SOAP Header `wsa:Action` live in two different layers/locations. Do not treat them as a single field. If the profile requires consistency, verify them and reject mismatches before executing operations with side effects.

### Exercise 10. Does Having `wsse:Security` Mean Authenticated?

A request contains `{...wssecurity-secext-1.0.xsd}Security` with an invalid XML signature.

**Answer:** No. Matching the QName only means the block was recognized, not that the signature, token, or certificate is valid. A WS-Security processor/interceptor, signature/trust validation, and policy checks are required; the request must be rejected if security requires it.

### Exercise 11. Does `MessageContext` Automatically Emit Response Headers?

An interceptor runs:

```java
context.setProperty("orders.correlationId", "corr-42");
```

**Question:** Will the client automatically see a `meta:CorrelationId` SOAP response header?

**Answer:** No. A `MessageContext` property is strictly server-side processing-cycle data. For the client to read a header, the server must explicitly write the block with the right QName into the SOAP response, respecting response contract and Fault handling rules.

### Exercise 12. SOAP 1.2 with a SOAP 1.1 XPath

A client sends a SOAP 1.2 Envelope, yet the test XPath uses:

```xpath
/s:Envelope/s:Header/meta:CorrelationId
```

where `s` is bound to `http://schemas.xmlsoap.org/soap/envelope/`.

**Answer:** The XPath finds nothing because SOAP 1.2 Envelope belongs to `http://www.w3.org/2003/05/soap-envelope`. Bind the namespace matching the SOAP version and keep Content-Type/processing pipeline consistent.

### Exercise 13. Valid Header Targeting Another Node

In an architecture with a SOAP intermediary, a `RoutingHint` header block uses a role/actor targeting the intermediary. The ultimate receiver also sees the message.

**Answer:** Do not assume the ultimate receiver should process every header with that QName. Check role/actor and SOAP version relay/`mustUnderstand` rules, and avoid stripping or altering headers meant for other nodes outside policy.

### Exercise 14. Receiving Only HTTP `X-Request-ID`

A gateway adds `X-Request-ID: http-42`, yet the SOAP Envelope has no `meta:CorrelationId`.

**Answer:** Do not treat an HTTP header as a SOAP Header block. If the system wants to bridge them, explicitly define the trust boundary and ID precedence/generation rules, then write the SOAP Header intentionally when required by contract.

## 19. Enterprise Deployment Checklist

| Item | Question to Confirm |
| --- | --- |
| Contract | Which headers are required/optional? What are the exact QNames, types, and cardinality? |
| Namespace | Are both namespace URI + local part compared, independent of prefixes? |
| Structure | Are only direct header blocks inspected when the contract expects direct blocks? |
| XSD/WSDL | Are global element schemas and `soap:header`/policies provided if codegen is needed? |
| Role/actor | Does the header target the current SOAP node? Are `mustUnderstand`/relay handled properly? |
| Validation | Are format, length, duplicate, missing, and nested-content checks enforced? |
| Spring-WS runtime | Are interceptors/header resolvers registered on the right context and endpoint mappings? |
| Response | Must the header be echoed in responses/Faults? Does it match the response contract? |
| JAXB | Does the generated `JAXBElement`/`@XmlRootElement` root QName match the contract? |
| WS-Addressing | Must `wsa:Action` be validated and consistent with SOAPAction? |
| WS-Security | Are signatures/tokens/certificates/replay verified rather than merely checking `wsse:Security` presence? |
| XML security | Do parsers/transformers disable external entities, DTDs, and bound resources? |
| Observability | Is correlation ID validated and safely logged, with proper request-scoped cleanup? |
| Tests | Do tests cover different prefixes, wrong namespaces, duplicates, nested elements, missing headers, roles, SOAP 1.2, and Faults? |
| Interoperability | Tested against published WSDL/XSD and independent partner SOAP clients? |

## 20. Summary

**Locating the right SOAP Header is an XML identification and contract-enforcement problem, not tag-name string matching.** In Spring-WS:

- HTTP headers and SOAP Headers are two distinct data layers.
- `SoapHeader` holds header blocks; look for **direct child elements with the exact QName**.
- A QName is defined by **namespace URI + local name**. Prefixes can change without changing QName; the same local name in a different namespace is a different element.
- Default namespaces apply to unprefixed elements in scope, **not automatically to unprefixed attributes**.
- `SoapHeaderElement.getName()` and `QName.equals(...)` identify the right block; follow up with presence, cardinality, role, and content checks.
- `mustUnderstand` is a SOAP header processing rule for targeted nodes; it **does not** replace mandatory-presence checks from the application contract.
- `EndpointInterceptor`, `@SoapHeader`, JAXB, and `MessageContext` serve distinct needs. Properties in context are **not automatically emitted in SOAP responses**.
- WS-Addressing Action, SOAPAction, and `wsse:Security` each have their own location and rules; **a matching QName alone never proves security**.
- Tests must cover varying namespaces/prefixes, duplicates, nested elements, SOAP versions, response headers, Faults, and operation authorization.

Concise mental model:

```text
Receive SOAP XML
    -> Identify SOAP version / Header container
    -> Iterate direct header blocks
    -> Compare {namespaceURI}localPart against contract QName
    -> Verify role, cardinality, mustUnderstand
    -> Validate content / security / business policy
    -> Store safe data in MessageContext or pass to endpoint
    -> Emit response header/Fault if required by contract
```

When multiple organizations integrate via SOAP, treat header QNames and their processing rules as a **tested communication contract**, rather than free-form XML presentation details.

### References

- [W3C — Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP Version 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — SOAP Version 1.2 Part 2: Adjuncts](https://www.w3.org/TR/soap12-part2/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — Web Services Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
