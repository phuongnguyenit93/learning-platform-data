# Distinguishing WS-Addressing Action from Transport SOAPAction

## 1. The Problem: Two “Action” Values That Do Not Live in the Same Protocol Layer

A Spring Boot application using **Spring Web Services (Spring-WS)** calls a partner ERP's `GetOrder` SOAP service. The WSDL states:

- The request has global element `{urn:example:orders:v1}GetOrderRequest`.
- The HTTP/SOAP 1.1 binding has `soapAction="urn:example:orders:v1:GetOrderRequest"`.
- The integration policy also requires **WS-Addressing 1.0**: the SOAP Header must contain `wsa:Action`, `wsa:To`, and `wsa:MessageID`.
- The response uses a different `wsa:Action` to distinguish the **reply message** from the request, along with `wsa:RelatesTo` linking the response to the request.

A developer adds:

```java
new SoapActionCallback("urn:example:orders:v1:GetOrderRequest")
```

yet the partner still reports a missing `wsa:Action`. Why? **`SoapActionCallback` sets the action at the SOAP-over-HTTP layer; it is not equivalent to building full WS-Addressing message addressing properties in the SOAP Header.**

In another project, a developer adds only `wsa:Action` to the SOAP Header, and the gateway reports **HTTP `SOAPAction` does not match WSDL**. That is the opposite direction of the same confusion.

**This lesson addresses that exact distinction.** It belongs to the **WS-Addressing** chapter of the **SPRING_WEB_SERVICES** module, within the contract-first SOAP development path covering XSD/WSDL, JAXB, Spring-WS endpoints and clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

**Expected outcomes:**

1. Correctly locate `wsa:Action`, HTTP `SOAPAction`, and the SOAP 1.2 media-type `action` parameter.
2. Understand how they relate to WSDL, payload QNames, and operations.
3. Know how to configure `ActionCallback` and `SoapActionCallback` in Spring-WS without treating the two callbacks as one.
4. Identify routing errors, `ActionMismatch`, `mustUnderstand` failures, and missing/invalid WS-Addressing headers.
5. Correlate request–response pairs using `MessageID`/`RelatesTo` without confusing them with business correlation or idempotency.
6. Test HTTP headers, SOAP headers, and XSD/WSDL compliance together; apply WS-Security policies properly.

## 2. Three-Layer Model: Business Payload, WS-Addressing, and HTTP Transport

Separate the three layers right from the start:

```mermaid
flowchart TD
    A["Business contract / XSD"] --> B["SOAP Body: GetOrderRequest QName"]
    C["WS-Addressing 1.0"] --> D["SOAP Header: wsa:Action, To, MessageID, ReplyTo"]
    E["SOAP over HTTP binding"] --> F["HTTP SOAPAction (SOAP 1.1) or Content-Type action (SOAP 1.2)"]
    B --> G["Single SOAP Envelope"]
    D --> G
    G --> H["HTTP(S) request"]
    F --> H
```

### 2.1. Brief Comparison

| Concept | Where does it live? | Primary meaning | Where does it come from? |
|---|---|---|---|
| **Payload QName** | First child element of SOAP Body | Business document type, e.g., `GetOrderRequest` | XSD and WSDL message/element |
| **`wsa:Action`** | **SOAP Header**, WS-Addressing namespace | Action semantics of the **WS-A message**, whether request, response, or fault | WS-Addressing metadata/policy and service convention |
| **HTTP `SOAPAction`** | **HTTP request header** of SOAP 1.1 | Action hint at SOAP-over-HTTP binding; often used by gateways/dispatchers to route | WSDL 1.1 `soap:operation/@soapAction` and endpoint policy |
| **`action` of `application/soap+xml`** | **HTTP Content-Type parameter** in SOAP 1.2 | Action hint in the SOAP 1.2-over-HTTP binding | SOAP 1.2 binding/policy |
| **Java method name** | Client/server source code | Code organization; does not automatically become a wire value | Application structure |

Even though `wsa:Action` and `SOAPAction` often hold a similar URI such as `urn:example:orders:v1:GetOrderRequest`, they are **not the same field** and **cannot substitute for each other's wire position**.

### 2.2. Rule to Remember

> **`wsa:Action` describes the purpose of the SOAP message under WS-Addressing. `SOAPAction`/media-type action is SOAP-over-HTTP binding information. The payload QName defines the XML structure of the Body.**

A system may require these action values to **match according to a profile/binding**. However, even when values match, you must still verify each field appears in its proper place. **Never assume “same meaning” implies “the framework generates all of them automatically.”**

## 3. SOAP 1.1: Where Does HTTP `SOAPAction` Actually Live?

SOAP 1.1 over HTTP defines an HTTP request header named `SOAPAction`. Example invoking `GetOrder`:

```http
POST /soap/orders HTTP/1.1
Host: erp.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrderRequest"

<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

Analysis:

1. `SOAPAction` is an **HTTP header** outside the XML Envelope.
2. `Content-Type: text/xml` is standard in the SOAP 1.1 HTTP binding.
3. The `GetOrderRequest` QName is defined by **XSD**, not produced by the `SOAPAction` string.
4. A gateway may route by `SOAPAction`, while Spring-WS endpoint mapping may be configured by payload QName; both mechanisms must align with the WSDL.
5. The action value is a contractual URI; **do not invent it from a Java method name** or endpoint URL.

### 3.1. Empty Value, Absent Header, and Quotes

SOAP 1.1 distinguishes forms such as:

```http
SOAPAction: "urn:example:orders:v1:GetOrderRequest"
SOAPAction: ""
SOAPAction:
```

These **are not necessarily equivalent**, and some gateways/partners handle them differently. A quoted empty string is not the `GetOrder` action. Absence of the header versus sending an empty header without a value can also be distinguished at the binding layer.

**Do not strip quotes, invent an arbitrary URI, or drop the header just to pass a test.** Read `soapAction` from the WSDL, check partner policy, and verify the actual HTTP request on the wire in tests.

### 3.2. HTTP `SOAPAction` Differs from a SOAP Header

This is **not** how WS-Addressing is written:

```xml
<!-- Wrong if mistaken for HTTP SOAPAction -->
<soap:Header xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <SOAPAction>urn:example:orders:v1:GetOrderRequest</SOAPAction>
</soap:Header>
```

An arbitrary `<SOAPAction>` element inside the SOAP Header cannot replace the HTTP `SOAPAction` header. Conversely, sending HTTP `SOAPAction` does not automatically create a `wsa:Action` element inside the SOAP Envelope.

## 4. WS-Addressing 1.0: `wsa:Action` Is a SOAP Header

**WS-Addressing (WS-A)** defines a set of more transport-independent *message addressing properties* describing:

- **Where** the message is addressed (`To`).
- **What action** the message represents (`Action`).
- **Where** the receiver should reply (`ReplyTo`) and send Faults (`FaultTo`) if supported by policy.
- **Which identifier** the message carries (`MessageID`).
- **Which request** a response/Fault relates to (`RelatesTo`).

In WS-Addressing 1.0, the standard namespace is:

```text
http://www.w3.org/2005/08/addressing
```

A WS-A request can look like:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <soap:Header>
    <wsa:Action soap:mustUnderstand="1">
      urn:example:orders:v1:GetOrderRequest
    </wsa:Action>
    <wsa:To soap:mustUnderstand="1">
      https://erp.example.org/soap/orders
    </wsa:To>
    <wsa:MessageID>
      urn:uuid:2f82d3a6-b7f9-4793-9521-8065e4b4be51
    </wsa:MessageID>
    <wsa:ReplyTo>
      <wsa:Address>
        http://www.w3.org/2005/08/addressing/anonymous
      </wsa:Address>
    </wsa:ReplyTo>
  </soap:Header>
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

The `wsa:Action` value here is an **IRI/URI identifying message semantics**. It is not a network address for an HTTP client to connect to; `wsa:To` describes the destination address in WS-A, while the real transport URL is configured on the sender. These values are related, yet not interchangeable.

**Example formatting note:** The XML is indented for readability. When matching `wsa:Action`, `wsa:To`, and `wsa:MessageID` against contractual values, avoid accidentally introducing unwanted whitespace into IRI text on the wire. Real applications should emit headers via library APIs rather than pasting multiline XML text nodes and comparing strings.

### 4.1. WS-A Headers to Distinguish

| Header | Meaning | Commonly used for |
|---|---|---|
| `wsa:Action` | Identifies message meaning | Routing, operation metadata, validation |
| `wsa:To` | Destination endpoint reference address | Recipient validation, addressing policy |
| `wsa:ReplyTo` | Endpoint reference for responses | Anonymous reply or callback/out-of-band reply |
| `wsa:FaultTo` | Endpoint reference for Faults | Routing faults per policy |
| `wsa:MessageID` | Identifies a single message | Correlation, response matching |
| `wsa:RelatesTo` | Links to a prior message | Response/fault correlation |

Not every SOAP service requires you to author every Header manually; **required/optional rules and handling depend on the WS-A version, WSDL/policy, and partner binding**. `Action` is central, while `ReplyTo`, `FaultTo`, or `MessageID` may carry specific requirements depending on the interaction pattern.

### 4.2. `mustUnderstand` Is a Processing Constraint, Not Decoration

SOAP 1.1 example:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing"
            soap:mustUnderstand="1"
            xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  urn:example:orders:v1:GetOrderRequest
</wsa:Action>
```

