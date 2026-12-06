# Business SOAP Headers and Routing, Security Data

A **contract-first** SOAP service does not only have business content in `soap:Body`. Messages can also carry `soap:Header` containing **correlation IDs**, **request identifiers**, **caller source information**, **routing directives**, or **security data** such as WS-Security UsernameToken, Timestamp, and XML Signature. When integrating enterprise systems, failing to clearly distinguish between these types of data can cause routing errors, loss of traceability, improper access grants, or invalidated XML signatures.

This lesson belongs to the **Headers and Context** chapter of the **SPRING_WEB_SERVICES** module. The goal is to understand everything from the SOAP protocol and XSD/WSDL contracts to declaring/reading/writing headers in Spring Web Services (Spring-WS), transferring information into a **verified processing context**, and testing SOAP client/endpoint behavior. Related topics such as JAXB/OXM, SOAP Fault, interceptors, XML security, WS-Security, and certificates are placed in their proper roles to ensure stable integration.

**Central idea:** `soap:Header` is an **extensibility area of a SOAP message**, not a pre-authenticated record. **Business headers**, **routing headers**, and **security headers** can coexist, but they differ in namespace, purpose, trust rules, and responsible handlers.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between SOAP Envelope, Header, Body, HTTP headers, and context information that only exists inside the server.
- Read the QName of **header blocks** and explain `mustUnderstand`, `actor`, `role`, and `relay` in SOAP 1.1 and SOAP 1.2.
- Design business headers with a clear XSD, linking them to `wsdl:message` and `soap:header` in WSDL 1.1.
- Identify WS-Addressing `To`, `Action`, `MessageID`, `ReplyTo`, and `RelatesTo`, and distinguish them from SOAPAction or `@PayloadRoot`.
- Distinguish `wsse:Security`, tokens, timestamps, signatures, and TLS/HTTP security; avoid treating client-sent tenant/caller fields as proof of identity.
- Use Spring-WS to read headers in an endpoint, write headers from `WebServiceTemplate`, and organize interceptors/context without mixing state across requests.
- Determine when errors must be converted into a SOAP Fault, especially when a `mustUnderstand` header cannot be processed by the receiving node.
- Build a test matrix covering headers, QNames, security, correlation, and interoperability.

## 2. SOAP Envelope Structure: Where Does the Header Sit?

SOAP 1.1 uses the namespace `http://schemas.xmlsoap.org/soap/envelope/`. An Envelope can contain an optional `Header`, followed by a mandatory `Body`.

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:body:v1"
    xmlns:ctx="urn:example:orders:header:v1">
    <soap:Header>
        <ctx:ClientContext soap:mustUnderstand="1">
            <ctx:correlationId>corr-8a12</ctx:correlationId>
            <ctx:sourceSystem>partner-portal</ctx:sourceSystem>
        </ctx:ClientContext>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

Here, `ctx:ClientContext` is a **header block**: a direct child element of `soap:Header`. Meanwhile, `ctx:correlationId` and `ctx:sourceSystem` are child elements **inside the header block**.

A message can carry multiple independent header blocks:

```text
SOAP Envelope
├── SOAP Header
│   ├── ctx:ClientContext        (business / observability)
│   ├── wsa:Action               (WS-Addressing, if used)
│   ├── wsa:MessageID            (WS-Addressing, if used)
│   └── wsse:Security            (WS-Security, if used)
└── SOAP Body
    └── ord:GetOrderStatusRequest
```

**SOAP Header is distinct from SOAP Body.** For a Spring-WS endpoint routing with `@PayloadRoot`, the QName of the **first payload element inside the Body** is normally used to locate the handler. Just because the SOAP Header has `ctx:ClientContext` or `wsa:Action` does not mean `@PayloadRoot` will automatically switch to using them.

### Distinguishing the Layers of "Headers"

| Name | Where is it located? | Example | Who processes it? |
|---|---|---|---|
| **HTTP header** | HTTP request/response, outside the XML Envelope | `Authorization`, `Content-Type`, `SOAPAction` | Transport, gateway, HTTP security |
| **SOAP header block** | Inside `soap:Header` | `ctx:ClientContext` | SOAP node, endpoint/interceptor |
| **WS-Addressing header** | SOAP Header per the WS-Addressing standard | `wsa:Action`, `wsa:MessageID` | WS-Addressing infrastructure / application |
| **WS-Security header** | `wsse:Security` inside SOAP Header | `wsu:Timestamp`, `ds:Signature` | Security engine/interceptor |
| **Application request context** | Processing memory inside the server | Authenticated caller, normalized correlation ID | Framework and business code |
| **SOAP Body payload** | Inside `soap:Body` | `ord:GetOrderStatusRequest` | JAXB/OXM, schema validator, endpoint |

Do not use the generic term "header" in integration specifications: explicitly state **HTTP header** or **SOAP header block**, which namespace it belongs to, whether it is required, who validates it, and the error response conditions.

## 3. Header Blocks Are Also Identified by QName

Just like business elements, a header's name is identified by **namespace URI + local name**, not by its prefix.

The following two headers have the same expanded QName:

```xml
<a:ClientContext xmlns:a="urn:example:orders:header:v1"/>
<b:ClientContext xmlns:b="urn:example:orders:header:v1"/>
```

The QName in both cases is:

```text
{urn:example:orders:header:v1}ClientContext
```

If you change the URI `urn:example:orders:header:v1` to `urn:example:orders:header:v2`, you have changed the QName even if you still write `a:ClientContext`. Spring-WS should check header QNames using `javax.xml.namespace.QName` or a namespace-aware XML parser, rather than comparing prefix strings `a`/`b`.

**A SOAP Header can contain multiple namespaces** within the same message: business header `urn:example:orders:header:v1`, body `urn:example:orders:body:v1`, and WS-Addressing and WS-Security in their own standards. This is normal design, not a "wrong namespace".

### Default Namespace and Common Mistakes

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <ClientContext xmlns="urn:example:orders:header:v1">
        <correlationId>corr-8a12</correlationId>
    </ClientContext>
</soap:Header>
```

Both `ClientContext` and `correlationId` belong to the default namespace `urn:example:orders:header:v1`, equivalent to writing them with the `ctx` prefix. However, in:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:orders:header:v1">
    <ctx:ClientContext>
        <correlationId>corr-8a12</correlationId>
    </ctx:ClientContext>
</soap:Header>
```

`correlationId` has **no namespace** (no default namespace), even though the root has the right QName. If the XSD requires child elements to be `qualified`, the header will be invalid.

A more dangerous mistake is placing the SOAP default namespace over business elements as well: the `ClientContext` header could accidentally become an element in the SOAP Envelope namespace. Always inspect the actual QName instead of guessing from the tag name.

