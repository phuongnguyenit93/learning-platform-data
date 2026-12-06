# SOAP and WSDL at the Conceptual Level of Messages and Service Contracts

## 1. What Problem Do SOAP and WSDL Solve in System Integration?

Suppose an enterprise needs its sales system to query order status from a shipping system. Both teams could build an API with an operation named **GetOrder**. Yet agreeing on an operation name alone leaves many critical questions unanswered:

- What structure must the client send in its message?
- Where are element names, data types, required fields, and element order specified?
- How are the service address and message transport mechanism described?
- When an order is not found, what error structure does the system return?
- Can a system written in Java accurately call a service written in .NET, and vice versa?
- How do both sides authenticate, sign messages, protect data, handle timeouts, and maintain version compatibility?

Within **API styles and interaction models**, SOAP and WSDL provide a classic approach widely seen in enterprise integration: **exchanging structured XML messages governed by an explicit machine-readable service contract**.

- **SOAP (Simple Object Access Protocol, historical name)** is an XML-based messaging protocol/framework. SOAP defines message structure, header extensibility, and SOAP-level error representation.
- **WSDL (Web Services Description Language)** is a machine-readable service description language specifying which operations a service exposes, their input/output messages, data types, protocol bindings, and network endpoints.
- **XML Schema (XSD)** describes the structure and data constraints of XML elements carried inside messages.

These three are related but **not synonymous**. SOAP is a **message format and exchange framework**; WSDL is a **contract document**; XSD is the **data schema** for XML elements. A SOAP message can exist without WSDL, and WSDL can describe non-SOAP bindings. In practice, SOAP + WSDL + XSD is a standard pairing.

**Lesson objectives:** read a SOAP Envelope, understand the main parts of WSDL, trace request–response and SOAP Faults, distinguish binding/message-style options, and identify security, reliability, performance, and compatibility requirements before committing to an integration contract.

## 2. The Big Picture: From Contract to Message

Conceptual flow:

~~~mermaid
flowchart TD
    A["Business need: order lookup"] --> B["WSDL contract"]
    B --> C["Operations / Messages"]
    B --> D["XML Schema (XSD)"]
    B --> E["Binding + Endpoint"]
    C --> F["Client/SDK builds SOAP request"]
    D --> F
    E --> F
    F --> G["Send XML over agreed transport"]
    G --> H["Server receives and validates message"]
    H --> I{"Processing succeeded?"}
    I -->|Yes| J["SOAP response / result payload"]
    I -->|No| K["SOAP Fault or transport-layer error"]
~~~

**WSDL is not sent inside every request.** Integrators typically obtain the WSDL/XSD during integration, use them to implement a client or generate a proxy/SDK, and then exchange SOAP messages conforming to the agreed structure.

It is also essential to separate **structural contracts** from **business and operational behavior**. WSDL can describe an operation accepting an order ID and returning a status, yet usually does not specify SLAs, requests-per-second quotas, retry policies, duplicate protection, per-order authorization, or version rollout rules. Both parties must publish those explicitly.

## 3. What Are the Parts of a SOAP Message?

A SOAP message is encoded as XML. Its core parts are:

| Part | Role | Required? |
| --- | --- | --- |
| **Envelope** | Root element identifying the document as a SOAP message and declaring the SOAP version via its namespace | Yes |
| **Header** | Holds processing metadata such as security, routing, correlation, or transaction extensions | Optional; may be omitted |
| **Body** | Holds business payload or a SOAP Fault | Yes |
| **Fault** | SOAP-defined error element; placed inside Body following the SOAP version's structure | Required when the message is a SOAP Fault |

Conceptual structure:

~~~xml
<soap:Envelope xmlns:soap="SOAP_ENVELOPE_NAMESPACE">
  <soap:Header>
    <!-- Contract-defined header blocks -->
  </soap:Header>
  <soap:Body>
    <!-- Business message or SOAP Fault -->
  </soap:Body>
</soap:Envelope>
~~~

This is a **structural skeleton**, not valid SOAP XML ready to send, since **SOAP_ENVELOPE_NAMESPACE** is merely a placeholder. A complete example with real namespaces appears in Section 5.

### 3.1. Envelope Identifies the SOAP Version

Two key namespace URIs:

~~~text
SOAP 1.1 Envelope:
http://schemas.xmlsoap.org/soap/envelope/

SOAP 1.2 Envelope:
http://www.w3.org/2003/05/soap-envelope
~~~

These two URIs **differ**. You cannot simply swap `Content-Type` while keeping the same Envelope and assume the server will accept the other version. If a client sends an Envelope mismatched with the endpoint's supported version, processing can fail before reaching business logic.

### 3.2. Header Carries Processing Semantics, Not Merely "Extra Info"

A SOAP Header can hold blocks identified by distinct namespaces. Example:

~~~xml
<soapenv:Header
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:common:v1">
  <meta:CorrelationId>req-20261127-001</meta:CorrelationId>
</soapenv:Header>
~~~

