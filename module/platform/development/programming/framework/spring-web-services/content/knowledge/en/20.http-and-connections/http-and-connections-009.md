# Content-Type, Charset, SOAPAction, and Transport-Managed Headers

## 1. Why Can an XSD-Valid SOAP Message Still Be Rejected?

In a **contract-first** **Spring Web Services (Spring-WS)** service, XSD defines XML elements and data types, WSDL publishes operations/bindings/addresses, JAXB maps XML ↔ Java, and `@Endpoint` with `@PayloadRoot` handles business logic. Yet before an endpoint is ever invoked, a SOAP message must pass through **HTTP transport**, the web container, reverse proxies, and the SOAP Envelope reader.

For example, a client sends a `GetOrderRequest` Body with the right namespace and receives `415 Unsupported Media Type`. Or a request carries UTF-8 XML while the header declares `charset=ISO-8859-1`, corrupting Vietnamese diacritics. In another case, a client sends an HTTP `SOAPAction` mismatching the WSDL, and a developer edits `@PayloadRoot` instead of checking the binding and mapping. These are **transport ↔ SOAP protocol boundary** failures, not always XSD/JAXB bugs.

**Lesson topic:** how to configure, distinguish, and test `Content-Type`, `charset`, `SOAPAction`, and transport-managed HTTP headers within the `SPRING_WEB_SERVICES` module—contract-first SOAP development with Spring-WS, XSD/WSDL, JAXB, endpoints/clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise compatibility testing.

### Learning Objectives

After this lesson in the **HTTP and Connections** chapter, you will be able to:

1. Explain the differences among HTTP headers, SOAP Envelope/Body/Header, and XSD business data.
2. Choose the right `Content-Type` for **SOAP 1.1** and **SOAP 1.2**, including MTOM requirements.
3. Explain `charset` relative to the XML declaration, byte encoding, BOM, and Unicode.
4. Distinguish **HTTP `SOAPAction`**, SOAP 1.2's `action` parameter, `wsa:Action` (WS-Addressing), and the QName in `@PayloadRoot`.
5. Identify HTTP headers **managed by the HTTP client/server/container/proxy** so you never overwrite them manually or confuse them with SOAP Headers.
6. Configure `WebServiceTemplate`, SOAP message factories, and callbacks to send requests matching the binding, and observe transport via servlet filters.
7. Write integration tests covering request/response headers, SOAP Faults, security, encoding, and contract compatibility.

> **Principle:** XSD-valid XML satisfies the **payload** requirement, not whether the HTTP request/response carries the right MIME type, SOAP version, action, or encoding. Conversely, valid HTTP headers do not prove the SOAP Body is valid or the caller is authorized.

## 2. Three Data Regions: HTTP Header, SOAP Header, SOAP Body

Conceptualize a SOAP-over-HTTP request as:

```text
HTTP request line:
  POST /ws HTTP/1.1

HTTP headers (transport):
  Host, Content-Type, SOAPAction, Authorization,
  Content-Length / Transfer-Encoding, Accept-Encoding, ...

HTTP entity body:
  <soap:Envelope>
      <soap:Header> ... WS-Security, WS-Addressing ... </soap:Header>
      <soap:Body> ... GetOrderRequest from XSD ... </soap:Body>
  </soap:Envelope>
```

```mermaid
flowchart TD
    A["HTTP/TLS client"] --> B["Proxy / gateway / load balancer"]
    B --> C["HTTP connector & MessageDispatcherServlet"]
    C --> D["SoapMessageFactory: read Envelope per SOAP version"]
    D --> E["SOAP Header: security, addressing, mustUnderstand"]
    D --> F["SOAP Body: root QName → EndpointMapping"]
    F --> G["Payload validation / JAXB / @Endpoint"]
    G --> H["SOAP response or SOAP Fault"]
    H --> I["HTTP response status + headers + body"]
```

| Region | Examples | Typically managed by |
| --- | --- | --- |
| **HTTP request/response headers** | `Content-Type`, `SOAPAction`, `Content-Length`, `Authorization`, `Accept-Encoding`. | HTTP message sender, servlet container, reverse proxy/gateway; some configured by the app. |
| **SOAP Envelope namespace** | SOAP 1.1 `http://schemas.xmlsoap.org/soap/envelope/`; SOAP 1.2 `http://www.w3.org/2003/05/soap-envelope`. | SOAP message factory and protocol. |
| **SOAP Header** | `wsse:Security`, `wsa:Action`, `wsa:MessageID`, contract metadata. | SOAP processing/interceptors and WS-Security/WS-Addressing policies. |
| **SOAP Body** | `ord:GetOrderRequest`, `ord:GetOrderResponse`, `soap:Fault`. | XSD/WSDL contract, endpoint mapping, JAXB/OXM/serializer. |

**Do not confuse:** the HTTP `SOAPAction` header does **not** live inside `<soap:Header>`. HTTP `Authorization` is **not** a WS-Security `UsernameToken`. They can appear together while protecting completely different layers.

### 2.1. HTTP and SOAP Have Independent Responsibilities

- HTTP specifies **transport path, method, MIME type, encoding parameters, transferred entity, and transport security metadata**.
- SOAP governs **Envelope structure, Headers, Body, Faults, SOAP node roles, and protocol namespaces**.
- XSD/WSDL describes the business **wire contract**—QNames, elements, types, SOAP binding/operations/service address.
- JAXB/OXM maps **payload** XML to/from Java classes per binding; it does not choose HTTP `Content-Type` merely because a class carries `@XmlRootElement`.

If a SOAP 1.2 Envelope is sent with `Content-Type: text/xml` meant for SOAP 1.1, failure can happen **before** the app reaches JAXB decoding. If `Content-Type: application/soap+xml` is sent with the wrong Body root QName, the SOAP stack parses the version cleanly yet finds no matching endpoint.

## 3. `Content-Type`: Distinguishing SOAP 1.1 and SOAP 1.2

`Content-Type` is an **HTTP entity header** describing the entity body's media type. When sending SOAP over HTTP, it tells the stack which representation and envelope rules apply. Never treat `Content-Type` as arbitrary application metadata.

### 3.1. SOAP 1.1 Typically Uses `text/xml`

Typical **SOAP 1.1** request example:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.com/orders/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
  <soap:Header/>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

In real HTTP/1.1, an entity body also requires **length framing** (such as `Content-Length` or chunked transfer). The example omits length headers deliberately to focus on MIME/action; **it is a structural illustration, not a raw byte-for-byte TCP capture**.

Alignment required:

