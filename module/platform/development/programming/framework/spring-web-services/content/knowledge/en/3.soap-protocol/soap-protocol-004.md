# Application Headers, WS-* Headers, and HTTP Headers in SOAP

## 1. Learning Objectives

In a SOAP call, the word "header" can refer to **three different kinds of information at separate layers**:

1. **HTTP headers** belonging to the HTTP request/response, such as `Content-Type`, `Authorization`, `SOAPAction`, and `X-Correlation-ID`.
2. **SOAP application headers**, which are XML elements defined by the application or enterprise inside `<soap:Header>`, such as `RequestContext`, `TenantContext`, or `BusinessChannel`.
3. **SOAP headers from the WS-* specifications** that conform to a supplementary standard, such as `wsa:Action` from WS-Addressing, `wsse:Security` from WS-Security, or headers from WS-ReliableMessaging.

The goal of this lesson is to distinguish the **location, scope, meaning, and handling** of all three header types; understand `mustUnderstand` and SOAP node roles; choose the right header for contract requirements; and practice with Spring Web Services (Spring-WS) following a **contract-first** approach using XSD/WSDL, JAXB, endpoints, SOAP clients, and interceptors.

This belongs to the **SOAP Protocol** chapter of the `SPRING_WEB_SERVICES` module. This lesson does not assume any WS-* specification is mandatory for all systems; specific policies must be confirmed with integration partners.

## 2. Distinguishing the Three Header Layers

| Criterion | HTTP Header | SOAP Application Header | SOAP WS-* Header |
| --- | --- | --- | --- |
| **Where is it located?** | In the HTTP request/response headers, outside the SOAP XML. | Child elements of `soap:Header`. | Child elements of `soap:Header`, belonging to a WS-* specification namespace. |
| **Who defines it?** | HTTP, SOAP/HTTP binding, gateway, or application. | Development team / partners via a custom XML contract. | The corresponding specification, e.g., WS-Addressing, WS-Security. |
| **Examples** | `Content-Type`, `SOAPAction`, `Authorization`. | `m:RequestContext`, `m:PartnerId`. | `wsa:Action`, `wsa:MessageID`, `wsse:Security`. |
| **Representation** | HTTP header field name and value. | XML element with a QName (namespace + local name). | XML element with a standardized QName. |
| **Who processes it?** | HTTP server, proxy, gateway, transport layer; sometimes the application. | SOAP endpoint/interceptor per the contract. | Middleware and WS-* processors with compatible configuration. |
| **Part of SOAP Envelope?** | No. | Yes. | Yes. |
| **Does `mustUnderstand` apply?** | No; HTTP has its own rules. | Yes, on each SOAP header block. | Yes, on each SOAP header block. |
| **Impact when switching transport?** | Depends on HTTP transport. | Can preserve SOAP message semantics across other transports. | Depends on the WS-* specification and supported transport/binding. |

> **Key point:** `SOAPAction` (an HTTP header in SOAP 1.1) and `wsa:Action` (a WS-Addressing SOAP header) are **two fields at two different layers**. They may need to be consistent according to configuration or policy, but they cannot arbitrarily replace one another.

SOAP is commonly sent over HTTP/HTTPS. However, the SOAP Envelope format and SOAP header semantics are not identical to HTTP header semantics.

### 2.1. Location Diagram

```mermaid
flowchart TD
    A["HTTP request"] --> H["HTTP headers: Content-Type, Authorization, SOAPAction ..."]
    A --> B["HTTP message body"]
    B --> C["SOAP Envelope"]
    C --> D["SOAP Header"]
    C --> E["SOAP Body"]
    D --> F["Application headers: RequestContext, TenantContext ..."]
    D --> G["WS-* headers: wsa:Action, wsse:Security ..."]
    E --> I["Business payload: GetOrderRequest ..."]
```

`Header` in SOAP is an **XML element of the Envelope**. The term `header` in HTTP refers to a **field at the transport protocol layer**. This determines where each is parsed, validated, routed, and logged.

## 3. Structure of `soap:Header`

A basic SOAP message has an `Envelope` containing at most one `Header` and exactly one `Body`. If `Header` is present, it must precede `Body`. Each direct child element of `Header` is called a **SOAP header block**. Blocks carry independent data or follow a specific processing specification.