**CorrelationId** here is an application convention for correlating requests across services; SOAP does not require systems to use this name.

SOAP provides mechanisms such as **mustUnderstand** to mark header blocks that the targeted receiver must understand and process under the SOAP version's rules. If a mandatory block is not understood, the receiver may need to return a SOAP Fault instead of ignoring it. Consequently, adding a mandatory header can break compatibility with older clients or servers.

Never confuse a **SOAP Header** with an **HTTP header**:

- **SOAP Header** is XML **inside the Envelope**, which can be protected by message-level security standards.
- **HTTP Header** sits at the HTTP transport layer—such as **Content-Type**, **Authorization**, and **SOAPAction** in SOAP 1.1 HTTP binding.

### 3.3. Body Carries the Business Payload

In **document/literal** SOAP usage, the Body holds application XML elements governed by a published schema. For example, the **GetOrder** operation carries **GetOrderRequest**:

~~~xml
<soapenv:Body
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <ord:GetOrderRequest>
    <ord:orderId>ord_42</ord:orderId>
  </ord:GetOrderRequest>
</soapenv:Body>
~~~

The name **GetOrderRequest**, namespace **urn:example:order:v1**, and field layout are **conventions of this example service**, not built-in SOAP elements. SOAP provides Envelope/Body; XSD and the service contract define the business elements inside Body.

## 4. XML Namespaces: Qualified Element Names Matter More Than Prefixes

XML Namespaces distinguish elements sharing the same local name across different vocabularies.

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:order:v1">
  <ord:orderId>ord_42</ord:orderId>
</ord:GetOrderRequest>
~~~

Under namespace semantics, the root element is identified by the pair:

~~~text
{urn:example:order:v1}GetOrderRequest
~~~

The prefix **ord** could change to **o** and still resolve to the exact same namespace URI. Thus two XML documents differing only in prefix names can represent identical element names.

Conversely, changing the namespace URI from **urn:example:order:v1** to **urn:example:order:v2** creates a completely different XML element name even though the local name stays **GetOrderRequest**. This is a common reason SOAP endpoints report **unrecognized operation** or **deserialization failure** even when XML looks "identical" at a glance.

Always verify **namespace URI, element name, nesting structure, and data types**—not just seeing the text **GetOrderRequest**.

## 5. End-to-End Example: Looking Up an Order Using SOAP 1.1

Suppose system A needs to call system B's order-status lookup service.

**Illustrative business contract:**

| Property | Convention |
| --- | --- |
| Operation name | **GetOrder** |
| Request | Required non-empty string field **orderId** |
| Response | **orderId**, **status**, **amountMinorUnits** |
| Meaning of **amountMinorUnits** | Count of smallest currency units as a decimal string to avoid precision loss in large integers across platforms |
| Business error | **ORDER_NOT_FOUND** returned as a SOAP Fault per example contract |
| Message style | **SOAP 1.1**, **document/literal** style |
| Example transport | **HTTP POST over HTTPS** |
| Example address | **https://api.example.com/soap/orders** |

### 5.1. Request: A SOAP Envelope Over HTTP

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:order:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1"
    xmlns:meta="urn:example:common:v1">
  <soapenv:Header>
    <meta:CorrelationId>req-20261127-001</meta:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ord_42</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Layer-by-layer breakdown:

1. **POST /soap/orders** is the example endpoint address, not the operation name. SOAP does not require each operation to have its own URL.
2. **Content-Type: text/xml** is typically used for SOAP 1.1 over HTTP.
3. **SOAPAction** is a SOAP 1.1 HTTP binding header whose value is defined by the binding contract to indicate request intent.
4. **soapenv:Envelope** identifies SOAP 1.1.
5. **meta:CorrelationId** is optional application metadata in this example; the sample WSDL shown later describes the business payload and does not declare a formal `soap:header` requirement for this header.
6. **ord:GetOrderRequest** and **ord:orderId** are business elements governed by XSD.

The mapping between an **operation** and Body elements comes from the WSDL/binding. Here the operation is **GetOrder** while the Body element is **GetOrderRequest**. Never assume every SOAP service names the Body element identically to the operation.

HTTP snippets in this lesson omit message-framing headers such as **Content-Length** or **Transfer-Encoding** to focus on SOAP. Real HTTP clients and servers must still follow framing rules for the HTTP version in use.

### 5.2. Success Response

~~~http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <soapenv:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ord_42</ord:orderId>
      <ord:status>PAID</ord:status>
      <ord:amountMinorUnits>125000</ord:amountMinorUnits>
    </ord:GetOrderResponse>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Here **GetOrderResponse** is the element defined by the contract. The value **125000** is **XML element text**, not automatically an integer merely because it contains digits. XSD and business rules specify whether it represents a decimal-digit string, monetary amount, or other data.

**SOAP still receives HTTP responses**, yet the client must inspect the **XML Body** for business outcomes. Never treat HTTP **200** as proof every business field is valid; validate against schemas, required fields, and contract constraints.