## 4. Designing Business Headers: What to Send and What Not to Send?

Business headers are suited for **exchange metadata** when that information is not the core part of the business action. For example, with an order status lookup service:

| Field | Meaning | Reference Policy |
|---|---|---|
| `correlationId` | Correlates logs/requests across systems | Generate/normalize if missing; limit length and characters |
| `sourceSystem` | Self-declared sending system | Useful for observability; do not use alone to grant permissions |
| `tenantHint` | Tenant hint for business routing | Must be cross-checked against the authenticated identity |
| `locale` | Preferred language for user messages | Constrain to allowed values, do not pass directly into XPath/SQL |
| `idempotencyKey` | Deduplication identifier for operations with side effects | Requires a unique constraint/store and retry policy |
| `businessProcessId` | Process flow identifier linking multiple operations | Does not automatically replace WS-Addressing MessageID |
| `deadline` | Client-requested processing deadline | Server enforces a trusted ceiling/limit, does not ignore internal timeouts |

Not all metadata needs to live in the SOAP Header. If a field directly determines the **semantics of the operation** or is mandatory for business processing, putting it in the SOAP Body can also be reasonable. Base the decision on contract design, client generation capabilities, and clarity for partners.

### Avoid Putting Arbitrary Credentials in Business Headers

Do not invent:

```xml
<ctx:ClientContext>
    <ctx:isAdmin>true</ctx:isAdmin>
    <ctx:tenantId>another-customer</ctx:tenantId>
</ctx:ClientContext>
```

and treat it as truth by default. Any client crafting XML can fill in these values if there is no authentication and integrity verification mechanism. Trusted identity, roles/permissions, and tenant must be **verified at the security layer** (TLS/mTLS, HTTP auth, WS-Security, or a mutually approved mechanism) before being placed into the business context.

`correlationId` is also sender-supplied data; you should restrict its length and format, prevent newline/log injection, and never let it become an access key to sensitive data.

## 5. Contract-First XSD for SOAP Header and Body

To describe a header clearly, you can define a **global element** in a separate XSD alongside the business XSD for the Body. For example, `order-header-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ctx="urn:example:orders:header:v1"
    targetNamespace="urn:example:orders:header:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="CorrelationIdType">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
            <xs:maxLength value="80"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="ClientContext">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="correlationId"
                            type="ctx:CorrelationIdType"/>
                <xs:element name="sourceSystem"
                            type="xs:string"/>
                <xs:element name="tenantHint"
                            type="xs:string"
                            minOccurs="0"/>
                <xs:element name="idempotencyKey"
                            type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
            <!-- Allow attributes from the SOAP namespace,
                 such as soap:mustUnderstand, if present.
                 Does not replace protocol processing. -->
            <xs:anyAttribute namespace="##other"
                             processContents="lax"/>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

And `order-body-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:body:v1"
    xmlns:ord="urn:example:orders:body:v1"
    elementFormDefault="qualified">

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
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In this example:

- The SOAP Header uses `{urn:example:orders:header:v1}ClientContext`.
- The SOAP Body request uses `{urn:example:orders:body:v1}GetOrderStatusRequest`.
- The two namespaces are **deliberately separated** so that versioning metadata policies does not automatically change the entire business payload.
- `xs:sequence` requires child elements inside `ClientContext` to follow the declared order.
- `processContents="lax"` on `xs:anyAttribute` allows certain SOAP attributes outside the header namespace when configured accordingly; it **does not mean** skipping mustUnderstand requirements or arbitrarily accepting any other header.
- `idempotencyKey` in the header can be useful for write operations; for `GetOrderStatus` it only illustrates a shared structure, and you should not infer that a lookup operation needs deduplication for writes.

**Validation warning:** Spring-WS's `PayloadValidatingInterceptor` focuses on the **SOAP Body payload**. Passing XSD validation on the Body does not prove that `ClientContext` in the SOAP Header is schema-valid. The header must be explicitly parsed/validated by its responsible component or a separately configured validation solution.

## 6. Where Does WSDL 1.1 Declare SOAP Headers?

In WSDL 1.1, you must first have `wsdl:message` and `wsdl:part` pointing to the corresponding **global element** in the XSD. The SOAP header is attached to input/output at the **binding layer**, typically via the `soap:header` element.

An **illustrative** WSDL 1.1 with all key parts (the XSD paths must be published/accessible properly from the WSDL URL):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:tns="urn:example:orders:wsdl:v1"
    xmlns:ord="urn:example:orders:body:v1"
    xmlns:ctx="urn:example:orders:header:v1"
    targetNamespace="urn:example:orders:wsdl:v1"
    name="OrdersService">

    <wsdl:types>
        <xs:schema targetNamespace="urn:example:orders:wsdl:v1">
            <xs:import
                namespace="urn:example:orders:body:v1"
                schemaLocation="order-body-v1.xsd"/>
            <xs:import
                namespace="urn:example:orders:header:v1"
                schemaLocation="order-header-v1.xsd"/>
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

    <wsdl:message name="ClientContextMessage">
        <wsdl:part name="context"
                   element="ctx:ClientContext"/>
    </wsdl:message>

    <wsdl:portType name="OrdersPortType">
        <wsdl:operation name="GetOrderStatus">
            <wsdl:input message="tns:GetOrderStatusInput"/>
            <wsdl:output message="tns:GetOrderStatusOutput"/>
        </wsdl:operation>
    </wsdl:portType>

    <wsdl:binding name="OrdersSoap11Binding"
                  type="tns:OrdersPortType">
        <soap:binding
            style="document"
            transport="http://schemas.xmlsoap.org/soap/http"/>

        <wsdl:operation name="GetOrderStatus">
            <soap:operation
                soapAction="urn:example:orders:GetOrderStatus"/>
            <wsdl:input>
                <soap:body use="literal"/>
                <soap:header
                    message="tns:ClientContextMessage"
                    part="context"
                    use="literal"/>
            </wsdl:input>
            <wsdl:output>
                <soap:body use="literal"/>
            </wsdl:output>
        </wsdl:operation>
    </wsdl:binding>

    <wsdl:service name="OrdersService">
        <wsdl:port name="OrdersSoap11Port"
                   binding="tns:OrdersSoap11Binding">
            <soap:address
                location="https://api.example.org/ws/orders"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>
```

Traceability path:

```text
wsdl:binding / wsdl:operation / wsdl:input
  soap:body use="literal"
    -> wsdl:message GetOrderStatusInput
    -> wsdl:part parameters
    -> XSD element ord:GetOrderStatusRequest

  soap:header message="tns:ClientContextMessage"
              part="context" use="literal"
    -> wsdl:message ClientContextMessage
    -> wsdl:part context
    -> XSD element ctx:ClientContext