SOAP 1.2 example with an application header:

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:meta="urn:example:orders:meta:v1"
    xmlns:ord="urn:example:orders:api:v1">
  <env:Header>
    <meta:RequestContext env:mustUnderstand="true">
      <meta:PartnerId>partner-17</meta:PartnerId>
      <meta:CorrelationId>req-20261127-0042</meta:CorrelationId>
    </meta:RequestContext>
  </env:Header>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-0042</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Here:

- `env:Header` is the SOAP container.
- `meta:RequestContext` is a custom application-defined header block.
- `env:mustUnderstand="true"` requires the targeted SOAP node to understand and process the header according to its published semantics; a mandatory header cannot be silently ignored.
- `ord:GetOrderRequest` is the business payload inside the SOAP Body.

The namespace `urn:example:orders:meta:v1` separates the metadata contract from the business namespace `urn:example:orders:api:v1`. Prefix names like `meta`, `env`, or `ord` are merely XML aliases; element identity is determined by the **namespace URI and local name**.

Header blocks should be XML elements with explicit namespaces. Avoid relying on hardcoded prefixes or comparing raw XML strings, since prefixes, whitespace, and attribute order can change while the message retains the exact same meaning.

## 4. SOAP 1.1 and SOAP 1.2: `mustUnderstand`, `actor`, `role`, and `relay`

### 4.1. What Does `mustUnderstand` Mean?

`mustUnderstand` is a SOAP-defined attribute that requires the **targeted** SOAP node to properly process the header block's semantics. If the node does not understand a mandatory header, it must return a SOAP Fault with the **MustUnderstand** code for the corresponding SOAP version.

SOAP 1.1 example:

```xml
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
             xmlns:meta="urn:example:orders:meta:v1">
  <meta:RequestContext soap:mustUnderstand="1">
    <meta:PartnerId>partner-17</meta:PartnerId>
  </meta:RequestContext>
</soap:Header>
```

SOAP 1.2 example:

```xml
<env:Header xmlns:env="http://www.w3.org/2003/05/soap-envelope"
            xmlns:meta="urn:example:orders:meta:v1">
  <meta:RequestContext env:mustUnderstand="true">
    <meta:PartnerId>partner-17</meta:PartnerId>
  </meta:RequestContext>
</env:Header>
```

In SOAP 1.1, `mustUnderstand` uses `"0"` or `"1"`. In SOAP 1.2, XML Schema lexical booleans allow `"false"`/`"true"` or `"0"`/`"1"`. Always follow the published SOAP version/binding and partner test suite.

**`mustUnderstand` is not an authentication or authorization mechanism.** It marks a SOAP-layer processing obligation for the header. A parsed header can still have invalid values, lack access permissions, or violate business rules.

### 4.2. Which Node Is the Header Intended For?

A SOAP message can pass through intermediary nodes such as gateways or routers before reaching the final application. SOAP allows a header to target a specific role rather than assuming every header is meant only for the final application.

| Aspect | SOAP 1.1 | SOAP 1.2 |
| --- | --- | --- |
| Target attribute name | `soap:actor` | `env:role` |
| Target omitted | Implicitly targeted at the ultimate receiver under the SOAP 1.1 processing model. | Defaults to the `ultimateReceiver` role. |
| "Next node" target | `http://schemas.xmlsoap.org/soap/actor/next` | `http://www.w3.org/2003/05/soap-envelope/role/next` |
| Predefined "ultimate receiver" role | No equivalent standard role URI in SOAP 1.1. | `http://www.w3.org/2003/05/soap-envelope/role/ultimateReceiver` |
| Role "no node processes this" | No standardized equivalent value. | `http://www.w3.org/2003/05/soap-envelope/role/none` |
| Attribute requesting forwarding if unprocessed | No `relay` equivalent. | `env:relay`. |

SOAP 1.2 example targeting a header at the next node:

```xml
<meta:RouteHint
    xmlns:meta="urn:example:orders:meta:v1"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:role="http://www.w3.org/2003/05/soap-envelope/role/next"
    env:mustUnderstand="false"
    env:relay="true">
  region-apac
</meta:RouteHint>
```

