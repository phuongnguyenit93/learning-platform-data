# SOAP Envelope, Header, Body and the Role of Each Component

## 1. The Big Picture: What Does a SOAP Message Consist Of?

**SOAP (Simple Object Access Protocol)** is an XML-based message exchange protocol. SOAP defines the message structure, how nodes process message extensions, and how errors are represented. SOAP is commonly transmitted over HTTP/HTTPS in enterprise systems, but the SOAP message model **is not identical to HTTP** and can use other transport mechanisms.

In **Spring Web Services (Spring-WS)**, understanding SOAP structure is a foundational prerequisite for designing **contract-first** services: building data models with XSD, publishing WSDL contracts, mapping XML via JAXB, processing requests with endpoints, invoking services with a SOAP client, and testing interoperability. Advanced topics such as SOAP Faults, interceptors, XML security, WS-Security, certificates, and security policies also operate on the message components introduced here.

Every SOAP message has **a single root element `Envelope`**, inside which there may be a `Header` and there must be a `Body`:

```text
SOAP Envelope
├── SOAP Header (optional)
│   ├── Header block: identification/routing
│   ├── Header block: security
│   └── Header block: business context
└── SOAP Body (required)
    ├── Payload: business request or response
    └── or SOAP Fault: structured SOAP error information
```

| Component | Required? | Primary Function | Example |
| --- | --- | --- | --- |
| **Envelope** | Yes | Marks the document as a SOAP message, establishes the SOAP version via namespace, and encloses the parts. | `env:Envelope` |
| **Header** | No | Contains additional **header blocks** for SOAP nodes to process: routing, authentication, signatures, tracking IDs, transactions… | `wsse:Security`, `wsa:Action`, `ctx:Tracking` |
| **Body** | Yes | Contains the main message content: request/response payload or a `Fault` structure when an error occurs. | `ord:GetOrderRequest`, `ord:GetOrderResponse` |
| **Fault** | Only when reporting a SOAP error | Describes a SOAP processing error in a standardized format; resides **inside Body**, not as a sibling of Header or Body. | `env:Fault` |

> A SOAP message can **omit `Header`**, but **must not omit `Envelope` or `Body`**. `Body` can still carry no business payload in certain scenarios; whether it is empty or not must conform to the contract and the message exchange pattern.

### Learning Objectives

You will be able to read SOAP XML, explain the responsibilities of `Envelope`/`Header`/`Body`, distinguish SOAP Headers from HTTP headers, determine which headers must be understood according to `mustUnderstand`, identify a SOAP Fault, and map each part accurately to the Spring-WS programming model.

## 2. Analyzing a Complete SOAP 1.1 Message

Suppose a partner application invokes the `GetOrder` order lookup service. Both parties agree on the business namespace `https://example.com/orders/v1` and the metadata namespace `https://example.com/context/v1`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1"
    xmlns:ctx="https://example.com/context/v1">

    <env:Header>
        <ctx:Tracking env:mustUnderstand="0">
            <ctx:correlationId>req-2026-0007</ctx:correlationId>
        </ctx:Tracking>
    </env:Header>

    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

Reading from the outside in:

1. `env:Envelope` is the root element belonging to the **SOAP 1.1 namespace**.
2. `env:Header` contains `ctx:Tracking`, an application-defined header block for passing a correlation ID to trace the request.
3. `env:mustUnderstand="0"` indicates that the node receiving this header is **not required** to understand and process it under SOAP's `mustUnderstand` mechanism.
4. `env:Body` contains `ord:GetOrderRequest`, which is the root element of the business payload.
5. `ord:orderId` is the data to be processed. Its constraints are described in the business XSD and validated at the schema or business layer.

**Key point:** `env`, `ord`, and `ctx` are only **prefixes** chosen by the XML author. XML elements are identified by the `{namespace URI}localName` pair (QName). Changing `env` to `soap`, or `ord` to `o`, does not change the meaning as long as the namespace URI remains the same. Conversely, changing the URI changes the element's identity.