If a SOAP node targeted by a header marked `mustUnderstand` cannot process it under the required role, it must follow SOAP mustUnderstand fault semantics rather than silently ignoring the header and continuing business processing.

SOAP 1.2 has different namespace, role, and boolean attribute rules than SOAP 1.1. Do not copy `soap:mustUnderstand` from SOAP 1.1 into SOAP 1.2 without checking the binding.

### 4.3. `wsa:Action` Differs from `wsa:To`

Compare:

```text
wsa:Action = urn:example:orders:v1:GetOrderRequest
wsa:To     = https://erp.example.org/soap/orders
HTTP URL   = https://erp.example.org/soap/orders
```

`Action` says **what the message intends to do**. `To` says **where the message is addressed**. `HTTP URL` is the physical address the transport connects to. `To` and HTTP URL are often aligned by policy, though a reverse proxy/gateway can make public and internal addresses differ; verify endpoint references, dispatch, policies, and the published WSDL.

## 5. SOAP 1.1 Can Carry Both Actions Simultaneously

When a partner requires **SOAP 1.1 + WS-Addressing**, a single request may carry both:

```http
POST /soap/orders HTTP/1.1
Host: erp.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrderRequest"
```

and inside the SOAP Envelope:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
  <soap:Header>
    <wsa:Action>urn:example:orders:v1:GetOrderRequest</wsa:Action>
    <wsa:To>https://erp.example.org/soap/orders</wsa:To>
  </soap:Header>
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

In this example, the two actions **have the same value** because the sample contract requires consistency. Nevertheless:

- The HTTP header and SOAP Header are **two distinct wire locations**.
- A client may accidentally send only one of the two.
- A gateway may inspect the HTTP action while the backend checks the WS-A action.
- A profile/binding may require both values to be consistent. Never decide they can differ without reading the relevant metadata/policy.
- If the message moves to a non-HTTP transport, `wsa:Action` keeps its transport-independent WS-A role; HTTP `SOAPAction` does not travel along as a SOAP Header.

**Implementation principle:** treat the two actions as **two properties configured and tested separately**, then enforce compatibility constraints per contract. Never assume the framework derives one from the other automatically.

## 6. SOAP 1.2: Does Not Use HTTP `SOAPAction` in the Same Way as SOAP 1.1

SOAP 1.2 uses:

- SOAP Envelope namespace: `http://www.w3.org/2003/05/soap-envelope`.
- HTTP media type: `application/soap+xml`.
- An **`action` parameter** on the media type, used according to binding/policy.

Example:

```http
POST /soap/orders HTTP/1.1
Host: erp.example.org
Content-Type: application/soap+xml; charset=utf-8; action="urn:example:orders:v1:GetOrderRequest"
```

The message can still carry WS-A Headers:

```xml
<soap12:Envelope
    xmlns:soap12="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
  <soap12:Header>
    <wsa:Action soap12:mustUnderstand="true">urn:example:orders:v1:GetOrderRequest</wsa:Action>
    <wsa:To>https://erp.example.org/soap/orders</wsa:To>
  </soap12:Header>
  <soap12:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
  </soap12:Body>
</soap12:Envelope>
```

Exact comparison:

| Aspect | SOAP 1.1 over HTTP | SOAP 1.2 over HTTP |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical media type | `text/xml` | `application/soap+xml` |
| Transport action | HTTP `SOAPAction` header | `action` parameter of `application/soap+xml` if used by binding |
| `wsa:Action` | SOAP Header when WS-A is used | SOAP Header when WS-A is used |
| SOAP Fault | `faultcode`, `faultstring`, `detail` | `Code`, `Reason`, `Detail` |
| WS-A reply/relates-to | Per WS-A policy | Per WS-A policy |

**Do not hardcode an HTTP `SOAPAction` header on a SOAP 1.2 client just because you saw it in SOAP 1.1.** Verify how Spring-WS's message factory and callbacks emit transport actions against the WSDL binding and framework version.

### 6.1. MTOM and Content-Type

When using MTOM/XOP, the outer HTTP media type may be `multipart/related`. Therefore, searching for `application/soap+xml; action=...` directly on the outer HTTP `Content-Type` header is not sufficient. Inspect the MIME root part, SOAP binding, and partner action policy.

`wsa:Action` remains a SOAP Header in the message; it does not turn into an HTTP MIME part just because the payload includes attachments.

## 7. What Information Does the WSDL Publish?

In contract-first SOAP, XSD typically describes **elements and data types**. WSDL describes **operations, input/output messages, bindings, transport actions, and endpoints**. WS-Addressing metadata can supply **message actions** for each input, output, and fault.

### 7.1. HTTP SOAPAction in a WSDL 1.1 Binding

Excerpt from WSDL:

```xml
<!-- Illustrative snippet: namespaces are declared on wsdl:definitions. -->
<wsdl:binding name="OrdersSoap11Binding" type="tns:OrdersPortType">
  <soap:binding style="document"
                transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="GetOrder">
    <soap:operation
        soapAction="urn:example:orders:v1:GetOrderRequest"/>
    <wsdl:input>
      <soap:body use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
```

The `soap` prefix namespace here is **`http://schemas.xmlsoap.org/wsdl/soap/`** — not the SOAP Envelope namespace. The `soapAction` value defines the transport action on the binding operation.

### 7.2. WS-Addressing Action Metadata per Message

Another excerpt from the same WSDL 1.1:

```xml
<!-- Illustrative excerpt, not a complete WSDL. -->
<wsdl:portType name="OrdersPortType">
  <wsdl:operation name="GetOrder">
    <wsdl:input
        message="tns:GetOrderInput"
        wsam:Action="urn:example:orders:v1:GetOrderRequest"/>
    <wsdl:output
        message="tns:GetOrderOutput"
        wsam:Action="urn:example:orders:v1:GetOrderResponse"/>
  </wsdl:operation>
</wsdl:portType>
```

`wsam` in this example belongs to **`http://www.w3.org/2007/05/addressing/metadata`**. Some older documents/tools use earlier metadata representations or WS-Addressing WSDL extension namespaces; **do not mix versions arbitrarily**.

Key takeaway:

- **Input** has WS-A action `...GetOrderRequest`.
- **Output** has a **different** WS-A action: `...GetOrderResponse`.
- A SOAP 1.1 binding operation normally has one `soapAction` corresponding to the request operation.
- Do not assume the output `wsa:Action` equals the request's HTTP `SOAPAction`.

### 7.3. Separating Four Values Clearly

| Property | Sample value | Where it lives in contract / on-wire |
|---|---|---|
| Operation name | `GetOrder` | `wsdl:operation/@name` |
| Request payload QName | `{urn:example:orders:v1}GetOrderRequest` | XSD global element and SOAP Body |
| HTTP SOAPAction request | `urn:example:orders:v1:GetOrderRequest` | `soap:operation/@soapAction`, HTTP request header |
| WS-A request action | `urn:example:orders:v1:GetOrderRequest` | `wsam:Action` on input, `wsa:Action` SOAP Header |
| WS-A response action | `urn:example:orders:v1:GetOrderResponse` | `wsam:Action` on output, `wsa:Action` response Header |

This example happens to use similar local names for clarity. **There is no universal rule requiring action URIs to be formed from XSD namespace + local name.** Always read the contract/policy rather than synthesizing action strings in code.

### 7.4. WSDL and Policy Can Mandate WS-Addressing

When WSDL/WS-Policy advertises WS-Addressing support or requires addressing, a SOAP client must send the appropriate message addressing properties. Reading `soap:operation/@soapAction` alone can be **insufficient** to tell whether the server requires `wsa:Action` or `wsa:MessageID`.

Check:

1. Required WS-Addressing version and namespace.
2. WS-A Action for input, output, and fault.
3. Whether `ReplyTo`, `FaultTo`, and `MessageID` are mandatory and which values are allowed.
4. SOAP 1.1/1.2 binding and corresponding HTTP action.
5. WS-Security policy: which Headers must be signed plus timestamp/replay handling.
6. Requirements for `mustUnderstand` and SOAP processing roles.

## 8. WS-A 1.0 vs. Legacy WS-A: Different Namespace Means Different Contract

Older SOAP systems may use an earlier WS-Addressing namespace, such as the 2004 submission:

```text
WS-Addressing 1.0:
  http://www.w3.org/2005/08/addressing

WS-Addressing submission 2004/08:
  http://schemas.xmlsoap.org/ws/2004/08/addressing
```

They **do not have the same QName**:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1:GetOrderRequest
</wsa:Action>
```

differs from:

```xml
<old:Action
    xmlns:old="http://schemas.xmlsoap.org/ws/2004/08/addressing">
  urn:example:orders:v1:GetOrderRequest
</old:Action>
```

A server requiring WS-A 1.0 will not necessarily understand 2004 Headers; if a Header is marked `mustUnderstand`, an error can occur before the business endpoint ever runs.

**Do not try to fix the error by renaming prefix `old` to `wsa`** if the namespace URI remains the old one. Configure the real addressing version matching the Spring-WS/partner stack. Also do not confuse WS-A SOAP header namespaces with WS-A metadata namespaces in WSDL.

## 9. WS-Addressing Response: Separate `Action` and `RelatesTo`

In a synchronous request–response exchange, the caller usually receives the response on the same HTTP exchange. Even so, WS-Addressing still models an independent **response message**:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
  <soap:Header>
    <wsa:Action>
      urn:example:orders:v1:GetOrderResponse
    </wsa:Action>
    <wsa:RelatesTo>
      urn:uuid:2f82d3a6-b7f9-4793-9521-8065e4b4be51
    </wsa:RelatesTo>
  </soap:Header>
  <soap:Body>
    <o:GetOrderResponse>
      <o:orderId>ORD-1001</o:orderId>
      <o:state>CONFIRMED</o:state>
    </o:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

Here:

- Request `wsa:MessageID` was `urn:uuid:2f82...`.
- Response `wsa:RelatesTo` references **that exact request ID**.
- Response `wsa:Action` is the **reply message's** action, not reusing the request action when metadata defines a separate one.
- The XSD global element `GetOrderResponse` governs only the payload; it does not generate WS-A headers automatically.

### 9.1. `RelatesTo`, Correlation ID, and Idempotency Key

| Identifier | Semantics | Who typically creates it? |
|---|---|---|
| `wsa:MessageID` | Identifies a WS-A message | Sender or WS-A infrastructure per policy |
| `wsa:RelatesTo` | Links response/fault to request message ID | Receiver creating the reply |
| `correlationId` | Groups related logs/traces across services | Client, gateway, or tracing system |
| `clientRequestId` | Identifies a **business command** across retries | Consumer/business contract |
| `orderId` | Business entity identifier | Order-owning system |

If a request times out and the client retries, the WS-A `MessageID` of the retry usually needs to be a **new ID for a new message**, whereas the **business idempotency key** may need to stay constant so the server does not create a duplicate order. Do not blindly use `MessageID` as an idempotency key; establish an explicit agreement and proper replay/deduplication policies.

### 9.2. Anonymous `ReplyTo` Does Not Make a Client Asynchronous

In WS-A 1.0:

```text
http://www.w3.org/2005/08/addressing/anonymous
```

is used for an endpoint reference allowing replies over the appropriate channel—typically the same HTTP connection in traditional request–response.

If `ReplyTo` points to a non-anonymous callback URL, that is an **architecturally different** response-routing requirement. `WebServiceTemplate.marshalSendAndReceive(...)` is a synchronous API; merely setting a callback URL in `ReplyTo` **does not create an HTTP listener, correlation store, or background receiver** to accept a later response.

A callback implementation also needs a response-receiving endpoint, incoming message authentication, `RelatesTo` verification, timeout/replay handling, persistence, and business transaction state tracking.

## 10. Spring-WS Client: `SoapActionCallback` for Transport Action

Spring-WS provides:

```java
import org.springframework.ws.soap.client.core.SoapActionCallback;
```

Example:

```java
package com.example.orders.integration.soap;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersSoap11TransportClient {
    private static final String SOAP_ACTION =
            "urn:example:orders:v1:GetOrderRequest";

    private final WebServiceTemplate template;

    public OrdersSoap11TransportClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object jaxbRequest) {
        return template.marshalSendAndReceive(
                jaxbRequest,
                new SoapActionCallback(SOAP_ACTION));
    }
}
```

Requirements for the example to run properly:

- `template` must have a JAXB marshaller/unmarshaller, message factory, and URI/sender matching the WSDL.
- `jaxbRequest` must be a root JAXB element or `JAXBElement<?>` matching the generated binding.
- With SOAP 1.1, the callback sets the SOAP action for the transport per the SOAP binding.
- With SOAP 1.2, HTTP action representation differs; verify `Content-Type` on the wire.

**Important:** `SoapActionCallback` **does not mean the client implements WS-Addressing**. If the WSDL/policy requires `wsa:Action`, add the corresponding WS-A handling.

### 10.1. When Only SOAPAction Is Required

A SOAP 1.1 endpoint **without WS-A enabled** may require only:

```text
HTTP SOAPAction: urn:example:orders:v1:GetOrderRequest
SOAP Body:      {urn:example:orders:v1}GetOrderRequest
SOAP Header:    No wsa:Action needed if policy does not require WS-A
```

Do not send `wsa:Action` and `mustUnderstand` to a partner that does not support WS-A; doing so can trigger a MustUnderstand Fault.

### 10.2. A Callback Is Per-Call Configuration, Not a WSDL Edit

`new SoapActionCallback(...)` only changes how **one request message** is prepared. It does not alter the server's WSDL, XSD, payload QName, or verify WS-Security signatures.

If action URIs differ across operations, take the exact value from the **contract operation**; never hardcode `GetOrder`'s action constant and reuse it for `CancelOrder`.

## 11. Spring-WS Client: `ActionCallback` for WS-Addressing

For WS-Addressing, Spring-WS provides a separate callback:

```java
import org.springframework.ws.soap.addressing.client.ActionCallback;
```

Example usage in a client with a configured `WebServiceTemplate`:

```java
package com.example.orders.integration.soap;