This example depicts optional routing metadata; when a node does not process the header, SOAP 1.2's `relay` attribute governs forwarding according to the SOAP processing model. It **does not create a proxy by itself** or guarantee an intermediary will forward it.

Avoid three incorrect inferences:

1. A header with `mustUnderstand="true"` does not mean **every node along the path** must process it; the obligation applies to the node targeted via `actor`/`role`.
2. A node that understands the XML syntax of a header does not necessarily **enforce its semantics**.
3. When using an intermediary, whether headers are kept, modified, removed, or forwarded must follow the SOAP version's processing model and integration contract; do not assume every HTTP gateway is a SOAP intermediary.

### 4.3. The `MustUnderstand` SOAP Fault

If the receiver has no handler for a mandatory header targeting it, the proper SOAP-layer response is a Fault rather than processing the payload as if the header were absent. SOAP 1.1 typically sets `faultcode` to `soap:MustUnderstand`; SOAP 1.2 sets `env:Code/env:Value` to `env:MustUnderstand` and may provide `env:NotUnderstood` to identify the offending header.

When debugging, inspect the full element name (QName), SOAP version, header roles, interceptor configuration, and WS-* capabilities on both sides. Marking a header as mandatory in a request does not automatically make a Spring-WS endpoint know how to handle it.

## 5. Application Headers: When Are They Needed and How to Design Them?

Application headers are used to carry **shared metadata** for a call, such as sender source, correlation ID, integration channel version, or processing context shared across multiple operations.

Data that directly defines an operation's business behavior—such as `orderId`, `amount`, or `currency`—usually belongs in the **Body** to keep request/response contracts clear. Placing data in a header does not automatically make it secure or trustworthy.

### 5.1. Example of a Shared Metadata Contract

| Field | Role | Design Notes |
| --- | --- | --- |
| `PartnerId` | Declared partner identifier. | Must be cross-checked against authenticated identity; never rely solely on a client-asserted value for authorization. |
| `CorrelationId` | Tracks the same processing flow across logs and tracing. | Validate format/length; do not use as security evidence. |
| `ClientVersion` | Aids compatibility diagnostics. | Do not use as a substitute for namespace/XSD versioning. |
| `Channel` | Marks integration channel: B2B, batch, portal. | Restrict accepted values and accompanying processing rules. |
| `Locale` | Message language hint. | Must not alter the semantics of structured error codes. |

For contract-first design, define application headers in a dedicated or shared XSD, then publish them in the WSDL with the appropriate binding.

### 5.2. XSD for an Application Header

Condensed XSD example:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:meta:v1"
           xmlns:tns="urn:example:orders:meta:v1"
           elementFormDefault="qualified">

  <xs:element name="RequestContext" type="tns:RequestContextType"/>

  <xs:complexType name="RequestContextType">
    <xs:sequence>
      <xs:element name="PartnerId" type="xs:string"/>
      <xs:element name="CorrelationId" type="xs:string"/>
      <xs:element name="ClientVersion" type="xs:string"
                  minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>