For example, the following two forms are equivalent in terms of QName:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1"/>
<o:GetOrderRequest xmlns:o="https://example.com/orders/v1"/>
```

However, this form is **not equivalent**, because the namespace differs:

```xml
<ord:GetOrderRequest xmlns:ord="https://example.com/orders/v2"/>
```

## 3. Envelope: Outer Frame and SOAP Version Identifier

`Envelope` has three key responsibilities:

- **SOAP identification:** A SOAP message is not just arbitrary XML; the root element must belong to the corresponding SOAP namespace.
- **Message organization:** Envelope encloses the optional `Header` and the required `Body`, with `Header` placed **before** `Body` if present.
- **Establishing processing scope:** Roles (role/actor), the `mustUnderstand` mechanism, and Faults are interpreted according to the SOAP processing model of the corresponding version.

Example of a minimal SOAP 1.1 Envelope:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <m:Ping xmlns:m="https://example.com/health/v1"/>
    </soap:Body>
</soap:Envelope>
```

`Envelope` does not predefine what the `m:Ping` element means. The business layer or the WSDL/XSD contract defines the meaning, data types, and processing operation of the payload.

### 3.1. SOAP 1.1 and SOAP 1.2 Namespaces

The two most important SOAP versions in enterprise integration are **SOAP 1.1** and **SOAP 1.2**. You cannot simply change prefix notation to switch between the two versions, because **their namespaces, certain processing rules, and Fault formats differ**.

| Property | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Envelope Namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Commonly Used HTTP `Content-Type` | `text/xml; charset=utf-8` | `application/soap+xml; charset=utf-8` |
| Attribute Identifying Header Target | `env:actor` | `env:role` |
| Header Understanding Requirement | `env:mustUnderstand="0"` or `"1"` | `env:mustUnderstand="true"`/`"false"` or `"1"`/`"0"` |
| Forwarding Unprocessed Headers | No `relay` attribute like SOAP 1.2 | Has `env:relay` per SOAP 1.2 rules |
| Fault Structure | `faultcode`, `faultstring`, `faultactor`, `detail` | `Code`, `Reason`, `Node`, `Role`, `Detail` (some parts optional) |

With SOAP 1.1 over HTTP, the `SOAPAction` HTTP header plays a specific role and many integrations expect a specific value. With SOAP 1.2, the `action` parameter may appear in the `application/soap+xml` media type when used; how it is configured depends on the binding and contract. Do not infer the version solely from an endpoint name like `/ws` or from a Java class.

Example of an equivalent SOAP 1.2 message for looking up an order:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="https://example.com/orders/v1">
    <env:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2026-001</ord:orderId>
        </ord:GetOrderRequest>
    </env:Body>
</env:Envelope>
```

**Common pitfall:** sending XML with the SOAP 1.2 namespace but HTTP `Content-Type: text/xml` as in SOAP 1.1; or using SOAP 1.1 when the server binding only supports SOAP 1.2. The endpoint may reject the message before reaching business code.

### 3.2. Envelope Order and Structural Validity

SOAP specifies the frame structure; the following example is **invalid** because `Header` is placed after `Body`:

```xml
<env:Envelope xmlns:env="http://schemas.xmlsoap.org/soap/envelope/">
    <env:Body/>
    <env:Header/>
</env:Envelope>
```

The following example is also **invalid** because `Body` is missing:

```xml
<env:Envelope xmlns:env="http://schemas.xmlsoap.org/soap/envelope/">
    <env:Header/>
</env:Envelope>
```

These structural checks are independent of whether the business payload is valid according to the order XSD.

## 4. Header: Metadata and Processing Requirements Along the Path

`Header` is the extension area of SOAP. Each direct child element of `env:Header` is a **header block**. A message can contain multiple blocks, each with its own namespace and its own processing policy.

Examples of headers in enterprise systems:

| Category | Common Data | Purpose |
| --- | --- | --- |
| Tracing | `correlationId`, `requestId` | Links logs and events of the same request across multiple systems. |
| Routing | WS-Addressing `To`, `Action`, `MessageID`, `ReplyTo` | Provides routing/message-exchange information when the application uses WS-Addressing. |
| Message Security | WS-Security `Security` with tokens, timestamps, signatures… | Carries message-level security data when an appropriate security policy is configured. |
| Coordination | Transaction ID, interaction context | Passes information related to a transaction or processing flow. |
| Related Business Context | Tenant, sales channel, locale | Supplies processing context per the integration contract. |

`Header` is **not automatically secure**. An arbitrary `Authentication` field in the header does not constitute a trustworthy authentication mechanism. To authenticate or protect content, there must be trust rules, proper validation of tokens/signatures/timestamps, access control checks, and transport protection such as TLS when needed.

### 4.1. Header Blocks and Child Elements

```xml
<env:Header xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:ctx="https://example.com/context/v1">
    <ctx:Tracking env:mustUnderstand="0">
        <ctx:correlationId>req-2026-0007</ctx:correlationId>
    </ctx:Tracking>
    <ctx:ClientContext>
        <ctx:channel>PARTNER_API</ctx:channel>
    </ctx:ClientContext>