```

**Important:**

1. `soap:header` resides in the **binding**; `wsdl:portType` still describes a request–response operation with one input and one output. A SOAP header does not create a new operation.
2. Header messages can be declared **separately** from the Body message, as shown in this example. WSDL allows the binding header to reference the corresponding message/part.
3. `wsdl:part/@element` points to a **global element**, not merely an `xs:complexType` name.
4. `soap:header` is a wire-level packaging description; it **does not automatically verify** signatures, tokens, permissions, or generate SOAP Faults.
5. WSDL 1.1 cannot fully express every constraint such as "this header is required for authorization" or WS-SecurityPolicy. Accompanying contract documentation, security policies, and interoperability tests are needed.
6. If the WSDL has relative XSD imports but the server does not publish those two XSD files, client generation tools can fail even when the endpoint runs properly.

If the integration contract is strict about `soap:header`, faults, and WS-Policy, maintaining a **static WSDL** owned by the team is often easier to control than solely generating WSDL from XSD Request/Response conventions. Always inspect the actual published WSDL.

## 7. `mustUnderstand`: Required Processing Rather Than "Can Be Ignored"

`mustUnderstand` is a SOAP protocol attribute on a **header block**, used to require the targeted SOAP node to understand and process the header according to its semantics. That value does not by itself make the header content trusted or valid.

SOAP 1.1:

```xml
<ctx:ClientContext
    xmlns:ctx="urn:example:orders:header:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1">
    <ctx:correlationId>corr-8a12</ctx:correlationId>
    <ctx:sourceSystem>partner-portal</ctx:sourceSystem>
</ctx:ClientContext>
```

If the receiving node is the intended processor of this header block and **does not understand or cannot process it as required**, it must follow SOAP's `MustUnderstand` processing rules, typically returning a corresponding SOAP Fault instead of silently ignoring it and continuing as if successful.

### What `mustUnderstand` Does Not Guarantee

- Does not prove `sourceSystem` is authenticated.
- Does not automatically trigger a Spring-WS XSD parser for the header.
- Does not automatically require the system to sign/encrypt the header.
- Does not automatically ensure the header is present in every request or generated properly by the client.
- Does not define business behavior when inner fields are invalid.
- Does not allow the server to arbitrarily ignore a header targeted at it with `mustUnderstand="1"`.

A header **without mustUnderstand** can still be **mandatory under the business contract**. In that case, the application must verify its presence and content, then return an error per policy when missing or invalid. Conversely, `mustUnderstand="1"` emphasizes the processing obligation under the SOAP protocol; it does not replace application access policies.

### Differences Between SOAP 1.1 and SOAP 1.2

| Aspect | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Role routing attribute | `soap:actor` | `env:role` |
| Mandatory processing | `soap:mustUnderstand="1"` | `env:mustUnderstand="true"` or `"1"` |
| Header forwarding | SOAP 1.1 rules | Adds `env:relay` for appropriately routed headers |
| Fault when mandatory header not understood | `MustUnderstand` per SOAP 1.1 | `env:MustUnderstand` per SOAP 1.2 |
| Fault structure | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |

In SOAP 1.1, the `mustUnderstand` value is represented per SOAP 1.1 boolean rules (`0`/`1`). In SOAP 1.2, attribute representation follows the corresponding boolean type, and `role`/`relay` govern how headers are handled across nodes.

Do not use SOAP 1.1's `soap:actor` as a drop-in replacement for SOAP 1.2's `env:role` without switching the entire Envelope/binding accordingly.

## 8. `actor`, `role`, and SOAP Intermediaries

A message may pass through multiple SOAP nodes: gateways, relays, intermediaries, and then to the business service. Header blocks can be **targeted at a specific role/node**, rather than automatically intended for every node along the path.

SOAP 1.1 example:

```xml
<ctx:AuditHint
    xmlns:ctx="urn:example:orders:header:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:actor="http://schemas.xmlsoap.org/soap/actor/next"
    soap:mustUnderstand="1">
    ...
</ctx:AuditHint>
```

The value `http://schemas.xmlsoap.org/soap/actor/next` indicates a standard actor for the next SOAP 1.1-compliant node. In SOAP 1.2, roles can be expressed with `env:role`, using standard URIs such as `http://www.w3.org/2003/05/soap-envelope/role/next` and `.../ultimateReceiver`.

```mermaid
flowchart LR
    A["SOAP client"] --> G["SOAP gateway / intermediary"]
    G --> S["SOAP service / ultimate receiver"]
    G --> H["Header for role next"]
    S --> B["Header for ultimate receiver"]
```

The diagram only illustrates header processing roles. An HTTP reverse proxy does not automatically become a SOAP intermediary that understands roles; if a gateway merely forwards bytes over the network, do not assume it processes `mustUnderstand`. To process SOAP headers, a gateway must be designed as a SOAP node with appropriate behavior.

### Do Not Arbitrarily Remove or Forward Signed Headers

An intermediary may have an obligation to process/remove/forward headers according to the SOAP processing model and role/relay. However, in a **WS-Security** environment, removing or modifying a header within a signed scope can invalidate the signature.

Therefore, gateway design must establish: which node verifies the signature, which node is the ultimate receiver, which headers may be transformed, and when needed, provide verification/re-signing mechanisms within a trust boundary. Do not assume that "changing a prefix is equivalent" means **XML signatures will always remain valid**.

## 9. Routing Data: `@PayloadRoot`, SOAPAction, and WS-Addressing

Three types of directives are often conflated:

| Information | Location | Typical Meaning |
|---|---|---|
| Body payload QName | Inside `soap:Body` | Selects the business request type |
| `SOAPAction` | HTTP header for SOAP 1.1 HTTP binding | Describes request intent per binding; may be used by gateways/frameworks |
| `wsa:Action` | SOAP Header per WS-Addressing | Semantic action identifier in the WS-Addressing model |
| `wsa:To` | SOAP Header | Logical destination address |
| `wsa:MessageID` | SOAP Header | Message identifier |
| `wsa:ReplyTo` | SOAP Header | Endpoint receiving the reply in the addressing model |
| `wsa:RelatesTo` | SOAP Header | Correlates a response to a prior message |

**There is no universal rule that all these values must equal the Java method name or the Body local name.** Contract, binding, and policy determine how they are used; some systems may check consistency between SOAPAction and WS-Addressing Action.

### SOAPAction Lives in HTTP, Not by Default in `soap:Header`

SOAP 1.1 example:

```http
POST /ws/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrderStatus"

[SOAP 1.1 Envelope containing GetOrderStatusRequest]
```

`SOAPAction` is neither `ctx:ClientContext` nor `wsa:Action`. In Spring-WS, `@PayloadRoot` maps by Body QName; another configuration may map by SOAPAction. Therefore, you cannot claim "Spring-WS always routes solely by SOAPAction" or "SOAPAction is never used".