## 6. How Does WSDL Describe a Service?

Conceptually, a **WSDL 1.1** document connects several layers of description:

| WSDL 1.1 Component | Question Answered | Example |
| --- | --- | --- |
| **types** | Which XML elements/data types are exchanged? | **GetOrderRequest**, **GetOrderResponse** in XSD |
| **message** | What parts make up an input or output message? | **GetOrderInput**, **GetOrderOutput** |
| **portType** | Which logical operations does the service expose? | **GetOrder** |
| **binding** | How are logical operations mapped to a protocol and encoding? | SOAP 1.1 document/literal over HTTP |
| **service** | Group of reachable service ports | **OrderLookupService** |
| **port** | Concrete endpoint referencing a binding | **OrderLookupPort** |
| **soap:address** | URL of the port for a SOAP HTTP binding | **https://api.example.com/soap/orders** |

Visualized as a flow:

~~~mermaid
flowchart TD
    T["types (XSD): GetOrderRequest / Response"] --> M["message: GetOrderInput / Output"]
    M --> P["portType: GetOrder"]
    P --> B["binding: SOAP 1.1 / document / literal"]
    B --> S["service + port: HTTPS endpoint"]
    S --> C["Client sends properly structured messages"]
~~~

This reflects **WSDL 1.1**. In **WSDL 2.0**, terminology and structure change—for example, using **interface** and **endpoint** rather than keeping all WSDL 1.1 element names. Real projects still frequently encounter WSDL 1.1, so verify **which WSDL version a service uses** before configuring tooling.

### 6.1. "Abstract Contract" vs. "Concrete Binding"

Two vital mental layers:

- **Abstract contract:** what operations exist, their input/output/fault messages, and their data types.
- **Concrete binding:** how messages sit inside SOAP, which SOAP version is used, which transport carries them, and which endpoint URL receives them.

Separating these layers allows one business interface to support multiple bindings. Still, **changing a binding or endpoint does not automatically keep clients compatible**; clients must support the exact SOAP version, transport, security policy, and deployment setup.

### 6.2. WSDL Does Not Replace Business Documentation

A WSDL may define **status** as **xsd:string** without clarifying whether valid values are **NEW**, **PAID**, **CANCELLED**, or others unless restricted in the schema. Nor does it document authorization rules, quotas, data retention, retry behavior, or support SLAs.

Therefore, always ship WSDL/XSD alongside **business semantics, error rules, authentication requirements, SLOs, versioning policies, and sample messages**.

## 7. WSDL 1.1 Example: Connecting Operation, XSD, and Endpoint

The example below is a **WSDL 1.1 contract using SOAP 1.1 document/literal** for the GetOrder service. It is an educational example with illustrative namespaces and endpoints, presenting all core components in one document.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    name="OrderLookupService"
    targetNamespace="urn:example:order:v1"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:order:v1">

  <!-- 1. XML Data Structures -->
  <wsdl:types>
    <xsd:schema
        targetNamespace="urn:example:order:v1"
        elementFormDefault="qualified">

      <xsd:element name="GetOrderRequest">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="orderId" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>

      <xsd:element name="GetOrderResponse">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="orderId" type="xsd:string"/>
            <xsd:element name="status" type="xsd:string"/>
            <xsd:element name="amountMinorUnits" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>

      <xsd:element name="OrderFault">
        <xsd:complexType>
          <xsd:sequence>
            <xsd:element name="code" type="xsd:string"/>
            <xsd:element name="message" type="xsd:string"/>
          </xsd:sequence>
        </xsd:complexType>
      </xsd:element>
    </xsd:schema>
  </wsdl:types>

  <!-- 2. Messages Exchanged -->
  <wsdl:message name="GetOrderInput">
    <wsdl:part name="parameters" element="tns:GetOrderRequest"/>
  </wsdl:message>

  <wsdl:message name="GetOrderOutput">
    <wsdl:part name="parameters" element="tns:GetOrderResponse"/>
  </wsdl:message>

  <wsdl:message name="GetOrderFaultMessage">
    <wsdl:part name="fault" element="tns:OrderFault"/>
  </wsdl:message>

  <!-- 3. Logical Operations -->
  <wsdl:portType name="OrderLookupPortType">
    <wsdl:operation name="GetOrder">
      <wsdl:input message="tns:GetOrderInput"/>
      <wsdl:output message="tns:GetOrderOutput"/>
      <wsdl:fault name="OrderLookupFault"
                  message="tns:GetOrderFaultMessage"/>
    </wsdl:operation>
  </wsdl:portType>

  <!-- 4. Binding Operations to SOAP 1.1 over HTTP -->
  <wsdl:binding name="OrderLookupSoap11Binding"
                type="tns:OrderLookupPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="GetOrder">
      <soap:operation soapAction="urn:example:order:v1/GetOrder"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
      <wsdl:output>
        <soap:body use="literal"/>
      </wsdl:output>
      <wsdl:fault name="OrderLookupFault">
        <soap:fault name="OrderLookupFault" use="literal"/>
      </wsdl:fault>
    </wsdl:operation>
  </wsdl:binding>

  <!-- 5. Service Endpoint Address -->
  <wsdl:service name="OrderLookupService">
    <wsdl:port name="OrderLookupPort"
               binding="tns:OrderLookupSoap11Binding">
      <soap:address location="https://api.example.com/soap/orders"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