</env:Header>
```

In this example, `ctx:Tracking` and `ctx:ClientContext` are **two header blocks**; `ctx:correlationId` and `ctx:channel` are merely child elements inside the blocks. SOAP attributes such as `mustUnderstand` and `actor`/`role` are placed on the **header block** to be controlled, and must not be assumed to apply arbitrarily to the entire message.

### 4.2. `mustUnderstand`: When Must a Header Not Be Ignored?

The `env:mustUnderstand` attribute indicates whether **the SOAP node targeted by the header block** is required to understand and properly process that extension.

```xml
<sec:Security env:mustUnderstand="1"
              xmlns:sec="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
              xmlns:env="http://schemas.xmlsoap.org/soap/envelope/">
    <!-- Security content generated by a WS-Security tool -->
</sec:Security>
```

In SOAP 1.1, `"1"` means mandatory to understand; `"0"` means optional. SOAP 1.2 allows both `true`/`false` and `1`/`0`.

Core processing rules:

1. The SOAP node identifies which header blocks **target it**.
2. For a block with `mustUnderstand=true`/`1`, that node must understand and properly process the semantics of the block.
3. If the node cannot understand or cannot enforce the mandatory rules of the header, it must generate a **SOAP `MustUnderstand` Fault** according to the SOAP version in use, rather than silently ignoring it.
4. For an optional block, processing or ignoring it is decided based on the node's role and the application's policy; this does not mean the data is always harmless.

**Important note:** `mustUnderstand` **does not prove** that a signature is valid, a token is correct, or the caller is authorized. It is a SOAP-layer header processing rule. Authentication, signature verification, and replay protection are handled by actual security mechanisms.

### 4.3. `actor`/`role`: Which Node Is the Header Addressed To?

A SOAP message can pass through multiple intermediary nodes before reaching its final destination. Each node may take responsibility for certain headers, while the payload in `Body` is typically intended for the **ultimate receiver**.

```mermaid
flowchart LR
    A["SOAP client"] --> B["Gateway / SOAP intermediary"]
    B --> C["Spring-WS service"]
    B -.-> D["Process headers targeted at intermediary"]
    C -.-> E["Process headers and Body at ultimate receiver"]
```

**SOAP 1.1:** Uses `env:actor` to target a header at a specific processing role; there is a special URI `http://schemas.xmlsoap.org/soap/actor/next` for the next SOAP node. A header that does not declare `actor` is typically understood to be intended for the ultimate receiver.

**SOAP 1.2:** Uses `env:role`. Standard roles include `next` (the next processing SOAP node), `ultimateReceiver` (the final destination), and `none` (not targeted at any processing node). A header that does not declare `role` defaults to targeting the ultimate receiver. SOAP 1.2 also has the `relay` attribute to control cases where an unprocessed header needs to be forwarded through an intermediary according to specific protocol rules.

Example of SOAP 1.2 targeting a header at the next SOAP node:

```xml
<env:Header xmlns:env="http://www.w3.org/2003/05/soap-envelope"
            xmlns:ctx="https://example.com/context/v1">
    <ctx:HopInfo
        env:role="http://www.w3.org/2003/05/soap-envelope/role/next"
        env:mustUnderstand="false"
        env:relay="true">
        <ctx:traceId>trace-123</ctx:traceId>
    </ctx:HopInfo>
</env:Header>
```

`relay` is a SOAP 1.2 forwarding rule, not a requirement for intermediaries to arbitrarily copy every header, nor is it a substitute for security. Using intermediaries in practice must comply with routing/security policies and the SOAP roles that the node advertises support for.

### 4.4. Distinguishing SOAP Headers from HTTP Headers

A request sent over HTTPS has **two independent header layers**:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/orders/GetOrder"