import java.net.URI;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

public final class OrdersAddressingClient {
    private static final URI REQUEST_ACTION = URI.create(
            "urn:example:orders:v1:GetOrderRequest");

    private final WebServiceTemplate template;

    public OrdersAddressingClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object jaxbRequest) {
        return template.marshalSendAndReceive(
                jaxbRequest,
                new ActionCallback(REQUEST_ACTION));
    }
}
```

**Distinction:**

- `org.springframework.ws.soap.client.core.SoapActionCallback` handles the **SOAP transport action** through Spring-WS's abstraction.
- `org.springframework.ws.soap.addressing.client.ActionCallback` handles the **WS-Addressing message action** and related addressing properties per implementation/version.

Both class names include *Action*, yet **their packages and semantics differ**. Confusing these imports is one of the most common mistakes with Spring-WS SOAP clients.

### 11.1. Comparison Table of Call Approaches

| Need | Spring-WS API | What you must verify on the wire |
|---|---|---|
| SOAP 1.1 with HTTP SOAPAction | `SoapActionCallback` | HTTP `SOAPAction` |
| WS-Addressing with `wsa:Action` | `ActionCallback` in `soap.addressing.client` | SOAP Header `wsa:Action` with right namespace and value |
| SOAP 1.2 with binding action | SOAP 1.2 message factory + matching action callback | `Content-Type: application/soap+xml; action="..."` |
| Partner requires both WS-A and transport action | Combined config per API/version/policy | **Both HTTP metadata and SOAP Header**, not just one side |

### 11.2. When Both WS-A Action and Transport Action Are Needed

Request callbacks can be combined if supported by the API/version. Conceptual snippet:

```java
import java.net.URI;
import org.springframework.ws.WebServiceMessageCallback;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.client.core.SoapActionCallback;

final String soapAction =
        "urn:example:orders:v1:GetOrderRequest";
final URI addressingAction =
        URI.create("urn:example:orders:v1:GetOrderRequest");

WebServiceMessageCallback combined = message -> {
    // Populate WS-Addressing SOAP headers via the WS-A callback.
    new ActionCallback(addressingAction).doWithMessage(message);

    // Set the SOAP transport action per WSDL binding.
    new SoapActionCallback(soapAction).doWithMessage(message);
};

Object result = template.marshalSendAndReceive(request, combined);
```

This is an **illustrative snippet inside a method** that already has `template` and `request`, not a standalone Java class. The two action values match because the **example contract** chose them so, not because the two header types are identical.

**Point to verify before production use:** how `ActionCallback` behaves with extra WS-A properties and the SOAP transport action can vary by Spring-WS version, addressing version, and message factory. If the WS-A callback also adjusts the transport action, **callback ordering matters**. Check your pinned dependency's API and capture the real HTTP request instead of trusting code alone.

### 11.3. `ActionCallback` Does Not Build the Entire WS-A Architecture

A callback helps populate WS-Addressing headers, but it **does not automatically**:

- Publish or update WSDL `wsam:Action`.
- Guarantee the server supports the same WS-A namespace/version.
- Open an asynchronous callback listener when `ReplyTo` is an external address.
- Verify WS-Security XML Signatures or server certificate trust.
- Authorize business access or prevent duplicate orders on retry.
- Prove `wsa:Action` and HTTP action on the wire comply with policy without testing.

**Contract-first:** action URIs and addressing policies come from the agreed WSDL/WS-Policy, not from a JAXB `ObjectFactory`.

## 12. Spring-WS Server: WS-A Action Mapping vs. PayloadRoot Mapping

On the server side, Spring-WS can select an endpoint method in multiple ways. Two important options are:

1. **Payload root mapping:** uses the request element QName in the SOAP Body, e.g., `@PayloadRoot`.
2. **WS-Addressing action mapping:** uses the message's `wsa:Action` when a WS-Addressing-aware mapping is configured, declarable via `@Action` in the corresponding stack.

### 12.1. Endpoint Based on Payload QName

```java
package com.example.orders.soap.endpoint;

import com.example.orders.soap.generated.v1.GetOrderRequest;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class OrdersPayloadEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderQueryService queryService;
    private final OrderContractMapper mapper;

    public OrdersPayloadEndpoint(OrderQueryService queryService,
                                 OrderContractMapper mapper) {
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return mapper.toResponse(
                queryService.findById(request.getOrderId()));
    }
}
```

`OrderQueryService` and `OrderContractMapper` are project-supplied interfaces/beans. This snippet illustrates **mapping by XML QName**, not a complete business implementation.

### 12.2. Endpoint Based on WS-Addressing Action

In a Spring-WS stack with `@Action`/annotation action endpoint mapping:

```java
import org.springframework.ws.soap.addressing.server.annotation.Action;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public final class OrdersAddressingEndpoint {
    private final OrderQueryService service;
    private final OrderContractMapper mapper;

    public OrdersAddressingEndpoint(
            OrderQueryService service, OrderContractMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @Action("urn:example:orders:v1:GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return mapper.toResponse(
                service.findById(request.getOrderId()));
    }
}
```

`GetOrderRequest`/`GetOrderResponse` and the mapper/service match the payload example above; import the generated classes from the right package in a real Java file.

**Deployment verification point:** `@Action` requires an endpoint mapping in the application context that understands WS-Addressing Action. `@EnableWs` and Spring-WS/Boot auto-configuration determine which mappings are present and their precedence. **Do not assume placing both `@PayloadRoot` and `@Action` forces the framework to verify both.** The two endpoint mappings can act as two independent method-selection strategies.

### 12.3. Risk When a Server Accepts Inconsistent Actions

Suppose the SOAP Body contains:

```xml
<o:CancelOrderRequest xmlns:o="urn:example:orders:v1">
  <o:orderId>ORD-1001</o:orderId>
</o:CancelOrderRequest>
```

while the WS-A Header says:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:v1:GetOrderRequest
</wsa:Action>
```

If a mapping selects the endpoint by `wsa:Action` while the JAXB payload is `CancelOrderRequest`, the system might:

- Fail to unmarshal the request due to QName mismatch.
- Invoke the wrong handler if the parameter type is overly generic.
- Cause hard-to-trace routing errors at the gateway.
- Worse: bypass authorization assumptions if security/routing layers inspect a different action than the business layer.

Design **consistent validation across WS-A Action, Body QName, and WSDL operation** per policy rather than letting two independent layers believe different targets.

## 13. When Two Actions Mismatch: Layers React Differently

Suppose the partner expects:

```text
HTTP SOAPAction: urn:example:orders:v1:GetOrderRequest
wsa:Action:      urn:example:orders:v1:GetOrderRequest
Payload QName:   {urn:example:orders:v1}GetOrderRequest
```

But the client sends:

```text
HTTP SOAPAction: urn:example:orders:v1:CancelOrderRequest
wsa:Action:      urn:example:orders:v1:GetOrderRequest
Payload QName:   {urn:example:orders:v1}GetOrderRequest
```

Several outcomes are possible:

| Component | May rely on | Risk |
|---|---|---|
| HTTP gateway/reverse proxy | HTTP `SOAPAction` | Routes request to the CancelOrder branch |
| WS-A-aware gateway | `wsa:Action` | Rejects due to action mismatch |
| Spring-WS `PayloadRoot` mapping | Payload QName | Selects GetOrder even if gateway routed differently |
| Spring-WS WS-A action mapping | `wsa:Action` | Selects GetOrder handler |
| JAXB/schema validator | XML payload QName/type | Misses wrong HTTP action without a policy check |
| WS-Security interceptor | Nodes/headers signed per policy | Does not automatically know if HTTP SOAPAction matches business metadata |