### WS-Addressing When Required by Integration Systems

Example of WS-Addressing 1.0 header blocks:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">

    <wsa:To>https://api.example.org/ws/orders</wsa:To>
    <wsa:Action>urn:example:orders:GetOrderStatus</wsa:Action>
    <wsa:MessageID>urn:uuid:5ae5b2f1-7788-4c40-aefa-000000000001</wsa:MessageID>
    <wsa:ReplyTo>
        <wsa:Address>
            http://www.w3.org/2005/08/addressing/anonymous
        </wsa:Address>
    </wsa:ReplyTo>
</soap:Header>
```

Here the URIs/content are examples. An anonymous `ReplyTo` represents returning replies via the corresponding back-channel in many cases; **not every system supports callbacks to arbitrary URLs from ReplyTo**. Letting clients specify arbitrary callback URLs can introduce SSRF risks or send data to untrusted destinations, so an allowlist/verification policy is required.

If the service **does not use WS-Addressing**, do not arbitrarily add `wsa:*` headers just to "improve routing capability". A SOAP client must adhere to the WSDL/binding/policy published by the partner.

### `MessageID`, `correlationId`, and `idempotencyKey` Are Not Identical

- **WS-Addressing MessageID:** identifies a single SOAP message in the addressing model; a response may use `RelatesTo` to reference it.
- **Business correlationId:** groups multiple requests, logs, and events belonging to a workflow.
- **Idempotency key:** helps the server recognize retries of the same operation with side effects to prevent duplicate processing.

For example, a retry sequence might create a new SOAP message with a new `MessageID` while **keeping the same idempotency key** so two orders are not created. Do not use `MessageID` in place of an idempotency key unless the contract specifies it and a deduplication data store is in place.

## 10. WS-Security: Security Headers and Trust Boundaries

WS-Security places multiple security structures inside one or more `wsse:Security` header blocks. Common components include:

- **UsernameToken**: authentication credentials per policy; password text/digest and replay protection must be evaluated alongside TLS.
- **Timestamp**: creation/expiration time; requires clock skew limits and replay controls per policy.
- **BinarySecurityToken** or certificate reference: carries/identifies tokens/certificates in specific mechanisms.
- **XML Signature**: proves integrity and origin of signed elements per keys/policy.
- **XML Encryption**: protects encrypted content at the message layer.
- **SecurityTokenReference**: references the token used for verification.

An abbreviated header showing the WS-Security shape (values and elements intentionally omitted; **not a signed or verified message**):

```xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1">
    <wsu:Timestamp wsu:Id="TS-1">
        <wsu:Created>2026-11-27T00:00:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T00:05:00Z</wsu:Expires>
    </wsu:Timestamp>
    <!-- Standard signatures / tokens are generated and verified by a WS-Security library. -->
</wsse:Security>
```

The example above is **insufficient** to satisfy a policy requiring Signature or UsernameToken. Do not manually concatenate XML Signatures from strings or treat a standalone `wsu:Timestamp` as authenticated. Use a WS-Security-capable library and run interoperability tests with partners.

### Three Distinct Security Layers

| Layer | Objective | Example |
|---|---|---|
| Transport | Protect the connection and authenticate certificates at the channel level | HTTPS/TLS, mutual TLS |
| HTTP access control | Access permissions for URLs/operations at the HTTP layer | Spring Security Basic/OAuth2, gateway policy |
| SOAP message | Verify tokens, expiration, signatures, message encryption | Spring-WS Security / Apache WSS4J |

TLS does not guarantee that a business SOAP header `tenantHint` is truthful; a WS-Security signature also does not automatically grant a caller access to every tenant. Both **identity and business authorization must be verified**.

### Which Headers Should Be Signed?

If `ClientContext` contains information used in security decisions or deduplication, you must agree on an integrity policy and source of trust. You may require signing the Body, Timestamp, WS-Addressing headers, and critical business headers per the partner's policy. If only the Body is signed while `tenantHint`/`Action` remain unprotected, the system must account for the risk of intermediaries tampering with metadata.

**Do not assume "having a SOAP signature means every header is signed."** A signature covers specific references/parts. When verifying, use WSS4J and check which elements are **required to be signed** by policy, guard against signature wrapping, and handle XML IDs/canonicalization properly.

## 11. How Does Spring-WS Read Headers in an Endpoint?

In Spring-WS, `@Endpoint` receives the XML payload via `@RequestPayload`. For SOAP Headers, `@SoapHeader` can be used to request the framework to supply a `SoapHeaderElement` by QName.

Structural endpoint example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrderEndpoint {

    private static final String BODY_NS =
        "urn:example:orders:body:v1";

    private final OrderService service;
    private final ClientContextReader contextReader;

    public OrderEndpoint(OrderService service,
                         ClientContextReader contextReader) {
        this.service = service;
        this.contextReader = contextReader;
    }

    @PayloadRoot(
        namespace = BODY_NS,
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request,
            @SoapHeader(
                "{urn:example:orders:header:v1}ClientContext"
            ) SoapHeaderElement clientContextHeader) {

        ClientContext context =
            contextReader.readAndValidate(clientContextHeader);

        return service.getOrderStatus(
            request.getOrderId(),
            context.correlationId()
        );
    }
}
```

The classes `OrderService`, `ClientContextReader`, `ClientContext`, and the JAXB request/response types are application-defined; this snippet shows the **integration point**, not a standalone endpoint. In a real implementation, you must verify the behavior when the header is missing and how your specific Spring-WS version's argument resolver handles that case. `ClientContextReader` must parse with namespace awareness, enforce schema/field rules, and never self-authenticate `sourceSystem` as an identity.

Distinguish:

- `@PayloadRoot` selects the method from the **Body payload QName**.
- `@SoapHeader` retrieves the **header block** matching the QName specified in the annotation.
- `@ResponsePayload` places the business response into the Body.
- Security interceptors/HTTP layers handle **trusted identity** and verify signatures/tokens; the endpoint must not treat plain header text as valid credentials.

If a header can validly be absent, design a clear handling path and test it rather than assuming `@SoapHeader` always passes null. An alternative is reading `SoapMessage`/`MessageContext` via the SOAP Header API and deciding explicitly when the element is not found.

### Manual Lookup via `MessageContext`

