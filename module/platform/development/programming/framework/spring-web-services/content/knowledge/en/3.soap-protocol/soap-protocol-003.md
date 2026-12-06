# Application Payload and SOAP Envelope Are Two Different Layers

When developing SOAP services with **Spring Web Services (Spring-WS)**, a common misconception is treating the entire XML sent over the wire as the "business payload." In reality, the **SOAP Envelope** is the protocol-level wrapper, whereas the **application payload** is the business data placed *inside* the `SOAP Body`. These two layers have distinct namespaces, rules, and processing responsibilities.

This is foundational knowledge for the **SOAP Protocol** chapter, and it is especially important in the **contract-first** approach: using XSD to design data models, WSDL to describe services, JAXB to map XML–Java, Spring-WS endpoints/clients to exchange messages, and interceptors to handle schema validation, errors, or security. Understanding the boundary between the Envelope and the payload helps prevent endpoint routing failures, namespace errors, confusing SOAP Headers with HTTP headers, and issues during WS-Security integration.

## 1. Two XML Layers Coexisting in One Message

Suppose an ordering system needs to send a `GetOrderRequest` to look up order `42`. The data required for the business operation is simply the request along with the order ID:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/contracts/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

The XML snippet above is the **application payload**. It states "look up order 42," but by itself it does not indicate whether this is SOAP 1.1 or SOAP 1.2, what security headers are present, or how protocol errors must be represented.

When sending via SOAP 1.1, the system typically wraps the payload in a full `Envelope`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/contracts/orders/v1"
    xmlns:meta="https://example.com/integration/metadata/v1">

    <soap:Header>
        <meta:CorrelationId>req-00042</meta:CorrelationId>
    </soap:Header>

    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Here there are **three content scopes** to recognize:

- **`soap:Envelope`:** the root element per the SOAP specification, identifying this as a SOAP message and establishing the SOAP version via the Envelope's namespace.
- **`soap:Header`:** an optional section carrying metadata for message processing, such as correlation IDs, routing, or security.
- **`soap:Body`:** the container for the main content. In the successful request of this example, the `ord:GetOrderRequest` element inside Body is the actual **application payload** that the business endpoint processes.

`soap:Body` itself is **not synonymous** with the `GetOrderRequest` element. Body is the *container defined by SOAP*; `GetOrderRequest` is the *structured content defined by the business contract*. This distinction becomes even clearer when Body contains `soap:Fault` instead of a business response.

```mermaid
flowchart TB
    HTTP["HTTP(S): URL, Content-Type, HTTP headers"] --> SOAP["SOAP Envelope: SOAP version and structure"]
    SOAP --> HEADER["SOAP Header (optional): metadata, security, addressing"]
    SOAP --> BODY["SOAP Body: container"]
    BODY --> PAYLOAD["GetOrderRequest: business XML per XSD"]
    BODY -. "If a SOAP error occurs" .-> FAULT["SOAP Fault"]
```

This diagram is meant to separate responsibilities. When a Fault occurs, Body holds the Fault per SOAP rules; a `GetOrderRequest`/`GetOrderResponse` payload is not always present. HTTPS is the transport channel, not an XML element of the Envelope.

## 2. Namespaces Distinguish the "Protocol Wrapper" from the "Business Core"

XML allows elements to share the same local name while belonging to different namespaces. An element is uniquely identified by its **QName** (*qualified name*): the `{namespace URI}localName` pair.

In the request above:

| Element | Namespace URI | Who Defines It? |
| --- | --- | --- |
| `soap:Envelope` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 specification |
| `soap:Header` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 specification |
| `soap:Body` | `http://schemas.xmlsoap.org/soap/envelope/` | SOAP 1.1 specification |
| `ord:GetOrderRequest` | `https://example.com/contracts/orders/v1` | Business contract of the service |
| `ord:orderId` | `https://example.com/contracts/orders/v1` | Business XSD, with qualified element form |
| `meta:CorrelationId` | `https://example.com/integration/metadata/v1` | Metadata contract of the integration system |

Prefix names such as `soap`, `env`, or `ord` are merely aliases within the XML document. For example, `env:Body` is still the SOAP Body if `env` maps to the proper SOAP namespace. Do not match against hardcoded prefix strings; always compare the **namespace URI and local name**.

The QName of the payload element in this example is:

```text
{https://example.com/contracts/orders/v1}GetOrderRequest
```

This is precisely what Spring-WS typically uses to select an endpoint with `@PayloadRoot`. By contrast, the QName of the `Body` container is:

```text
{http://schemas.xmlsoap.org/soap/envelope/}Body
```

Therefore, mapping a business endpoint using `localPart = "Body"` is incorrect. You should also avoid placing `GetOrderRequest` into the SOAP namespace: the SOAP namespace is reserved for protocol elements, while the application namespace is for business data.

**A small change that causes a major error:** if a client sends `<ord:GetOrderRequest>` with `ord` pointing to `https://example.com/contracts/orders/v2`, that is a different QName. Even if `GetOrderRequest` and the inner fields look identical, a server configured for the `v1` namespace may fail to locate the endpoint or reject it during validation.

## 3. XSD Defines the Payload, While the SOAP Specification Defines the Envelope

In **contract-first** development, start with the shape of the business data. The following XSD declares the request and response:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/contracts/orders/v1"
           targetNamespace="https://example.com/contracts/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

The XSD specifies that the `GetOrderRequest` payload must contain `orderId` as a positive integer. It does not need to redeclare `soap:Envelope`, `soap:Header`, or `soap:Body`. Those elements belong to the SOAP standard and are handled by the SOAP runtime.

Against the XSD above, a valid request at the payload level is:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/contracts/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

The following request is still well-formed XML, yet **invalid against the business XSD**:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/contracts/orders/v1">
    <ord:orderId>-42</ord:orderId>
</ord:GetOrderRequest>
```

Because `xs:positiveInteger` does not accept negative numbers.

Conversely, an XML document containing a valid payload can still be an **invalid SOAP message** if it lacks `Envelope`, uses the wrong SOAP namespace, or places elements in the wrong position. These two kinds of validation must be kept distinct:

- **SOAP validation:** whether the message has a valid Envelope/Header/Body structure for the SOAP version, and whether mandatory headers are processed.
- **Business XSD validation:** whether the element inside Body has the exact structure, data types, sequence order, and namespace required by the contract.

In Spring-WS, `PayloadValidatingInterceptor` can be used to validate the XML payload against an XSD when configured. It does not replace full SOAP parsing, `mustUnderstand` processing, WS-Security, or transport-layer error checks.

### When Does Envelope Also Appear in a Schema?

Technically, it is possible to construct an XML Schema involving Envelope or validate the entire SOAP XML using XML tools. However, in contract-first Spring-WS service design, **business schemas typically focus on payload elements**, while the Envelope structure belongs to the SOAP specification and the SOAP stack. Putting `Envelope` directly into a business XSD usually creates unnecessary coupling to a specific SOAP version and makes data contract reuse harder.

## 4. WSDL Connects Business Elements to the SOAP Binding

XSD describes "what a valid payload looks like," whereas **WSDL 1.1** describes "what messages the service receives/returns and what mechanism transmits them." In the **document/literal** style, a `wsdl:part` typically references a global XSD element:

```xml
<!-- Excerpt inside a WSDL 1.1 document;
     prefixes ord, wsdl, and soap are declared in definitions. -->

<wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
</wsdl:message>

<wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
</wsdl:message>

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input message="tns:GetOrderInput"/>
        <wsdl:output message="tns:GetOrderOutput"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersBinding" type="tns:OrdersPortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation soapAction="urn:orders:GetOrder"/>
        <wsdl:input><soap:body use="literal"/></wsdl:input>
        <wsdl:output><soap:body use="literal"/></wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

`wsdl:part element="ord:GetOrderRequest"` points to the **application payload element**, not `soap:Envelope`. Meanwhile, `soap:binding` and `soap:body` describe how abstract messages map onto SOAP. A complete, usable WSDL 1.1 also requires sections such as `definitions`, `types`/XSD imports, and `service`/`port`/endpoint address. The snippet above focuses solely on the relationship between data and binding.

In the common document/literal design, the sender puts the `GetOrderRequest` element into the SOAP Body, and the receiver extracts that payload for processing. The term **"document/literal wrapped"** typically refers to a design convention where a document root element wraps the operation's parameters; it does not mean the SOAP Envelope is generated from the `GetOrderRequest` class.

Additional points to keep in mind:

1. WSDL can describe **SOAP Headers** using appropriate binding declarations, or be accompanied by security policies; not every header belongs inside the business payload XSD.
2. **Changing the payload XSD** can break the contract even if the WSDL operation name stays the same.
3. **Changing the SOAP binding/version** can make clients incompatible even when the XSD payload is unchanged.

## 5. SOAP Headers Are Not HTTP Headers