**There is no single “guaranteed error” true across every stack.** Behavior depends on the WS-A profile, WSDL, SOAP binding, endpoint mapping, framework version, and gateway. Some systems return a SOAP Fault; others reject at the HTTP layer before constructing a SOAP message.

### 13.1. Crucial Verification Rules

- If the contract/profile defines a relationship between HTTP action and `wsa:Action`, validate it explicitly.
- If WSDL metadata specifies an input WS-A Action, match inbound `wsa:Action` against it.
- If operations are QName-based, validate Body/XSD rather than only checking that “the action looks right.”
- If the system uses multiple mappings, define precedence and avoid ambiguous routing.
- When a proxy rewrites paths, re-verify `wsa:To` and endpoint reference policies.
- When security policies require signing WS-A headers, verify those Headers are actually protected.

### 13.2. Do Not Fix Mismatches by Hardcoding One URI for All Actions

A dangerous shortcut:

```java
// ANTI-PATTERN: all operations share one action.
private static final String ACTION = "urn:example:orders:v1:GetOrderRequest";
```

In a client that also calls `CreateOrder`/`CancelOrder`, this causes other operations to send wrong request metadata. Define actions **per input message** as specified in the WSDL and test each operation individually.

## 14. WS-Security: Action and To Are Not Trustworthy Just Because They Are in the SOAP Header

Routing values like `wsa:Action` and `wsa:To` can affect endpoint selection or security policy enforcement. Therefore, evaluate them within your **trust model**.

### 14.1. HTTP Action and WS-A Action Differ in Signature Coverage

WS-Security XML Signature protects **XML nodes referenced by the signature**; HTTP `SOAPAction` sits outside the SOAP Envelope, so **it does not become an XML element signed by WS-Security just because the SOAP Body is signed**.

If security policy requires integrity of `wsa:Action`/`wsa:To`, configure signing for the appropriate SOAP headers and verify signatures. Never trust `wsa:Action` merely because:

- The Header uses the `wsa` prefix.
- The Body is signed, while the Action Header is outside the signature scope.
- HTTPS is enabled, when intermediate proxies/gateways apply different policies across hops.
- WS-A `MessageID` looks like a valid UUID.

TLS protects each connection's channel and trust chain. WS-Security protects the message/signed parts per policy. Neither replaces business authorization.

### 14.2. A Request with a Signed Body but Tampered Action

Scenario:

```text
Signed body:   GetOrderRequest(orderId=ORD-1001)
Unsigned wsa:Action:  CancelOrderRequest  <- can be altered
HTTP SOAPAction:       GetOrderRequest
```

If the backend routes by WS-A Action without checking Body/QName and signed parts, it risks invoking the wrong handler or at least failing unpredictably. Defenses:

1. Sign/verify required addressing headers per WS-SecurityPolicy.
2. Validate consistency across `wsa:Action`, `wsa:To`, and Body QName against the contract.
3. Never let business logic rely on an unverified header.
4. Authorize based on verified identity and resource, not a self-declared action string.
5. Test that requests whose `wsa:Action` is altered after signing are rejected when policy requires integrity.

### 14.3. Replay and Timestamps

`wsa:MessageID` helps identify a message, yet **does not automatically prevent replay**. When replay defense is needed, combine authentication, WS-Security timestamps, nonce/message-ID caches (bounded by policy window), freshness checks, and command idempotency.

Even when two SOAP messages share the same `MessageID`, server duplicate handling must be explicitly defined: it may be an addressing/security error, which **does not automatically equal** successful business idempotency.

### 14.4. Certificates and Endpoint Routing

Over HTTPS or mTLS, the client must verify the server certificate, hostname, and trust chain. A matching `wsa:To` does not prove the HTTPS target is trusted; it is just a value inside the message, not a substitute for the TLS handshake.

Conversely, successful TLS does not prove SOAP Header Action and To have valid semantics. **Transport trust and message-level trust** must be verified independently.

## 15. SOAP Faults When WS-Addressing Fails

The WS-Addressing/SOAP binding defines fault conditions when addressing data is missing or invalid. Common names seen in WS-A exchanges include:

- `MessageAddressingHeaderRequired`: a mandatory addressing header is missing where required.
- `InvalidAddressingHeader`: an addressing header is invalid.
- `ActionNotSupported`: the receiver does not support the requested action.
- `ActionMismatch`: actions in places required to be consistent by binding/profile do not match.
- `DestinationUnreachable`: the target destination cannot be reached per WS-A semantics.

**This does not mean every case returns the exact same fault code.** Code/subcode names, placement, SOAP 1.1/1.2 envelope structure, and fault details depend on the WS-A version, WSDL/WS-Policy, and concrete implementation.

### 15.1. SOAP 1.1 Faults and SOAP 1.2 Faults Differ in Structure

SOAP 1.1 has:

```xml
<soap:Fault xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <faultcode>soap:Client</faultcode>
  <faultstring>Unsupported WS-Addressing action</faultstring>
</soap:Fault>
```

This is only an **illustrative Fault sample**, not showing all WS-A fault details. SOAP 1.2 uses `Code`, `Reason`, and optionally `Subcode` and `Detail`.

If a service publishes schema-typed SOAP Fault details, the Spring-WS client must parse faults per contract rather than merely catching `Exception` and inspecting `faultstring` text as a business error code.

### 15.2. WS-A Responses and Faults Also Have Actions

With WS-Addressing:

- A normal response carries the `wsa:Action` published for the **output message**.
- A Fault may use a fault action from contract metadata or a standard/policy default action.
- `wsa:RelatesTo` can reference the request's `MessageID` for correlation.

Do not reuse the request action for every normal response and Fault. If a client validates WS-A response actions, a server returning a valid JAXB payload with the wrong `wsa:Action` will still be considered incompatible.

### 15.3. HTTP 500 Alone Does Not Prove a WS-A Fault

An HTTP 500 may contain:

1. A SOAP Fault caused by missing/invalid WS-Addressing.
2. A SOAP Fault from a business operation.
3. An HTML/text HTTP error from a proxy.
4. A SOAP version or security failure from the server.

Debugging must inspect **HTTP status, Content-Type, SOAP Envelope, Fault code/subcode/detail, and WS-A headers**. Never diagnose a WS-A error from HTTP status alone.

## 16. Proxies and Gateways: `wsa:To` and Endpoint URL May Differ

Enterprise setups commonly look like:

```text
Public WSDL endpoint:
  https://api.partner.example/erp/orders

Reverse proxy forwards to:
  http://erp-backend.internal/ws

WS-A To sent by client:
  https://api.partner.example/erp/orders

SOAPAction:
  urn:example:orders:v1:GetOrderRequest
```

Here `wsa:To` reflects the **public endpoint reference address**, while the backend receives the HTTP request at an internal path. If a backend validator compares `wsa:To` strictly as a string against `http://erp-backend.internal/ws`, valid client requests may be rejected.

### 16.1. Define Clear Trust Boundaries

- Public WSDL/WS-A EPRs must declare the exact address clients are permitted to use.
- Reverse proxies must preserve or map addressing metadata under a consistent policy; if rewriting `wsa:To`, account for XML Signatures.
- Never modify a signed SOAP Header and expect its signature to remain valid.
- Never accept arbitrary endpoint URLs from callers to open server-side connections (SSRF risk).
- Authenticate partner identity via TLS/WS-Security rather than trusting `wsa:To` pointing to a hostname.
- Audit request routing by operation, action, endpoint alias, and correlation without logging secrets.

### 16.2. Gateway Routes by HTTP SOAPAction While Backend Uses WS-A Action

A SOAP 1.1 gateway might route HTTP as:

```text
SOAPAction = urn:example:orders:v1:CancelOrderRequest -> backend /cancel
```