When you need to inspect multiple headers or handle presence/absence conditionally, an interceptor can iterate over `SoapHeader` directly:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class HeaderLookup {

    private static final QName CONTEXT_NAME =
        new QName(
            "urn:example:orders:header:v1",
            "ClientContext"
        );

    public static SoapHeaderElement findContext(
            MessageContext context) {

        SoapMessage request =
            (SoapMessage) context.getRequest();
        SoapHeader header = request.getSoapHeader();

        Iterator<SoapHeaderElement> matches =
            header.examineHeaderElements(CONTEXT_NAME);

        return matches.hasNext() ? matches.next() : null;
    }
}
```

This is a helper to find the **header element**; it does not yet validate the content or enforce cardinality, nor does it account for actor/role and mustUnderstand. If the contract allows only one `ClientContext` header, reject cases with multiple headers sharing the same QName; do not take the first element and silently ignore the rest.

`javax.xml.namespace.QName` remains part of the JDK even when the application uses Jakarta JAXB. If using Spring-WS with a non-SOAP transport, do not cast the message to `SoapMessage` without verifying the message type.

## 12. Server Context: Converting Raw Headers into Verified Data

A sound design separates **received data** into three clear categories:

1. **Raw header data:** XML sent by the client, untrusted.
2. **Validated business metadata:** checked for QName/schema/format/ranges and business header policies.
3. **Authenticated security context:** identity/role/tenant/claims verified by a security component according to policy.

Flow example:

```mermaid
flowchart TD
    A["SOAP Header: ctx:ClientContext"] --> B["Parse & validate schema / format"]
    C["WS-Security / HTTP auth / mTLS"] --> D["Authenticate identity and permissions"]
    B --> E["Normalized metadata"]
    D --> F["Trusted caller identity"]
    E --> G{"Does tenant hint match caller?"}
    F --> G
    G -- "No" --> H["Reject / SOAP Fault per policy"]
    G -- "Yes" --> I["Internal RequestContext"]
    I --> J["@Endpoint and business service"]
