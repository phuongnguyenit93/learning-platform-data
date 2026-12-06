# How Data Contracts and Service Contracts Complement Each Other

When integrating a SOAP service between two enterprise systems, the questions "**What shape must the data have?**" and "**Which operations does the service expose, and how is data sent and received?**" are related yet distinct. A system can produce completely valid XML and still fail to invoke the service because it picked the wrong operation, wrong SOAP binding, or wrong address. Conversely, a fully published WSDL does not guarantee that every payload a client produces conforms to the XSD.

In the **SPRING_WEB_SERVICES** (Spring Web Services) module, the **contract-first** approach places these contracts at the center. They form the foundation for generating **JAXB** classes, writing **SOAP endpoints** and **SOAP clients**, handling **SOAP Faults**, configuring **interceptors**, implementing **XML security / WS-Security** with certificates, and testing cross-platform interoperability. This lesson focuses on how the **data contract (XSD)** and **service contract (WSDL)** complement each other through a consistent end-to-end example from design to operations.

## 1. Two Contracts Answer Two Different Sets of Questions

### Data Contract: XSD

**XML Schema Definition (XSD)** describes which XML documents or elements are valid:

- **Names and namespaces** of elements and attributes.
- **Data types**: `xs:string`, `xs:decimal`, `xs:dateTime`, or custom-defined types.
- **Structure and ordering**: `xs:sequence`, `xs:choice`, nested elements, lists.
- **Occurrence constraints**: `minOccurs`, `maxOccurs`, `nillable`.
- **Value domains**: `xs:enumeration`, `xs:pattern`, `xs:minInclusive`, etc.

XSD does not directly specify what URL the service listens on, which operations it offers, which SOAP version/binding it uses, or when a client should call an operation.

### Service Contract: WSDL

**Web Services Description Language (WSDL)** describes the interface a client needs to interact with a service. In **WSDL 1.1**, commonly used in Spring-WS/SOAP integrations, the main components are:

| WSDL 1.1 Component | Question It Answers |
| --- | --- |
| `types` | Where are the needed data types/elements described or referenced? |
| `message` | Which parts make up each request, response, or fault? |
| `portType` | Which operations and message exchange patterns does the service expose? |
| `binding` | Over which protocol and packaging format are operations transmitted? |
| `service` / `port` | At what concrete address is the binding published? |

WSDL can embed or reference XSD inside `types`. **WSDL defines how data is used in the service; XSD defines how that data is valid.**

| Question to Verify | Deciding Contract |
| --- | --- |
| Can `orderId` be empty? | XSD, plus stricter business rules if needed |
| Must the response include `status` in the exact order? | XSD |
| Does a `GetOrder` operation exist? | WSDL |
| Which request/response does `GetOrder` use? | WSDL referencing elements from XSD |
| Send via SOAP 1.1 document/literal or SOAP 1.2? | Binding in WSDL and corresponding implementation |
| Which URL does the client connect to? | WSDL `service/port` (may be overridden per deployment environment) |
| Is the caller authorized to view the order? | Security/business rules, not just basic XSD or WSDL |

> **Distinguish the levels:** an XML instance is an actual message; XSD is the contract for **the shape of the XML**; WSDL is the contract for **the service interface**. Each level has its own tests.

## 2. Complementary Relationship in a SOAP Transaction

Consider a partner wanting to query an order's status. The provider supports the `GetOrder` operation, accepting `GetOrderRequest` and returning `GetOrderResponse`. The partner needs to know **both what data is valid and how to send it**.

~~~mermaid
flowchart LR
    X["XSD<br/>Defines GetOrderRequest / GetOrderResponse"] -->|Referenced by| W["WSDL<br/>GetOrder operation, messages, binding, port"]
    X -->|Generates / maps| J["JAXB classes<br/>Java request / response"]
    W -->|Describes how to call| C["SOAP client"]
    J --> C
    C -->|SOAP Envelope| E["Spring-WS endpoint"]
    E -->|Reads and returns payload per XSD| J
~~~

In this typical flow:

1. The design team agrees on the **XSD** for payloads.
2. The **WSDL** references global elements from the XSD, wiring them to operations and bindings.
3. The client uses WSDL/XSD to generate or configure calling code; the server uses XSD to generate compatible JAXB classes.
4. At runtime, the client sends a **SOAP Envelope**. Spring-WS routes based on payload or endpoint mapping configuration; JAXB converts the payload to Java objects.
5. Both sides test actual exchanged XML against XSD, operation/binding/address against WSDL, and business semantics against accompanying documentation.

Important note: **WSDL is not a SOAP message** sent on every call. It is a contract description that clients typically read prior to integration or during code generation. Likewise, XSD is not business data; it is a rule set for validating data structure.

## 3. Contract-First Example: Starting from the Data Contract

We deliberately use two separate namespaces:

- Order data: `urn:example:orders:data:v1`.
- Service interface: `urn:example:orders:service:v1`.

Separating namespaces is not mandatory, but it helps distinguish **reusable data definitions** from a **specific service interface**. In the example, `orders.xsd` defines two root elements allowed inside the SOAP Body.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:data:v1"
           targetNamespace="urn:example:orders:data:v1"
           elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:minLength value="1"/>
            <xs:pattern value="[A-Z0-9-]+"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="OrderStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="PENDING"/>
            <xs:enumeration value="CONFIRMED"/>
            <xs:enumeration value="CANCELLED"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="ord:OrderIdType"/>
                <xs:element name="status" type="ord:OrderStatusType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Here, the data contract specifies:

- The request root QName is **`{urn:example:orders:data:v1}GetOrderRequest`** and the response root QName is **`{urn:example:orders:data:v1}GetOrderResponse`**.
- Every request must contain **exactly one** `orderId` because the default `minOccurs` and `maxOccurs` for `xs:element` are 1.
- `orderId` has at least one character and accepts only ASCII uppercase letters, digits, or `-` per the example pattern.
- The response requires `orderId` **before** `status` due to `xs:sequence`; `status` accepts only one of the three enumerated values.
- Because `elementFormDefault="qualified"`, local elements `orderId` and `status` also belong to the data namespace when appearing in an XML instance.

XSD only knows `PENDING` is a valid value; it **does not know** which business condition should return that status; that rule belongs to the service/domain.

### Valid and Invalid XML Examples

Valid payload:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:data:v1">
    <ord:orderId>O-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

Schema-invalid payload due to missing namespace on the child element:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:data:v1">
    <orderId>O-1024</orderId>
</ord:GetOrderRequest>
~~~

The two XMLs look nearly identical, yet `orderId` in the second example is in the **empty namespace**, violating `elementFormDefault="qualified"`. In SOAP integration, namespace/qualified-name errors routinely cause compatibility failures even when the text content is exact.

### Why Use Global Elements?

With common **document/literal** style, WSDL typically uses `wsdl:part` pointing to an XSD **global element**, such as `ord:GetOrderRequest`. This lets client and server agree on the exact root element inside the SOAP Body, instead of each side inventing its own wrapper.

`xs:complexType` defines a **structural type**; `xs:element` defines an **XML element with a concrete QName**. WSDL can reference either `element` or `type` depending on design, but `element` is especially important for document/literal style when cross-stack interoperability matters.

## 4. Adding WSDL: Turning Data into a Callable Service Interface

Once `orders.xsd` exists, `orders.wsdl` below illustrates WSDL 1.1 with **SOAP 1.1 document/literal**. The XSD file sits at the relative path `orders.xsd` from the WSDL; in a real project, ensure tools and servers can resolve that path.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:service:v1"
    xmlns:ord="urn:example:orders:data:v1"
    targetNamespace="urn:example:orders:service:v1"
    name="OrderService">

    <wsdl:types>
        <xs:schema targetNamespace="urn:example:orders:service:v1">
            <xs:import namespace="urn:example:orders:data:v1"
                       schemaLocation="orders.xsd"/>
        </xs:schema>
    </wsdl:types>

    <wsdl:message name="GetOrderInput">
        <wsdl:part name="parameters" element="ord:GetOrderRequest"/>
    </wsdl:message>
    <wsdl:message name="GetOrderOutput">
        <wsdl:part name="parameters" element="ord:GetOrderResponse"/>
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
                soapAction="urn:example:orders:service:v1/GetOrder"/>
            <wsdl:input>
                <soap:body use="literal"/>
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
                location="https://api.example.org/soap/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