</xs:schema>
```

XSD defines the structure and data types. When publishing WSDL with a SOAP 1.1 or SOAP 1.2 binding, you can use the `soap:header` element of the **WSDL 1.1 SOAP binding** to indicate which message part is carried in the SOAP Header; do not confuse this binding element with `<soap:Header>` in runtime messages.

Additionally, specify:

- Which headers are required for which operations; when missing, what Fault or business error is returned.
- Whether the header is signed/encrypted; who is allowed to modify it at an intermediary.
- Whether `mustUnderstand` is required or only application-level validation.
- Versioning and compatibility rules when adding fields or changing namespaces.
- Rules for protecting logs, sensitive data, and value lengths.

**XSD validation is not the entirety of security.** A `PartnerId` header that passes XSD validation can still be spoofed if it is not bound to the caller's verified identity.

## 6. WS-* Headers: Use Standards When a Corresponding Policy Exists

"WS-*" is an umbrella term for various web services specifications. Not every WS-* standard is supported by a given SOAP stack, and simply adding an element to the SOAP Header does not make it compliant. Key specifications in enterprise integration include:

| Group | Typical Headers | Purpose |
| --- | --- | --- |
| **WS-Addressing** | `wsa:Action`, `wsa:To`, `wsa:MessageID`, `wsa:ReplyTo`, `wsa:RelatesTo` | Logical addressing, message intent, and request/response correlation. |
| **WS-Security** | `wsse:Security` containing tokens, timestamps, signatures, or encryption metadata per policy | Message-level protection when properly configured. |
| **WS-ReliableMessaging** | Sequence and acknowledgment headers per WS-RM version | Provides specific delivery assurances if both stacks and parties implement it. |
| **WS-Policy / WS-SecurityPolicy** | Not a fixed data header; policies may be published via metadata/WSDL. | Expresses capabilities/requirements such as algorithms, tokens, and parts to be signed. |

### 6.1. WS-Addressing

WS-Addressing decouples message identity and logical addressing from transport details. Key elements include:

- `wsa:To`: logical destination address.
- `wsa:Action`: URI describing the message intent/operation per the contract.
- `wsa:MessageID`: unique identifier for the message.
- `wsa:ReplyTo`: endpoint reference indicating the reply address in supported scenarios.
- `wsa:RelatesTo`: points to a related message, typically used to correlate a response with a request.

Simple example:

```xml
<env:Header
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Action env:mustUnderstand="true">
    urn:example:orders:v1/GetOrder
  </wsa:Action>
  <wsa:To env:mustUnderstand="true">
    https://api.example.com/ws/orders
  </wsa:To>
  <wsa:MessageID>
    urn:uuid:550e8400-e29b-41d4-a716-446655440000
  </wsa:MessageID>
</env:Header>
```

`wsa:Action` is not SOAP 1.1's `SOAPAction`. If both parties use WS-Addressing and an HTTP-level action in the SOAP binding, verify the action consistency rules of the applicable binding/specification. Also do not assume every partner supports asynchronous replies simply because `ReplyTo` can be sent.

### 6.2. WS-Security

WS-Security declares security data in one or more `wsse:Security` header blocks, such as timestamps, security tokens, XML signatures, or encryption directives. Example **illustrating a timestamp, not yet a digitally signed and authenticated message**:

```xml
<wsse:Security
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    env:mustUnderstand="true">
  <wsu:Timestamp wsu:Id="TS-1">
    <wsu:Created>2026-11-27T02:00:00Z</wsu:Created>
    <wsu:Expires>2026-11-27T02:05:00Z</wsu:Expires>
  </wsu:Timestamp>
</wsse:Security>
```

A timestamp enables time-window validation if the receiver actually configures verification for it. **A timestamp alone does not prove identity, integrity, or prevent replay attacks.** You need authentication policies, signatures/tokens, clock synchronization, nonces/unique identifiers, and/or replay-cache state when required.

In Spring-WS, `Wss4jSecurityInterceptor` can help handle several WS-Security mechanisms based on WSS4J. The exact configuration must match the policy and library version: keystore/truststore, certificates, algorithms, signed parts, expiration checks, tokens, and processing order.

### 6.3. WS-ReliableMessaging Is Not a Default Feature

WS-RM headers can describe sequences and acknowledgments to provide delivery guarantees defined by the specification. Using SOAP does not automatically make requests safe to retry or give you exactly-once business processing.

If a partner requires WS-RM, verify the version, implementation engine, persistence, timeouts, disconnect handling, and interoperability tests. In many systems, **business idempotency** remains a separate requirement even when the messaging layer has reliable delivery mechanisms.

## 7. HTTP Headers in SOAP/HTTP

HTTP headers are processed at the transport, proxy, gateway, servlet container, or security layer before the SOAP message reaches the endpoint.

| HTTP Header | Common Role | Pitfall to Avoid |
| --- | --- | --- |
| `Content-Type` | Declares media type and encoding of the HTTP request body. | SOAP 1.1 and SOAP 1.2 use different bindings/media types. |
| `SOAPAction` | SOAP 1.1 HTTP binding field used to indicate request intent. | Not the same header as `wsa:Action` inside the SOAP Envelope. |
| `Authorization` | HTTP-layer authentication credentials, e.g., Basic/Bearer per system. | Does not replace WS-Security when the contract requires message-level security. |
| `Accept` | HTTP response media types accepted by the client. | Does not determine which SOAP version the server will process. |
| `X-Correlation-ID` or `traceparent` | Traces requests across HTTP infrastructure. | Gateways may alter or strip headers; a propagation strategy is needed. |
| `Host` | Identifies the target HTTP host. | May differ from the logical `wsa:To` URI behind a reverse proxy. |
| `Content-Encoding` | E.g., gzip compression in HTTP. | Decompression overhead and compatibility must be tested. |

### 7.1. SOAP 1.1 HTTP Example

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
Authorization: Bearer <access-token>
X-Correlation-ID: req-20261127-0042
```