```

An internal context can be an immutable record:

```java
public record VerifiedRequestContext(
    String correlationId,
    String authenticatedCaller,
    String tenantId,
    String sourceSystem
) {}
```

This is an application data structure. `authenticatedCaller` and `tenantId` must be established by the security/authorization layer, not simply copied from client-declared `sourceSystem` and `tenantHint`.

### Mechanisms for Storing Context in Spring-WS

You can pass `VerifiedRequestContext` directly via method parameters/service calls, or use a **MessageContext property** if it needs to be shared among components participating in the same dispatch. With `MessageContext`, an interceptor can attach the object:

```java
messageContext.setProperty(
    "app.verifiedRequestContext",
    verifiedContext
);
```

A downstream component retrieves it using the corresponding key and checks its type before use. This data is **scoped to the MessageContext of the current invocation**; it is not a `currentRequestContext` field on a singleton interceptor.

If using a request-scoped bean or ThreadLocal, you must verify the specific transport and lifecycle:

- **Servlet HTTP request scope** does not automatically exist in SOAP/JMS or async workers.
- **ThreadLocal** can leak across thread pools if `remove()` is missing in a `finally` block.
- **Async processing** does not automatically propagate context from the servlet thread to workers.
- **Multiple replicas** do not share memory; persistent state must be stored in an appropriate DB/queue/storage.
- **Sensitive data** must not be retained in caches or logs after the request completes.

The cleanest rule for simple endpoints remains **passing verified values explicitly**.

## 13. How Does a Spring-WS Client Write SOAP Headers?

With `WebServiceTemplate`, `WebServiceMessageCallback` lets you modify the SOAP request before sending. You can use JAXB/Spring OXM to marshal the **header's global element** into `SoapHeader`, rather than concatenating XML strings containing user-supplied data.

Example assuming a `Jaxb2Marshaller` configured for the header package, and `clientContextRoot` is a JAXB object with `@XmlRootElement` or a `JAXBElement<T>` for the `ClientContext` global element:

```java
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class OrdersSoapClient {

    private final WebServiceTemplate template;
    private final Jaxb2Marshaller headerMarshaller;
    private final String endpointUri;

    public OrdersSoapClient(
            WebServiceTemplate template,
            Jaxb2Marshaller headerMarshaller,
            String endpointUri) {
        this.template = template;
        this.headerMarshaller = headerMarshaller;
        this.endpointUri = endpointUri;
    }

    public Object getStatus(
            Object bodyRequest,
            Object clientContextRoot) {

        return template.marshalSendAndReceive(
            endpointUri,
            bodyRequest,
            message -> {
                SoapMessage soap = (SoapMessage) message;
                soap.setSoapAction(
                    "urn:example:orders:GetOrderStatus"
                );

                // clientContextRoot has QName ClientContext.
                headerMarshaller.marshal(
                    clientContextRoot,
                    soap.getSoapHeader().getResult()
                );
            }
        );
    }
}
```

**Key assumptions:** `template` is configured with a marshaller/unmarshaller for the Body, `headerMarshaller` has the appropriate JAXB metadata, the message factory uses SOAP 1.1 per the example WSDL, and `clientContextRoot` is a valid JAXB root. `Object` in the signature is only for readability; production code should use generated JAXB types and explicitly handle responses/Faults.

Each invocation must create its **own header context** (or an immutable object not modified during marshaling). Do not hold a mutable `ClientContext` in a singleton field and repeatedly swap `correlationId` before each call — concurrent threads can mix data. `Jaxb2Marshaller` can be shared once configured if its adapters/listeners are thread-safe.

### If `mustUnderstand` Must Be Set

`mustUnderstand` is a SOAP attribute on the **header block**, not a business field inside `ClientContext`. Depending on the API and SOAP message type, you can obtain the `SoapHeaderElement` and invoke the corresponding mustUnderstand setter, or construct a header structure managed by the framework/WS-Security interceptor. Do not create an un-namespaced `mustUnderstand` attribute: the attribute must belong to the version-appropriate **SOAP Envelope namespace**.

Conceptual snippet when the header block has already been created via the SOAP API:

```java
SoapHeaderElement headerElement = /* element created via SoapHeader */;
headerElement.setMustUnderstand(true);
```

When marshaling the header root directly into `SoapHeader` via JAXB, how you retrieve the corresponding `SoapHeaderElement` and set the attribute depends on the message API/implementation; test the actual output rather than assuming this snippet is a complete method.

### Choosing SOAPAction According to the Contract

`SOAPAction` is an HTTP header in the SOAP 1.1 HTTP binding. `soap.setSoapAction(...)` is the Spring-WS API applied to `SoapMessage`; do not assemble it manually by adding `<SOAPAction>` inside the SOAP Header. When using SOAP 1.2, action/Content-Type representation differs, so follow the published binding.

## 14. Creating SOAP Response Headers on the Server

If the contract requires responses to also carry correlation metadata, the server can add a `ServerContext` or `ClientContextResponse` header block defined separately in the XSD/WSDL.

SOAP 1.1 response example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:orders:header:v1"
    xmlns:ord="urn:example:orders:body:v1">
    <soap:Header>
        <ctx:ServerContext>
            <ctx:correlationId>corr-8a12</ctx:correlationId>
            <ctx:processedBy>orders-service</ctx:processedBy>
        </ctx:ServerContext>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:orderId>ORD-100</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

`ServerContext` here is an **additional illustrative example**, not yet included in the XSD/WSDL from sections 5–6. To make it part of a real contract, declare its global element, message, and `soap:header` in the response binding, and test that clients can read it.

An endpoint/interceptor can use `MessageContext.getResponse()` to access the response message and add headers via the SOAP/JAXB API. Distinguish:

- **Response Header** may contain correlation ID, server metadata, or WS-Addressing `RelatesTo`.
- **Response Body** contains `GetOrderStatusResponse` data or `soap:Fault`.
- **HTTP response headers** such as caching/security headers do not automatically appear inside the SOAP Header.
- **Outbound WS-Security** may sign/encrypt the corresponding parts; let the security interceptor execute in the configured order.

If no response is generated because an error occurs before the SOAP dispatcher (TLS handshake, HTTP auth, proxy), the application may not have an opportunity to create a SOAP response header. Do not expect every network-layer error to carry `correlationId` in SOAP XML.

## 15. Handling Missing, Duplicate, Wrong-Namespace, and Spoofed Headers

A header parser that merely reads XML is not enough to enforce the contract. You need policies for these cases:

| Case | Example | Recommended Handling |
|---|---|---|
| Required business header missing | No `ctx:ClientContext` | Reject per contract or generate fallback if contract allows |
| Optional header missing | No `correlationId` | Server generates a new ID and records the source |
| Duplicate header blocks with same QName | Two `ctx:ClientContext` elements | Reject if contract expects one; avoid picking arbitrarily |
| Wrong header namespace | `ctx:ClientContext` pointing to `/v2` | Do not treat as a `v1` header |
| Wrong child namespace | Un-namespaced `<correlationId>` when XSD requires qualified | Header validation fails |
| Field too long or contains control chars | Correlation ID exceeds limit | Reject/safely sanitize; do not log verbatim |
| `tenantHint` mismatches caller | Client declares a different tenant | Reject authorization; do not trust raw header |
| `mustUnderstand="1"` for unsupported header | Mandatory header targeted at node | Follow SOAP processing model: MustUnderstand Fault |
| Unusual `wsa:To`/`ReplyTo` | Destination violates policy or internal URL | Reject or ignore per policy; prevent SSRF |
| Expired WS-Security timestamp | Replay/stale request | Reject per policy and clock skew tolerance |
| Signature missing required header | Critical metadata unsigned | Reject per signed-parts policy |
| SOAP version mismatch | Envelope 1.2 sent to 1.1 binding | Protocol-level error; do not "fix" by swapping prefixes |
| SOAPAction differs from Action | HTTP action and `wsa:Action` mismatch | Validate per WSDL/WS-A policy; do not guess blindly |

**Namespace matching rule:** QNames compare **namespace URI + local name**, case-sensitively, distinguishing trailing `/` or `urn:...:v1` vs `urn:...:v2`. Different prefixes with the same URI and local name still represent the same header QName.

### When to Return a SOAP Fault?

Classify errors properly:

- **MustUnderstand Fault**: the receiving node is targeted to process a mandatory header but does not understand how to process it per SOAP.
- **SOAP protocol error**: invalid Envelope version, Header/Body structure, or encoding.
- **Header contract validation error**: missing/malformed `ClientContext`; can be mapped to a client/sender Fault per policy.
- **Security Fault**: invalid token/signature/timestamp or WS-SecurityPolicy violation.
- **Business Fault**: queried order does not exist, insufficient domain permissions, or other contract-defined business states.
- **Transport error**: TLS/mTLS, DNS, timeout, or HTTP authentication blocked before SOAP processing; may not produce a SOAP Fault.

Neither `@EnableWs` nor `@PayloadRoot` automatically gives all these error types the same XML Fault detail. Define fault mapping and client error handling at each layer.

## 16. SOAP Fault and `mustUnderstand` Across Versions

An abbreviated SOAP 1.1 MustUnderstand Fault example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:MustUnderstand</faultcode>
            <faultstring>Required SOAP header is not understood</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This illustrates the **protocol fault shape**, without claiming every Spring-WS message factory/interceptor emits this exact wording. SOAP 1.1 uses `faultcode`/`faultstring`; SOAP 1.2 uses `Code`, `Reason`, and may identify the un-understood header in a standard structure.

For business header errors, the system may need a Fault detail per XSD:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="urn:example:orders:error:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid client context</faultstring>
            <detail>
                <err:HeaderValidationFault>
                    <err:code>INVALID_CONTEXT</err:code>
                </err:HeaderValidationFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`err:HeaderValidationFault` is a **custom contract example** not yet declared in the sample XSD/WSDL. To publish it, define the element, add a WSDL fault if appropriate for the operation model, and implement the Fault detail. Do not place tokens, raw credentials, key material, or stack traces into `faultstring`/`detail`.

With WS-Security, verification errors may occur **before the business endpoint** and be handled differently by the security interceptor than business exceptions. Some security error details may be masked to avoid leaking authentication configuration.

## 17. Spring-WS Interceptors: Where to Validate and Store Context

Spring-WS supports `EndpointInterceptor` with callbacks for request, response, fault, and completion. An interceptor can:

- Read the SOAP Header, checking presence and QName.
- Check types, limits, and XSD of the business header.
- Cross-check metadata against the authenticated identity.
- Store `VerifiedRequestContext` in the invocation's `MessageContext`.
- Safely attach the correlation ID to logs/responses when appropriate.
- Return an error per policy if metadata is invalid.

Sketch of a **stateless** interceptor:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class BusinessHeaderInterceptor
        implements EndpointInterceptor {

    private final ClientContextValidator validator;

    public BusinessHeaderInterceptor(
            ClientContextValidator validator) {
        this.validator = validator;
    }

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) throws Exception {

        var header = HeaderLookup.findContext(context);

        VerifiedRequestContext verified =
            validator.validateWithAuthenticatedCaller(
                header, context
            );

        context.setProperty(
            "app.verifiedRequestContext", verified
        );
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {
        // Clean up any resources allocated for this invocation, if any.
    }
}
```

`ClientContextValidator`, `VerifiedRequestContext`, and `HeaderLookup` are application-built components; this code **does not yet implement** identity verification or SOAP Fault construction. A production interceptor must verify the exact interface methods and exception handling for the Spring-WS version in use.

**Do not store** `private String currentCorrelationId` or `private ClientContext lastHeader` on a singleton interceptor. Concurrent requests will overwrite one another. If caching is needed, keys must include tenant/version clearly, never cache mutable SOAP messages, and use thread-safe structures.