~~~

Inspecting this WSDL reveals each concrete link:

| Component | Example Value | Relationship to XSD |
| --- | --- | --- |
| `xs:import` inside `types` | `urn:example:orders:data:v1` | Loads elements/types defined in `orders.xsd` |
| `GetOrderInput` | `ord:GetOrderRequest` | Request points to XSD **global element** |
| `GetOrderOutput` | `ord:GetOrderResponse` | Response points to XSD **global element** |
| `OrderPortType` | `GetOrder` operation | Pairs request and response into one logical operation |
| `OrderSoap11Binding` | `document` + `literal` + SOAP/HTTP | Defines how messages are packaged and transmitted |
| `OrderSoap11Port` | `https://api.example.org/soap/orders` | Concrete endpoint address for the binding |

Notice three names that are frequently confused:

1. **`GetOrder`** is the **operation name** in WSDL.
2. **`GetOrderRequest`** is the **global element name** in XSD.
3. **`GetOrderInput`** is the WSDL **message name** referencing the element.

These names are linked by WSDL definitions, but **are not the same concept**. A client code generator may generate a method named `getOrder` from the operation, while the JAXB object represents `GetOrderRequest`.

### Document/Literal Means More Than Just "Using XML"

`style="document"` and `use="literal"` apply to the **SOAP binding**: the SOAP Body contains XML conforming to elements/types described in the schema. In the common document/literal wrapped pattern, there is typically one global element representing the request and one global element for the response of an operation.

Do not infer that **all** SOAP services use document/literal or SOAP 1.1. A partner may use SOAP 1.2, another message style, or custom interaction policies. Clients must read the **actual binding**, including SOAP Envelope namespace, content type, `SOAPAction` if applicable, and Fault handling.

## 5. Runtime Messages Connect Both Contracts

With the WSDL/XSD above, a SOAP 1.1 request looks like:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:data:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>O-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

SOAP 1.1 response:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:data:v1">
    <soapenv:Body>
        <ord:GetOrderResponse>
            <ord:orderId>O-1024</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
    </soapenv:Body>
</soapenv:Envelope>
~~~

The two elements inside `soapenv:Body` have QNames matching the XSD. The WSDL places them in an **input/output relationship for the `GetOrder` operation**, defining the binding and endpoint. The **SOAP Envelope** adds protocol framing to transport the payload.

For SOAP 1.1 over HTTP, an example client sends:

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:service:v1/GetOrder"
~~~

Following the HTTP headers is the SOAP Envelope from the earlier example. This is **one illustrative binding**, not a requirement for all SOAP services. SOAP 1.2 uses a different Envelope namespace and content-type rules; the active WSDL/binding specification must be the deciding source.

### How Does Spring-WS Select an Endpoint?

Java example (assuming JAXB classes were generated from XSD and Spring-WS is configured):

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String DATA_NS = "urn:example:orders:data:v1";
    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = DATA_NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handle(@RequestPayload GetOrderRequest request) {
        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(orderService.findStatus(request.getOrderId()));
        return response;
    }
}
~~~

`@PayloadRoot` maps requests by the QName of the **XML root inside the SOAP Body**, not automatically by the WSDL operation name `GetOrder` or by URL like Spring MVC. `GetOrderRequest`/`GetOrderResponse` come from XML binding; exact JAXB configuration and Java classes depend on the code-generation tool.

**Conditions for both contracts to stay consistent:**

- XSD defines `GetOrderRequest`; WSDL `GetOrderInput` points to that exact QName.
- The SOAP client sends a Body with the matching root QName; the Spring-WS endpoint has a matching QName mapping.
- The response produced by the endpoint/JAXB is valid against `GetOrderResponse` and described in WSDL `GetOrderOutput`.
- The SOAP stack uses the exact SOAP version, transport, and endpoint required by the binding/port.

If you rename the XSD root to `FindOrderRequest` while leaving the WSDL pointing to `GetOrderRequest`, the bug is not just a JAXB class mismatch: **the two contract documents are out of sync**.

