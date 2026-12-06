# The Relationship Between XML, XSD, WSDL, SOAP, and WS-* Standards

In enterprise systems, a SOAP service typically exchanges strictly structured messages so applications written in Java, .NET, or other languages can understand the same contract. **XML, XSD, WSDL, SOAP, and WS-*** solve different parts of this problem. They are closely related, yet do not replace one another.

This lesson belongs to the **Spring-WS Overview** section, laying the groundwork for developing **contract-first** SOAP services with Spring Web Services (Spring-WS): designing XSD schemas and WSDL contracts first, generating/mapping data with JAXB, implementing endpoints and clients, then adding error handling, security, and interoperability testing.

## 1. The big picture: what question does each standard answer?

Suppose a sales system needs to let an accounting system query an order by ID. Both sides must agree on *what data is sent*, *what valid data looks like*, *which operations the service exposes*, *how messages are packaged*, and *whether digital signatures or authentication are required*.

| Component | Primary role | Question the component answers | Example |
| --- | --- | --- | --- |
| **XML** (Extensible Markup Language) | Represents data using elements, attributes, and namespaces | "What does the message content look like?" | `<ord:orderId>42</ord:orderId>` |
| **XSD** (XML Schema Definition) | Defines structure and data-type constraints of XML | "Which XML is valid under the data contract?" | `orderId` is a positive integer; `status` belongs to an allowed set |
| **WSDL** (Web Services Description Language) | Describes service interface, messages, operations, bindings, and addresses | "What function to call, which message types to send/receive, and where?" | Operation `GetOrder` accepts `GetOrderRequest` |
| **SOAP** (Simple Object Access Protocol) | Defines how XML messages are wrapped and processed, including `Envelope`, `Header`, `Body`, `Fault` | "In what format are messages transmitted and processed?" | A SOAP Envelope containing `GetOrderRequest` in Body |
| **WS-*** (Web Services specification family) | Adds mechanisms such as message security, addressing, policies, and reliable delivery | "How are advanced enterprise integration requirements handled?" | WS-Security signs SOAP; WS-Addressing identifies messages |

Distinguish two vital relationships:

- **XML is syntax; XSD is the rulebook for XML.** A *well-formed* (syntactically valid) XML document is not necessarily *schema-valid* (XSD-compliant).
- **WSDL describes the contract; SOAP is the wire message format.** WSDL typically references elements/data types from XSD, while the SOAP Body holds the corresponding XML elements. SOAP can exist without publishing a WSDL, yet in contract-first integrations WSDL is the entry point for both sides to understand how to invoke the service.

```mermaid
flowchart TD
    A["Business case: order lookup"] --> B["XSD: elements, types, and constraints"]
    B --> C["WSDL: messages, operations, bindings, endpoints"]
    B --> D["JAXB/XJC: Java model from XSD"]
    C --> E["SOAP client consumes contract"]
    E --> F["SOAP Envelope over HTTP/HTTPS"]
    F --> G["Spring-WS endpoint handles SOAP Body"]
    D --> G
    H["WS-* per integration needs"] -. "Security, addressing, reliability" .-> F
```

The diagram illustrates the **flow of designing and using a contract**, not that XSD, WSDL, or JAXB must travel inside every SOAP request. Over the wire, the payload is primarily a SOAP message; WSDL/XSD are typically retrieved during integration or contract verification.

## 2. XML: the common language of messages

XML forms the syntactic foundation of both business payloads and the SOAP Envelope. An XML snippet can contain element names, values, attributes, and namespaces:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:GetOrderRequest xmlns:ord="https://example.com/schema/orders/v1">
    <ord:orderId>42</ord:orderId>
</ord:GetOrderRequest>
```

Here, `GetOrderRequest` and `orderId` are elements; `42` is a text value in XML. Prefix `ord` binds to namespace `https://example.com/schema/orders/v1`. The full identity of the element is its **QName** (*qualified name*), conceptually written `{https://example.com/schema/orders/v1}GetOrderRequest`.