### Registering Interceptors via `WsConfigurer`

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
public class SoapInterceptorConfiguration implements WsConfigurer {

    private final BusinessHeaderInterceptor businessInterceptor;

    public SoapInterceptorConfiguration(
            BusinessHeaderInterceptor businessInterceptor) {
        this.businessInterceptor = businessInterceptor;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(businessInterceptor);
    }
}
```

This example assumes `BusinessHeaderInterceptor` is already declared as a bean in an independent configuration or via appropriate component registration. Avoid circular dependencies between a configuration class and beans declared by that same class.

**Interceptor ordering matters:** WS-Security verification, business header checking, and validation must follow a concrete policy order. Do not let handlers trust `tenantHint` before the security layer has established the caller identity. On the other hand, some errors such as unmatched endpoints, HTTP security, or TLS failures can occur **before** these endpoint interceptors are invoked. Therefore, do not rely on them as the sole security barrier in front of all SOAP requests.

## 18. Testing Headers, Context, and Security

A test suite should cover **XML/SOAP**, **context**, **security**, and **transport**.

| Code | Scenario | Expected Outcome |
|---|---|---|
| H01 | `ctx` prefix changed to `h` while keeping URI/local name | Header recognized as the same QName |
| H02 | Valid Body, missing ClientContext header | Reject or fallback per policy |
| H03 | Two ClientContext headers with same QName | Do not arbitrarily process only the first header |
| H04 | Valid header root, un-namespaced child | Header validation rejects |
| H05 | correlationId exceeds max length | Rejected/not logged verbatim |
| H06 | tenantHint differs from authenticated tenant | Authorization rejected |
| H07 | Spoofed SourceSystem without authentication | Permissions never granted based on self-declared value |
| H08 | Header `mustUnderstand="1"` unsupported by receiving node | Responds per MustUnderstand SOAP processing |
| H09 | Optional header omitted | Still processed if contract allows |
| H10 | WS-Addressing Action/To violates policy | Rejected/routed per policy; conflict not ignored |
| H11 | Signature omits required protected header | Rejected when signed-parts policy requires it |
| H12 | Expired / replayed Timestamp | Rejected per security policy |
| H13 | SOAP 1.2 Envelope sent to SOAP 1.1-only service | Version/binding error, not treated as bad business header |
| H14 | Two concurrent requests with distinct correlationIds | No cross-mixing of headers, logs, responses, or context |
| H15 | WSDL referencing header XSD returns 404 | Contract publication test fails |
| H16 | Client uses different prefix in response header | Client reads properly by QName |

### Spring-WS Testing

- **`MockWebServiceClient`**: send a SOAP Envelope containing Header/Body or construct messages via appropriate helpers; verify the endpoint/interceptor receives `ClientContext` and returns the expected SOAP response/Fault. Matchers that only check the Body payload are insufficient to prove headers were processed.
- **`MockWebServiceServer`**: mock the SOAP server for `WebServiceTemplate`; use custom matchers reading `SoapMessage.getSoapHeader()` to assert QNames and required fields rather than matching only the Body.
- **JAXB unit tests**: marshal/unmarshal global header elements, asserting namespace/local name, element order, and XSD constraints.
- **Security integration tests**: use dedicated test certificates/keys in the test environment to test UsernameToken, Timestamp, signed parts, and replay; never use production private keys.
- **HTTP/TLS integration tests**: verify HTTP headers, SOAPAction, SOAP version, mTLS, proxy behavior, and published WSDL/XSD URLs.
- **Concurrency tests**: send requests A/B with different correlationIds and tenants, verifying logs, MessageContext, and responses/Faults contain no cross-request metadata.

**Note:** a mock test that merely asserts an endpoint method returns a result does not prove WS-Security signatures are truly verified, truststores are correct, or headers behave properly through a proxy. Interoperability testing with independent clients/servers is essential for enterprise integrations.

### Example Combined Routing Matrix

| Body QName | Header ClientContext | SOAPAction | Outcome |
|---|---|---|---|
| Valid `GetOrderStatusRequest` | Valid, complete metadata | Matches binding | Expected to succeed |
| Valid | Header prefix changed, URI unchanged | Matches | Still processed if contract/QName preserved |
| Valid | Header URI changed to another version | Matches | Header contract mismatch; reject/policy |
| Valid | Missing required header | Matches | Reject/fallback per contract |
| Wrong `GetOrderStatusRequest` URI | Valid header | Matches | `@PayloadRoot` normally does not match |
| Valid | Valid header, invalid signature | Matches | Security layer rejects |
| Valid | Valid header | Different SOAPAction | Depends on mapping strategy/policy; must test |

Do not conclude that a "valid" SOAPAction fixes a wrong Body QName; likewise, do not conclude a valid header QName means the message is valid when credentials/signatures fail.

## 19. Common Errors and Diagnostic Workflow

| Symptom | Possible Cause | Verification Step |
|---|---|---|
| Endpoint receives Body but cannot see ClientContext | Wrong header QName or header absent | Inspect QNames of direct children of SOAP Header |
| Spring-WS reports unexpected element in header | Wrong JAXB package namespace or stale header XSD | Compare `@XmlSchema`/`@XmlRootElement` and XSD global element |
| Payload validation passes but ClientContext is invalid | `PayloadValidatingInterceptor` enabled only for Body | Add separate validation for Header |
| Client sends token but still gets 401 | HTTP/mTLS/auth differs from WS-Security | Identify the first failing layer |
| MustUnderstand Fault | Required header not understood/processed by target node | Check role/actor, policy, and SOAP version |
| SOAPAction and wsa:Action conflict | Client uses mismatched binding config | Compare WSDL/WS-A policy with actual headers |
| Response A contains correlationId B | Singleton interceptor/endpoint holds mutable field | Move state to MessageContext/request-local |
| Signature fails after gateway rewrites XML | Modified signed parts/namespaces/canonicalization | Inspect signature verification and gateway path |
| Generated client fails to understand header | WSDL lacks `soap:header` or XSD import fails to load | Check binding message/part and schema URLs |
| SourceSystem escalates privileges | Trusting self-declared value as identity | Cross-check against authenticated caller identity |
| Retry creates duplicate order | Sending idempotencyKey without atomic dedup | Unique key, transaction, idempotency policy |
| No SOAP response on TLS error | Request blocked before SOAP engine | Check TLS/proxy/HTTP logs instead of looking for SOAP Fault |
| Response header valid but Body wrong | Conflating Header tests with Body tests | Validate XSD for each part and the full Envelope |
| SOAP 1.2 Header has invalid `actor` attribute | Using SOAP 1.1 conventions on SOAP 1.2 | Check role/relay/version |

A reusable debugging workflow:

1. Check **transport**: HTTP path, TLS/mTLS, authentication, Content-Type, SOAP version.
2. Parse the SOAP Envelope with namespace awareness; list **expanded QNames of header blocks** and the first Body element.
3. Confirm `mustUnderstand`, actor/role, and which node is actually responsible for processing each header.
4. Trace WSDL: `wsdl:binding` → `soap:header` → `wsdl:message` → `wsdl:part/@element` → XSD global element.
5. Compare XSD/JAXB for the header; check child QNames, sequence, types, and data limits.
6. Check WS-Addressing Action/To/MessageID against policy if the system uses it.
7. Verify WS-Security signature, Timestamp, tokens, and authorization **before trusting metadata**.
8. Inspect request-local context, response Header/Body, and Faults; cross-check correlation IDs across layers.
9. Re-run with two distinct requests to catch state leaks; do not rely on a single successful request.
10. Test with an independent client consuming the published WSDL/XSD to catch contract publication issues.

## 20. Hands-on Exercise: Classifying Headers and Determining Trust Levels

An order system provides `GetOrderStatus` and `CreateOrder`. Partners send SOAP 1.1 requests to `/ws/orders`; each operation's Body has a global element from XSD. Policy requires `ClientContext` containing a correlation ID; `CreateOrder` requires an idempotency key; the service uses WS-Security signatures to authenticate the caller and protect required elements.

Given this illustrative SOAP request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:orders:header:v1"
    xmlns:ord="urn:example:orders:body:v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <soap:Header>
        <ctx:ClientContext soap:mustUnderstand="1">
            <ctx:correlationId>corr-9001</ctx:correlationId>
            <ctx:sourceSystem>partner-portal</ctx:sourceSystem>
            <ctx:tenantHint>tenant-A</ctx:tenantHint>
            <ctx:idempotencyKey>idem-1001</ctx:idempotencyKey>
        </ctx:ClientContext>
        <wsa:Action>urn:example:orders:CreateOrder</wsa:Action>
        <wsa:MessageID>urn:uuid:5ae5b2f1-7788-4c40-aefa-000000000002</wsa:MessageID>
        <!-- wsse:Security is omitted in this exercise. -->
    </soap:Header>
    <soap:Body>
        <ord:CreateOrderRequest>
            <ord:orderId>ORD-201</ord:orderId>
        </ord:CreateOrderRequest>
    </soap:Body>
</soap:Envelope>
```