## 6. What Is Verified at Each Layer?

A request can pass through several independent verification steps:

~~~mermaid
flowchart TD
    A["HTTP / Transport<br/>right URL, TLS, authentication"] --> B["SOAP Envelope<br/>right version / headers"]
    B --> C["Operation / binding<br/>matches WSDL"]
    C --> D["XML Payload<br/>valid per XSD"]
    D --> E["JAXB binding<br/>XML ↔ Java objects"]
    E --> F["Business rules<br/>view permissions and order state"]
    F --> G["SOAP response / fault<br/>contract-compliant"]
~~~

This diagram is a **separation-of-responsibilities analysis**; it does not claim Spring-WS enforces all steps strictly in this order or validates every layer automatically. For example, an endpoint mapping may dispatch by payload QName before application-level XSD validation runs; enabling schema validation requires explicit configuration.

| Case | XSD | WSDL | Conclusion |
| --- | --- | --- | --- |
| `orderId` contains lowercase `o-1024` | Fails example pattern | Still describes the operation | Must reject or handle validation error |
| `orderId` matches pattern but request uses wrong SOAP version | Valid payload structure | Violates SOAP 1.1 binding | Protocol/binding error |
| Valid `GetOrderRequest` payload sent to non-existent URL | Valid | Address/deployment mismatch | Connection/routing error |
| XML valid per XSD but caller lacks permission to view order | Valid | Matching operation exists | Rejected by security/business policy |
| Client sends elements with `v2` namespace | Does not match v1 XSD | Message still points to v1 namespace | May fail endpoint mapping or be rejected |
| Response XML matches schema but wrong business status | Valid | Valid interface | Business logic bug requiring dedicated tests |

**A necessary condition is not a sufficient condition:** passing XSD validation does not guarantee invocation succeeds; successfully generating a client from WSDL does not guarantee runtime XML matches the contract or satisfies business rules.

## 7. Contracts Also Cover Faults and Interaction Semantics

### A SOAP Fault Is Not an Ordinary Business Response

If `orderId` does not exist, the service needs to distinguish that from `GetOrderResponse` returning a valid status. In SOAP, error conditions are typically communicated via a **SOAP Fault**. Illustrative SOAP 1.1 example:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid Order ID</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

SOAP 1.2 uses a different Fault structure (`Code`, `Reason`, `Detail`, etc.). A contract can define a **typed fault** using an XSD element for the fault detail and declaring `wsdl:fault` on the WSDL 1.1 operation with its corresponding binding. Client code generators can then recognize the declared fault type.

Not every error is fully represented with `wsdl:fault`; infrastructure, security, or dispatch errors can arise at the protocol layer. Therefore:

- XSD defines the structure of the **fault detail** when the service publishes typed errors.
- WSDL can declare faults belonging to an **operation**'s contract.
- Spring-WS uses exception resolvers/handlers to map exceptions to appropriate SOAP Faults; error-handling policy must be clearly defined.
- The API contract and business documentation must state when errors occur, whether to retry, and which errors are caller-side vs. system-side.

### What XSD/WSDL Do Not Express Completely

The two contracts are the foundation for machines to understand data and interfaces, but they do not replace:

- **Business invariants**: only the order owner may view status; canceled orders cannot be re-confirmed.
- **Idempotency and transactions**: whether a command can be safely retried, whether transaction ID keys are needed.
- **SLAs and operations**: timeouts, rate limits, retry/backoff, network outages.
- **Time rules**: datetime values pass XSD yet differ in timezone or interpretation.
- **Access rights**: authentication/authorization requirements, certificate issuance, and key lifecycle management.

These rules must be documented, tested, and governed alongside the contract. For standard requirements, WS-Policy/WS-SecurityPolicy can also be used when partners support them; never assume WSDL/XSD alone expresses all security rules.

## 8. Good Contract Design: Separated Yet Consistent

### 8.1. Define Data for Reuse

Instead of repeating an `OrderIdType` in every request/response, define it as a shared type in XSD. Simple types can capture stable data rules such as patterns, length bounds, and enumerations. Complex types can be reused when structures genuinely share the same meaning.