**Prefixes can change without changing meaning**, as long as they still point to the same namespace URI. Conversely, two elements sharing the name `GetOrderRequest` in two different namespaces are treated as two distinct elements. In Spring-WS, this is especially important because endpoints are typically resolved by the `namespace` and `localPart` pair.

A namespace URI is a logical identifier; looking like a URL does not mean the XML processor must issue an HTTP request to that URI. The location used to load an XSD is a separate concept (such as `schemaLocation`).

Syntactically well-formed XML requires matching opening/closing tags, a single root element, and properly escaped content. However, an XML parser cannot tell on its own whether `orderId` may be negative or whether a response must include `status`. That is XSD's job.

## 3. XSD: the contract for shape and data types

XSD defines valid XML elements, appearance order, cardinality, and data types. Example data contract for the order lookup operation:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="https://example.com/schema/orders/v1"
           targetNamespace="https://example.com/schema/orders/v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderStatus">
        <xs:restriction base="xs:string">
            <xs:enumeration value="NEW"/>
            <xs:enumeration value="PAID"/>
            <xs:enumeration value="SHIPPED"/>
        </xs:restriction>
    </xs:simpleType>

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
                <xs:element name="status" type="tns:OrderStatus"/>
                <xs:element name="totalAmount" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Key meanings to read immediately from the XSD:

1. `targetNamespace` specifies the namespace of global declarations like `GetOrderRequest` and `GetOrderResponse`.
2. `elementFormDefault="qualified"` requires local elements declared in the schema (such as `orderId`, `status`) to carry the corresponding namespace.
3. `xs:sequence` requires child elements to appear in the exact defined order. In the response, `status` precedes `totalAmount`.
4. `xs:positiveInteger` rejects `0` or negative numbers during schema validation; `xs:decimal` represents exact decimal numbers in XML Schema syntax.
5. `xs:enumeration` restricts `status` to `NEW`, `PAID`, and `SHIPPED`.
6. Since `minOccurs` is omitted, its default is `1`: the listed fields are required. If optional fields are needed, design `minOccurs="0"` intentionally.

For example, `<ord:orderId>-1</ord:orderId>` is still well-formed XML, yet **invalid against the XSD** above. Likewise, `<ord:status>CANCELLED</ord:status>` is not in the allowed value set.

In **contract-first**, the integration team finalizes the XSD before implementing code. **JAXB/XJC** tooling can generate Java classes for marshalling (Java → XML) and unmarshalling (XML → Java); for instance, `xs:positiveInteger` usually maps to `BigInteger`, `xs:decimal` to `BigDecimal`, and `OrderStatus` to an enum. Exact generated classes depend on JAXB/XJC settings and library versions. **The Java model is an implementation of the contract, not a replacement definition for the XSD.**

Note: simply unmarshalling with JAXB **does not guarantee all XSD constraints were checked**. If rejecting schema-invalid messages is required, configure an explicit schema validation step.

## 4. WSDL: which XSD elements does the service contract use?

XSD suffices to describe *data*, yet does not state who calls whom, what the operation is named, or where the service lives. **WSDL** supplies that information. Spring-WS typically works with **WSDL 1.1** in SOAP systems.

Common components of WSDL 1.1:

| Component | Role |
| --- | --- |
| `types` | Contains or imports XSD definitions |
| `message` | Declares logical messages; in document/literal style, a `part` typically references a global XSD element |
| `portType` | Declares abstract interfaces and `operation`s with inputs/outputs |
| `binding` | Binds the interface to a concrete protocol, e.g., SOAP over HTTP, `document`/`literal` |
| `service` / `port` | Publishes concrete endpoints and access addresses |