~~~

### 7.1. Reading Each Section Along the Call Flow

1. **types:** XSD declares three root elements: **GetOrderRequest**, **GetOrderResponse**, and **OrderFault**.
2. **message:** messages reference XSD elements. In this document/literal pattern, each message has one **part** pointing to one element.
3. **portType:** operation **GetOrder** takes **GetOrderInput**, returns **GetOrderOutput**, and can raise **OrderLookupFault**.
4. **binding:** SOAP 1.1 uses **document/literal** style; **soapAction** maps the operation in the HTTP binding.
5. **service/port:** states the HTTPS endpoint and binding clients call.

When generating a client from WSDL, tooling may produce a method like **getOrder(orderId)** and build the XML automatically. However, exact language types, method names, and exception mappings **depend on the tool and version**. Never mistake generated SDK function names for the SOAP standard itself.

### 7.2. Details Intentionally Kept Simple

The sample WSDL uses **xsd:string** for status and amountMinorUnits. Production contracts should add XSD restrictions or explicit validation covering **allowed status enums**, **decimal-integer format**, **lengths**, **value bounds**, and **currency units**.

Likewise, **CorrelationId** in the SOAP Header from Section 5 is illustrative metadata **not declared in the WSDL binding via `soap:header`**; do not expect code generated from this WSDL to require or emit that header automatically.

WSDL documents can also **import external XSD/WSDL files** instead of inlining everything. During integration, ensure imported paths remain stably hosted and reachable from the client's network environment.

## 8. SOAP Fault: Message-Level Error Contract

When an operation fails, SOAP defines a dedicated error structure called a **Fault**. In **SOAP 1.1**, an error looks like:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/xml; charset=utf-8

<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:order:v1">
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Order not found</faultstring>
      <detail>
        <ord:OrderFault>
          <ord:code>ORDER_NOT_FOUND</ord:code>
          <ord:message>OrderId ord_42 does not exist.</ord:message>
        </ord:OrderFault>
      </detail>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Core **SOAP 1.1 Fault** fields:

| Field | Meaning |
| --- | --- |
| **faultcode** | Protocol/processing fault classification, e.g., **Client**, **Server**, **MustUnderstand**, **VersionMismatch** |
| **faultstring** | Human-readable error description |
| **faultactor** | Optional element identifying the actor that caused the fault |
| **detail** | Details specific to Body processing, which may hold service-defined XSD business fault elements |

In the example, **ORDER_NOT_FOUND** is a service-defined business code, **not a standard SOAP faultcode**. Over HTTP in SOAP 1.1, SOAP processing faults normally accompany **HTTP 500** with a SOAP Fault body. However, HTTP errors occurring before the SOAP layer—such as gateway auth failures, missing endpoints, or transport errors—may **carry no SOAP Envelope**. Contracts must clarify this so clients do not blindly try to parse every HTTP error response as a SOAP Fault.

### 8.1. SOAP 1.2 Uses a Different Fault Structure

SOAP 1.2 uses elements such as **Code**, **Reason**, **Node**, **Role**, and **Detail**. Abbreviated example:

~~~xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">Invalid request</env:Text>
      </env:Reason>
    </env:Fault>
  </env:Body>
</env:Envelope>
~~~

Never put SOAP 1.1 **faultcode/faultstring** elements inside a SOAP 1.2 Envelope. Client stacks must match the SOAP version when parsing faults. Also note that **Sender** and **Receiver** in SOAP 1.2 do not share the same names as **Client** and **Server** in SOAP 1.1.

### 8.2. Which Error Categories Must Be Documented?

For an integrated SOAP API, distinguish at minimum:

- **Structural/message errors:** missing required elements, wrong types or namespaces, mismatched Envelope version.
- **Business errors:** unknown order ID, disallowed state transition, limit exceeded.
- **Authentication/authorization errors:** invalid credentials, invalid signatures/mandatory headers, insufficient permissions.
- **Infrastructure errors:** timeouts, closed connections, unavailable dependencies, gateway errors lacking SOAP Faults.
- **Concurrency errors:** resource version changed before update, requiring conflict detection.

**Do not treat every error with a retry.** Retrying a request missing a required element will not fix it. For write operations, a timeout can happen after the server executed the action; clients need idempotency rules or status lookup before retrying.

## 9. Distinguishing SOAP 1.1 and SOAP 1.2 Over HTTP