However, **do not force a single `Order` type for every operation** when requests and responses carry different semantics. For example, `CreateOrderRequest` may contain only user-supplied fields, while `GetOrderResponse` includes system-generated IDs and status. Separating them prevents accidentally granting write access to fields clients should not control.

### 8.2. Name Operations After Service Capabilities

An operation in WSDL should represent one clear behavior: `GetOrder`, `CreateOrder`, `CancelOrder`. Do not wrap arbitrary XML in a generic request and parse strings to guess the intended function.

Request/response types should align with operations and business rules, even when WSDL generators apply naming conventions. More important than naming is the exact link: **message → XSD element → operation → binding**.

### 8.3. Namespaces Are Technical Identities

A namespace URI may look like a URL or URN, yet it functions as an **identifier**, not necessarily a downloadable resource location. Changing the prefix does not change the QName if the URI and local name stay the same; changing the URI changes the QName. In contract-first SOAP, that change can break mappings at both endpoint and client.

### 8.4. Distinguish Optional, Nil, and Empty Strings

These three cases can differ semantically:

~~~xml
<!-- No note element -->

<ord:note xmlns:ord="urn:example:orders:data:v1"/>

<ord:note xmlns:ord="urn:example:orders:data:v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>
~~~

- **Absent:** valid only if the declaration allows it, typically via `minOccurs="0"`.
- **Empty element:** the element is present; content is an empty string or corresponding XML value, which must still satisfy the XSD type.
- **`xsi:nil="true"`:** valid only when the element declaration allows `nillable="true"`.

JAXB can represent absence vs. nil differently depending on generated classes, `JAXBElement`, and binding configuration. A seemingly tiny XSD change can alter serialization and client behavior.

### 8.5. Avoid Circular Dependencies Between Schemas

When splitting XSDs across multiple files and namespaces, use `xs:include` for schemas in the same target namespace and `xs:import` for schemas in different namespaces per XML Schema rules. Ensure schema paths are published and resolvable in both development and production environments.

Do not cram every definition into one giant WSDL if many schemas are reused; at the same time, do not fragment into overly complex imports that partners cannot fetch. A release must include **the entire bundle of WSDL + dependent XSDs**.

## 9. Contract Changes and Version Compatibility

With contract-first, **the contract is the public integration interface**, so every change must be evaluated for impact on both the data contract and service contract.

| Change | Affected Layer | Compatibility Risk |
| --- | --- | --- |
| Adding optional field `minOccurs="0"` to response | XSD, JAXB classes | Schema-compatible in theory, yet older clients may ignore or reject unexpected fields; must test |
| Adding enum value `REFUNDED` to `OrderStatusType` | XSD, JAXB binding, handling logic | Older clients may use closed enums and fail on the new value |
| Renaming `GetOrderRequest` to `FindOrderRequest` | XSD, WSDL message, endpoint mapping | Usually a breaking contract change |
| Changing namespace v1 to v2 | XSD and WSDL references | New QNames; usually requires a new endpoint/contract version |
| Adding operation `CancelOrder` | WSDL, new XSD request/response | Can be a backward-compatible extension for old clients if existing operations are untouched |
| Switching SOAP 1.1 to SOAP 1.2 | WSDL binding, SOAP stack/client | Protocol change; usually not directly compatible |
| Changing only endpoint URL between staging/production | `service/port` or client config | Deployment change; verify connectivity/TLS, not necessarily a data contract change |
| Requiring SOAP Body signing where previously unrequired | Security policy/interceptor, client | Changes call prerequisites even though payload XSD is unchanged |

There is no rule that **adding an optional field is always safe**: some generated clients run strict validators or bind against old schemas, and message semantics can shift. Compatibility conclusions must be verified by testing against active clients.

### Safe Change Workflow

1. **Identify the layer changing:** XSD only, WSDL only, binding, endpoint, fault, or security policy.
2. **Assess existing clients:** do they regenerate code, and do they depend on namespaces, enums, or field order?
3. **Run tests against old and new contracts:** sample requests/responses, positive/negative cases, SOAP Faults, signatures, and certificates.
4. **Manage versions:** for breaking interface changes, publish v2 with a matching namespace/WSDL or endpoint, keeping v1 active during migration when needed.
5. **Publish the full artifact set:** WSDL and all accompanying XSDs/imports; verify the actual public address.