A SOAP message traveling over HTTP(S) typically has **two kinds of headers**: HTTP headers outside the XML and SOAP Headers inside the Envelope. They differ in both location and meaning.

Example of SOAP 1.1 communication at the HTTP level (illustrative):

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:orders:GetOrder"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="https://example.com/contracts/orders/v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Key distinctions:

| Component | Where Is It? | Typical Purpose |
| --- | --- | --- |
| HTTP `Content-Type` | HTTP request header | Identifies media type, charset, and content conventions |
| HTTP `SOAPAction` in SOAP 1.1 | HTTP request header | Indicates the action per the SOAP HTTP binding; must match endpoint/partner requirements |
| `soap:Header` | Inside the XML Envelope | Carries SOAP header blocks such as WS-Security or WS-Addressing |
| `soap:Body` | Inside the XML Envelope | Carries the business XML payload or a SOAP Fault |
| `ord:GetOrderRequest` | Inside the Body | Carries business data conforming to the XSD |

If **WS-Addressing** is used, a `wsa:Action` element may appear in the SOAP Header. `wsa:Action` is **different** from HTTP `SOAPAction`: both may coexist, yet they belong to separate layers and must be configured consistently per the contract.

HTTP headers like `Authorization` serve to secure HTTP access; they do not automatically become `wsse:Security` in the SOAP Header. Likewise, tokens/signatures in the SOAP Header do not automatically replace the requirement to establish an HTTPS connection or authentication mechanisms deployed at the HTTP layer.

## 6. SOAP 1.1 and SOAP 1.2 Use Different Envelopes

The Envelope namespace is a primary indicator for identifying the SOAP version.

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP Media Type | `text/xml` | `application/soap+xml` |
| Action over HTTP | HTTP `SOAPAction` per SOAP 1.1 HTTP binding | Can use the `action` parameter of `application/soap+xml` per SOAP 1.2 binding |
| Fault | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` with a different structure |

Condensed SOAP 1.2 Envelope:

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:ord="https://example.com/contracts/orders/v1">
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

**The business payload can stay the same** when switching between the two SOAP versions; what changes are the Envelope, binding, and transport rules. However, you cannot switch SOAP 1.1 to SOAP 1.2 simply by changing the media type string: client, server, Envelope namespace, SOAP message factory, and WSDL binding must all be compatible.

In Spring-WS, the component that creates/processes SOAP messages (such as a configuration based on `SaajSoapMessageFactory`) is responsible for the SOAP version. JAXB classes generated from the payload XSD should not need to know whether the Envelope is SOAP 1.1 or SOAP 1.2.

## 7. Which Layer Does Spring-WS Handle at Each Step?

Spring-WS encourages programming around the **XML payload**. This keeps business logic decoupled from SOAP Header, transport, or Envelope version details.

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant M as SOAP message factory
    participant I as Interceptor / security
    participant E as Spring-WS endpoint
    participant S as Business application
    C->>M: Java/XML payload + metadata
    M->>I: SOAP Envelope containing Body/Header
    I->>E: Valid SOAP message; extract payload from Body
    E->>S: Mapped GetOrderRequest
    S-->>E: GetOrderResponse
    E-->>M: Response XML payload
    M-->>C: Response SOAP Envelope
```

The diagram illustrates functional responsibilities and does not claim that every interceptor runs in one fixed order. Spring-WS executes request and response/fault processing steps in an order that depends on configuration.

### 7.1. Endpoint Routing by Payload Root