| Criterion | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope namespace | **http://schemas.xmlsoap.org/soap/envelope/** | **http://www.w3.org/2003/05/soap-envelope** |
| Typical HTTP Content-Type | **text/xml** | **application/soap+xml** |
| Action in HTTP binding | Usually via **SOAPAction** header | Can use the **action** parameter on **application/soap+xml** |
| Fault structure | **faultcode**, **faultstring**, **detail** | **Code**, **Reason**, **Detail**, and related elements |
| Example WSDL binding extension | SOAP 1.1 extension in WSDL 1.1 | Requires corresponding SOAP 1.2 extension/binding |

HTTP example with SOAP 1.2:

~~~http
POST /soap/orders HTTP/1.1
Host: api.example.com
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:order:v1/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="urn:example:order:v1">
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ord_42</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
~~~

This SOAP 1.2 example **does not match the SOAP 1.1 binding in Section 7's WSDL**; to support both versions, a service must agree on and publish separate matching bindings/endpoints. Never tweak headers and namespaces arbitrarily against a service publishing only one version.

## 10. Document/Literal, RPC, and What "SOAP Style" Means

Saying "it's a SOAP service" still does not specify exact Body structure. Common WSDL/SOAP binding options include:

| Style | Concept | What to Watch |
| --- | --- | --- |
| **Document/literal** | Body holds application XML elements described directly by XSD | Widely used for cross-platform interoperability; verify exact root element and namespace |
| **RPC/literal** | Body represents an RPC call where parameters/operations map per binding rules | Seen in older services; must follow RPC mapping conventions |
| **RPC/encoded** | Uses historical SOAP encoding model | Prone to tooling incompatibilities; rarely recommended for new integrations |

**Document/literal** is used in our examples to emphasize that messages are **schema-validated XML documents**, not "a raw serialized Java method call" sent over the wire.

In many codebases, developers still call SOAP via a proxy resembling a local function call. Yet **the SDK's function-call ergonomics** differ from **the actual wire message format**.

SOAP is commonly used for request–response, though its messaging model and WSDL support other exchange patterns depending on version and binding. Never assume every SOAP operation is a synchronous HTTP POST returning final data immediately. Contracts must specify response mechanics, deadlines, and completion criteria.

## 11. How XSD Expresses Required Fields, Nulls, and Lists

Because SOAP messages are XML, data structures are typically constrained with XSD rather than JSON Schema.

Example local declaration of element **note** inside an **xsd:sequence** of a complex type:

~~~xml
<xsd:element name="note"
             type="xsd:string"
             minOccurs="0"
             nillable="true"
             xmlns:xsd="http://www.w3.org/2001/XMLSchema"/>
~~~

These two attributes **mean different things**:

- **minOccurs="0":** the element may be **omitted** from its parent element.
- **nillable="true":** the element may **appear with `xsi:nil="true"`** to represent a nil value in XSD.

Distinguish three distinct states:

~~~xml
<!-- A. Element note is absent from parent -->
<ord:UpdateOrder xmlns:ord="urn:example:order:v1"/>

<!-- B. note is present with nil -->
<ord:UpdateOrder
    xmlns:ord="urn:example:order:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <ord:note xsi:nil="true"/>
</ord:UpdateOrder>

<!-- C. note is present as an empty string -->
<ord:UpdateOrder xmlns:ord="urn:example:order:v1">
  <ord:note/>
</ord:UpdateOrder>
~~~

For **xsd:string**, Case C represents an empty string if schema and application permit. **`xsi:nil="true"`** is not synonymous with an empty element. And for partial updates, whether omitting a field means "leave unchanged" or "reset to default" is a **business rule**, not something deduced from **minOccurs** alone.

For lists, XSD uses **maxOccurs="unbounded"** or a finite cap to specify element repetition. Empty collections must be modeled clearly with **minOccurs="0"** or an appropriate wrapper element. When designing integrations, document the meaning of empty lists and whether individual elements may be nil.

### 11.1. Data Types Across Languages

Fields prone to cross-runtime bugs when mapping XSD:

| Type / Concept | Integration Risk | Mitigation |
| --- | --- | --- |
| **xsd:dateTime** | Differing handling of time zones, fractional seconds, and missing offsets | Standardize time zone rules, precision, and formatting |
| **xsd:decimal** | Clients converting to binary floating-point lose precision | Use exact decimal types; verify precision/scale |
| **xsd:integer**, **xsd:long** | Overflow or precision loss when parsed into JavaScript Number | Specify bounds, use exact integer/string types, test boundary values |
| **xsd:boolean** | Parsers/SDKs may coerce differently; avoid free-form strings | Adhere to XSD lexical space and schema |
| **xsd:string** for IDs | Normalizing or casting to numbers strips leading zeros | Treat IDs as opaque strings whenever the contract defines them so |
| Optional or nillable elements | DTOs may collapse absent vs. nil vs. empty | Use presence-aware types or explicit presence flags |

When using **xsd:decimal** for money, confirm units, scale, rounding rules, and max bounds. Having a typed schema is insufficient if an intermediary truncates precision during parsing.

## 12. Which Integration Needs Do WS-* Standards Address?