The abbreviated WSDL 1.1 below uses the exact XSD elements from the previous example. Assume `orders.xsd` is published at a path resolvable via `schemaLocation`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.com/schema/orders/v1"
    xmlns:tns="https://example.com/ws/orders/v1"
    targetNamespace="https://example.com/ws/orders/v1"
    name="OrdersService">

    <wsdl:types>
        <xs:schema targetNamespace="https://example.com/ws/orders/v1">
            <xs:import namespace="https://example.com/schema/orders/v1"
                       schemaLocation="orders.xsd"/>
        </xs:schema>
    </wsdl:types>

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

    <wsdl:binding name="OrdersSoapBinding" type="tns:OrdersPortType">
        <soap:binding style="document"
                      transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetOrder">
            <soap:operation soapAction="https://example.com/ws/orders/v1/GetOrder"/>
            <wsdl:input><soap:body use="literal"/></wsdl:input>
            <wsdl:output><soap:body use="literal"/></wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoapPort" binding="tns:OrdersSoapBinding">
            <soap:address location="https://api.example.com/ws/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

Notice **there are two different namespaces** in the example: `ord` identifies *business data* from the XSD, whereas `tns` identifies *WSDL constructs* like messages and portTypes. This is normal. `soap:address` is the actual endpoint URL; a namespace URI cannot substitute for this URL.

`style="document"` and `use="literal"` mean the SOAP Body content follows literal schema-based XML structure. This is a widely used design choice to improve cross-platform interoperability. `soapAction` on a SOAP 1.1 binding is metadata/action used when calling over HTTP; it is **not identical** to the request element's QName, nor to the WS-Addressing `Action` field.

For partners to consume the WSDL, all imported/included XSDs must actually be reachable from where the contract is published. A syntactically valid WSDL referencing `orders.xsd` with an unresolvable path can still cause client code-generation tools to fail.

## 5. SOAP: the actual message sent over the wire

**SOAP** defines an XML-based message exchange format. A SOAP message has an outer `Envelope`, an optional `Header` for metadata, and a `Body` holding the payload or `Fault`. Example **SOAP 1.1** request:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/schema/orders/v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

Corresponding response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/schema/orders/v1">
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:status>PAID</ord:status>
            <ord:totalAmount>125.50</ord:totalAmount>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
```

Tracing from inside out:

1. `ord:GetOrderRequest` is a global element defined by **XSD**.
2. `GetOrderInput` in **WSDL** references that element and binds it to the `GetOrder` operation.
3. **SOAP Body** carries the request element; **SOAP Envelope** provides the standard message wrapper.
4. **The Spring-WS endpoint** receives and processes the Body payload, then returns the `GetOrderResponse` element described by XSD.

Over HTTP, SOAP 1.1 typically uses `Content-Type: text/xml` together with the `SOAPAction` HTTP header when required by the binding. SOAP 1.2 changes the corresponding conventions:

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common HTTP media type | `text/xml` | `application/soap+xml` |
| Action indicator over HTTP | HTTP `SOAPAction` (per binding) | Can sit in the `action` parameter of `application/soap+xml` |
| Fault structure | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` (and related elements) |

The two versions **cannot be swapped merely by changing Content-Type**. Envelope namespaces, fault rules, and bindings must align with each other and across client and server. SOAP commonly travels over HTTP(S), yet the SOAP model is not restricted solely to HTTP; the concrete transport must be supported and agreed upon by both sides.

### SOAP Faults are not ordinary HTTP errors

When unable to process a SOAP message, the service can return a **SOAP Fault**. Example SOAP 1.1 Fault shape:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/schema/orders/v1">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid orderId</faultstring>
            <detail>
                <ord:ValidationError>
                    <ord:code>INVALID_ORDER_ID</ord:code>
                </ord:ValidationError>
            </detail>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