<env:Envelope xmlns:env="http://schemas.xmlsoap.org/soap/envelope/">
  <env:Header>
    <!-- SOAP header blocks reside inside the XML content -->
  </env:Header>
  <env:Body>
    <!-- XML payload resides inside the XML content -->
  </env:Body>
</env:Envelope>
```

| Criterion | HTTP Header | SOAP Header |
| --- | --- | --- |
| Location | At the beginning of the HTTP message, outside the XML. | Inside the `Envelope` element of the SOAP XML. |
| Example | `Content-Type`, `Authorization`, `SOAPAction`. | `wsse:Security`, `wsa:Action`, `ctx:Tracking`. |
| Processing Rules | Governed by HTTP, transport protocol, and server configuration. | Governed by SOAP version, header roles, `mustUnderstand`, and extensions. |
| WSDL Relationship | May be bound by the SOAP/HTTP binding and integration policies. | May be described in the binding/policy and header schema. |

**Do not confuse HTTP `SOAPAction` with the `wsa:Action` element of WS-Addressing**: the two mechanisms may be related according to system specifications, but they are neither the same field nor guaranteed to always have the same value.

## 5. Body: Where Request, Response, or Fault Payloads Reside

In the common document/literal model of enterprise SOAP, `Body` carries a root business XML element, along with child elements described by XSD.

Example request:

```xml
<env:Body xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:ord="https://example.com/orders/v1">
    <ord:GetOrderRequest>
        <ord:orderId>ORD-2026-001</ord:orderId>
    </ord:GetOrderRequest>
</env:Body>
```

Example response:

```xml
<env:Body xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:ord="https://example.com/orders/v1">
    <ord:GetOrderResponse>
        <ord:orderId>ORD-2026-001</ord:orderId>
        <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
</env:Body>
```

Points to distinguish:

- `env:Body` belongs to the **SOAP namespace**; `ord:GetOrderRequest` belongs to the **business namespace**.
- `Body` does not necessarily contain a Java method name. In Spring-WS, endpoints are typically selected based on the **QName of the payload element**.
- The XML payload must satisfy the XSD contract: element names, namespaces, data types, `xs:sequence` order, and required/optional status of fields.
- SOAP allows different message exchange patterns; for example, one-way messaging does not require a business response in all cases. Do not assume every `Body` has a request–response pair.
- XSD describes the **shape** of the data; business behavior, access permissions, and operational side effects are still enforced by the application.

### 5.1. SOAP Body Is Not Necessarily RPC

SOAP was historically used for RPC-based representations, but **SOAP does not mandate the RPC model**. In **document/literal** services, the Body element represents an agreed-upon business document/message. `GetOrderRequest` is the XML element name in the contract, with no requirement that it match the name of the Java method handling it.

In the **contract-first** approach, the sequence aligning with Spring-WS is typically:

```mermaid
flowchart LR
    A["XSD defines payload"] --> B["WSDL describes operation / binding"]
    A --> C["JAXB maps XML ↔ Java"]
    D["SOAP Envelope"] --> E["Spring-WS receives SOAP Body"]
    E --> F["Routes by payload QName"]
    F --> G["@Endpoint processes business logic"]
    C --> G
```

WSDL describes how clients call the service and exchange messages; XSD describes the payload elements and data types. `Envelope` is the protocol layer wrapping that data.

### 5.2. Headers Can Vary While Body Remains Unchanged

Two applications can send the exact same `GetOrderRequest` in the Body while using different tracing schemes or security policies in the Header. This keeps the business payload stable while adding cross-cutting system information.

However, if a header is **required by the integration contract** and the client omits it, the service can still reject the request even if the Body is valid against the XSD. These constraints may be described via WSDL, WS-Policy, or supplementary integration documentation, depending on the system.

## 6. Where Does SOAP Fault Live and What Is It For?

When message processing encounters an error, SOAP defines the `Fault` element **inside Body**. Fault usually replaces the normal business response payload, providing an error code, a description, and detailed information when permitted.

Example error in **SOAP 1.1**:

```xml
<env:Envelope
    xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.com/errors/v1">
    <env:Body>
        <env:Fault>
            <faultcode>env:Client</faultcode>
            <faultstring xml:lang="en">Invalid request</faultstring>
            <detail>
                <err:ValidationError>
                    <err:field>orderId</err:field>
                    <err:message>Must not be blank</err:message>
                </err:ValidationError>
            </detail>
        </env:Fault>
    </env:Body>