An ecosystem of specifications commonly called **WS-\*** extends SOAP/WSDL for enterprise needs including message-level security, routing, reliable delivery, policy advertisement, and transactions.

| Specification | Conceptual Purpose | What Not to Assume |
| --- | --- | --- |
| **WS-Security** | Places security metadata in SOAP Headers, supporting digital signatures, message encryption, and tokens per configuration | Using SOAP does not imply messages are signed or encrypted |
| **WS-Addressing** | Encodes logical endpoint addresses, actions, and routing metadata in messages | Does not automatically correlate messages unless both sides follow agreed rules |
| **WS-ReliableMessaging** | Protocol-level reliable message delivery across configured endpoints | Does not guarantee business-level duplicate freedom without idempotency design |
| **WS-Policy** | Expresses and attaches service requirements/policies per published configuration | Plain WSDL alone does not expose every operational policy |
| **WS-AtomicTransaction** | Coordinates certain distributed transaction scenarios | Never enable just because you "want rollback"; complexity and mutual support matter greatly |

Always distinguish **a standard existing** from **a partner actually deploying, enabling, and configuring compatible profiles**. Two services both "using SOAP" do not necessarily support the same WS-* suite.

### 12.1. Transport Security vs. Message Security

- **TLS/HTTPS** protects the transport channel between two TLS endpoints. If a gateway terminates TLS and forwards plaintext internally, inspect the TLS termination boundary and downstream hops.
- **Message-level security** protects signed or encrypted portions inside the SOAP message itself via mechanisms like WS-Security, depending on protected parts and key/certificate design.
- **Authentication and authorization** remain system responsibilities: authenticating a client never automatically authorizes it to access every order.

XML signatures, canonicalization, timestamps, and X.509 certificates have many subtle failure modes; use vetted libraries/protocol stacks rather than rolling custom SOAP security code.

## 13. Reliability, Performance, and Operating SOAP Services

### 13.1. SOAP Often Uses HTTP, Yet Is Not Just HTTP

SOAP can bind to multiple transports, though **SOAP over HTTP(S)** is the most common integration scenario. In that case, evaluate both layers:

- **HTTP:** connections, timeouts, status codes, headers, proxies, body size limits.
- **SOAP:** Envelope/Body, Header, Fault, operation, namespaces, schemas, and business semantics.

A client must not try to parse a SOAP Fault when a gateway returns an HTML 502 error or resets the connection mid-flight. Conversely, a response carrying a SOAP Fault must be handled per SOAP rules even when the HTTP transport succeeded.

### 13.2. Timeouts and Retries

A SOAP call may traverse client → gateway → service → database/partner. Specify:

- Connection and response-wait timeouts at each layer.
- Synchronous completion vs. immediate acceptance followed by asynchronous processing.
- Whether clients retry on timeout/503, plus max attempts and backoff.
- For **write** operations, whether **requestId, idempotency keys**, or reconciliation lookup prevent duplicate records.
- Whether duplicate deliveries produce consistent results on the server.

An HTTP timeout **does not prove the business action did not occur**. Retrying an order-creation call without duplicate protection can create two orders. Reliable-messaging protocols solve only part of the problem and never replace business idempotency checks.

### 13.3. XML Size and Processing Overhead

XML is typically more verbose than equivalent JSON due to opening/closing tags and namespaces, though **actual cost must be measured on representative payloads** rather than guessed with a fixed multiplier. Examine:

- SOAP Envelope size, nested elements, large lists, and security Headers.
- Cost of XML parsing, XSD validation, SDK object hydration, and response serialization.
- Overhead of signing/verifying and encrypting/decrypting when WS-Security is active.
- Attachment sizes; for large binaries, consider **MTOM/XOP** if supported by both sides instead of embedding huge base64 blobs in Body.
- Limits on body size, XML depth, element count, timeouts, concurrency, quotas, and HTTP compression if supported.

**Do not turn synchronous SOAP calls into an unbounded file-transfer channel.** For multi-gigabyte exports, use an asynchronous job and dedicated file download contract with size limits, integrity checks, and authorization.

### 13.4. Safe XML Processing

SOAP servers must configure XML parsers safely—specifically disabling or strictly controlling unnecessary **external entities/DTDs** to mitigate XXE and resource-exhaustion attacks. Enforce parser limits on nesting depth, entity expansion, message length, and malformed structures.

Never log credentials, tokens, or full SOAP Headers containing secrets by default. Log controlled metadata: operation, correlationId, duration, Fault code, and payload size.

## 14. Compatibility and Versioning of WSDL Contracts

### 14.1. Why Schema Changes Break Older Clients

Proxies generated from WSDL/XSD often bind tightly to **element names**, **namespaces**, **data types**, **occurrence**, and **element order** when using **xsd:sequence**. Seemingly minor changes—like renaming **orderId** to **id**, changing a namespace, turning optional elements required, or switching from SOAP 1.1 to SOAP 1.2—can break deserialization in older clients.