```

`faultcode` classifies the error under SOAP 1.1 (such as `Client` or `Server`). `detail` can carry business error data; `ValidationError` in the example is an illustrative extension **not yet declared in the abbreviated XSD/WSDL above**. To publish a structured fault to partners, define the error element/type in XSD and declare a corresponding `wsdl:fault` when required by the contract. SOAP 1.2 uses a different fault representation (`Sender`/`Receiver`, `Code`/`Reason`/`Detail`).

HTTP status codes still matter at the transport layer, yet SOAP clients must read and interpret the *SOAP Fault* to determine protocol- and business-level error details. In Spring-WS, exceptions can be mapped to Faults using appropriate `EndpointExceptionResolver` implementations.

## 6. WS-*: extending enterprise integration capabilities

**WS-*** is an umbrella term for a family of specifications, **not a single protocol**. They typically add rules for the SOAP Header and message-processing steps. Not every system needs every specification; choosing specifications depends on the contract and partner requirements.

| Standard / family | Problem solved | Typical indicator |
| --- | --- | --- |
| **WS-Security** | Protects content and authenticates SOAP messages: XML signatures, XML encryption, security tokens, timestamps | SOAP Header containing `wsse:Security`, signatures, X.509 certificates, or policy-compliant tokens |
| **WS-Addressing** | Embeds routing/identity metadata directly inside the message | `Action`, `To`, `MessageID`, `ReplyTo` headers |
| **WS-Policy** / WS-SecurityPolicy | Expresses and publishes technical requirements/capabilities of an endpoint | Policy assertions requiring signing, encryption, or specific token types |
| **WS-ReliableMessaging** | Supports reliable message-level delivery via sequences/acknowledgements | Sequence IDs, acknowledgements, and lost-message detection/recovery |
| **WS-Trust**, **WS-SecureConversation** | Token issuance/exchange and security context establishment scenarios | Security Token Service or agreed security sessions |

An ordinary SOAP request may contain only an empty `Header`. When a partner requires WS-Security, `Header` can carry timestamps, tokens, and XML signatures. **Business XSD/WSDL still describes the payload**, while security policies and interceptors handle the additional message envelopes.

Example partial WS-Addressing header (illustrative only, not a complete message):

```xml
<soapenv:Header xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action>https://example.com/ws/orders/v1/GetOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:5c51bfe1-7fad-4338-9e55-cb93512e4b8b</wsa:MessageID>
    <wsa:To>https://api.example.com/ws/orders</wsa:To>
</soapenv:Header>
```

`wsa:Action` belongs in the WS-Addressing SOAP Header. In SOAP 1.1 over HTTP, `SOAPAction` is an HTTP header defined by the SOAP binding. Systems must configure both concepts consistently when used together, though they are not automatically the same field.

### How do TLS, certificates, and WS-Security differ?

**HTTPS/TLS** protects the connection channel between communicating endpoints. **WS-Security** can protect the SOAP message itself with XML signatures and encryption, helping preserve message integrity/authenticity across intermediaries in line with the designed trust model. Both mechanisms can be used simultaneously.

In X.509 certificate integrations, distinguish these roles:

- **Keystore and private key**: typically used by the sender to sign or by the receiver to decrypt, depending on design.
- **Certificate/public key/truststore**: used to verify signatures, encrypt for a recipient, or validate trust chains per policy.
- **Timestamps, replay protection, and key/certificate lifecycle**: requires checking time windows, nonces/message IDs where applicable, trust scopes, and certificate rotation/revocation procedures.

Merely declaring a policy in WSDL **does not cause a Spring-WS service to enforce that policy automatically**. Client and server must configure matching implementations, such as WS-Security interceptors backed by WSS4J, key management, and interoperability tests. Because WS-* specifications have multiple versions/profiles, align on versions, algorithms, and header placement with partners.

**WS-I Basic Profile** is frequently cited alongside SOAP to guide interoperability in how SOAP/WSDL/XSD are used, yet it is an *interoperability guideline/profile*, not an independent SOAP Header mechanism like WS-Addressing.

## 7. How the components connect in Spring Web Services

Spring-WS centers on **XML message/payload** processing and encourages **contract-first** design. Typical implementation flow:

1. Analyze business requirements and author an **XSD** with clear namespaces, requests/responses, data types, and compatibility rules.
2. Publish **WSDL 1.1** describing operations, inputs/outputs, SOAP binding, and endpoint; either maintain a static WSDL or use `DefaultWsdl11Definition` to generate a WSDL from XSD and config properties.
3. Generate data classes with **JAXB/XJC** and configure XML ↔ Java marshalling/unmarshalling; modern stacks use the `jakarta.xml.bind` JAXB package, while legacy apps may use `javax.xml.bind`.
4. Write a **Spring-WS endpoint** to receive matching payloads, invoke business logic, and construct schema-compliant responses.
5. Configure **interceptors** as needed for schema validation, controlled logging, or WS-Security; map exceptions to appropriate SOAP Faults.
6. Build a **SOAP client** (Spring-WS `WebServiceTemplate` or another compatible tool), test with real requests/responses, and verify the contract.

Example endpoint demonstrating how Spring-WS locates a handler by the QName of the first element in the SOAP Body:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.com/schema/orders/v1";
    private final OrderApplicationService service;

    public OrdersEndpoint(OrderApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
        // Application service executes business logic and produces an XSD-valid response.
        return service.findOrder(request);
    }
}
```