The **HTTP body** following the headers contains a SOAP 1.1 Envelope with namespace `http://schemas.xmlsoap.org/soap/envelope/`. The token above is merely a placeholder, not real credentials.

### 7.2. SOAP 1.2 HTTP Example

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
Authorization: Bearer <access-token>
X-Correlation-ID: req-20261127-0042
```

The **HTTP body** following the headers contains a SOAP 1.2 Envelope with namespace `http://www.w3.org/2003/05/soap-envelope`. In the SOAP 1.2 HTTP binding, the `action` parameter of the `application/soap+xml` media type can indicate message intent. **Do not add or copy a `SOAPAction` field out of SOAP 1.1 habit** once the service has agreed on SOAP 1.2; always follow the partner's binding and policy.

### 7.3. Limitations to Understand

- HTTP headers belong to a single HTTP request/response exchange. When a SOAP service travels over another transport, HTTP-specific fields cease to exist automatically.
- Proxies can add, strip, or rewrite HTTP headers. A message-level SOAP intermediary has different roles and responsibilities than an HTTP reverse proxy.
- HTTP headers are parsed under HTTP rules, where field names are case-insensitive. XML element names are QNames and are case-sensitive.
- TLS/mTLS protects the connection per configuration; WS-Security can protect the message and signed content across multiple hops. Both layers may be needed together.
- Never use `Host`, `X-Forwarded-*`, or client-supplied application headers as the source for identity/authorization decisions without a verified trust chain and proper validation.

## 8. Complete Example: One Call with All Three Header Layers

Suppose an order lookup application uses SOAP 1.2. The contract specifies:

- SOAP Body contains `GetOrderRequest`.
- SOAP application header `meta:RequestContext` contains `PartnerId` and `CorrelationId`.
- WS-Addressing requires `wsa:Action` and `wsa:To`.
- HTTP uses `Content-Type: application/soap+xml` and a correlation ID at the gateway.
- Transport-layer security uses a Bearer token per hypothetical policy; if the partner requires digital message signing, add WS-Security per the agreed policy.

**HTTP request:**

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1/GetOrder"
Authorization: Bearer <access-token>
X-Correlation-ID: req-20261127-0042
```

**SOAP Envelope in the HTTP body:**

```xml
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:meta="urn:example:orders:meta:v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:api:v1">
  <env:Header>
    <meta:RequestContext env:mustUnderstand="true">
      <meta:PartnerId>partner-17</meta:PartnerId>
      <meta:CorrelationId>req-20261127-0042</meta:CorrelationId>
    </meta:RequestContext>
    <wsa:Action env:mustUnderstand="true">
      urn:example:orders:v1/GetOrder
    </wsa:Action>
    <wsa:To env:mustUnderstand="true">
      https://api.example.com/ws/orders
    </wsa:To>
    <wsa:MessageID>urn:uuid:550e8400-e29b-41d4-a716-446655440000</wsa:MessageID>
  </env:Header>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-0042</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Table showing what the receiver can process:

| Information | Source | Usage |
| --- | --- | --- |
| `Content-Type` and action parameter | HTTP header | Identifies the SOAP media type and handles the appropriate binding. |
| `Authorization` | HTTP header | Authenticates the caller at the transport/gateway layer per policy. |
| `X-Correlation-ID` | HTTP header | Tracks the request across HTTP infrastructure. |
| `meta:RequestContext` | SOAP application header | Reads partner context and correlation ID after authentication/validation. |
| `wsa:Action`, `wsa:To` | WS-Addressing SOAP header | Provides message intent and logical address when the stack supports WS-Addressing. |
| `ord:GetOrderRequest` | SOAP Body | Passes the business request to the endpoint. |

Both `CorrelationId` values in the HTTP and SOAP headers are set identically in this example by **integration convention**. SOAP and HTTP do not synchronize them automatically. If they differ, the system must have rules for choosing the trusted source, checking consistency, or logging both values for tracing.