| Change | Risk |
| --- | --- |
| Rename operation or element | Old clients send names that are no longer valid |
| Change **targetNamespace** | Element/operation QNames no longer match |
| Change optional to required | Older requests omit the field and fail validation |
| Change string type to numeric | Older parsers/SDKs fail or lose precision |
| Add element to **xsd:sequence** | Some older clients/schema validators reject or ignore unexpected positions |
| Change SOAP binding or URL | Old clients send mismatched Envelopes/headers or hit wrong endpoints |
| Add mandatory **mustUnderstand** header | Older receivers return Faults because they do not recognize the header |

Evaluate compatibility against **actual WSDL/XSD contracts and real client stacks**, rather than assuming "adding a field is always safe" across all SOAP toolkits.

### 14.2. Versioning Principles

1. **Manage WSDL/XSD as versioned contract artifacts.** Establish an authoritative publication source, import URLs, and lifecycle windows.
2. **Separate compatible from breaking changes.** For breaking changes, consider a new namespace, binding, endpoint, or service version per policy.
3. **Announce schema and error-policy changes early.** Clients need lead time to regenerate proxies, update mappings, and re-test.
4. **Maintain versioned sample SOAP requests/responses/Faults.** Never publish bare WSDL without real test fixtures.
5. **Test across diverse SDKs and runtimes.** Java, .NET, legacy stacks, and integration middleware handle optional/nillable fields, namespaces, dateTime, and faults differently.

WSDL provides a machine-readable contract, yet **does not automatically guarantee versioning or backward compatibility**.

## 15. SOAP/WSDL vs. REST/JSON: Choosing by Integration Need

SOAP/WSDL and REST/JSON represent common ways to structure contracts and interactions, though **you should never reduce "REST = HTTP/JSON" to an absolute definition**. REST is an architectural style, JSON is a data format, and SOAP is a messaging protocol with its own rules. Base choices on partners, system capabilities, and operational needs.

| Criterion | SOAP + WSDL | Resource API with HTTP/JSON (Common) |
| --- | --- | --- |
| Modeling focus | Service operations and structured messages | Resources and HTTP methods |
| Machine-readable contract | WSDL/XSD | Typically OpenAPI/JSON Schema |
| Wire payload | XML SOAP Envelope | Usually JSON, though not restricted to JSON |
| Errors | SOAP Faults and transport errors | API-defined HTTP statuses and error bodies |
| Advanced security | Mature WS-* suite for message-level security when enabled | Usually TLS, OAuth/OIDC, mTLS, and ecosystem mechanisms |
| Tooling | Proxies/SDKs generated from WSDL; longstanding enterprise stacks | SDKs, HTTP clients, browsers, pervasive web tooling |
| Integration risks | Namespaces, bindings, XSD, WS-*, and SOAP stack quirks | Schema versioning, HTTP semantics, pagination, error contracts, consistency |

**SOAP/WSDL is often a sound choice** when integrating with partners who already expose WSDL, when standardized message-level security contracts are required, or within enterprise ecosystems built on SOAP tooling.

**HTTP/JSON APIs** are typically convenient for web/mobile apps or new services where WS-* is unnecessary and teams prefer lightweight resource models. Neither choice automatically guarantees security, speed, or reliability without careful design and testing.

When an enterprise must bridge an existing SOAP service to a REST/JSON system, use an **adapter/gateway**. The adapter must preserve data and error semantics: map SOAP Faults to clear API error codes, preserve large IDs, distinguish absent/nil/empty fields, propagate correlation IDs, and enforce appropriate retry/idempotency rules.

## 16. Checklist for Reading a Partner-Provided WSDL

When handed a partner's WSDL/XSD, inspect in order:

1. **WSDL and SOAP versions:** WSDL 1.1 or 2.0, SOAP 1.1 or 1.2, exact binding and transport?
2. **Service/endpoint:** test and production URLs, environment differences, HTTPS vs. mTLS?
3. **Operations:** which operations meet business needs, what are inputs/outputs/faults, request–response or another MEP?
4. **XML Schema:** root elements, namespace URIs, field names, sequence order, data types, minOccurs, maxOccurs, nillable, enums?
5. **HTTP/Binding:** Content-Type, SOAPAction or action parameter, timeouts, routing, size caps?
6. **SOAP Headers and policies:** mandatory headers, mustUnderstand, certificates, signatures, timestamps, tokens?
7. **Errors:** which SOAP Faults have stable schemas/codes; which HTTP errors occur outside SOAP; when may clients retry?
8. **Reliability:** write idempotency, retries, duplicate handling, ordering, reconciliation methods?
9. **Performance:** expected load, RPS, XML size, batching, quotas, p95/p99 latency, SLOs?
10. **Versioning and maintenance:** change notifications, WSDL/XSD lifecycle, client migration plans, compatibility tests?
11. **Observability:** correlationId, log redaction, error codes, tracing across gateways and partners?
12. **Data security:** resource authorization, safe XML parser settings, sensitive data and attachment controls?

Never assume "we have the WSDL" means integration will succeed smoothly. WSDL is the **structural foundation**; operational and data constraints must still be locked down in the contract.