</env:Envelope>
```

- `faultcode` indicates the error category; SOAP 1.1 commonly uses basic codes such as `Client`, `Server`, `MustUnderstand`, and `VersionMismatch`.
- `faultstring` provides a human-readable explanation.
- `faultactor` (when present) identifies the node that generated the Fault under the SOAP 1.1 mechanism.
- `detail` (when present) carries detailed data related to Body processing errors, such as a business error code with its own namespace.

With **SOAP 1.2**, the Fault shape is **different** and does not use `faultcode`/`faultstring` like SOAP 1.1:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope">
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
```

SOAP 1.2 also allows elements such as `Subcode`, `Node`, `Role`, and `Detail` depending on context. The sender-side error code is `Sender`; the receiver-side error code is `Receiver`; other categories include `MustUnderstand`, `VersionMismatch`, and `DataEncodingUnknown`.

**Some SOAP errors occur before the endpoint is invoked.** For example, an incorrect Envelope namespace can trigger `VersionMismatch`; a header with `mustUnderstand=1` that the receiving node does not support can trigger `MustUnderstand`. A non-existent `orderId`, by contrast, is typically a business error that needs to be mapped consistently into a SOAP Fault or a business response according to the contract.

Do not infer success or failure from the HTTP status alone: when integrating SOAP over HTTP, you must inspect the **HTTP status, SOAP message type, and Body/Fault content** according to the actual binding and policy. Never expose stack traces, secrets, or unnecessary internal details inside `detail`.

## 7. How Does Spring-WS View SOAP Components?

Spring-WS is built around a **message-oriented** paradigm. Endpoint code typically focuses directly on the payload element of the SOAP Body, while Header information is accessed and inspected separately when needed.

### 7.1. Routing by Body Using `@PayloadRoot`