Example endpoint using request/response classes generated from XSD by JAXB/XJC:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String ORDER_NS =
            "https://example.com/contracts/orders/v1";

    private final OrderService orderService;

    public OrdersEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = ORDER_NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        return orderService.findById(request);
    }
}
```

In this example, `OrderService` is a custom business service; `GetOrderRequest` and `GetOrderResponse` represent JAXB models configured for the application. With payload-root-based endpoint mapping, Spring-WS selects the handler by QName:

```text
{https://example.com/contracts/orders/v1}GetOrderRequest
```

It does not route by `Envelope`, `Body`, full URL, or the Java method name `getOrder`. For Spring-WS to convert the payload into JAXB objects, the application must have a marshaller/adapter configuration compatible with the Spring-WS and JAXB versions in use.

**Path of an incoming request:**

1. The runtime receives the SOAP message and parses the Envelope according to the SOAP version.
2. Shared processing components may check headers, WS-Security, or the schema.
3. Endpoint mapping inspects the root element of the **payload inside Body** to select the matching `@PayloadRoot`.
4. The data mapper transforms the XML payload into a Java request object.
5. The endpoint invokes business logic and returns a response object; the runtime serializes the payload into XML and places it inside the response's SOAP Body.

If the request XML contains `<ord:GetOrderRequest>` but the `ord` prefix points to the wrong namespace, endpoint mapping can fail even when the business code is completely correct.

### 7.2. JAXB Marshalling Only Handles Business Content

JAXB can marshal a `GetOrderRequest` object into:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/contracts/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

JAXB **does not determine** outer parts such as `soap:Envelope`, HTTP `Content-Type`, security SOAP Headers, or the endpoint address. Those are handled collaboratively by the SOAP stack, client configuration, and interceptors/callbacks.

On the Spring-WS client side, `WebServiceTemplate` typically uses `Jaxb2Marshaller` to turn a Java object into the outgoing payload:

```java
import java.math.BigInteger;
import org.springframework.ws.soap.client.core.SoapActionCallback;

// webServiceTemplate is already configured with a marshaller, unmarshaller,
// and a SOAP message factory compatible with the target endpoint.

GetOrderRequest request = new GetOrderRequest();
request.setOrderId(BigInteger.valueOf(42));

GetOrderResponse response = (GetOrderResponse)
        webServiceTemplate.marshalSendAndReceive(
                "https://api.example.com/ws/orders",
                request,
                new SoapActionCallback("urn:orders:GetOrder"));
```

`SoapActionCallback` is used to set the SOAP 1.1 action in this integration case. The snippet does not automatically configure WS-Security, timeouts, or custom SOAP Headers; those requirements must be additionally configured/implemented per the contract. The Java type of `orderId` may vary depending on JAXB bindings and specific class generation settings.

### 7.3. Use the Right Component to Process Headers

Do not stuff `soap:Header` fields into the `GetOrderRequest` JAXB class just so an endpoint can read them. Instead, use:

- **Header-handling endpoint/interceptor:** for metadata such as correlation ID, routing, or access control criteria.
- **`Wss4jSecurityInterceptor`:** configured to verify/generate WS-Security per policy, including tokens, signatures, and encryption as appropriate.
- **`WebServiceMessageCallback` on the client:** to add headers or customize messages before sending.
- **Endpoint exception resolver:** to convert processing exceptions into valid SOAP Faults.

When using annotations to read SOAP Headers or manipulating `SoapMessage` directly, validate header namespaces and structures independently of the payload XSD.

## 8. SOAP Headers Can Control Processing, Yet Are Not Primary Business Data

A header may carry a `CorrelationId` to correlate logs across multiple services. It does not necessarily change how an order is looked up. Another header might demand **mandatory processing**:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:meta="https://example.com/integration/metadata/v1">
    <meta:PolicyCheck soap:mustUnderstand="1">
        strict
    </meta:PolicyCheck>
</soap:Header>
```

This is an **illustrative SOAP 1.1 fragment**, not a complete message. With `mustUnderstand="1"`, a SOAP node targeted by the header must understand and properly process that header block per SOAP rules; otherwise, the node may have to generate a `MustUnderstand` Fault. The `meta:PolicyCheck` header is merely a custom example, not a standard WS-* specification.

In SOAP 1.1, the `actor` attribute identifies the node/role handling the header; SOAP 1.2 uses the `role` concept and corresponding `mustUnderstand` rules. Therefore, mandatory SOAP Headers must never be arbitrarily stripped or ignored, even when the application payload is valid.

### WS-Security Operates on the Envelope Yet Can Protect the Body

Enterprise requirements like **WS-Security** typically place a `wsse:Security` element in the SOAP Header. This header may carry XML signature details, timestamps, tokens, or encryption metadata; the **signed/encrypted targets** can include the payload in the Body itself.

Thus, distinguish between:

- **Where security metadata lives:** typically the SOAP Header.
- **What is protected:** can include the SOAP Body and related headers.
- **Business semantics:** still come from the XSD payload once the message has been validly verified/decrypted.

Digital signatures require validating the signed data, algorithms, certificates/public keys, timestamps, and trust policies. Merely seeing `wsse:Security` in the Header is not enough to conclude the message is authenticated. With XML Encryption, Body data observed on the wire may be encrypted and only appear as the business XML payload after decryption.

**HTTPS/TLS** secures the transport channel; **WS-Security** secures at the message level. Systems traversing intermediaries may require both. This does not change the fundamental roles: the SOAP Envelope structures the message, and the payload describes the business request.

## 9. On Error: SOAP Fault Resides in Body, Yet Is Not a Business Response

A successful order lookup response might look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/contracts/orders/v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>42</ord:orderId>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

If the message cannot be processed, SOAP 1.1 may return a Fault:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/contracts/errors/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
            <detail>
                <err:ValidationError>
                    <err:code>INVALID_ORDER_ID</err:code>
                </err:ValidationError>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Here:

- `soap:Fault` is a protocol structure inside the SOAP Body.
- `faultcode` and `faultstring` are defined by SOAP 1.1; `detail` can hold detailed error information.
- `err:ValidationError` is an illustrative application error XML and **was not declared in the business XSD in section 3**. If contract-defined errors are desired, you must declare error elements/types and describe the corresponding `wsdl:fault`.
- A SOAP Fault is not equivalent to a `GetOrderResponse` with `status="ERROR"`. SOAP clients normally handle Faults through a dedicated fault mechanism.

SOAP 1.2 uses a different Fault structure, such as `Code`/`Reason`/`Detail` and `Sender`/`Receiver` codes instead of SOAP 1.1's `Client`/`Server` model. Fault resolver or interceptor configuration in Spring-WS must adhere to the SOAP version in use.

**Note on HTTP:** when SOAP runs over HTTP, the response carries an HTTP status code at the transport layer. Still, to determine whether the root cause is a SOAP error or a business error, you must inspect both the message and the Fault according to the actual binding; never inspect only the XML content or only the HTTP status while ignoring the other layer.

## 10. Tests Should Verify Each Layer Separately

When implementing contract-first SOAP endpoints and clients, tests can be divided into three groups to pinpoint exact root causes:

| Test Group | Input / Artifact | What to Verify |
| --- | --- | --- |
| **Payload XML/XSD** | Standalone `GetOrderRequest` element | Namespace, `orderId`, element order/data types, XSD constraints |
| **SOAP message** | Full `Envelope` containing Body/Header | SOAP version, Envelope structure, mandatory Headers, Faults, security |
| **Transport & binding** | HTTP request/response, WSDL | URL, Content-Type, SOAPAction/action, TLS, binding, and service address |

Specific scenarios to test:

1. **Valid payload:** send a request with `orderId=42` and XSD-matching namespace; the endpoint receives the value and responds with the expected payload type.
2. **Schema-invalid payload:** send `orderId=-42`. If server-side schema validation is enabled, the request must be rejected per the configured mechanism.
3. **Valid payload, wrong namespace:** use `v2` instead of `v1`; confirm the endpoint does not mistakenly process the request.
4. **Wrong Envelope version:** send a SOAP 1.2 Envelope to a SOAP 1.1-only endpoint; confirm the system returns an appropriate error response.
5. **Optional header:** add a correlation ID in the Header; confirm business logic still receives the payload cleanly.
6. **Mandatory unrecognized header:** send `mustUnderstand` targeting the corresponding node; verify Fault behavior per the spec and runtime config.
7. **WS-Security:** test valid/invalid signatures, expired timestamps, untrusted certificates; verify enforcement before business invocation.
8. **Faults:** trigger controlled input and server errors; confirm the client distinguishes a SOAP Fault from a business response.
9. **Independent client:** generate/initialize a client from the published WSDL; send real requests and compare wire XML against the contract.

In Spring-WS, **`MockWebServiceClient`** is useful for testing endpoints and payloads; **`MockWebServiceServer`** is useful for testing client-generated requests and simulated responses. Mock tests should be complemented with at least one real integration test over HTTP(S) using the partner's SOAP version, headers, and security when required by the system.

### Quick Diagnostic Workflow When a Request Fails to Reach Business Logic

```mermaid
flowchart TD
    A["Business logic not invoked"] --> B{"Did HTTP reach the right endpoint?"}
    B -- "No" --> C["Check URL, TLS, auth, proxy, Content-Type"]
    B -- "Yes" --> D{"Is SOAP Envelope valid?"}
    D -- "No" --> E["Check SOAP 1.1/1.2, namespace, Header/Body"]
    D -- "Yes" --> F{"Are security/headers accepted?"}
    F -- "No" --> G["Check tokens, signatures, mustUnderstand, WS-* policy"]
    F -- "Yes" --> H{"Does payload QName match endpoint?"}
    H -- "No" --> I["Check namespace and localPart of Body child"]
    H -- "Yes" --> J{"Does payload pass XSD and JAXB?"}
    J -- "No" --> K["Check XML structure, types, order, JAXB binding"]
    J -- "Yes" --> L["Check application logic and SOAP Fault mapping"]
```

This is a troubleshooting workflow and does not assert that all steps execute in the exact same sequence across every stack. For example, a security verification interceptor may run before data is unmarshalled.

## 11. Common Misconceptions and How to Fix Them

| Misconception | Why Is It Wrong? | Correct Understanding / Fix |
| --- | --- | --- |
| "The payload is the entire `soap:Envelope`." | The Envelope also contains containers, headers, and protocol details. | In standard document/literal APIs, the business payload is the XML element inside Body. |
| "The business XSD must declare `Envelope` and `Body`." | Those elements belong to the SOAP specification. | Define request/response elements in the business XSD; configure the SOAP stack for the Envelope. |
| "`@PayloadRoot` must accept `Body`." | Spring-WS maps by the QName of the payload's root element. | Use the business namespace and `GetOrderRequest`. |
| "Changing prefix `ord` to `x` breaks the message." | Prefixes are only aliases. | Inspect the mapped namespace URI; only changing the URI changes the QName. |
| "HTTP's `Authorization` header is `soap:Header`." | HTTP and SOAP are two separate layers. | Handle HTTP auth, SOAP Headers, and WS-Security at their respective layers. |
| "SOAP Header is only for logging." | Headers may enforce security or mandatory `mustUnderstand` processing. | Check roles, policies, and appropriate header-handling mechanisms. |
| "JAXB marshalling is enough to call SOAP." | JAXB generates the XML payload; it does not choose endpoints, SOAP bindings, or build all headers. | Use a SOAP message factory, `WebServiceTemplate`, and proper client configuration. |
| "If the payload is valid, the whole SOAP request is valid." | Envelope, Header, version, and transport can still be wrong. | Validate SOAP syntax, XSD, and integration policies separately. |
| "A SOAP Fault is a failed `GetOrderResponse`." | Fault has a specific SOAP structure. | Use fault-handling mechanisms and clearly contracted error conventions. |

### Advanced Case: Payloads with Binary Data

With SOAP using MTOM/XOP, a logical payload can carry binary data (e.g., an XSD `xs:base64Binary` field) via an optimization mechanism alongside MIME attachments. When inspecting the message on the wire, the content may appear as `multipart/related` with `xop:Include` pointing to the binary part, rather than a large base64 string embedded directly in the XML. This makes the **on-the-wire packaging** more complex, yet you must still separate **data payload**, **SOAP Envelope**, and **transport/MIME packaging**. MTOM does not turn a SOAP Header into a business payload.

## 12. Self-Check Exercises

**Scenario 1:** The client sends the element:

```xml
<x:GetOrderRequest xmlns:x="https://example.com/contracts/orders/v1">
    <x:orderId>42</x:orderId>
</x:GetOrderRequest>
```

The server declares `@PayloadRoot(namespace = "https://example.com/contracts/orders/v1", localPart = "GetOrderRequest")`. Does using `x` instead of `ord` break the mapping?

**Answer:** No. The QName remains identical because neither the namespace URI nor the local name changed.

**Scenario 2:** The payload is valid against the XSD, but the request's Envelope uses SOAP 1.2 while the server is configured for SOAP 1.1 only. Should the request still be processed by business logic just because the XML payload is valid?

**Answer:** No. SOAP version and binding checks are independent of XSD data validation; the runtime may reject the message before the endpoint ever receives the payload.

**Scenario 3:** A partner requires a WS-Security header with a signature covering the SOAP Body. Should you add a `<Signature>` element inside `GetOrderRequest` so JAXB generates it?

**Answer:** No. WS-Security must be handled at the SOAP message layer (typically via an interceptor and the SOAP Header), signing the exact parts required by policy. Do not alter the business payload XSD just to hold security protocol elements.

**Scenario 4:** The client receives a `soap:Fault` inside the Body. Should it be unmarshalled as a `GetOrderResponse`?

**Answer:** No. A SOAP Fault has its own format and handling mechanism, even though the `detail` section may carry error XML agreed upon by both parties via XSD/WSDL.

The most important lesson when developing SOAP with Spring Web Services is maintaining clear **boundaries of responsibility**: XML/XSD defines business data; WSDL connects data to operations and bindings; SOAP Envelope/Header/Body/Fault structure and govern the message; and JAXB, endpoints, clients, interceptors, and WS-Security implement contract-compliant processing. When these layers are designed and tested independently yet work together cohesively, SOAP integration across enterprise systems becomes far easier to maintain and interoperate.