`CreateOrderRequest`, `CreateOrder`, `ServerContext`, and the WS-Security policy in this exercise extend beyond the sample XSD/WSDL in sections 5–6, so this is a **standalone exercise payload**, not XML claimed to be valid against the two earlier sample schemas.

### Questions

1. How many explicit SOAP header blocks appear in `soap:Header` in this exercise? Which children are merely content inside a single block?
2. What is the expanded QName of `ClientContext`?
3. Does changing the `ctx` prefix to `h` while keeping the URI change the QName?
4. Are `sourceSystem=partner-portal` and `tenantHint=tenant-A` sufficient to prove the caller is authorized to access `tenant-A`?
5. When retrying `CreateOrder` after a timeout, should `idempotencyKey` stay the same or be regenerated? Can `MessageID` be used directly as a replacement?
6. Why does `@PayloadRoot` normally rely on `CreateOrderRequest` in the Body rather than `ctx:ClientContext`?
7. If a header has `soap:mustUnderstand="1"` but the receiving node does not know how to process it, how must it respond?
8. If the WS-Security signature only covers the Body, what risk arises if an intermediary alters `tenantHint`?
9. When a client sends SOAP 1.2, which protocol conventions must change?
10. If a response contains another request's correlation ID, which types of shared state in endpoints/interceptors should be checked?

### Reference Answers

1. There are **three explicit header blocks**: `ctx:ClientContext`, `wsa:Action`, and `wsa:MessageID`. `ctx:correlationId`, `ctx:sourceSystem`, `ctx:tenantHint`, and `ctx:idempotencyKey` are children of `ClientContext`, not direct header blocks. `wsse:Security` is only a comment and does not count.
2. `{urn:example:orders:header:v1}ClientContext`.
3. No, provided the namespace URI/local name stay the same and binding logic does not confuse prefixes.
4. No. Authenticated identity, tenant authorization, and integrity/signature checks per policy are required.
5. Keep the same idempotency key for a retry of the same operation; WS-Addressing MessageID serves a different purpose and should only replace it if the contract explicitly defines it and deduplication handling supports it.
6. `@PayloadRoot` maps by the QName of the direct business element inside the SOAP Body. Headers are a separate metadata source; other mapping strategies may exist, but should not be assumed by default.
7. A SOAP `MustUnderstand` Fault matching the SOAP version and actor/role of the processing node.
8. If a critical header is unsigned/unprotected and the application trusts it, tampering, wrong tenant selection, or logic bypass can occur; it must be cross-checked against the security context and signed-parts policy.
9. Envelope namespace, Content-Type/action, role/relay, and Fault structure must match SOAP 1.2; not merely changing XML prefixes.
10. Mutable fields on singleton endpoints/interceptors, shared JAXB DTOs, context/caches missing tenant keys, ThreadLocals without cleanup, callbacks, and async context propagation.

### Extended Experiments

Build three automated test cases:

- **Same QName, different prefix:** send `ClientContext` with prefix `ctx` then `h`, verifying identical parsing and validation rules.
- **Invalid security context:** send `tenantHint` differing from the authenticated caller, verifying the business service is not invoked and no sensitive details leak in the Fault.
- **Two concurrent requests:** send two distinct correlation IDs; verify responses, Faults, logs, and contexts **do not cross-contaminate data**.

Expected results must go beyond HTTP 200. Verify SOAP Header/Body, QNames, header validation, security policies, and idempotency in the data store.

## 21. Summary

The SOAP Header is the structured extensibility region of a SOAP message. **Business headers** carry metadata such as correlation IDs and idempotency keys; **WS-Addressing** carries action, destination, and message correlation info; **WS-Security** carries authentication data, signatures, timestamps, and encryption. Header blocks are identified by **QName**, may use `mustUnderstand` and actor/role to designate processing responsibility, yet **do not become trustworthy** merely by sitting inside a SOAP Envelope.

In **contract-first** Spring Web Services, declare global header elements in XSD, bind them via `soap:header` in WSDL when needed, process them through endpoints/interceptors, and convert raw header data into a **per-request verified context**. Distinguish Header from Body, SOAPAction from `wsa:Action`, and self-declared client metadata from authenticated identity. Combined with safe XML parsing, WS-Security/TLS, and an interoperability test suite, this structure enables SOAP services to handle routing, security, and business context reliably across enterprise systems.