`wsa:MessageID` is a WS-Addressing message identifier; it is not automatically a transaction idempotency key. For state-changing commands, client and server must still agree on a business idempotency strategy.

## 9. Handling Headers in Spring Web Services

### 9.1. Path from HTTP to Endpoint

A typical flow when using Spring-WS on a servlet stack:

```mermaid
flowchart TD
    A["SOAP client"] --> B["HTTP/TLS, proxy, gateway"]
    B --> C["Servlet filter and security"]
    C --> D["MessageDispatcherServlet"]
    D --> E["Spring-WS EndpointInterceptor"]
    E --> F["WS-Security / schema validation per config"]
    F --> G["@Endpoint: payload + SOAP application header"]
    G --> H["Business service"]
    H --> I["SOAP response / Fault"]
```

The diagram shows **responsibility boundaries** and does not mandate an exact runtime interceptor order. Specific interceptor configuration determines execution order. HTTP filters run at the servlet layer; `EndpointInterceptor` inspects the SOAP message; `@Endpoint` executes business logic.

### 9.2. Reading Application Headers with `@SoapHeader`

Suppose the client sends `meta:RequestContext`. Spring-WS supports a `SoapHeaderElement` parameter in `@Endpoint` methods using the `@SoapHeader` annotation.

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:api:v1";
    private final OrderQueryService orderQueryService;

    public OrderEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            @SoapHeader("{urn:example:orders:meta:v1}RequestContext")
            SoapHeaderElement requestContext) {

        // Convert requestContext.getSource() into an XSD-validated XML model
        // using an Unmarshaller or appropriate mechanism.
        // Authorize access based on the authenticated identity.
        RequestContext context = parseAndValidate(requestContext.getSource());
        return orderQueryService.getOrder(request.getOrderId(), context);
    }

    private RequestContext parseAndValidate(javax.xml.transform.Source source) {
        // Illustrates mapping/validation hook; actual implementation
        // depends on JAXB context, XSD, and security policy.
        throw new UnsupportedOperationException("Implement XML validation");
    }
}
```

This is an **illustrative skeleton** showing where to read the header, not a ready-to-run endpoint. To make it complete, you need DTO/JAXB generated classes, `OrderQueryService`, marshalling configuration, and an implementation of `parseAndValidate`. If a mandatory header is missing, convert it into a contract-compliant error response rather than relying on a `NullPointerException`.

Depending on the Spring-WS version and how JAXB classes are generated from XSD, methods may accept/return `JAXBElement<T>` or classes annotated with `@XmlRootElement`. Align the code with your actual JAXB output.

### 9.3. Using `EndpointInterceptor` for Shared Logic

If multiple endpoints need the same header validation, an interceptor is usually better than duplicating parsing logic in every endpoint.

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

public class RequestContextInterceptor implements EndpointInterceptor {

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint)
            throws Exception {
        SoapMessage message = (SoapMessage) context.getRequest();
        SoapHeader header = message.getSoapHeader();

        // Locate block by QName; validate content; combine with
        // authenticated identity to verify PartnerId/tenant.
        // If invalid, throw/generate a contract-compliant Fault.
        // For mandatory headers, satisfy SOAP mustUnderstand
        // semantics per actual stack configuration.
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint)
            throws Exception {
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint)
            throws Exception {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex)
            throws Exception {
        // Cleanup if needed.
    }
}
```

The template above only demonstrates the extension point. You must register the interceptor in Spring-WS configuration, define schema validation and error mapping, verify `mustUnderstand` for the target SOAP version, and test with a real client. Notably, having `@SoapHeader` or an `EndpointInterceptor` **does not automatically guarantee handling of all WS-* protocols**.

### 9.4. Writing Application Headers from a SOAP Client

In a client using `WebServiceTemplate`, a callback lets you attach SOAP headers when sending a request. You can leverage a JAXB marshaller instead of concatenating XML manually.