`GetOrderRequest` and `GetOrderResponse` in the code are JAXB-generated classes (imported into the project); `OrderApplicationService` is an illustrative business abstraction. The endpoint **does not need to parse raw XML strings manually** once payload conversion is configured. Spring-WS uses `@PayloadRoot` to route by QName; therefore, changing the namespace in a request can stop the endpoint from matching even if the local name stays `GetOrderRequest`.

A minimal dynamic WSDL configuration might look like this (assuming the Spring-WS servlet is registered at `/ws/*` and `orders.xsd` is on the classpath):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@EnableWs
@Configuration
public class OrdersWsConfig {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(new ClassPathResource("orders.xsd"));
    }

    @Bean(name = "orders")
    public DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition wsdl = new DefaultWsdl11Definition();
        wsdl.setPortTypeName("OrdersPort");
        wsdl.setLocationUri("/ws");
        wsdl.setTargetNamespace("https://example.com/ws/orders/v1");
        wsdl.setSchema(ordersSchema);
        return wsdl;
    }
}
```

With appropriate servlet mapping and configuration, the bean named `orders` can be published at a URL like `/ws/orders.wsdl`. Spring-WS's **auto-generated** WSDL may differ from the hand-written WSDL in the earlier example (message names, operation names, bindings, addresses). If a partner requires a fixed WSDL or complex policies/extensions, control the exact published WSDL artifact and test generating a client from that exact artifact. XSDs using `Request`/`Response` element name suffixes are commonly leveraged by dynamic WSDL generators to infer operations by convention; this is a configuration convention, not a mandatory rule of the WSDL standard.

On the client side, once `WebServiceTemplate` and `Jaxb2Marshaller` are configured for the JAXB classes, an invocation can look like:

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId(java.math.BigInteger.valueOf(42));

GetOrderResponse response = (GetOrderResponse)
        webServiceTemplate.marshalSendAndReceive(
                "https://api.example.com/ws/orders", request);
```

This snippet focuses on how the payload flows through the marshaller and `WebServiceTemplate`; bean setup, WS-Security authentication, timeouts, SOAPAction, or SOAP 1.2 must be configured per the actual contract. If the API requires HTTP `SOAPAction`, the client must set the right action (e.g., via `SoapActionCallback` in Spring-WS).

## 8. Checking validity and compatibility layer by layer

When a system reports "SOAP doesn't work," isolate the cause by layer. Checking sequentially from contract to runtime prevents fixing the wrong place:

| Symptom | Layer to check first | Common causes |
| --- | --- | --- |
| XML parser error | XML | Mismatched tags, unescaped characters, non-well-formed XML |
| Request rejected by validation | XSD | Wrong type, wrong `xs:sequence`, missing required element, wrong namespace |
| Client code-generation tool fails | WSDL/XSD | `wsdl:part` points to wrong element; `xs:import`/`schemaLocation` unresolvable |
| No handler endpoint found | SOAP Body / Spring-WS | Payload QName does not match `@PayloadRoot` or missing mapping |
| Client and server report version mismatch | SOAP binding | Incompatible SOAP 1.1/1.2 Envelope or Content-Type |
| Client receives SOAP Fault | SOAP / business | Bad request, business error handling, service failure, or fault mapping |
| Signature rejected | WS-Security | Wrong trust certificate/key, timestamp, signed element scope, or algorithm |
| Header/action rejected | WSDL binding / WS-Addressing | `SOAPAction`, `wsa:Action`, policy, or header version mismatch |

### A practical contract-first testing workflow

1. **Validate XSD** with valid requests/responses and intentional negative samples: `orderId=-1`, missing `status`, wrong element order, wrong namespace. In Spring-WS, `PayloadValidatingInterceptor` can validate payloads against XSD when properly configured.
2. **Inspect the published WSDL**: verify operation names, messages pointing to the right XSD elements, binding SOAP version, endpoint address, and reachability of all imports. Try generating an independent client from the live WSDL.
3. **Verify SOAP exchanges**: send requests using tools like SoapUI or HTTP tests, inspecting the full Envelope, Body, HTTP status, response, and SOAP Faults. Spring-WS `MockWebServiceClient` helps test endpoints inside the app; `MockWebServiceServer` helps test the client side.
4. **Verify policies/security**: send both messages with valid signatures/tokens and cases missing signatures, with skewed timestamps, or untrusted certificates. Logging configs must avoid recording passwords, tokens, and sensitive data.
5. **Test bidirectional compatibility**: retain golden request/response samples from integrated systems and re-test whenever XSD, WSDL, or WS-* settings change.

Certain contract changes demand special caution: changing namespaces or QNames usually stops existing clients from matching; adding required fields can break existing requests; reordering `xs:sequence` can trigger validation errors; adding enum values can sometimes break clients generated with a fixed set of values. Adding an optional element (`minOccurs="0"`) can reduce risk yet **does not guarantee** existing clients will handle every response. For APIs used by multiple partners, version schemas and WSDLs and run backward-compatibility tests before rollout.

## 9. Applying it: tracing a change from business requirement to wire message

Suppose the system wants to return an additional `currency` (e.g., `VND`) in `GetOrderResponse`. Trace across the layers:

1. **XSD:** decide the element name, data type, and whether it is required; weigh impact on existing clients. For example, add `currency` of type `xs:string` with `minOccurs="0"` at a defined position in `xs:sequence`.
2. **WSDL:** if the message already points to the `GetOrderResponse` XSD element, the operation name can stay unchanged, while the published contract artifact and schemas exposed by the WSDL must reflect the new definition.
3. **JAXB:** regenerate/update the Java model from the updated XSD; update the business mapper to populate `currency`.
4. **SOAP:** over-the-wire responses gain `<ord:currency>VND</ord:currency>` inside `GetOrderResponse`, matching the XSD namespace and order.
5. **WS-*/runtime:** if payloads are signed with WS-Security, signatures must be computed and verified over the updated message content; policies and compatibility rules must continue to hold.
6. **Testing:** confirm the updated schema, new clients, and supported legacy clients handle the response as expected.

This is the core of **contract-first with Spring Web Services**: XML/XSD/WSDL contracts align parties on message meaning and shape; SOAP carries messages across system boundaries; and WS-* adds necessary technical assurances. JAXB, endpoints, clients, interceptors, SOAP Faults, and testing are the implementation mechanisms that keep Java applications compliant with that contract in production.