## 17. Basic Pre-Integration Test Matrix

Using the example **GetOrder** operation, run these tests in a staging environment matching the contract configuration:

| # | Test Case | What to Verify |
| --- | --- | --- |
| 1 | Valid SOAP 1.1 request for an existing **orderId** | Response Body matches **GetOrderResponse** with accurate values |
| 2 | Non-existent **orderId** | Receives structured business SOAP Fault containing **ORDER_NOT_FOUND** |
| 3 | Missing **orderId** element | Schema/validation error per contract |
| 4 | Empty **orderId** | Matches published business constraints; basic example schema needs added restriction |
| 5 | Wrong request namespace instead of **urn:example:order:v1** | Not silently accepted as valid when QName differs |
| 6 | Send SOAP 1.2 Envelope to a SOAP 1.1-only endpoint | Clear version/binding error |
| 7 | Send invalid **SOAPAction** under SOAP 1.1 contract | Routing/rejection matches published policy |
| 8 | Missing or invalid credentials/signature when required | Rejected without leaking data |
| 9 | Send Header with **mustUnderstand** unsupported by receiver | Fault conforming to header-processing rules |
| 10 | Response with very large **amountMinorUnits** | Client preserves digits/units without rounding |
| 11 | Response with **nillable** / optional elements | Client distinguishes absent, nil, and empty per business rules |
| 12 | SOAP Fault with **detail** element | SDK maps business error cleanly or exposes intact Fault details |
| 13 | Server stalls and client times out | Client does not assume operation never ran; executes retry/reconciliation flow |
| 14 | Peak load with production-like XML and WS-Security | p95/p99 and CPU/memory meet targets |
| 15 | Namespace change or element addition in staging version | Observe impact on old clients; catch breaking changes |
| 16 | Gateway returns HTTP 502 with no Envelope | Client recognizes transport error and avoids parsing as SOAP Fault |
| 17 | Oversized XML request or external entity payload | Blocked by size limits and safe parser policy |
| 18 | Repeated write request after retry (if write ops exist) | No duplicate side effects violating idempotency contract |

Do not treat this illustrative matrix as a rigid checklist for every service. Tailor real test suites to the partner's specific **WSDL, XSD, security policy, errors, quotas, and business semantics**.

## 18. Exercise: Reading a Contract Without Mixing Up Layers

A team receives these details from a partner:

- Exposes operation **GetOrder**.
- SOAP 1.1 document/literal over HTTPS.
- Binding requires **SOAPAction: "urn:example:order:v1/GetOrder"**.
- Request is **GetOrderRequest** with string **orderId**.
- When not found, server returns a SOAP Fault.
- Client uses a WSDL-generated SDK.

Answer for yourself:

1. Must **GetOrder** and **GetOrderRequest** have the exact same name?
2. Does changing XML prefix **ord** to **order** while keeping the same namespace URI alter the XML element name?
3. Can the client inspect only HTTP 200 to conclude the business call succeeded?
4. When the server returns HTTP 502 with an HTML body, should the client parse it as a SOAP Fault?
5. Is switching from SOAP 1.1 to SOAP 1.2 just by changing `Content-Type` sufficient?
6. Does WSDL itself define a 100 RPS quota, retries, and timeout limits?
7. If **orderId** contains many digits yet is an identifier, should all clients cast it to a 64-bit integer or JS Number?

**Suggested answers:** (1) No; operation names and Body element names are governed separately by binding/schema. (2) No; the namespace-qualified QName remains identical. (3) No; inspect response content and business outcome. (4) No; that is a gateway/transport error. (5) No; matching Envelope namespace and binding are required. (6) No; operational policies must be documented separately. (7) No; if an ID is an opaque string, preserve it as a string.

## 19. Takeaways

- **SOAP** is an XML messaging framework with **Envelope**, optional **Header**, **Body**, and **Fault**. **WSDL** describes the service contract; **XSD** defines XML types and structures.
- In **WSDL 1.1**, read along the chain **types → message → portType → binding → service/port**. Operation names, XML elements, and endpoints belong to distinct layers.
- **SOAP 1.1 and SOAP 1.2** differ in Envelope namespaces, typical HTTP Content-Type, and Fault layouts. Clients must match the version/binding published by the service.
- **XML Namespaces** form part of an element's identity; changing a namespace can be a breaking change.
- **Fault** represents a SOAP message-level error; gateway, network, or HTTP auth failures may not include a SOAP Fault.
- **WSDL/XSD alone is insufficient** to specify business semantics, security, quotas, timeouts, idempotency, SLOs, and versioning. These must be agreed upon and tested.
- **Successful integration** occurs when all platforms share consistent message structures and service behavior; generating a proxy from WSDL is only the starting line.

By reading SOAP and WSDL across the layers of **message – contract – data types – binding – endpoint – operations**, an API designer can collaborate accurately with integrators, catch compatibility risks early, and choose the right interaction model for real-world needs.