Then the backend reads:

```text
wsa:Action = urn:example:orders:v1:GetOrderRequest
```

Without a consistency policy, two layers can process the request under conflicting assumptions. The safest approach is **contract validation at ingress** and clarity on which layer owns dispatch. A gateway should not blindly route sensitive operations on an unverified action.

### 16.3. Why “Changing SOAPAction to Fix Routing” Is Dangerous

When a `GetOrderRequest` fails, changing HTTP `SOAPAction` to `CancelOrderRequest` just because a gateway accepts that URI does not fix the underlying XSD/WSDL mismatch. It produces a request with **contradictory operation metadata and XML semantics**, leading to bugs or security risks.

The proper fix is to **read the WSDL, verify the real operation's action URI, ensure the payload QName is right, and check WS-A policy**.

## 17. Testing: Inspect Both HTTP and SOAP Headers, Not Just Body

A unit test asserting only that JAXB marshals `GetOrderRequest` does not prove WS-A Action or transport `SOAPAction` is correct.

### 17.1. Minimum Test Matrix

| Test | What to observe |
|---|---|
| SOAP 1.1 client needing only HTTP action | HTTP `SOAPAction` header matches WSDL; no unsolicited WS-A headers |
| WS-A client | SOAP Header `wsa:Action` has right namespace/version and URI |
| Combined SOAP 1.1 + WS-A | **Both** appear in their proper places and obey binding rules |
| SOAP 1.2 + WS-A | `application/soap+xml; action=...` if required, plus `wsa:Action` |
| Payload QName | `{urn:example:orders:v1}GetOrderRequest` per XSD |
| Response | `wsa:Action` is output action; `RelatesTo` points to request MessageID |
| Fault | Fault action/detail per policy; code/subcode compatible with SOAP version |
| Omit WS-A when partner lacks support | No MustUnderstand Fault from unwanted headers |
| WS-A 2004/08 vs. 2005/08 | Wrong namespace is not accepted by mistake |
| HTTP action / WS-A action mismatch | Detected per policy, not routed arbitrarily |
| WS-A action / Body QName mismatch | Rejected or handled with proper contract checks |
| Signed header tampered | WS-Security signature verification fails |
| HTTPS/mTLS | Server certificate/hostname/client identity verified |
| Proxy rewrite | `wsa:To` and routing handled per public endpoint policy |

### 17.2. `MockWebServiceServer`: Useful for JAXB and Client Callbacks

For an outbound Spring-WS client, `MockWebServiceServer` can verify request payloads and JAXB responses without real network traffic:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

// Snippet inside a JUnit test method with a configured JAXB template.
MockWebServiceServer server =
        MockWebServiceServer.createServer(template);

String expectedRequest = """
    <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
      <o:orderId>ORD-1001</o:orderId>
    </o:GetOrderRequest>
    """;
String response = """
    <o:GetOrderResponse xmlns:o="urn:example:orders:v1">
      <o:orderId>ORD-1001</o:orderId>
      <o:state>CONFIRMED</o:state>
    </o:GetOrderResponse>
    """;

server.expect(payload(new StringSource(expectedRequest)))
      .andRespond(withPayload(new StringSource(response)));

Object result = template.marshalSendAndReceive(
        request,
        new SoapActionCallback("urn:example:orders:v1:GetOrderRequest"));
server.verify();
```

Here `request` must be a prepared JAXB fixture object; import `SoapActionCallback` as in Section 10. This test **verifies only the payload**; it adds no assertions for WS-A Headers or HTTP action unless matching matchers are added.

If your `spring-ws-test` version provides matchers such as `soapAction(...)` or SOAP Header matchers, use them to verify the request message. Still, do not confuse them:

- A **payload matcher** does not prove SOAP Headers exist.
- A **message-level SOAPAction matcher** does not necessarily prove an HTTP proxy preserves the wire header.
- A **mock server** performs no real network round-trip to an HTTP endpoint.

Therefore, to test both HTTP `SOAPAction` and WS-A Headers **on the wire**, run a test with a local HTTP/HTTPS server.

### 17.3. HTTP Integration Test: Capturing Real Headers and Body

The example below uses JDK's `com.sun.net.httpserver.HttpServer` to receive a SOAP 1.1 request and capture transport metadata. This is a skeleton **inside a JUnit test method**, exercising the integration path rather than manually invoking a client callback:

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.ws.soap.SoapVersion;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.xml.transform.StringSource;
import org.springframework.xml.transform.StringResult;

HttpServer httpServer = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);
AtomicReference<String> actionHeader = new AtomicReference<>();
AtomicReference<String> envelope = new AtomicReference<>();

httpServer.createContext("/soap", exchange -> {
    try {
        actionHeader.set(
                exchange.getRequestHeaders().getFirst("SOAPAction"));
        envelope.set(new String(
                exchange.getRequestBody().readAllBytes(),
                StandardCharsets.UTF_8));

        String response = """
            <s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
                        xmlns:o="urn:example:orders:v1">
              <s:Body>
                <o:GetOrderResponse>
                  <o:orderId>ORD-1001</o:orderId>
                  <o:state>CONFIRMED</o:state>
                </o:GetOrderResponse>
              </s:Body>
            </s:Envelope>
            """;
        byte[] bytes = response.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "text/xml; charset=utf-8");
        exchange.sendResponseHeaders(200, bytes.length);
        try (var output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    } finally {
        exchange.close();
    }
});
httpServer.start();

try {
    SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
    factory.setSoapVersion(SoapVersion.SOAP_11);
    factory.afterPropertiesSet();

    WebServiceTemplate template = new WebServiceTemplate(factory);
    template.setMessageSender(new HttpUrlConnectionMessageSender());

    String url = "http://127.0.0.1:"
            + httpServer.getAddress().getPort() + "/soap";
    String payload = """
        <o:GetOrderRequest xmlns:o="urn:example:orders:v1">
          <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
        """;

    StringResult reply = new StringResult();
    template.sendSourceAndReceiveToResult(
            url, new StringSource(payload),
            new SoapActionCallback(
                    "urn:example:orders:v1:GetOrderRequest"),
            reply);

    // Verify SOAP 1.1 transport action:
    org.junit.jupiter.api.Assertions.assertTrue(
            actionHeader.get().contains(
                    "urn:example:orders:v1:GetOrderRequest"));
    org.junit.jupiter.api.Assertions.assertTrue(
            envelope.get().contains("GetOrderRequest"));
} finally {
    httpServer.stop(0);
}
```

This test uses Java 17+ and the `sendSourceAndReceiveToResult` overload taking URI, request `Source`, callback, and `Result` found in standard Spring-WS stacks. Variables are local to a method; in a real test add `@Test`, full imports, and verify the exact overload in your dependency version. If using the Java module-path, the JDK `jdk.httpserver` module may need to be added to test configuration.

**This is only a starting point:** the example sends `SoapActionCallback`, so `wsa:Action` is not expected yet. To verify **both Actions**:

1. Replace the callback with a combined WS-A `ActionCallback` and SOAP transport action setup per policy as in Section 11.
2. Parse `envelope.get()` with a securely configured **namespace-aware** XML parser.
3. Assert the SOAP Header contains an element with QName `{http://www.w3.org/2005/08/addressing}Action`.
4. Assert the text value of `wsa:Action` equals the expected URI.
5. Assert the HTTP `SOAPAction` header / SOAP 1.2 media-type action separately per binding.
6. Also check `wsa:To` and `wsa:MessageID` if required by policy.
7. On the response, return compatible WS-A metadata and verify output `wsa:Action` and `wsa:RelatesTo`.

**Do not rely on raw XML string matching as the primary check for QNames.** A serializer can rename prefix `wsa` to `ns3` while preserving the exact same QName. Also configure your test XML parser to block DTDs/external entities so tests do not introduce an XXE vulnerability.