```java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-0042");

RequestContext context = new RequestContext();
context.setPartnerId("partner-17");
context.setCorrelationId("req-20261127-0042");

Object response = webServiceTemplate.marshalSendAndReceive(
    request,
    message -> {
        SoapMessage soap = (SoapMessage) message;
        // Applies when a SOAP 1.1 contract requires SOAPAction;
        // for SOAP 1.2, verify the corresponding binding/action.
        soap.setSoapAction("urn:example:orders:v1/GetOrder");

        // headerMarshaller is configured with JAXB metadata
        // for RequestContext and its root element RequestContext.
        headerMarshaller.marshal(
            context, soap.getSoapHeader().getResult());
    });
```

This snippet assumes `webServiceTemplate`, `headerMarshaller`, and JAXB classes are already configured. The comment regarding `setSoapAction` should be adjusted to match the actual SOAP binding; do not reuse the exact same sender configuration for SOAP 1.1 and 1.2 without verification.

For WS-Security, use supported interceptor/policy mechanisms instead of appending tokens or signing XML strings manually. Digital signing requirements involve canonicalization, element references, certificates, and signature validation, none of which can be safely handled via string replacement.

### 9.5. Reading or Writing HTTP Headers

HTTP headers belong to filters, gateways, or the transport layer. In a servlet-based Spring application, they can be read in a servlet filter:

```java
String correlationId = request.getHeader("X-Correlation-ID");
String authorization = request.getHeader("Authorization");
```

Here `request` is an `HttpServletRequest` in a registered servlet filter. For typical HTTP security, delegate token validation to Spring Security/filter chains or a trusted gateway; do not copy raw bearer tokens into a SOAP application header just for "easier forwarding."

On the SOAP client, HTTP headers can be added via a message sender or transport callback compatible with your Spring-WS and HTTP client versions. Check the actual sender library rather than assuming `@SoapHeader` can manipulate HTTP headers.

## 10. Choosing the Right Place for Data

Where information is placed affects interoperability, security, and portability across transports:

| Data | Recommended Location | Reason |
| --- | --- | --- |
| Order ID, amount, business content | SOAP Body | Tied to the operation and request/response schema. |
| Partner metadata shared across operations | SOAP application header | Separate XML contract, reusable, supports `mustUnderstand` rules if needed. |
| Standardized logical address, Action, MessageID | WS-Addressing SOAP header | WS-* ecosystem defines clear semantics once agreed upon. |
| Signatures, security tokens, and message-level timestamps | WS-Security SOAP header | Message-level security policy and cross-hop verification capability. |
| Authentication for HTTP API connection | HTTP `Authorization`, TLS/mTLS | Handled by the corresponding HTTP/security layer. |
| Media type and SOAP/HTTP binding | HTTP `Content-Type`, `SOAPAction` in SOAP 1.1 | Enables HTTP/SOAP processors to select the right binding. |
| Trace ID across HTTP hops | HTTP `traceparent`/correlation header | Supported by observability tools; if needed across non-HTTP SOAP transports, design explicit mapping. |
| Idempotency of state-updating commands | Defined in request/metadata contract | Must be persisted and checked at the business layer; never infer from auto-generated message IDs. |

A helpful rule of thumb: if a field only has meaning for a specific **operation**, prefer Body; if it is shared across operations and belongs to the message contract, consider an application header; if a matching WS-* standard exists, consider that standard; if it is an HTTP/TLS responsibility, use the transport layer.

## 11. Security, Interoperability, and Monitoring

### 11.1. Avoid Confusing Headers with Trust Levels

No header is inherently trustworthy simply because it appears in XML or HTTP. A client can forge `PartnerId`, `CorrelationId`, `wsa:To`, or `X-Forwarded-For`. The system must verify the trusted source, bind identity to authorization, and use digital signatures when integrity protection over specific content is required.

If signing SOAP messages, the policy must specify **exactly which components are signed**, including the Body and critical headers. Signing only the Body while trusting unprotected routing/partner headers can open security gaps. You must also guard against XML signature wrapping attacks and handle element references correctly.

### 11.2. Protecting the XML Parser

XML data in both SOAP Body and Header is untrusted input. Enforce limits on message size, structural depth, header size, entity expansion, and disable external entity resolution (XXE) on all applicable parsers. Use the framework's JAXB/XML APIs with secure settings rather than parsing directly with regex.

### 11.3. Contract-Based Interoperability Testing

Practical checklist:

1. **SOAP version:** Envelope namespace, `Content-Type`, and `SOAPAction`/action parameter match WSDL/binding.
2. **Application headers:** QName, required elements, child sequence per XSD, version, and namespace are accurate.
3. **`mustUnderstand` and roles:** test unknown headers, mandatory headers, and headers targeting intermediaries/ultimate receivers.
4. **WS-Addressing:** verify `wsa:Action`, `To`, `MessageID`, and `RelatesTo` if applicable; check consistency with the binding.
5. **WS-Security:** verify tokens, signatures, timestamps, trust chains, certificate expiration, replay protection, and signed elements per policy.
6. **HTTP transport:** test whether gateways/reverse proxies preserve `Authorization`, correlation headers, media types, and header length limits.
7. **Errors:** test structured SOAP Faults, HTTP statuses, authentication/authorization failures, timeouts, and correlation logging.
8. **Real clients:** test against published WSDL/XSD and real partner messages, not solely unit tests on internal DTOs.

### 11.4. Common Debugging Symptoms

| Symptom | Check First |
| --- | --- |
| `415 Unsupported Media Type` | Is SOAP 1.1 sending `text/xml` or SOAP 1.2 sending `application/soap+xml`? Did a proxy rewrite `Content-Type`? |
| Operation not found despite valid Body | Payload QName, namespace, `SOAPAction`/action parameter, `wsa:Action`, and endpoint mapping. |
| `MustUnderstand` SOAP Fault | Which mandatory header lacks a handler? Are role/actor and SOAP version aligned? |
| WS-Security verification fails | Certificates, timestamps, signature scope, tokens, canonicalization, and trust chain. |
| Request missing from trace | Correlation ID altered at gateway, mismatched between SOAP/HTTP, or not propagated. |
| One client works, another fails XML parsing | Namespace/prefix, schema version, element ordering, optional elements, JAXB mapping. |
| Tokens leaked in logs | Unmasked HTTP/SOAP header logging; fix log points and retention policies. |

In production systems, logs should include correlation IDs, operation QNames, SOAP Fault types, and processing duration. Avoid logging entire `wsse:Security`, `Authorization`, or payloads containing personal/financial document data.

## 12. Applied Exercise

**Scenario:** A partner connects to the `SubmitInvoice` service. They need an integration unit ID (`PartnerId`), use HTTP Basic authentication in the test environment, include `wsa:MessageID`, and require signing both the SOAP Body and `PartnerId`. The gateway expects `X-Correlation-ID` in logs.

Determine where each piece of information belongs before checking the hints:

- `InvoiceNumber` and invoice content: **SOAP Body**, as this is the operation's business data.
- `PartnerId`: **SOAP application header** per the parties' XSD/WSDL; must be bound to the sender's verified identity.
- `wsa:MessageID`: **WS-Addressing SOAP header**; used to identify the message, not as a default replacement for an idempotency key.
- Signature covering the SOAP Body and `PartnerId`: **WS-Security header** carrying the signature and references per the security policy; the signed parts must match the contract documentation.
- HTTP Basic credentials: **HTTP `Authorization`** over a TLS-protected connection, per partner policy.
- `X-Correlation-ID`: **HTTP header**, optionally synchronized by convention with an application header if cross-transport tracing is needed.

Test cases to include: correct SOAP version and binding, request missing `PartnerId`, unhandled `mustUnderstand` header, invalid signature, expired timestamp, proxy stripping `X-Correlation-ID`, and `SubmitInvoice` retried after a timeout. For retries, **business-level idempotency** is required to prevent duplicate invoices.

## 13. Knowledge Summary

In SOAP, `<soap:Header>` holds **SOAP header blocks**, not a list of HTTP headers. **Application headers** describe context specific to the integration contract; **WS-* headers** implement the semantics of specifications such as WS-Addressing or WS-Security; and **HTTP headers** control the transport layer.

When building services with Spring-WS using contract-first, design clear XSD/WSDL and header policies, map JAXB carefully, read/write application headers via SOAP APIs, use interceptors for shared cross-cutting logic, and handle WS-Security with standard mechanisms. Always verify `mustUnderstand`, `actor`/`role`, SOAP version, transport limits, and real-client interoperability. Properly separating these three header layers prevents routing, security, and message-processing failures when integrating enterprise systems.