Suppose `GetOrderRequest`/`GetOrderResponse` are classes generated from XSD using JAXB, marshalling configuration is already set up, and `OrderService` is a business service implemented by the application:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "https://example.com/orders/v1";

    private final OrderService orderService;

    public OrderEndpoint(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handle(@RequestPayload GetOrderRequest request) {
        return orderService.getOrder(request);
    }
}
```

The routing condition lies in **`{https://example.com/orders/v1}GetOrderRequest` inside the Body**. The Java method name `handle`, the class name `OrderEndpoint`, and the XML prefix `ord` do not determine whether the endpoint matches.

This code snippet is an **illustration of an extension point**, not a standalone runnable project: it requires Spring-WS configuration, `MessageDispatcherServlet`, JAXB marshalling/unmarshalling, business classes, and corresponding error handling. Do not rely on Java method signatures to conclude that a WSDL has been automatically generated; in Spring-WS's contract-first model, XSD/WSDL must still be managed separately.

### 7.2. Accessing the Raw Message's Header and Body

For headers that need to be handled inside an endpoint, Spring-WS allows access to `MessageContext` and the `SoapMessage` type:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

@Endpoint
public class OrderEndpointWithContext {
    private static final String NS = "https://example.com/orders/v1";

    private final OrderService orderService;

    public OrderEndpointWithContext(OrderService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse handle(
            @RequestPayload GetOrderRequest request,
            MessageContext messageContext) {

        SoapMessage soapRequest = (SoapMessage) messageContext.getRequest();
        SoapHeader soapHeader = soapRequest.getSoapHeader();

        // A dedicated component must validate required headers,
        // security policies, and access permissions before business processing.
        // soapHeader can be passed as input to that processor.
        return orderService.getOrder(request);
    }
}
```

This example illustrates **where to retrieve the SOAP Header**; it does not yet perform header validation or authentication. In a real application, if a header is mandatory, you must verify the correct header type, value, processing permissions, and error representation when missing or invalid; merely calling `getSoapHeader()` must not be considered security enforcement. Common cross-cutting rules should be placed in an **interceptor** or compatible **WS-Security** integration to avoid duplicating code across endpoints.

Spring-WS also provides `WebServiceTemplate` on the SOAP client side to send messages, marshal/unmarshal payloads via OXM/JAXB, and customize outgoing messages (for example, adding contract-compliant headers). The library includes classes for manipulating SOAP messages and SOAP Faults; use the API appropriate for the deployed Spring-WS version.

### 7.3. Where Each Type of Constraint Is Enforced

| Constraint | Appropriate Handling Layer |
| --- | --- |
| Envelope matches SOAP version, message has valid SOAP structure | SOAP message factory / protocol stack. |
| Header recognition and `mustUnderstand`/role rule checks | SOAP processing layer and registered extensions. |
| Signature, token, timestamp, and access permission checks | WS-Security configuration, authentication/authorization mechanisms, and security interceptors. |
| Validating data structure in Body | XSD/schema validation; Spring-WS's `PayloadValidatingInterceptor` can be used. |
| Mapping XML payload ↔ Java object | JAXB/OXM. |
| Processing `GetOrderRequest` into business result | `@Endpoint` together with business services. |
| Mapping errors to SOAP Faults | Contract-aligned exception resolver / fault handling mechanism. |

This separation of concerns keeps the business endpoint clean and well-structured while adding tracing, security, and error handling.

## 8. Troubleshooting Workflow for Reading a SOAP Request

When a request is not processed as expected, follow this sequence:

```mermaid
flowchart TD
    A["Receive HTTP request / SOAP message"] --> B{"Valid Envelope and SOAP version?"}
    B -->|No| V["Protocol error / VersionMismatch"]
    B -->|Yes| C{"Mandatory headers understood and processed?"}
    C -->|No| M["SOAP MustUnderstand Fault"]
    C -->|Yes| D{"Body payload has matching QName?"}
    D -->|No| R["Failed to route to correct endpoint"]
    D -->|Yes| E{"Payload valid against schema?"}
    E -->|No| S["Validation error / Configured Fault"]
    E -->|Yes| F["Business processing"]
    F --> G["SOAP response or SOAP Fault"]
```

This diagram is a **conceptual diagnostic checklist**, not a guarantee of the internal call order in every Spring-WS configuration. A security interceptor may reject a request early; a SOAP stack may detect structural errors before dispatching to an endpoint.

### Scenario A — Incorrect Envelope Namespace

The client sends SOAP 1.2 to an endpoint/stack that only accepts SOAP 1.1. The result may be a version error or rejection at the protocol layer. Check the `Envelope` namespace, HTTP media type, and WSDL binding.

### Scenario B — Unsupported Mandatory Header

The client sends a custom header with `mustUnderstand="1"`; the receiving node is the header's target but has no corresponding handler. This is a SOAP conformance error and typically requires a `MustUnderstand` SOAP Fault. It must not be ignored simply because the Body looks valid.

### Scenario C — Wrong Body QName

`GetOrderRequest` is in namespace `.../v2` while the endpoint maps namespace `.../v1`. As a result, the matching endpoint may not be found. Renaming the Java method alone will not fix it; you must fix the contract/routing or send the request with the correct namespace.

### Scenario D — Schema-Valid XML Violating Business Rules

`orderId` is a valid string in the right namespace, but the order does not exist or the caller lacks permission to view it. XSD cannot detect this. Business logic and the security layer must handle it according to the appropriate error contract.

## 9. Design and Security Practices to Apply

1. **Keep boundaries clear:** Envelope/Header belong to the SOAP frame; Body payload belongs to the business schema. Do not stuff all metadata into the payload when that data is designated as a shared header.
2. **Publish truly mandatory headers:** Clearly document the namespace, header name, values, processing roles, when to send, and behavior when missing or invalid; coordinate with WSDL and security policies as needed.
3. **Never hardcode prefix names:** Use QName (`namespace URI` + `localName`) for routing, checking, and extracting XML, because prefixes are chosen by the sender.
4. **Verify SOAP version and binding:** SOAP 1.1/1.2 differ in namespaces, media types, actor/role, Faults, and transport rules.
5. **Do not treat SOAP Header as a confidential channel:** SOAP over HTTP is still XML data that can be logged or pass through intermediaries. Use TLS, WS-Security, certificate management, and sensitive-data log masking rules as required by the integration.
6. **Separate protocol errors from business errors:** `VersionMismatch`/`MustUnderstand` differ from `OrderNotFound`. Design Faults clearly, consistently, and without leaking internal data.
7. **Configure XML parsers securely:** Apply XXE prevention, limit processing size/resources, control attachments when using MTOM, and verify signatures over the exact content being used.
8. **Test with real XML messages:** Interoperability is not just a successful compile; test Envelope, Header, Body QName, SOAP Faults, WSDL/XSD, and partner clients.

## 10. Practical Scenario: Handling a Message from a Partner

A partner sends the following SOAP 1.1 message:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.com/orders/v1"
            xmlns:c="https://example.com/context/v1">
    <s:Header>
        <c:Tracking s:mustUnderstand="0">
            <c:correlationId>t-00091</c:correlationId>
        </c:Tracking>
        <c:PolicyContext s:mustUnderstand="1">
            <c:policyId>POLICY-A</c:policyId>
        </c:PolicyContext>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-2026-001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

**Evaluation:**

- **Envelope:** Correct SOAP 1.1 namespace, `Header` and `Body` elements in the proper order.
- **Header block 1:** `Tracking` is not mandatory to understand per `mustUnderstand`; it can be used for tracing if a suitable processor exists.
- **Header block 2:** `PolicyContext` is mandatory to understand at the targeted receiving node (no `actor` is declared, so it defaults to the ultimate receiver). If the service does not support the semantics and processing of `PolicyContext`, it must return a `MustUnderstand` Fault; it must not proceed as if the header did not exist.
- **Body:** Payload root has QName `{https://example.com/orders/v1}GetOrderRequest`, matching the `@PayloadRoot` example above. However, this only confirms routing capability; schema validation and business processing are still required before producing a response.

**If only `Tracking` is present and `PolicyContext` is absent**, the message may proceed to Body processing without hitting this `MustUnderstand` error. The service may still require `PolicyContext` under the **business/policy contract**; that case must be enforced as a separate integration requirement. `mustUnderstand` and "a header that must be sent" are **two distinct concepts**.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "SOAP = XML sent over HTTP." | SOAP has its own message model and processing rules; HTTP is just one common transport. |
| "Header and Body are siblings of Envelope." | `Envelope` is the root element; `Header` and `Body` are child elements of Envelope. |
| "Every SOAP message must have a Header." | `Header` is optional; `Body` and `Envelope` are required. |
| "Placing Header after Body is fine." | If `Header` is present, it must precede `Body` according to the SOAP structure. |
| "`mustUnderstand=1` means the header is authenticated." | It only means the target node must understand/process the header; authentication and authorization are separate responsibilities. |
| "SOAP Header is the same as HTTP `Authorization`/`SOAPAction`." | HTTP headers live outside the XML; SOAP Header is part of the XML Envelope. |
| "Body always contains a Java method name." | In Spring-WS, the XML payload QName can be completely independent of Java method names. |
| "SOAP Fault lives inside Header." | SOAP Fault is an error structure located inside `Body`. |
| "Changing prefix `soap` to `env` changes the SOAP version." | The version is determined by the Envelope's namespace URI. |
| "If XSD is valid, the security Header is valid too." | Payload schema validation does not verify tokens, signatures, or security policies. |

## 12. Self-Check Questions

1. In a SOAP message, which element is the root, which is optional, and which is required?
2. `env:Header` has three direct child elements. How many header blocks are there? Does a child element of a block automatically become another block?
3. A client sends `s:GetOrderRequest` instead of `ord:GetOrderRequest`, but both prefixes point to the URI `https://example.com/orders/v1`. Can an endpoint routing via `@PayloadRoot` receive it?
4. Why does `mustUnderstand="1"` not equate to successful WS-Security authentication?
5. Under what circumstances is a `MustUnderstand` SOAP Fault generated, and where does that error reside in the Envelope?
6. A client sends a SOAP 1.2 Envelope with HTTP `Content-Type: text/xml`. What should be checked when the server rejects the request?
7. Are HTTP `SOAPAction` and `wsa:Action` in the SOAP Header the same field?
8. If `Body` is valid against the XSD but the order ID does not exist, should the error be handled at the protocol, validation, or business layer?

**Key takeaway:** `Envelope` defines the SOAP frame and version; `Header` carries supplementary information and processing rules targeted at specific SOAP nodes; `Body` contains business content or a `Fault`. Reading the boundaries among these three components accurately enables clean XSD/WSDL contract design, reliable JAXB and `@Endpoint` mapping in Spring-WS, and strong control over security and interoperability across enterprise systems.