A release containing a v2 XSD while WSDL still references v1 QNames is a **broken contract**. Similarly, updating the WSDL before the endpoint has the corresponding mapping lets clients generate against the new contract yet fail to reach the server.

## 10. Role of JAXB in the Contract Ecosystem

**JAXB is the bridge between XML ↔ Java objects**, not an independent source of service definition:

~~~text
orders.xsd
    └── JAXB codegen tool → GetOrderRequest / GetOrderResponse / ...

orders.wsdl
    └── SOAP client generator → service/port model, operation calls
        └── may reuse data classes generated from schemas

SOAP Body ↔ JAXB marshal/unmarshal ↔ Java endpoint/client
~~~

In Spring-WS, `Jaxb2Marshaller` is a common choice to map between XML and Java. In some projects, JAXB classes are generated directly from XSDs; in other toolchains, generating a SOAP client from WSDL also generates JAXB models from referenced schemas. Check configuration to avoid generating duplicate types across different packages for the same namespace.

Example of a mistaken assumption:

> We already have the Java class `GetOrderRequest`, so we can rename the field `orderId` to `orderCode` and the build stays green.

Not necessarily true. If annotations or JAXB code are edited while the public XSD/WSDL stays unchanged, runtime XML may stop matching the contract. Conversely, if the XSD changes without regenerating classes, client/server may process wrong data or fail unmarshaling.

**Preferred workflow:** design and review XSD/WSDL → generate JAXB/client code → implement endpoint/service → verify actual wire XML. Never edit generated classes as a substitute for updating the contract.

Java environment note: modern Jakarta JAXB stacks use the `jakarta.xml.bind` package, whereas older projects use `javax.xml.bind`. API, runtime, and generated code must belong to the same compatible generation. This difference is a code-generation/runtime configuration concern, **not a reason to arbitrarily alter XSD contract structure**.

## 11. Where Do SOAP Faults, Interceptors, WS-Security, and Certificates Fit?

Enterprise SOAP contracts usually require more than two XSD/WSDL files:

| Aspect | Where Defined/Controlled | Relation to Contract |
| --- | --- | --- |
| Request/response payload structure | XSD | Must match elements referenced by WSDL |
| Operations, messages, SOAP binding, endpoint | WSDL | Specifies how payloads are exchanged per service interface |
| Strongly typed fault detail | XSD + `wsdl:fault` when published | Clients can understand error shapes declared by the operation |
| Authentication/authorization | Application and connection security policies | May require tokens, mTLS, or other mechanisms |
| Signing and encrypting SOAP messages | WS-Security/WS-SecurityPolicy, interceptors | Affects SOAP Headers and message parts to protect |
| Certificates and keys | Keystore/truststore, operational policies | Used for TLS/mTLS, signatures, or encryption per requirements |
| Schema validation | Spring-WS interceptors or XML validators | Enforces runtime payloads against XSD |

**HTTPS/mTLS** protects the transport channel, while **WS-Security** can sign or encrypt parts of the SOAP message and carry message-level tokens. The two layers solve different needs; basic XSD/WSDL **do not automatically enable** them. You must configure Spring-WS interceptors, such as WSS4J-based solutions, and test actual policies with partners.

In particular, if the SOAP Body is signed, modifying data or namespaces after signing can invalidate the signature. XML canonicalization, XSLT, or JAXB transformations must sit in the proper place within the inbound/outbound pipeline to match how the system signs and verifies messages.

In Spring-WS, `PayloadValidatingInterceptor` is commonly used to validate payloads against XSD when configured; do not assume having an XSD means **every message is validated by default**. Likewise, SOAP Fault mapping and WS-Security must each be explicitly configured per contract requirements.

## 12. Testing Contracts Across Multiple Layers

Contract-first testing must prove both things: **the contract artifacts are usable** and **the service faithfully executes those artifacts**.