| Component | Value |
| --- | --- |
| Common HTTP method | `POST` |
| `Content-Type` | `text/xml; charset=utf-8` |
| HTTP `SOAPAction` | Action value from WSDL SOAP 1.1 binding, usually quoted. |
| SOAP Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` |
| Payload QName | `{https://example.com/orders/v1}GetOrderRequest` |

`text/xml` alone does not guarantee valid SOAP XML: a client could send plain XML with no Envelope. `@PayloadRoot` routes on the **QName of the root element inside the SOAP Body**, not on `Content-Type`.

### 3.2. SOAP 1.2 Typically Uses `application/soap+xml`

**SOAP 1.2** request example:

```http
POST /ws HTTP/1.1
Host: api.example.com
Content-Type: application/soap+xml; charset=utf-8; action="https://example.com/orders/GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope
    xmlns:env="http://www.w3.org/2003/05/soap-envelope"
    xmlns:ord="https://example.com/orders/v1">
  <env:Header/>
  <env:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
  </env:Body>
</env:Envelope>
```

Key differences:

- Media type is **`application/soap+xml`**, not `text/xml`.
- `action` is a **parameter on `Content-Type` itself** in the standard SOAP 1.2 HTTP binding; it does not sit in a standalone `SOAPAction` header as in SOAP 1.1.
- Envelope namespace is `http://www.w3.org/2003/05/soap-envelope`.
- SOAP 1.2 Faults use `env:Code`, `env:Reason`, and `env:Detail`, differing from SOAP 1.1.

The `action` parameter in SOAP 1.2 **is not always mandatory**; exact rules depend on the binding/WSDL/integration policy. When present, it should align with message semantics, yet **must never be used as proof of authentication or authorization**.

### 3.3. Quick Comparison Table

| Aspect | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
| --- | --- | --- |
| Common `Content-Type` | `text/xml; charset=utf-8` | `application/soap+xml; charset=utf-8` |
| Where HTTP action travels | `SOAPAction` header | `action` parameter on `Content-Type` when used. |
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Sender-side Fault | `faultcode=soap:Client` | `env:Code/env:Value=env:Sender` |
| Receiver-side Fault | `soap:Server` | `env:Receiver` |
| WSDL 1.1 binding | `soap:binding` / `soap:operation soapAction` | Uses matching SOAP 1.2 binding extensions. |
| Java JAXB payload code | Can **share** XSD/QName payloads. | Can **share** XSD/QName payloads. |
| Runtime SOAP message factory | Must match SOAP 1.1. | Must match SOAP 1.2. |

**Note:** Reusing the same JAXB class `GetOrderRequest` does not automatically switch a client from SOAP 1.1 to SOAP 1.2. That is a **SOAP protocol + HTTP binding** change, not a single JAXB annotation.

### 3.4. Response `Content-Type` Must Match Too

When returning success, the server serializes the corresponding SOAP Envelope with a matching HTTP response media type. Example:

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
      <ord:orderId>ORD-000123</ord:orderId>
      <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

In SOAP 1.2, responses normally carry `Content-Type: application/soap+xml; charset=utf-8` and the SOAP 1.2 Envelope namespace. **A SOAP Fault is also a SOAP message**, so response headers, Envelope version, and HTTP status must be tested together.

Never treat `HTTP 200` as proof the Body conforms to XSD/WSDL; and never assume every `HTTP 500` holds a SOAP Fault—proxies/gateways can return HTML, JSON, or an empty body.

### 3.5. Can `application/xml` or `text/plain` Be Used?

`application/xml` is a generic XML media type, **not** the standard media type for the SOAP 1.1/1.2 HTTP bindings above. `text/plain` is even less appropriate for SOAP. A custom server with a specialized adapter might accept variants, yet standard clients must send the **exact agreed binding** rather than relying on server leniency.

When receiving HTTP `415 Unsupported Media Type`, check the **request `Content-Type`** and SOAP version first; do not immediately tweak the XML Body or `@PayloadRoot`.

## 4. Charset, XML Declaration, and Byte Encoding

`charset` in `Content-Type` is a **MIME parameter** specifying how to decode the XML entity's bytes. It differs from:

- **Namespace URI:** identity of an XML element.
- **`encoding` in the XML declaration:** declares how the XML document is encoded.
- **`Accept-Language`:** client's preferred natural language, unrelated to UTF-8.
- **`Content-Encoding`:** HTTP payload transform such as `gzip`, not character encoding.

### 4.1. Recommended Consistent Configuration

```http
Content-Type: text/xml; charset=utf-8
```

And document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body/>
</soap:Envelope>
```

**Actual transmitted bytes must be UTF-8.** `UTF-8` in the XML declaration and `utf-8` in the header denote the same encoding regardless of casing.

For example, in a message containing `<ord:note>Đơn hàng đã xác nhận</ord:note>`: if the client encodes bytes as UTF-8 while declaring `charset=ISO-8859-1`, the receiver may misread characters, breaking signature verification, validation, bindings, or corrupting data.

### 4.2. Do Not Concatenate Strings to Build XML and Guess Charset

Anti-pattern example:

```java
// Broken model: encoding UTF-8 bytes while claiming ISO-8859-1 in HTTP.
byte[] bytes = xmlString.getBytes(StandardCharsets.UTF_8);
request.header("Content-Type", "text/xml; charset=ISO-8859-1");
```

Instead, use a properly configured JAXB/DOM/StAX serializer or SOAP message factory. When sending raw bytes in tests, **pick one charset, encode bytes accurately, and declare it consistently**.

### 4.3. Multiple Encoding Declarations Must Agree

| Source | Example | Meaning |
| --- | --- | --- |
| HTTP `Content-Type` | `charset=utf-8` | How HTTP entity bytes are interpreted per binding/XML rules. |
| XML declaration | `encoding="UTF-8"` | Encoding declared inside the XML document. |
| Byte Order Mark (BOM) | UTF-8 BOM or UTF-16 BOM | Can affect encoding detection per XML rules. |
| Java `String` | Character data inside the JVM | Not raw network bytes. |
| JAXB/StAX serializer | `UTF-8` output | Actual byte producer. |

**When declarations conflict**, behavior varies by XML/MIME rules, parsers, and stacks; avoid relying on fallbacks. Test **actual wire bytes** over HTTP rather than comparing `String`s in unit tests. For modern integrations, UTF-8 is usually the cleanest, most interoperable choice, whereas legacy contracts using UTF-16 or other encodings require deliberate support.

### 4.4. What When `charset` or XML Declaration Is Omitted?

XML parsers follow rules using the BOM, initial bytes, and XML declaration, while MIME/HTTP bindings define `charset` defaults. Never assume "no charset always means ISO-8859-1" or "always UTF-8" across **every** media type and XML version; defaults differ by media type, applicable spec, and library.

In contracts you control, **consistently send explicit UTF-8**. When receiving XML from partners omitting `charset`, test your exact parser/binding, BOM handling, and agreed encoding rather than letting the server guess from its OS locale.

### 4.5. Charset Is Not Language

`charset=utf-8` can encode Vietnamese, Japanese, and all Unicode characters; it does not dictate which natural language a SOAP Fault reason uses. SOAP 1.2 `env:Reason/env:Text` uses `xml:lang` for language tagging, e.g., `xml:lang="vi"`. SOAP 1.1 `faultstring` lacks the same structure as SOAP 1.2 Reason.

If a client requires Vietnamese UI text, that is a **localization and fault-contract policy**, not a reason to change character encoding away from UTF-8.

## 5. `SOAPAction`: The HTTP Binding Action Is Not a Java Method Name

`SOAPAction` often confuses teams because some SOAP services route on action, whereas most Spring-WS examples use `@PayloadRoot` to route on the Body QName.

### 5.1. In SOAP 1.1, `SOAPAction` Is an HTTP Request Header

The SOAP 1.1 HTTP binding defines the `SOAPAction` header to indicate the intent of a SOAP HTTP request. Common form:

```http
SOAPAction: "https://example.com/orders/GetOrder"
```

Two other forms carry distinct meanings in SOAP 1.1:

```http
SOAPAction: ""
```

and:

```http
SOAPAction:
```

Meanings under SOAP 1.1:

- **With URI:** action is expressed by the agreed URI reference; the WSDL normally defines it.
- **Quoted empty string `""`:** the SOAP HTTP request intent is conveyed by the HTTP request URI; some services/WSDLs specify an empty action.
- **Header present with no value:** provides no information about the message's intent.
- **Header absent:** distinct from a present empty header under client/gateway conventions.

Do not assume every server/gateway interprets the last three forms identically. SOAP 1.1 interoperability profiles (such as WS-I Basic Profile) and legacy systems may require the action **enclosed in double quotes**, even when empty. Follow **your WSDL/binding and tested integration rules**, not a one-off test client that happened to work once.

### 5.2. `soapAction` in WSDL 1.1

A WSDL 1.1 SOAP 1.1 binding may declare:

```xml
<!-- Excerpt inside wsdl:binding / wsdl:operation. -->
<soap:operation soapAction="https://example.com/orders/GetOrder"/>
<wsdl:input>
    <soap:body use="literal"/>
</wsdl:input>
<wsdl:output>
    <soap:body use="literal"/>
</wsdl:output>
```

Here:

- `soap:operation/@soapAction` belongs to the **WSDL SOAP binding**.
- Its value can be used by clients to populate SOAP 1.1's **HTTP `SOAPAction`**.
- It is **not** the request element's QName and does **not** have to match `GetOrderRequest`, Java method `getOrder`, or the servlet URL.
- Never alter the action when renaming a Java method if the external contract did not change.

For instance, one operation can involve:

```text
WSDL operation: GetOrder
WSDL soapAction: https://example.com/orders/GetOrder
SOAP Body QName: {https://example.com/orders/v1}GetOrderRequest
Java method: OrderEndpoint#findById(...)
HTTP URL: https://api.example.com/ws
```

These are **five distinct identifiers/paths with separate roles**; comparing raw strings casually causes misdiagnosis.

### 5.3. SOAP 1.2 `action` Parameter Differs from HTTP `SOAPAction`

SOAP 1.2 `application/soap+xml` can carry:

```http
Content-Type: application/soap+xml; charset=utf-8; action="https://example.com/orders/GetOrder"
```

This is a **MIME parameter**, not a separate `SOAPAction` HTTP header. SOAP 1.2 does not use SOAP 1.1's `SOAPAction` header as its standard action mechanism; partners demanding both represent a **custom compatibility convention** that must be verified against the binding and stack.

Some SOAP stacks expose a shared API named `setSoapAction` or `SoapActionCallback` to set the action. **Do not assume from the API name that wire headers look identical in both SOAP versions.** Always inspect `Content-Type` and the actual HTTP headers emitted by the message factory.

### 5.4. `wsa:Action` in the SOAP Header Is an Independent Axis

With **WS-Addressing**, a client may send:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action>https://example.com/orders/GetOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:6bdb0e1e-0f81-4b89-98bf-73354fa26320</wsa:MessageID>
</soap:Header>
```

`wsa:Action` resides in the **SOAP Header**, processed by WS-Addressing/endpoint mapping or supporting policies. It does not become HTTP `SOAPAction` just because the URI text matches.

One request may carry all three:

```text
HTTP SOAPAction (SOAP 1.1) or Content-Type action (SOAP 1.2)
SOAP Header wsa:Action
SOAP Body root QName
```

If the contract mandates they **stay consistent**, enforce validation explicitly and test mismatched combinations. Never assume Spring-WS automatically applies a logical **AND** across all three when multiple endpoint mappings exist.

### 5.5. `@PayloadRoot` and `@SoapAction` Map on Different Keys

Spring-WS supports multiple endpoint mapping strategies. Two common ones:

| Mapping | Annotation | Key used |
| --- | --- | --- |
| `PayloadRootAnnotationMethodEndpointMapping` | `@PayloadRoot(namespace, localPart)` | QName of the **root payload element in the SOAP Body**. |
| `SoapActionAnnotationMethodEndpointMapping` | `@SoapAction(value)` | SOAP action per supported mechanism. |

Example A — endpoint keyed by Body QName:

```java
@PayloadRoot(
    namespace = "https://example.com/orders/v1",
    localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request) {
    return service.findOrder(request);
}
```

Example B — a **separate** endpoint strategy keyed by `SOAPAction`:

```java
@SoapAction("https://example.com/orders/GetOrder")
@ResponsePayload
public GetOrderResponse getByAction(
        @RequestPayload GetOrderRequest request) {
    return service.findOrder(request);
}
```

Both snippets are **signature illustrations** assuming an `@Endpoint` bean with matching application service and JAXB classes. **Do not register two competing methods expecting the runtime to combine conditions automatically.** When multiple `EndpointMapping` beans exist and a request matches more than one, mapping order/precedence dictates which method runs.

**Never use `SOAPAction` for authorization:** action is sender-supplied protocol metadata. Any caller can send an arbitrary action; authenticate identity, WS-Security signatures, certificates, and resource permissions independently.

### 5.6. Mismatched Combinations to Test

| Body root QName | HTTP/WSDL action | What to verify |
| --- | --- | --- |
| Valid | Valid | Request reaches expected endpoint and returns right response. |
| Valid | Wrong | Payload-root mapping may still match; gateway/policy or action mapping may reject. |
| Wrong | Valid | Payload-root mapping misses; action mapping may behave differently. |
| Wrong | Wrong | No unintended business logic executes. |
| Valid | Empty action header per WSDL | Empty action convention (including quotes) transmitted and handled cleanly. |
| Valid | HTTP `SOAPAction` matches, `wsa:Action` differs | If using WS-Addressing, verify consistency policy rather than ignoring. |

`SOAPAction` may be used by firewalls, gateways, or middleware for filtering/routing, yet is **insufficient to establish identity or permissions**. When an endpoint is not matched, safely log **Body QName, `SOAPAction`, and active mappings** before altering the contract.

## 6. HTTP Headers Owned by Transport

When using `WebServiceTemplate`, the HTTP sender, HTTP server, and gateways collaborate to produce and read HTTP headers. Not every header should be set manually by business code.

### 6.1. Ownership Matrix

| Header | Usually managed by | What the application needs to know |
| --- | --- | --- |
| `Host` / `:authority` (HTTP/2) | HTTP client, connection, proxy. | Must match public/virtual host, TLS SNI, and certificate validation. |
| `Content-Type` | SOAP message factory + HTTP sender/container. | Must match SOAP 1.1/1.2, charset, MTOM, and binding. |
| `SOAPAction` (SOAP 1.1) | SOAP client callback/factory + HTTP sender. | Follows WSDL; distinct from Body QName. |
| `Content-Length` | HTTP sender/server. | Never hardcode from Java character count; computed from actual bytes and framing. |
| `Transfer-Encoding: chunked` (HTTP/1.1) | HTTP transport. | Governs transport framing only; **does not select SOAP operation**. |
| `Connection`, `Keep-Alive` | HTTP connection management. | Hop-by-hop; not a SOAP Header or business metadata. |
| `Accept` | Client/gateway. | Representations the client accepts; distinct from request `Content-Type`. |
| `Accept-Encoding` | HTTP client. | Advertises compression support like gzip if stack-compatible. |
| `Content-Encoding` | Transport/compression layer. | Indicates compressed/encoded body coding; distinct from `charset`. |
| `Authorization` | HTTP authentication/security stack. | Basic/Bearer etc. protect HTTP, **distinct** from SOAP Header WS-Security tokens. |
| `Cookie`/`Set-Cookie` | HTTP session/security or explicit app need. | Stateless SOAP usually avoids cookies, though some legacy systems require them. |
| `User-Agent` | HTTP client. | Useful for diagnosing client version; never trust for security. |
| `Retry-After` | Server/proxy on relevant errors. | HTTP retry hint only; client must still verify idempotency. |
| `Date`, `Server` | Web container/proxy. | Avoid unnecessarily exposing server version details. |
| `traceparent`, `tracestate` | Tracing infrastructure. | Validate and bound inputs; never treat as authentication. |
| `X-Forwarded-*` / `Forwarded` | Trusted reverse proxy. | Trust only via trusted-proxy configuration; external callers can spoof. |

**Hop-by-hop headers** such as `Connection`, `Transfer-Encoding`, and headers listed in `Connection` are owned by each HTTP hop; proxies must not forward them blindly as end-to-end metadata. Over HTTP/2, framing and pseudo-headers differ from HTTP/1.1—for example, `Transfer-Encoding: chunked` is disallowed in HTTP/2.

### 6.2. Why Not Set `Content-Length` Manually?

`Content-Length` measures **bytes** in the HTTP entity body, **not** Java `String` character count, XML element count, or pre-compression size.

Example:

```java
String xml = "<note>Đã thanh toán</note>";
int numberOfCharacters = xml.length();
int numberOfUtf8Bytes =
    xml.getBytes(StandardCharsets.UTF_8).length;
```

These two numbers differ because Unicode characters occupy multiple UTF-8 bytes. Adding compression or MIME multipart changes wire size further.

**Never set conflicting `Content-Length` and `Transfer-Encoding` headers** or mismatch the body length. HTTP framing conflicts not only break connections but can introduce security vulnerabilities like request smuggling when proxies and backends parse differently. Let a trusted HTTP client/container manage framing.

### 6.3. `Accept` Does Not Replace `Content-Type`

Example:

```http
Accept: application/soap+xml
Content-Type: text/xml; charset=utf-8
```

`Accept` indicates what representation the client wants back; `Content-Type` describes **the body the client is sending**. Sending a SOAP 1.1 Envelope with `text/xml` while adding `Accept: application/soap+xml` does not turn the request into SOAP 1.2.

Many SOAP endpoints support only one fixed SOAP version and do not negotiate via `Accept`; never expect the server to switch versions based on `Accept`. SOAP bindings are governed by the WSDL and explicit client/server settings.

### 6.4. `Content-Encoding` Is Not `charset`

When HTTP uses compression:

```http
Content-Type: text/xml; charset=utf-8
Content-Encoding: gzip
```

the entity bytes are **gzip-compressed**, and once decompressed they yield UTF-8 XML. Sending `Accept-Encoding: gzip` merely tells the server the client can decode gzip responses; it does not mean the current request is compressed.

In a SOAP stack, compression may be handled by the HTTP sender, server, or proxy. Test both **compression** and **decompression**, bound decompressed payload sizes against gzip bombs, and ensure logging does not dump raw compressed bytes as XML.

### 6.5. `Authorization` Header vs. WS-Security Header

Two examples:

```http
Authorization: Bearer <access-token-redacted>
```

and inside the SOAP Envelope:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
    <!-- wsse:Security generated/verified per system policy. -->
</soap:Header>
```

The SOAP Header snippet only illustrates **placement and namespace** for WS-Security, not a complete `wsse:Security` block. In real code, use WSS4J/framework APIs to generate and canonicalize signatures and tokens—never concatenate WS-Security XML strings manually.

**Never put real access tokens in docs or test fixtures.** Protect HTTP Basic/Bearer via TLS and token policies. Enforce WS-Security signatures, timestamps, encryption, and certificates per agreement. Passing one layer never proves the remaining layers pass.

### 6.6. Header Name Case-Insensitivity

HTTP header names are case-insensitive: `Content-Type` and `content-type` refer to the same header per HTTP specs. MIME media types and parameter names follow their own case-insensitivity rules; however, **action URI values and XML namespaces do not become case-insensitive**.

Never normalize `SOAPAction`/QName values with `toLowerCase()`. A URI such as `https://example.com/orders/GetOrder` may be matched case-sensitively by endpoints or gateways. Match the **binding contract** verbatim instead of normalizing arbitrarily.

## 7. Reverse Proxies, MTOM, and Transport Variations

### 7.1. Reverse Proxies Can Alter Requests Reaching the Server

In production:

```text
SOAP client
  → HTTPS public gateway
  → ingress / load balancer / WAF
  → internal HTTP(S)
  → MessageDispatcherServlet
  → EndpointMapping / Endpoint
```

A proxy may:

- Terminate TLS and open a new internal connection.
- Rewrite host/path and manage `Forwarded` or `X-Forwarded-*`.
- Inject or strip tracing and security headers per policy.
- Reject non-allowlisted `Content-Type` values or oversized bodies.
- Return `401`, `403`, `413`, `415`, `429`, `502`, `503`, `504` **without a SOAP Envelope**.
- Compress/decompress or buffer bodies before forwarding.

With `MessageDispatcherServlet.setTransformWsdlLocations(true)`, Spring-WS rewrites published WSDL addresses based on the incoming request. Yet if the proxy strips public scheme/host info, `soap:address` can still be wrong. Configure **forwarded headers from trusted proxies only** and verify `GET /ws/orders.wsdl` via the public URL.

Never blindly trust `X-Forwarded-Host` from arbitrary external callers; configure trusted proxies and keep unverified hosts out of SOAP Faults and redirects.

### 7.2. MTOM/XOP Makes `Content-Type` More Complex

When a SOAP message uses **MTOM** for binary payloads, the top-level HTTP entity is no longer a simple `text/xml` or `application/soap+xml` XML document. It becomes a MIME package:

```http
Content-Type: multipart/related; type="application/xop+xml"; boundary="..."; start="..."; start-info="application/soap+xml"
```

Nested parts carry their own `Content-Type`, `Content-ID`, and metadata. The root part typically uses media type `application/xop+xml`, while `start-info` identifies the underlying SOAP binding. For SOAP 1.1, `start-info` and related parameters align with `text/xml`/SOAP 1.1; for SOAP 1.2, they align with `application/soap+xml` and `action` if present.

The snippet above **only illustrates MIME header shape**, not a complete MTOM request; real wire formatting depends on the message factory and MTOM spec, including `boundary`, `start`, `Content-ID`, and binary part references. Avoid hand-assembling `multipart/related` or manually computing `Content-Length`.

When using JAXB `@XmlMimeType`/MTOM or `Jaxb2Marshaller.setMtomEnabled(true)`, ensure the SOAP message factory, transport, and client share the same attachment contract, security policy, size limits, temp-file cleanup, and partner compatibility.

### 7.3. Attachments, Streaming, and Buffering

An HTTP client using `Transfer-Encoding: chunked` **does not mean** the whole SOAP stack streams with near-constant heap:

- The SOAP message factory may materialize the SOAP Envelope.
- WS-Security/XML Signature may require DOM trees and canonicalization.
- JAXB unmarshalling `maxOccurs="unbounded"` can allocate large lists.
- MTOM attachments may spool to memory or temp disk depending on the provider.
- Logging/interceptors may buffer the entire payload for debugging.

When tuning large payloads, benchmark **end-to-end** with the same proxy, compression, security, validator, sender/factory, and concurrency—never extrapolate from a `chunked` header.

## 8. Spring-WS Client Configuration: Message Factory, JAXB, and `SOAPAction`

On the SOAP client side, `WebServiceTemplate` uses:

- **`WebServiceMessageFactory`** to build SOAP messages for the target SOAP version.
- **Marshaller/Unmarshaller** (e.g., `Jaxb2Marshaller`) for XSD-based XML payloads.
- **`WebServiceMessageSender`** (default or custom) to transmit SOAP over HTTP/HTTPS.
- **`WebServiceMessageCallback`** such as `SoapActionCallback` to set binding-compliant SOAP metadata.
- **`ClientInterceptor`** for outbound/inbound SOAP security, tracing, or validation.

Each component owns a distinct job. **The marshaller does not set `Content-Type`; the message factory and transport produce the proper HTTP representation.**

### 8.1. SOAP 1.1 Client Example Using `Jaxb2Marshaller`

Assume JAXB classes were generated from `orders-v1.xsd` into package `com.example.orders.contract.v1`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class OrderSoap11ClientConfig {

    @Bean
    public SaajSoapMessageFactory soap11MessageFactory() {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.setSoapVersion(SoapVersion.SOAP_11);
        return factory;
    }

    @Bean
    public Jaxb2Marshaller orderClientMarshaller() {
        Jaxb2Marshaller binding = new Jaxb2Marshaller();
        binding.setContextPath("com.example.orders.contract.v1");
        return binding;
    }

    @Bean
    public WebServiceTemplate orderSoap11Template(
            SaajSoapMessageFactory soap11MessageFactory,
            Jaxb2Marshaller orderClientMarshaller) {

        WebServiceTemplate template =
            new WebServiceTemplate(soap11MessageFactory);
        template.setMarshaller(orderClientMarshaller);
        template.setUnmarshaller(orderClientMarshaller);
        return template;
    }
}
```

**Notes for real projects:**

- These Java snippets are **configuration examples** requiring compatible Spring-WS, JAXB API/runtime, and SAAJ provider dependencies. In Spring Boot, auto-configuration may already create equivalent beans; avoid registering two competing factories unintentionally.
- `Jaxb2Marshaller` needs a valid JAXB/XJC package (`ObjectFactory` or `jaxb.index`), and root JAXB types may use `@XmlRootElement` or require `JAXBElement`/`ObjectFactory`.
- When an application hosts both a **SOAP server and a SOAP client**, do not assume a client bean named `soap11MessageFactory` stays isolated if Spring auto-wires it by name/type into the servlet; use clear bean names/qualifiers and server separation.
- Projects on Spring Framework 6 / Jakarta-compatible Spring-WS use `jakarta.xml.bind`, whereas legacy XJC/JAXB 2.x uses `javax.xml.bind`. Never mix both generations.

### 8.2. Sending Requests with `SoapActionCallback`

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");

Object received = orderSoap11Template.marshalSendAndReceive(
    "https://api.example.com/ws",
    request,
    new SoapActionCallback("https://example.com/orders/GetOrder")
);

GetOrderResponse response = (GetOrderResponse) received;
```

`SoapActionCallback` is Spring-WS's supported way to set the **SOAP action at the SOAP message layer**, rather than manually injecting HTTP `SOAPAction` through a separate low-level HTTP client outside the template's lifecycle. **Values must come from the WSDL/binding** and stay faithful to the contract.

If XJC generated `JAXBElement<GetOrderRequest>` as the root instead of `@XmlRootElement`, pass the wrapper created by `ObjectFactory` and unwrap the return type similarly.

In production:

- Set **connect/read/response timeouts** via a supported sender/HTTP client.
- Keep TLS certificate and hostname verification enabled, adding mTLS if required; **never disable certificate checks** to work around environment errors.
- Attach a WS-Security client interceptor if mandated by WSDL/policy.
- Classify SOAP Faults, HTTP 401/403/415/503, timeouts, and TLS errors **distinctly**.
- Base retries on operation idempotency; never blindly resend side-effecting calls.

### 8.3. SOAP 1.2 Client: Selecting the Right Message Factory

A dedicated SOAP 1.2 client can declare:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Bean
public SaajSoapMessageFactory soap12MessageFactory() {
    SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_12);
    return factory;
}
```

Then configure a dedicated `WebServiceTemplate` using this factory along with the proper marshaller and HTTP sender. **Never mix SOAP 1.1 and 1.2 message factories on one template without an explicit strategy.**

When an action is needed for SOAP 1.2, cross-check the **WSDL SOAP 1.2 binding** and how `SoapActionCallback`/`SoapMessage`/message factory in **your exact Spring-WS version** emit `application/soap+xml; action="..."`. Run a **wire-level test** confirming the action lands in the `Content-Type` parameter rather than assuming "an API named `SoapAction` behaves identically to SOAP 1.1."

### 8.4. Why Not Set `Content-Type` on `Jaxb2Marshaller`?

The marshaller simply accepts a Java object and writes XML to a `Result` or reads XML from a `Source`. It has no knowledge of HTTP transport concerns:

- SOAP 1.1 vs. SOAP 1.2 Envelope;
- MIME multipart/MTOM attachments;
- Compression;
- HTTP/1.1 chunking vs. HTTP/2 framing;
- TLS/gateways/cookies/authentication;
- Action binding and response statuses.

Therefore, **never set a `Content-Type` string on the marshaller expecting `WebServiceTemplate` to honor it**. Configure the right message factory/binding and verify the actual HTTP request sent by the sender.

### 8.5. XML SOAP Headers Are Configured Separately from HTTP Headers

If business logic needs `wsa:MessageID` or a custom SOAP Header, use a `WebServiceMessageCallback` to write into `SoapMessage.getSoapHeader()` via an appropriate `Result`; delegate WS-Security to a **WSS4J interceptor** configured for tokens/signatures rather than concatenating security XML strings.

For HTTP `Authorization`, `User-Agent`, or proxy authentication, use the **HTTP sender/HTTP client configuration**. **Never write `<soap:Header><Authorization>...</Authorization></soap:Header>` to replace HTTP Authorization**; the two layers are processed by different components.

## 9. Server Configuration: Servlet, SOAP Version, and HTTP Boundary

### 9.1. `@EnableWs` and `MessageDispatcherServlet`

Example server configuration receiving SOAP requests at `/ws/*`:

```java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;

@EnableWs
@Configuration
public class OrderSoapServerConfig {
    @Bean
    public ServletRegistrationBean<MessageDispatcherServlet>
            messageDispatcherServlet(ApplicationContext context) {

        MessageDispatcherServlet servlet =
            new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);

        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

**Servlet responsibilities:** accept HTTP requests matching the URL pattern, pass SOAP messages to the dispatcher/endpoint mappings, and optionally publish WSDL/XSD beans. `@EnableWs` sets up Spring-WS endpoint infrastructure; **it does not automatically guarantee all HTTP headers are right**.

When the server requires SOAP 1.2, configure the corresponding server `WebServiceMessageFactory` bean in the application context used by `MessageDispatcherServlet`, alongside the right WSDL binding and protocol policy. Never swap HTTP `Content-Type` alone to "turn on SOAP 1.2." Dual 1.1/1.2 support must be verified across the message factory, dispatcher, endpoint mappings, transport, and fault handling of your stack.

### 9.2. Servlet Filter: The Right Place to Observe HTTP Headers

A Spring-WS `EndpointInterceptor` runs on **SOAP messages** after the dispatcher receives and routes the request. To observe **HTTP method, URL, MIME headers, and response status**, a **Servlet Filter** mapped to `/ws/*` is usually the right fit.

Example logging minimal metadata **without reading the SOAP Body**:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SoapHttpDiagnosticsConfig {
    private static final Logger log =
        LoggerFactory.getLogger(SoapHttpDiagnosticsConfig.class);

    @Bean
    public FilterRegistrationBean<Filter> soapHttpTelemetryFilter() {
        Filter filter = (request, response, chain) -> {
            HttpServletRequest http =
                (HttpServletRequest) request;
            HttpServletResponse httpResponse =
                (HttpServletResponse) response;

            long started = System.nanoTime();
            boolean contentTypeProvided =
                http.getContentType() != null;
            boolean actionHeaderProvided =
                http.getHeader("SOAPAction") != null;

            try {
                chain.doFilter(request, response);
            } finally {
                long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000L;

                log.debug(
                    "SOAP HTTP method={} status={} contentTypePresent={} " +
                    "soapActionHeaderPresent={} durationMs={}",
                    http.getMethod(), httpResponse.getStatus(),
                    contentTypeProvided, actionHeaderProvided, elapsedMs
                );
            }
        };

        FilterRegistrationBean<Filter> registration =
            new FilterRegistrationBean<>();
        registration.setFilter(filter);
        registration.addUrlPatterns("/ws/*");
        return registration;
    }
}
```

**Why this example is sound:**

- The `Filter` observes metadata at the HTTP boundary; it is not an `EndpointInterceptor`.
- Measures duration with `System.nanoTime()`, never storing start times in mutable singleton fields.
- Never logs `Authorization`, `Cookie`, raw `SOAPAction`, or the full SOAP Envelope.
- `/ws/*` can serve both `GET /ws/orders.wsdl` and SOAP POSTs, so metrics must distinguish HTTP method during analysis.
- The Filter does not authenticate or validate requests; it is **diagnostics**, not a security layer.

If you need to log exact media types or actions for troubleshooting, sanitize and truncate values first under a privacy policy. Headers are **untrusted input**; never pass raw control characters, tokens, arbitrary URIs, or sensitive data into logs or metric labels.

### 9.3. Why Reading the SOAP Body in a Filter Can Break Requests

A request's `ServletInputStream` normally cannot be consumed twice without a buffering/replay wrapper. If a Filter calls `readAllBytes()` to log it, `MessageDispatcherServlet` receives an empty stream and fails to parse.

Guidelines:

- **Do not read the payload** if you only need headers/metrics.
- If payload auditing is genuinely mandated, use a bounded wrapper respecting privacy/security policies—never buffer unboundedly.
- For MTOM/attachments or large payloads, avoid buffering the full stream just for debug logs.
- SOAP XML Signatures can break if content is altered or re-serialized; ensure the data verified is the exact data consumed by the application.

### 9.4. Spring MVC `HandlerInterceptor` Does Not Replace `EndpointInterceptor`

| Mechanism | Scope |
| --- | --- |
| **Servlet Filter** | Container-level HTTP request/response, wrapping servlets in the chain. |
| **Spring MVC `HandlerInterceptor`** | MVC controllers/handlers; does not intercept Spring-WS's `MessageDispatcherServlet` by default. |
| **Spring-WS `EndpointInterceptor`** | SOAP messages routed through endpoint mapping/dispatcher. |
| **Spring-WS `ClientInterceptor`** | Outbound/inbound SOAP messages on `WebServiceTemplate`. |
| **HTTP client interceptors/handlers** | Wire HTTP headers, connection management, auth/proxy settings. |

Place logic at the right layer: **HTTP headers in HTTP transport**, **SOAP Headers in SOAP processing**, **XSD validation at the schema layer**, and **business authorization in application/domain services**.

## 10. Real HTTP Testing: Observing Exact Wire Headers

XML/JAXB unit tests and `MockWebServiceClient` are essential yet cannot replace tests sending requests through a **real HTTP sender, servlet container, and gateway**. A clean approach on Java 17+ is `java.net.http.HttpClient`.

### 10.1. Sending a SOAP 1.1 Request over HTTP

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

String soap11 = """
    <?xml version="1.0" encoding="UTF-8"?>
    <soap:Envelope
      xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
      xmlns:ord="https://example.com/orders/v1">
      <soap:Body>
        <ord:GetOrderRequest>
          <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
      </soap:Body>
    </soap:Envelope>
    """;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/ws"))
    .header("Content-Type", "text/xml; charset=utf-8")
    .header("SOAPAction",
        "\"https://example.com/orders/GetOrder\"")
    .POST(HttpRequest.BodyPublishers.ofString(
        soap11, StandardCharsets.UTF_8))
    .build();

HttpClient client = HttpClient.newHttpClient();
HttpResponse<byte[]> response = client.send(
    request, HttpResponse.BodyHandlers.ofByteArray());

System.out.println("HTTP status: " + response.statusCode());
System.out.println("Response Content-Type: " +
    response.headers().firstValue("Content-Type").orElse("<absent>"));

// Real test: decode/verify XML per response charset,
// Envelope SOAP version, Body QName, and SOAP Fault if present.
```

This is an **illustrative test/integration client body snippet**, not a complete Java file with `main`/JUnit class. The endpoint URL is an example; no live network call is executed in this lesson. For endpoints needing tokens, TLS/mTLS, or WSS4J, configure the test environment properly—**never bypass hostname/certificate validation**.

**Why `BodyHandlers.ofByteArray()`?** Tests can inspect **actual bytes** when checking charset/BOM/encoding instead of letting the library decode straight to a `String` under an assumed charset. Read `Content-Type`, `Content-Encoding`, and SOAP protocol rules properly rather than calling `new String(bytes)` blindly.

### 10.2. Sending SOAP 1.2 over HTTP

```java
String soap12 = """
    <?xml version="1.0" encoding="UTF-8"?>
    <env:Envelope
      xmlns:env="http://www.w3.org/2003/05/soap-envelope"
      xmlns:ord="https://example.com/orders/v1">
      <env:Body>
        <ord:GetOrderRequest>
          <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
      </env:Body>
    </env:Envelope>
    """;

HttpRequest request12 = HttpRequest.newBuilder(
        URI.create("https://api.example.com/ws"))
    .header(
        "Content-Type",
        "application/soap+xml; charset=utf-8; " +
        "action=\"https://example.com/orders/GetOrder\"")
    .POST(HttpRequest.BodyPublishers.ofString(
        soap12, StandardCharsets.UTF_8))
    .build();
```

Send this request **only when the server advertises SOAP 1.2 support**. Against a SOAP 1.1-only endpoint, tests may encounter `415`, `VersionMismatch`, or other stack-specific responses. **Do not hardcode a single mandatory status code across all stacks for protocol-mismatch errors.**

### 10.3. Byte-Exact Testing with `curl`

Illustrative command using a `soap11.xml` file containing UTF-8 XML (prepared as a project test asset):

```bash
curl -i -X POST "https://api.example.com/ws" \
  -H 'Content-Type: text/xml; charset=utf-8' \
  -H 'SOAPAction: "https://example.com/orders/GetOrder"' \
  --data-binary @soap11.xml
```

`--data-binary` sends the file's exact bytes instead of letting cURL apply `--data`'s body normalization. **Note:** this snippet uses Unix shell syntax with backslash line continuation; PowerShell/cmd have different quoting/continuation rules and `curl` may be aliased in Windows PowerShell. What matters are the **actual headers and actual bytes**, not copying shell syntax verbatim across shells.

Never pass flags that disable TLS verification just to make a test "pass": if a certificate or hostname fails, treat it as a real transport/security failure.

## 11. Multi-Tier Header Testing

Testing at **only one tier** creates a false sense of security: a JAXB endpoint unit test knows nothing about HTTP `Content-Type`, and an HTTP 200 check does not guarantee XSD/WSDL conformance. Separate three test groups:

1. **SOAP logic tests:** mappings, SOAP Envelope, Body, Faults, interceptors, and JAXB.
2. **HTTP wire tests:** request/response headers, bytes, MIME parameters, charset, TLS, proxies, and transport outcomes.
3. **Contract/security compatibility tests:** WSDL/XSD, SOAP version, `SOAPAction`/WS-Addressing policies, WS-Security, and legacy clients.

### 11.1. `MockWebServiceClient` Tests SOAP Processing, Not Raw HTTP

`MockWebServiceClient` in `spring-ws-test` dispatches XML payloads directly to Spring-WS's dispatcher inside a Spring test context:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

StringSource request = new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>ORD-000123</ord:orderId>
    </ord:GetOrderRequest>
    """);

StringSource expected = new StringSource("""
    <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>ORD-000123</ord:orderId>
        <ord:status>CONFIRMED</ord:status>
    </ord:GetOrderResponse>
    """);

client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expected));
```

This is an **illustrative test body**: `applicationContext` and mocked services must be wired in the test, matching the project's WSDL/XSD/JAXB. It verifies Body QName, adapter, and endpoint execution, yet **does not prove** real HTTP `Content-Type`, `Content-Length`, `Transfer-Encoding`, TLS, or reverse-proxy behavior.

### 11.2. `MockWebServiceServer` Tests Client-Side `SOAPAction` Logic

`MockWebServiceServer` mocks a server for `WebServiceTemplate`, verifying the **SOAP action placed on the message by the template**:

```java
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.ws.soap.client.core.SoapActionCallback;

import static org.springframework.ws.test.client.RequestMatchers.soapAction;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

MockWebServiceServer server =
    MockWebServiceServer.createServer(orderSoap11Template);

server.expect(soapAction("https://example.com/orders/GetOrder"))
    .andRespond(withPayload(new StringSource("""
        <ord:GetOrderResponse
            xmlns:ord="https://example.com/orders/v1">
          <ord:orderId>ORD-000123</ord:orderId>
          <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
        """)));

GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-000123");

orderSoap11Template.marshalSendAndReceive(
    "https://api.example.com/ws", request,
    new SoapActionCallback("https://example.com/orders/GetOrder")
);

server.verify();
```

**Limitation:** this verifies the **logical `SOAPAction` on the Spring-WS message**, not necessarily the literal HTTP wire header `SOAPAction: "..."` or SOAP 1.2's `Content-Type` `action` parameter. Confirming quotes, MIME parameters, and framing still requires an HTTP sender/wire-level test.

### 11.3. HTTP/SOAP Integration Test Matrix

| Test | HTTP `Content-Type` | SOAP Envelope | Action | Outcome to verify |
| --- | --- | --- | --- | --- |
| Standard SOAP 1.1 | `text/xml; charset=utf-8` | SOAP 1.1 | Valid WSDL action | Business success/Fault with matching response MIME. |
| Standard SOAP 1.2 | `application/soap+xml; charset=utf-8` | SOAP 1.2 | Valid `action` param if used | 1.2 server processes per binding and returns 1.2 Envelope. |
| Wrong MIME for 1.1 Envelope | `application/soap+xml` | SOAP 1.1 | Any | Never assume match; verify stack rejection. |
| Wrong MIME for 1.2 Envelope | `text/xml` | SOAP 1.2 | Any | Rejected or handled per policy; never hits wrong endpoint. |
| Generic XML MIME | `application/xml` | SOAP 1.1 | WSDL action | Do not assume server accepts non-binding media types. |
| Missing `Content-Type` | Absent | SOAP 1.1 | Valid | Observe explicit rejection rather than silent fallback. |
| `SOAPAction` with standard URI | `text/xml` | SOAP 1.1 | `"https://.../GetOrder"` | Interpreted per contract; verify mapping/policy. |
| Empty `SOAPAction` | `text/xml` | SOAP 1.1 | `""` | Allowed only when WSDL/policy permits; never guess action. |
| Missing `SOAPAction` | `text/xml` | SOAP 1.1 | No header | Verify profile/gateway/legacy expectations. |
| `SOAPAction` mismatches WSDL | `text/xml` | SOAP 1.1 | Wrong URI | No unintended operation runs; mapping/policy enforced. |
| Body QName mismatches action | Valid binding | Valid SOAP | Different operation URI | Verify mapping precedence and consistency rules if required. |
| `wsa:Action` differs from HTTP action | Valid binding | Valid SOAP | Two differing values | Verify WS-Addressing policy/`mustUnderstand` if enabled. |
| Consistent UTF-8 | `charset=utf-8` | UTF-8 XML, Vietnamese | Valid | No character corruption; schema/marshalling succeed. |
| Wrong charset | `charset=ISO-8859-1` | UTF-8 bytes | Valid | Failure detected rather than silently corrupting characters. |
| Invalid XML bytes | Valid MIME | Malformed XML | Valid | Parser/protocol rejects before business logic runs. |
| Request body over quota | Valid binding | Large Envelope | Valid | Safely rejected at transport/parser without OOM. |
| Missing HTTP auth | Valid binding | Valid SOAP | Valid | Gateway/security rejects, possibly without SOAP Fault. |
| Invalid SOAP Header security | Valid binding | Valid SOAP | Valid | WS-Security rejects; business logic never runs. |
| MTOM | Valid `multipart/related` | SOAP + attachment | Per binding | MIME parts, `Content-ID`, XOP, and security/size policies pass. |

**Do not expect one identical HTTP status everywhere:** proxies/gateways, SOAP message factories, exception resolvers, and Spring-WS versions may choose different codes. Write tests against your **deployment contract** rather than hardcoding "every error must be 400/415/500" across stacks.

### 11.4. Encoding Tests That Actually Exercise Bytes

To avoid tests that accidentally gloss over charset mismatches:

1. Prepare UTF-8 XML containing Vietnamese characters such as `Đơn hàng đã xác nhận` and a non-ASCII Unicode symbol.
2. Send UTF-8 bytes with `Content-Type` declaring UTF-8 — verify intact receipt.
3. Send the **exact same bytes** declaring a different charset — verify parser/transport handling without silently corrupting stored data.
4. Send an XML declaration conflicting with the HTTP charset — verify behavior matches the committed binding.
5. Test messages with and without a BOM where permitted by contract.
6. Re-run through a production-like proxy/gateway to catch unintended transcoding.

Never construct a Java `String` and assert it against itself before transmission. These tests target **wire byte representation**.

### 11.5. Testing Response Headers and SOAP Faults

Verify at minimum:

- Success responses carry `Content-Type` and a SOAP Envelope namespace matching the SOAP binding.
- SOAP Faults share the **exact contract SOAP version** with proper fault codes/Reasons/Details—never inspect HTTP status alone.
- Gateway HTTP errors without a SOAP Envelope are classified by the client as **transport/proxy errors**, never passed to JAXB unmarshalling as business responses.
- Servers never return an HTML error page labeled `Content-Type: text/xml` that tricks clients into parsing it as SOAP.
- Compression: `Content-Encoding` matches the sent body, and clients decompress safely.
- CORS/cache headers where enforced at gateways; never assume SOAP POSTs should be cached.
- `Retry-After` / HTTP `429` or `503` handling still respects idempotency and backoff.

Also verify tests **never accidentally log or leak `Authorization` tokens, `Cookie`s, or WS-Security Headers** into SOAP Fault details or traces.

## 12. Security and Trustworthiness of Transport Headers

HTTP metadata can be supplied by clients or proxies, so never treat every header as trustworthy. These risks arise at the **HTTP boundary before the SOAP endpoint runs**.

### 12.1. Never Use `SOAPAction` or `Host` for Authorization

- `SOAPAction` is a **declaration of intent**, not proof the caller is authorized for that operation.
- `Host` selects a virtual host at a gateway, never replacing authorization.
- `X-Forwarded-For`/`X-Forwarded-Proto` can be spoofed unless trusted exclusively from configured trusted proxies.
- `User-Agent` and tracing headers are client-controlled, not verified identity.
- `Content-Type` describes MIME representation only—never proving the Body is XSD-valid or signed.

Even when `@PayloadRoot` matches and an HTTP `Authorization` token is valid, **application services must still enforce resource-level authorization** (e.g., whether the order belongs to the caller's account).

### 12.2. Header Injection and Request Smuggling

If an app concatenates untrusted external header values directly into HTTP response headers, logs, or URLs, header injection or response splitting can occur. Use container/HTTP client APIs with validation, length caps, and control-character filtering per policy.

Parsing discrepancies between proxies and backends for `Content-Length` and `Transfer-Encoding` enable **HTTP request smuggling**. Defenses:

- Keep HTTP proxies and backends patched with aligned framing rules.
- Never allow business code to inject conflicting framing headers.
- Never trust client-supplied `Content-Length` to allocate unbounded buffers.
- Enforce request byte/header limits and timeouts at the edge.

Do not craft ambiguous framing manually in routine SOAP functional tests. Evaluate HTTP infrastructure hardening inside controlled security test environments.

### 12.3. XML Security and WS-Security Are Separate Layers

HTTP headers never replace:

- **XXE hardening** on XML parsers, schema resolvers, and transformers.
- **WS-Security** verifying signatures, tokens, timestamps, certificate trust, and canonicalization.
- **SOAP `mustUnderstand`** enforcement for Header blocks per role/actor.
- **XSD validation** on request and response payloads.
- **Business authorization**, rate limits, idempotency, and replay protection.

A request with the right `Content-Type` but an invalid WS-Security signature must be rejected. A request with a valid WS-Security signature whose Body fails XSD must also be rejected per schema/business policy. Never "fix" one layer's error by disabling another layer's checks.

### 12.4. TLS/mTLS and Certificates

Over HTTPS:

1. The HTTP client verifies the **certificate chain, hostname, and TLS policy** against trusted anchors.
2. Under **mTLS**, the server/gateway also validates the client certificate and maps identity per policy.
3. When a proxy terminates TLS, configure trusted-proxy rules and protect the internal leg per threat model.
4. `Host`, SNI, WSDL `soap:address`, and public URL must stay aligned to avoid hostname mismatches or calling wrong hosts.
5. When certificates expire or fail trust, requests fail **before any SOAP Envelope exists**—never force-map them into business SOAP Faults.

**Never install a `TrustManager` accepting all certificates or disable hostname verification in production or critical integration tests.** Doing so turns tests "green" while gutting transport security.

### 12.5. Cookies/Sessions and Sensitive Data

Some legacy SOAP integrations use HTTP cookies/sessions. Where operations can be stateless, avoid unnecessary session coupling; when required, protect cookies with TLS, `HttpOnly`/`Secure`/`SameSite` as appropriate, and strict expiry.

Never log full `Authorization`, `Cookie`, `Set-Cookie`, or SOAP `wsse:Security` blocks. Flags like `soapActionPresent=true`/`contentTypePresent=true` suffice for diagnostics; sanitized action values may be logged under privacy policy, yet never use arbitrary URIs as high-cardinality metric labels.

## 13. HTTP Connections: Timeouts, Pooling, and Retries

For stable SOAP integration, accurate headers alone are not enough. HTTP senders, containers, and gateways must manage **connections, timeouts, pooling, concurrency, and retry policies**.

### 13.1. Timeout Types

| Timeout / bound | Phase involved | Impact |
| --- | --- | --- |
| **Connect timeout** | Establishing TCP/HTTPS connection. | Cannot reach server/gateway in time. |
| **TLS handshake timeout** | Negotiating TLS/certificates. | Fails before SOAP request; some clients share a single connect/handshake timeout. |
| **Read/response timeout** | Waiting for response bytes after sending. | Outcome on the server may be unknown. |
| **Pool acquisition timeout** | Waiting for a free connection from the HTTP pool. | Local congestion even when the server is healthy. |
| **Idle eviction / keep-alive** | Maintaining reusable connections. | Prevents reusing closed sockets or leaking resources. |
| **Server request/body timeout** | Reading headers/body from clients. | Protects threads and memory from slow callers. |
| **Gateway timeout** | Proxy waiting on upstream. | May emit HTTP 504 with no SOAP Envelope. |

Exact property names depend on the **HTTP sender/client implementation and Spring-WS version**. One project uses JDK `HttpURLConnection`; another uses Apache HttpComponents 4 or 5. Never copy setter names across versions without checking dependencies; keep the goal of configuring complete timeouts on the right HTTP transport.

### 13.2. Pooling and Connection Counts

A `WebServiceTemplate` invoked concurrently by multiple threads typically needs a pooled HTTP client/sender configured for safe reuse. Measure:

- Total and per-host max connections.
- Concurrent SOAP request count.
- Payload/response and attachment sizes.
- Handshake, queueing, and downstream latency.
- Rates of connection resets, timeouts, and 429/503/504 responses.
- Resource cleanup when SOAP Faults or XML parse errors occur.

**Never create a brand-new HTTP client and TLS context per request** when your library supports application-scoped reuse, absent an explicit isolation requirement.

### 13.3. Retries: SOAP POST Is Not Automatically Idempotent

For read-only `GetOrder`, retrying a timeout may be reasonable, unlike side-effecting `CancelOrder` or `ChargePayment`. All three normally use HTTP `POST`, so **never infer idempotency from HTTP method or `SOAPAction` name**.

Consider a `CancelOrder` request:

1. Client sends over HTTPS.
2. Server updates state and commits to DB.
3. Response drops due to connection reset or gateway timeout.
4. Client does not know whether the operation succeeded and retries.

Without an idempotency policy, retrying can duplicate work or cause errors. Require an **idempotency key, operation status lookup, or transactional contract** per business operation. `Retry-After` or `retryable=true` in Fault detail is only a hint; it never overrides this constraint.

### 13.4. Do Not Mix Connection Errors with SOAP Faults

Client classification structure:

```text
WebServiceTemplate call
     │
     ├── Cannot connect / TLS / DNS / timeout
     │     └── Transport error; SOAP Envelope may not exist
     │
     ├── HTTP response rejected by gateway
     │     └── HTTP-level error; may not be SOAP
     │
     ├── SOAP Fault with valid Envelope
     │     └── SoapFaultClientException / fault handler
     │           └── Fault code + typed Detail per contract
     │
     └── SOAP success response
           └── JAXB/OXM or XML processing per XSD
```

Never lump `WebServiceIOException`, `SoapFaultClientException`, and `XmlMappingException` together as "SOAP server failed." Retryability, alerts, security implications, and ownership differ. Exact exception names vary by sender and version, so verify with integration tests on your live stack.

## 14. Case Study: Same XSD, Yet the Java Client Fails

### 14.1. Context

An enterprise publishes a SOAP 1.1 `GetOrder` service:

```text
Public URL: https://partner.example.com/ws
SOAP binding: SOAP 1.1
SOAPAction: https://example.com/orders/GetOrder
Payload QName: {https://example.com/orders/v1}GetOrderRequest
Expected Content-Type: text/xml; charset=utf-8
```

Partner A (.NET client) succeeds; Partner B (Java client) fails. Both use the **exact same XSD**, `GetOrderRequest` element, and order ID.

Client B sends:

```http
POST /ws HTTP/1.1
Host: partner.example.com
Content-Type: application/soap+xml; charset=utf-8; action="https://example.com/orders/GetOrder"
```

Yet the Body contains a SOAP 1.1 Envelope:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000123</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

### 14.2. Layer-by-Layer Root Cause Analysis

| Check | Result | Assessment |
| --- | --- | --- |
| Well-formed XML | Pass | Not an XML syntax bug. |
| Body root QName | Pass | `@PayloadRoot` would match if the dispatcher reached mapping. |
| XSD field `orderId` | Pass | JAXB DTO is not the primary culprit. |
| SOAP Envelope | SOAP 1.1 | Conflicts with the SOAP 1.2 HTTP media type. |
| HTTP `Content-Type` | `application/soap+xml` | Wrong published binding; server/gateway rejects early. |
| SOAP 1.1 `SOAPAction` | No HTTP `SOAPAction`; only `action` parameter | Violates WSDL SOAP 1.1 binding. |

Editing `@PayloadRoot`, JAXB packages, or XSD to "fix" this **targets the wrong layer**.

### 14.3. Resolution

1. Switch Client B to a **SOAP 1.1 message factory** matching the WSDL.
2. Set HTTP `SOAPAction` via Spring-WS callback/API matching the binding.
3. Ensure the HTTP entity uses `text/xml; charset=utf-8` alongside the SOAP 1.1 Envelope namespace.
4. Leave `GetOrderRequest` XSD/JAXB and `@PayloadRoot` intact since the payload was already valid.
5. Test the actual HTTP request/response through the public gateway rather than relying solely on `WebServiceTemplate` unit tests.
6. Check HTTP `Authorization`/WS-Security and TLS certificates separately if rejections continue.

**Expected outcome:** HTTP transport delivers the request to Spring-WS's dispatcher, endpoint mapping selects `GetOrderRequest`, and the app runs validation, authorization, and business logic normally. Valid HTTP headers still do not guarantee business success—an order may not exist or the caller may lack permission.

### 14.4. Another Pitfall: WSDL Advertising `http://` Behind a Reverse Proxy

Suppose a client downloads WSDL from `https://partner.example.com/ws/orders.wsdl`, yet `soap:address` inside advertises:

```xml
<soap:address location="http://internal-server:8080/ws"/>
```

Client generators then emit the wrong endpoint URL because Spring-WS behind the proxy sees an internal host/scheme. This is a **public URL, proxy forwarding, and WSDL location transformation** issue—not a `SOAPAction` or JAXB bug.

Fix it by verifying `setTransformWsdlLocations(true)`, configuring forwarded headers/trusted proxies, and reviewing how WSDLs are served; once a contract stabilizes, static WSDLs can also govern `soap:address` explicitly. Never hack the XSD or enable indiscriminate redirects.

## 15. Symptom-Based HTTP/SOAP Troubleshooting

### 15.1. Common Issues Table

| Symptom | Likely cause | First thing to check |
| --- | --- | --- |
| `415 Unsupported Media Type` | Wrong `Content-Type` for binding, gateway allowlist, or broken MIME multipart. | Raw `Content-Type` and SOAP version; do not start with JAXB. |
| `400 Bad Request` before endpoint | HTTP framing, malformed XML, request size, or parser. | Controlled transport logs, actual bytes, and Envelope. |
| `404 Not Found` at `/ws` | Wrong servlet mapping, URL, or proxy rewrite. | `MessageDispatcherServlet` mapping and public URL. |
| `401/403` before SOAP Fault | HTTP auth, gateway policy, or missing transport permission. | `Authorization`, TLS client cert, gateway/security logs. |
| `502/503/504` returning HTML | Gateway/backend unavailable or timed out. | HTTP status, `Content-Type`, proxy, and connection timeouts. |
| `Content-Type: text/xml` with SOAP 1.2 Envelope | SOAP version mismatch. | MIME vs. Envelope namespace. |
| `Content-Type: application/soap+xml` with SOAP 1.1 Envelope | SOAP version mismatch. | SOAP message factory and HTTP sender config. |
| Valid Body fails to hit endpoint | `SOAPAction`/mapping policy, wrong QName, security block. | Compare Body QName, `SOAPAction`, `wsa:Action`, and mappings. |
| Right `SOAPAction` still yields `No endpoint mapping found` | Mapping uses `@PayloadRoot`, Body QName is wrong. | Inspect `{namespace}localName` in SOAP Body. |
| `SOAPAction` header stripped or unquoted | Proxy, HTTP client behavior, or callback skipped. | Wire capture in a safe test environment. |
| Vietnamese text corrupted | Charset, XML declaration, bytes, or double transcoding. | Inspect raw bytes, BOM, and `Content-Type`. |
| Unexplained XML Signature verification failure | SOAP header/security, canonicalization, or altered payload. | Check WS-Security processing, proxy/content transforms. |
| Client throws `XmlMappingException` | SOAP arrived, but JAXB root/namespace/schema mismatches. | XSD/JAXB context and actual Body QName. |
| Client throws `SoapFaultClientException` | Server returned a valid SOAP Fault recognized by handler. | Fault code/Reason/Detail and operation semantics. |
| Client throws transport `IOException` | DNS, connect/read timeout, reset, or TLS failure. | Connection and sender; SOAP response may be absent. |
| Server replies yet client reports wrong `Content-Type` | Response factory/gateway rewrote MIME or sent HTML error page. | Actual response status + `Content-Type` + Body/Envelope. |
| MTOM request parsed as plain XML text | Multipart `Content-Type`/attachments unsupported. | Message factory, MIME boundary, root part, and XOP. |
| Large request blocked despite valid XSD | Byte quota, gateway, body buffering, or decompression limit. | HTTP 413/size limits, pools, memory, and MTOM. |
| WSDL shows internal address | Broken forwarded headers or scheme/host transformation. | `GET` WSDL from public URL; check `soap:address`. |
| Retry causes duplicate updates | Client treats every POST timeout as safe to retry. | Idempotency/transaction status and retry policy. |

### 15.2. Fault-Layer Isolation Diagram

```mermaid
flowchart TD
    A["SOAP call failed"] --> B{"Valid HTTPS/TLS connection?"}
    B -->|No| C["DNS, certificate, hostname, mTLS, timeout"]
    B -->|Yes| D{"HTTP URL & method reach servlet?"}
    D -->|No| E["Proxy, routing, servlet mapping, 404/405"]
    D -->|Yes| F{"Content-Type matches SOAP binding?"}
    F -->|No| G["Check text/xml vs application/soap+xml, MTOM"]
    F -->|Yes| H{"Envelope/bytes parseable?"}
    H -->|No| I["Charset, XML declaration, SOAP version, malformed XML"]
    H -->|Yes| J{"Action, Body QName, SOAP Header policy valid?"}
    J -->|No| K["SOAPAction/action/wsa:Action, EndpointMapping, WS-Security"]
    J -->|Yes| L{"SOAP Fault present?"}
    L -->|Yes| M["Read code/reason/detail; classify business or security"]
    L -->|No| N["Check JAXB/XSD, application service, and response"]
```

**Keep diagnostic logs minimal:** logging status, normalized media type, action presence, and XML QName is usually enough; dumping full Envelopes, `Authorization`, or WS-Security blocks in production leaks secrets. When capturing raw bytes is required, use a redacted test environment with clear retention rules.

### 15.3. Why Not Assert One Rigid HTTP Status for Every Error?

A request with a bad `Content-Type` might be rejected by an **edge gateway** before the servlet container, rejected by the **HTTP message receiver**, or accepted and rejected by the **SOAP parser**. The exact same mistake can produce different HTTP statuses or bodies depending on deployment topology.

Tests should lock down **agreed behavior** for your environment while verifying core invariants:

- Invalid requests are never processed as successes.
- No unintended side effects execute.
- Errors carry enough structured signal for operations and clients.
- Sensitive data never leaks via Faults, HTML error pages, or headers.
- Proxy/framework upgrades never silently alter published SOAP bindings.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "If JAXB is right, HTTP `Content-Type` is automatically right." | JAXB handles XML payloads; the SOAP message factory/HTTP sender manage HTTP representation. |
| "SOAP 1.1 and 1.2 only change the Envelope prefix." | Envelope namespace, MIME type, action binding, and SOAP Fault format all differ. |
| "`SOAPAction` is a child node inside `soap:Header`." | SOAP 1.1 `SOAPAction` is an **HTTP request header**; `wsa:Action` is the WS-Addressing SOAP Header. |
| "SOAP 1.2 must also send HTTP `SOAPAction` like SOAP 1.1." | Standard SOAP 1.2 binding uses the `action` parameter on `application/soap+xml` when present. |
| "`SOAPAction` must equal the Java method name." | It is defined by the WSDL/binding and may be any URI unrelated to method names. |
| "Right `SOAPAction` routes every request." | Payload-root mapping inspects the **Body QName**; mappings and security policies have separate roles. |
| "Right Body QName means `SOAPAction` does not matter." | Gateways or contracts may enforce consistent actions; test per binding. |
| "`Content-Type` is a SOAP Body field." | It is HTTP entity metadata owned by transport. |
| "`Accept` determines the request Body format." | `Content-Type` describes the sent Body; `Accept` states preferred response representations. |
| "`charset=utf-8` means the payload is gzipped." | Charset is character encoding; gzip is declared via `Content-Encoding`. |
| "XML characters in a Java `String` prove wire bytes are UTF-8." | Serialize explicitly with the right encoding and verify actual HTTP bytes. |
| "HTTP header names `Content-Type` and `content-type` are distinct." | HTTP header names are case-insensitive; URIs and QNames follow their own rules. |
| "`Content-Length` equals `String.length()`." | `Content-Length` counts entity-body bytes, not Java UTF-16 code units. |
| "Set `Content-Length` manually to be safe." | Let the HTTP sender/container handle framing, especially with gzip/MTOM/chunking. |
| "`Transfer-Encoding: chunked` guarantees full SOAP streaming." | SOAP factory, JAXB, signatures, and validation may still buffer/materialize payloads. |
| "HTTP `Authorization` replaces WS-Security." | They protect different layers and do not replace each other. |
| "`X-Forwarded-Proto` is always trustworthy." | Trust only when emitted by configured trusted reverse proxies. |
| "HTTP 500 always contains a SOAP Fault." | Gateways or containers can return non-SOAP errors. |
| "`MockWebServiceClient` tests raw HTTP headers." | It primarily tests the Spring-WS dispatcher; separate wire-level tests are needed. |
| "Every SOAP POST is safe to retry." | Side-effecting operations require idempotency/transaction status checks and retry policies. |

## 17. Implementation and Release Checklist

- [ ] **Contract-first** XSD/WSDL defines SOAP binding version, operations, actions, and public service address.
- [ ] SOAP 1.1 uses `text/xml` with right charset and HTTP `SOAPAction` per WSDL/policy.
- [ ] SOAP 1.2 uses `application/soap+xml`, SOAP 1.2 Envelope, and `action` parameter when required by binding.
- [ ] SOAP version is never guessed from JAXB DTOs, method names, or URLs.
- [ ] Request/response HTTP `Content-Type` matches **SOAP version** and MIME multipart when using MTOM.
- [ ] HTTP `charset`, XML declaration, and **actual wire bytes** agree, especially for Unicode/Vietnamese text.
- [ ] Valid, invalid, empty, missing, and Body-mismatched actions tested per policy.
- [ ] When using WS-Addressing, `wsa:Action`/`mustUnderstand` are handled cleanly and not confused with HTTP `SOAPAction`.
- [ ] `@PayloadRoot` routes on Body QName; `SOAPAction` is never used for authorization.
- [ ] HTTP sender/container owns `Host`, `Content-Length`, chunking, and connection headers; app code never overrides framing.
- [ ] HTTP `Authorization` and TLS/mTLS/certificates tested separately from SOAP Header WS-Security tokens/signatures.
- [ ] Reverse proxies/trusted forwarded headers publish valid public WSDL `soap:address` and reject spoofed headers.
- [ ] Compression/MTOM tested for MIME, `Content-ID`, limits, security, and buffering behavior.
- [ ] Connect/response/pool timeouts, proper pooling, idle eviction, and operational telemetry configured.
- [ ] Retries strictly respect operation idempotency and business transaction semantics.
- [ ] Servlet Filter/HTTP metrics record safe metadata only and never drain the SOAP `InputStream` before the dispatcher.
- [ ] Integration tests use a **real HTTP sender** checking actual headers/bytes/status and SOAP Envelopes.
- [ ] Spring-WS dispatcher/client mocks cover QNames, `SOAPAction` logic, JAXB, and SOAP Faults.
- [ ] Tests cover HTML error pages and gateway 401/403/413/415/502/503/504 **without assuming a SOAP Fault**.
- [ ] Negative tests cover charset mismatches, wrong MIME, SOAP version mismatches, unexpected headers, oversized bodies, and certificate failures.
- [ ] Regression tests run with legacy clients generated from WSDL/XSD before changing bindings or message factories.

## 18. Self-Check Questions

1. How do HTTP `Content-Type`, SOAP `Header`, and SOAP `Body` differ in role?
2. How do SOAP 1.1 and SOAP 1.2 differ in MIME type, Envelope namespace, and action delivery?
3. What does `SOAPAction: ""` mean in SOAP 1.1, and why should you not invent a new URI unilaterally?
4. Is `soap:operation/@soapAction` in WSDL 1.1 the QName of `GetOrderRequest` or a Java method name?
5. How does `wsa:Action` differ from HTTP `SOAPAction` and SOAP 1.2's `Content-Type action`?
6. If `@PayloadRoot` matches the Body QName while HTTP `SOAPAction` is wrong, does Spring-WS automatically combine them as an AND condition?
7. Why can a SOAP 1.2 Envelope sent with `Content-Type: text/xml` be rejected even if the XML is well-formed?
8. When a Java `String` contains Vietnamese characters, why does `String.length()` not equal `Content-Length`?
9. What is the difference between `charset=UTF-8` and `Content-Encoding: gzip`?
10. If the XML declaration says UTF-8 while the bytes are ISO-8859-1, at which layer must you investigate and why might a simple JAXB test miss it?
11. Do `Accept` and `Content-Type` in the same HTTP request mean the same thing?
12. Why should business code never manually set `Transfer-Encoding: chunked` or `Content-Length`?
13. When using `WebServiceTemplate`, how do `SoapActionCallback`, `SaajSoapMessageFactory`, and `Jaxb2Marshaller` differ in responsibility?
14. Why is a Servlet Filter suited for observing HTTP headers while an `EndpointInterceptor` fits SOAP processing?
15. If a Filter calls `request.getInputStream().readAllBytes()` to log without wrapping the request, what happens downstream?
16. Why can a SOAP service behind a reverse proxy publish the wrong `soap:address` even when `GET /ws/orders.wsdl` returns HTTP 200?
17. In MTOM, why can the top-level HTTP `Content-Type` be `multipart/related` instead of `text/xml`?
18. If a client receives HTTP 504 with no SOAP Envelope, should it be handled as a `SoapFaultClientException`?
19. Does valid HTTP `Authorization` guarantee a caller can view any arbitrary order?
20. A `CancelOrder` SOAP call times out after the server commits; why must the client not retry blindly?

## 19. Hands-On Exercise

Design an integration for `GetOrder` and `CancelOrder` with two SOAP clients: one partner uses SOAP 1.1, and another tests SOAP 1.2 in a test environment.

### Part A — Contract and Configuration

1. Create an XSD/WSDL defining `GetOrderRequest`/`GetOrderResponse` and operation `GetOrder` with explicit QNames; specify SOAP 1.1 `soapAction` and public URL.
2. Configure a Spring-WS `WebServiceTemplate` client with SOAP 1.1 `SaajSoapMessageFactory` and `Jaxb2Marshaller`.
3. Invoke the operation with `SoapActionCallback`; capture actual HTTP `Content-Type`, `SOAPAction`, charset, and Envelope namespace in a sanitized environment free of sensitive data.
4. Build a separate SOAP 1.2 test client with matching factory/binding; inspect `application/soap+xml` and the `action` parameter where required.

### Part B — Negative Tests

5. Send a SOAP 1.1 Body with `Content-Type: application/soap+xml`; record the rejection point and stack outcome.
6. Send a SOAP 1.2 Envelope with `text/xml`; compare MIME vs. Envelope handling.
7. Send a valid Body QName with a wrong `SOAPAction`; identify which endpoint mapping or gateway policy handles it.
8. Send UTF-8 bytes containing Vietnamese text with matching and mismatched charsets; verify the system never stores corrupted text.
9. Test empty and missing `SOAPAction` per WSDL policy, distinguishing missing vs. empty.
10. Send a WS-Addressing `wsa:Action` differing from the HTTP action (if WS-Addressing is enabled); inspect `mustUnderstand`/policy handling.
11. Return HTTP 401/415/503 from a gateway with no SOAP Envelope; verify the client classifies them differently from business SOAP Faults.
12. Test TLS hostname/certificate trust failures and mTLS where applicable without disabling certificate checks.

### Part C — Operations and Compatibility

13. Add a `Servlet Filter` recording HTTP status/duration/header presence without consuming the Body or logging tokens.
14. Verify public WSDL `soap:address` behind a reverse proxy with trusted forwarded headers.
15. Add an MTOM/binary attachment test if supported by the operation; verify MIME parts, `Content-ID`, quotas, and security.
16. Use client/dispatcher mocks for JAXB, QNames, and Faults, and real HTTP tests for raw bytes/headers; compare what each test tier proves.
17. For `CancelOrder`, document timeout handling, retries, idempotency, and transaction status checks.
18. Record a results matrix covering: SOAP version, MIME, HTTP action, Body QName, charset/bytes, HTTP status, SOAP outcome, and backend side effects.

**Passing criteria:** the system emits the exact HTTP wire contract; actions/headers are never conflated; business code never hand-crafts HTTP framing; clients distinguish transport errors, SOAP Faults, and payload errors; TLS/WS-Security and partner compatibility are verified at their respective layers.

## 20. Summary

In **Spring Web Services**, `Content-Type` and `charset` belong to **HTTP entity representation**, while `SOAPAction` expresses operation intent in the **SOAP 1.1 HTTP binding**; SOAP 1.2 typically uses `application/soap+xml` with an `action` parameter when needed. All of these are distinct from `wsa:Action` in the **SOAP Header** and the root element QName in the **SOAP Body** used by `@PayloadRoot`.

The HTTP sender, servlet container, and reverse proxy manage `Host`, `Content-Length`, `Transfer-Encoding`, `Content-Encoding`, authentication, connections, and timeouts. Application code must configure the right **SOAP message factory + WSDL binding + JAXB/OXM + client/server security** rather than overriding arbitrary HTTP headers to mask problems at another layer.

**Remember:** a resilient contract-first SOAP service needs **wire-level tests** verifying MIME types, actions, byte encodings, Envelopes, HTTP responses, and transport failures, alongside **XSD/WSDL validation, SOAP Faults, WS-Security, certificates, access control, timeouts/retries, and backward compatibility**. Each layer has its own job; diagnosing at the exact failing layer fixes root causes without breaking partner contracts.