### 17.4. Three-Source Cross-Check Test Pattern

A strong assertion suite checks across three sources:

```text
Contract (WSDL/XSD):
  SOAP version  = 1.1
  soapAction    = urn:example:orders:v1:GetOrderRequest
  input Action  = urn:example:orders:v1:GetOrderRequest
  output Action = urn:example:orders:v1:GetOrderResponse
  input QName   = {urn:example:orders:v1}GetOrderRequest

Captured HTTP:
  SOAPAction    = "urn:example:orders:v1:GetOrderRequest"
  Content-Type  = text/xml; charset=utf-8

Captured SOAP request:
  Header Action = {http://www.w3.org/2005/08/addressing}Action
  Action value  = urn:example:orders:v1:GetOrderRequest
  Body QName    = {urn:example:orders:v1}GetOrderRequest
```

If any layer diverges, the test should report precisely whether **transport action, WS-A action, or payload QName** failed instead of a generic “invalid SOAP” error.

## 18. Troubleshooting: Failure and Cause Reference

| Symptom | Possible cause | Check and fix |
|---|---|---|
| HTTP gateway rejects invalid action | Wrong/missing HTTP `SOAPAction` | Check WSDL `soap:operation/@soapAction` and captured HTTP |
| Server reports missing `wsa:Action` | Used only `SoapActionCallback` | Add WS-A `ActionCallback` and inspect SOAP Header |
| `SOAPAction` matches, yet `ActionNotSupported` | Wrong `wsa:Action` URI/version | Check WSDL input action, WS-A namespace, gateway policy |
| `wsa:Action` is right, yet proxy misroutes | Gateway routes by a different HTTP `SOAPAction` | Compare both actions; enforce consistency check |
| Payload QName matches, yet endpoint not invoked | Mapping uses WS-A Action or WSDL policy | Check `@Action` and endpoint mapping precedence |
| `@Action` is never triggered | Mapping missing/inactive in Spring context | Verify endpoint mapping config in actual version |
| WS-A Header triggers `MustUnderstand` Fault | Receiver does not support WS-A version/role | Verify WS-A version/policy; do not send unsolicited headers |
| SOAP 1.2 returns 415 | Wrong SOAP version or media type | Check `SaajSoapMessageFactory` / `application/soap+xml` |
| SOAP 1.2 has HTTP `SOAPAction` without media-type action | Applying SOAP 1.1 pattern to 1.2 binding | Check `Content-Type` and API version |
| Client rejects response `wsa:Action` | Server echoed request action or wrong output URI | Compare against WSDL output/fault action |
| `RelatesTo` mismatches request | Reused MessageID or replied to wrong message | Check ID generation and response correlation |
| `wsa:To` mismatches backend URL | Reverse proxy / public address difference | Align public endpoint reference / route policy |
| XML Signature breaks after Header edit | Modified signed node post-WS-Security signing | Write WS-A Headers before signing; verify cleanly |
| WS-A Action unprotected | Policy signs Body only, not Action | Configure signing for required addressing headers |
| WS-A 2004 client hits WS-A 1.0 server | Wrong WS-A namespace | Switch actual addressing version, not just prefix |
| Retry creates duplicate business action | Confusing MessageID with idempotency key | Use stable business key and reconciliation |
| Mock JAXB tests pass, production fails | Mocks skip HTTP/headers/policy | Run real HTTP/TLS and client interop tests |

### 18.1. Six-Step Debugging Workflow

1. **Read the WSDL**: operation, input/output WS-A actions, SOAP binding action, request/response QNames.
2. **Inspect transport capture**: HTTP status, `SOAPAction` or SOAP 1.2 `Content-Type`/action.
3. **Inspect SOAP Envelope**: version and SOAP Headers `wsa:Action`/`To`/`MessageID`.
4. **Check routing**: does the gateway route by HTTP action, WS-A action, or QName? Is consistency checked?
5. **Check security**: are WS-A Headers required to be signed? Are signatures valid after proxy transforms?
6. **Check response/Fault**: output/fault actions, `RelatesTo`, and payload/fault-detail schemas.

Do not start by “trying random `SOAPAction` strings” because each guess might route into another operation. Work from the contract and reliable wire captures.

## 19. Operations: Logging, Metrics, Concurrency, and Sensitive Data

An enterprise integration system should observe every action without storing full raw messages:

| Observable metadata | Safe recording approach |
|---|---|
| Operation alias | System-defined `orders.get` / `orders.cancel` |
| SOAP version | `1.1` / `1.2` |
| Transport action | Sanitized/allowlisted value or alias |
| WS-A action | Known contractual URI or alias |
| WS-A MessageID/RelatesTo | Validated, length-bounded ID, never used as a security key |
| Endpoint alias | `erp-primary` instead of sensitive internal hostnames when restricted |
| Status/Fault | Transport 4xx/5xx, SOAP Fault category |
| Latency | p50/p95/p99 for SOAP clients/endpoints |
| WS-Security result | Verified/rejected and safe reason without leaking tokens |

Avoid logging:

- Raw SOAP Headers containing `wsse:UsernameToken`, passwords, or bearer tokens.
- Private keys, keystore contents, or sensitive client certificates.
- Full payloads containing PII, order details, or financial data.
- HTTP `Authorization` values and headers holding secrets.

### 19.1. Do Not Store “Current Action” in a Singleton Bean

Bad example:

```java
@Component
class UnsafeActionContext {
    private String currentAction; // WRONG: request-specific mutable state
}
```

A Spring-WS client/endpoint can handle concurrent requests. If a singleton holds `currentAction`, `GetOrder` and `CancelOrder` requests can overwrite each other. Use:

- Action URIs selected from each **operation's** contract.
- A fresh callback per invocation.
- `MessageContext` properties if metadata must cross multiple interceptors.
- Explicitly passed immutable command/request contexts.

Similarly, never mutate `setDefaultUri`/`setInterceptors` on a shared `WebServiceTemplate` per request to switch partners or operations. Keep configuration stable and use safe per-call overloads or dedicated clients.

### 19.2. Action Is Not Authorization

A request carrying:

```text
wsa:Action = urn:example:orders:v1:CancelOrderRequest
```

does not prove the sender is authorized to cancel the order. The server must still:

1. Authenticate the caller via TLS/mTLS or WS-Security per policy.
2. Verify message and addressing-header integrity where required.
3. Map the caller to a trusted partner/tenant identity.
4. Check authorization on `orderId` and domain state.
5. Enforce idempotency, transactions, auditing, and business validation.

**Routing metadata is not authentication/authorization metadata.** This distinction is vital for sensitive operations like payments or order state changes.

## 20. Decision Flow: What Needs to Be Sent When?

```mermaid
flowchart TD
    A["Inspect SOAP service WSDL/XSD/policy"] --> B{"SOAP binding version?"}
    B -->|SOAP 1.1| C["Identify HTTP soapAction from WSDL binding"]
    B -->|SOAP 1.2| D["Identify application/soap+xml action per binding"]
    C --> E{"Is WS-Addressing required?"}
    D --> E
    E -->|No| F["Configure matching transport action, XSD-valid JAXB payload"]
    E -->|Yes| G["Determine WS-A version + input/output/fault Actions"]
    G --> H["Add wsa:Action, To, MessageID, and ReplyTo per policy"]
    H --> I["Check consistency rules with transport action"]
    I --> J["Configure security header signing/verification"]
    J --> K["Test HTTP + SOAP Header + Body + response/Fault"]
    F --> K
```

A concise implementation workflow:

1. **Read XSD/WSDL**: obtain request QName, SOAP binding, input/output actions, and Fault metadata.
2. **Confirm WS-A version**: 2005/08, legacy submission, or another extension; never guess from prefixes.
3. **Configure client**: `WebServiceTemplate` + JAXB + message factory + HTTP sender + URI.
4. **Set transport action**: SOAP 1.1 `SOAPAction` or SOAP 1.2 media-type action when required by binding.
5. **Set WS-A**: `ActionCallback` and matching addressing metadata; when both are needed, coordinate per version/policy.
6. **Verify request–response**: distinct input/output actions, valid `MessageID`/`RelatesTo`.
7. **Configure security**: TLS/mTLS and WS-Security signatures for required SOAP headers.
8. **Test routing and faults**: `MustUnderstand`, `ActionNotSupported`, `ActionMismatch`, HTTP 415, and SOAP Faults.
9. **Run contract/interop tests**: SOAP mocks, local HTTP capture, and independent cross-stack clients/servers.
10. **Monitor and evolve safely**: versioned URIs/actions per contract, with no mutable shared runtime state.

### Production Readiness Checklist

- [ ] Confirmed SOAP 1.1 or SOAP 1.2 from WSDL binding.
- [ ] HTTP `SOAPAction` or `Content-Type` action matches transport binding.
- [ ] `wsa:Action` is included in the SOAP Header **only when policy requires/permits WS-A**.
- [ ] WS-A namespace/version is accurate, without confusing prefixes and namespaces.
- [ ] Input, output, and Fault actions are defined **separately**.
- [ ] Payload QName matches XSD and is validated per contract.
- [ ] `wsa:To` aligns with public endpoint references and proxy/gateway policy.
- [ ] `MessageID`/`RelatesTo` follow the WS-A interaction pattern.
- [ ] `mustUnderstand`/role/actor match SOAP version and recipient.
- [ ] WS-Security signs/verifies protected headers; TLS/mTLS authenticates peers.
- [ ] Action mismatches are detected and reported per policy rather than routed ambiguously.
- [ ] Application enforces authorization/idempotency independently of the action string.
- [ ] HTTP wire, WS-A Header, response/Fault, timeout, and concurrency tests all pass.

## 21. Practice Exercises

### Exercise 1 — Pinpointing the Three Action Types

Given a SOAP 1.1 request with:

```text
HTTP SOAPAction: "urn:example:orders:v1:GetOrderRequest"
SOAP Header wsa:Action: urn:example:orders:v1:GetOrderRequest
SOAP Body root: {urn:example:orders:v1}GetOrderRequest
```

Answer:

1. Which line belongs to HTTP transport?
2. Which line belongs to the WS-Addressing SOAP Header?
3. Which line belongs to the business schema?
4. Why is `SoapActionCallback` insufficient to prove WS-A compliance?
5. If the server uses only `@PayloadRoot`, does the HTTP action determine the endpoint method on its own?

### Exercise 2 — Writing a Spring-WS Client Under Two Policies

Design a `WebServiceTemplate` using JAXB and SOAP 1.1:

- **Policy A:** partner requires only HTTP `SOAPAction`; use `SoapActionCallback`.
- **Policy B:** partner requires consistent WS-Addressing Action/To/MessageID and HTTP `SOAPAction`; use `ActionCallback` with a matching combined configuration.

Inspect captured HTTP requests/SOAP Headers rather than just code. Remove the HTTP action alone, then remove the WS-A Action alone; describe expected outcomes under each policy.

### Exercise 3 — SOAP 1.2 and Media-Type Action

Suppose the same operation is published using SOAP 1.2:

1. Switch the message factory to SOAP 1.2 per WSDL.
2. Verify the Envelope namespace.
3. Verify `application/soap+xml` and its `action` parameter if used by the binding.
4. If WS-A is present, verify `wsa:Action` remains in the SOAP Header.
5. Verify Faults switch to SOAP 1.2 structure.

Explain why SOAP 1.1's HTTP `SOAPAction` and SOAP 1.2's media-type `action` **must not** be treated as the same header.

### Exercise 4 — Response Correlation and Retry

A client sends a request:

```text
wsa:MessageID = urn:uuid:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
wsa:Action    = urn:example:orders:v1:CreateOrderRequest
clientRequestId = CREATE-2026-001
```

The server processes it successfully, but the response times out. The client sends a retry:

```text
wsa:MessageID = urn:uuid:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb
clientRequestId = CREATE-2026-001
```

Explain why a new `MessageID` is appropriate for the new message while `clientRequestId` must remain unchanged to preserve idempotency if specified by contract. Design a response carrying `RelatesTo` matching the specific request the server answers.

### Exercise 5 — Mismatch Between Gateway and Backend

An HTTP gateway routes on `SOAPAction=CancelOrderRequest`, while the Spring-WS backend reads `wsa:Action=GetOrderRequest` and the SOAP Body contains `GetOrderRequest`. Do the following:

1. Trace the path across the gateway, SOAP endpoint mapping, and application service.
2. Identify every place where the mismatch can be detected.
3. Propose a policy to reject the request before any business side effect.
4. Identify which headers WS-Security must sign under your threat model.
5. Write a negative test that asserts not only HTTP status, but also routing and a safe SOAP Fault.

### Exercise 6 — WSDL Input/Output Action and Fault

Create an illustrative WSDL 1.1 containing:

```text
Operation: GetOrder
soapAction: urn:example:orders:v1:GetOrderRequest
wsam:Action input:  urn:example:orders:v1:GetOrderRequest
wsam:Action output: urn:example:orders:v1:GetOrderResponse
wsam:Action fault:  urn:example:orders:v1:GetOrderFault
```

Then verify that the request, response, and fault messages carry their respective WS-A headers. Do not reuse the request's input action for the response/Fault simply because code shares a single constant.

### Exercise 7 — WS-Addressing Version and `mustUnderstand`

Create two requests differing by namespace:

```text
http://schemas.xmlsoap.org/ws/2004/08/addressing
http://www.w3.org/2005/08/addressing
```

The partner accepts only WS-A 1.0. Try sending the legacy-version request with `mustUnderstand`. Explain why renaming the prefix does not fix the failure, and distinguish a `MustUnderstand` Fault from an unsupported WSDL action URI error.

### Exercise 8 — Interoperability Testing with Independent Clients

Use a Java Spring-WS client and a client from another stack (e.g., .NET) generated from the same WSDL:

- Compare HTTP `SOAPAction` or SOAP 1.2 media-type `action`.
- Compare `wsa:Action` QName and value.
- Compare `MessageID`, `RelatesTo`, and response action.
- Test `To` through a reverse proxy.
- Test signed addressing headers/WS-Security.
- Test business responses and typed SOAP Faults.

Note differences in XML prefixes/serialization that still share identical QNames/semantics; do not require byte-for-byte identical messages.

## 22. Summary

**`wsa:Action` and `SOAPAction` can carry the same URI without being the same protocol component.** `wsa:Action` is a **SOAP Header** defined by WS-Addressing and can appear on requests, responses, and Faults; `SOAPAction` is an **HTTP request header** in the SOAP 1.1 binding; SOAP 1.2 typically expresses the transport action via the **`action` parameter of `application/soap+xml`**. Meanwhile, the **QName of the SOAP Body element** remains independent XML contract data.

In Spring-WS, distinguish **`SoapActionCallback`** from **`ActionCallback` in `soap.addressing.client`**, understand endpoint mapping by `@PayloadRoot` versus WS-A `@Action`, and verify the behavior of your framework version. **XSD/WSDL/WS-Addressing metadata** define contractual URIs; **JAXB** constructs payloads; **`WebServiceTemplate` and HTTP senders** transmit requests; **SOAP Faults, interceptors, TLS/mTLS, and WS-Security** enforce processing and security policies.

In enterprise deployments, **read the contract, populate both the HTTP layer and SOAP Headers when required, align routing and security, and run wire-level interoperability tests**. Doing so prevents “valid SOAP Body yet rejected request” failures and ensures the system never misinterprets actions in side-effecting operations.