| Test Level | Goal | Example |
| --- | --- | --- |
| **XSD validation** | XML matches QName, order, types, cardinality | `GetOrderResponse` must have `status` in the enum |
| **WSDL resolve/parse** | Imports, messages, portType, binding, port are valid and resolve properly | Every `wsdl:part` element resolves to an XSD element |
| **Code generation** | Client/JAXB tools read the complete contract | Generating classes from XSD and client from WSDL succeeds |
| **Endpoint mapping** | SOAP Body root routes to the right Spring-WS endpoint | `GetOrderRequest` reaches the `handle` method |
| **Message integration** | Server returns proper Envelope, payload, Fault | SOAP 1.1 document/literal request/response |
| **Business contract** | Business rules and errors are honored | Non-existent order returns the defined error |
| **Security/interoperability** | WS-Security, signatures, certificates, partner SOAP stacks interoperate | Calling from a .NET/Java client and testing invalid signatures |
| **Regression/versioning** | Older clients continue working for backward-compatible changes | Testing v1 against an upgraded server |

### Testing the XSD Example with Counterexamples

Start with a valid response:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:data:v1">
    <ord:orderId>O-1024</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
</ord:GetOrderResponse>
~~~

One by one, replace `CONFIRMED` with `UNKNOWN`, omit `orderId`, swap the order of the two elements, or change namespace v1 to v2. A properly configured XSD validator must reject all of those variants under the stated schema.

Next, keep the valid payload but switch the SOAP Envelope from 1.1 to 1.2 while client/server require a 1.1 binding. This case illustrates why **XSD validation can PASS while protocol testing must FAIL**.

### Testing Tools in Spring-WS

- **`MockWebServiceClient`** sends SOAP requests to endpoints in tests and verifies responses, schemas, or Faults.
- **`MockWebServiceServer`** verifies that a client using `WebServiceTemplate` produces the right SOAP request and handles responses from a simulated server.
- SOAP client tools or WSDL code generators test service consumption from an independent party; test against the partner's target SOAP stack whenever interoperability is required.

Do not stop at unit testing Java methods. A method may return a valid `GetOrderResponse` in memory yet marshal the wrong namespace, return the wrong SOAP version, or be rejected by WS-Security policies on the wire.

### Test Checklist Before Handing Over a Contract

1. WSDL opens in the integration environment and resolves all XSD imports without depending on developer machine paths.
2. Client code generation from the **published artifact bundle** succeeds without manual edits to fix QNames.
3. Sample requests/responses validate against XSD; schema-invalid payloads are rejected under clear error conventions.
4. Operations, SOAP version, relevant HTTP headers, binding, and endpoint match the WSDL.
5. SOAP Faults for business and technical scenarios follow the proper format without exposing sensitive data.
6. Tokens, TLS/mTLS, certificates, and SOAP signing/encryption are tested against policy; never assume WSDL enables security automatically.
7. Existing deployed clients and previous versions are tested per the compatibility plan.

## 13. Design Exercise for Self-Assessment

**Scenario:** The `GetOrder` contract needs a new `updatedAt` timestamp field in the response and a new `CancelOrder` operation.

1. Determine whether `updatedAt` must be added to **XSD**, **WSDL**, or both. If added as optional, define what an absent field means and check impact on older clients.
2. Design `CancelOrderRequest` and `CancelOrderResponse` in XSD; add `wsdl:message` and the `CancelOrder` operation to `portType`. Do not forget the corresponding binding.
3. List the steps to prove a SOAP client generated from the WSDL can invoke both `GetOrder` and `CancelOrder`.
4. If the partner requires signing the SOAP Body and using X.509 certificates, explain why XSD/WSDL alone cannot enforce that security requirement and which interceptors/policies must be configured.
5. Suppose `CancelOrderResponse` is completely valid per XSD, yet the server returns `CANCELLED` for an order the caller does not own. Identify which layer this bug belongs to and what test suite needs to be added.

**Conclusion:** **XSD protects XML structure and data types; WSDL places those elements into a service interface with clear operations, messages, bindings, and endpoints.** Together they form the backbone of contract-first SOAP, yet they do not replace the SOAP runtime, JAXB, security policies, or business testing. Designing them together, releasing them in sync, and testing both data and invocation is essential for a stable, long-lived, compatible Spring Web Services integration.
