# ActionCallback and Client-Side Header Configuration

## 1. The Problem: A SOAP Client Needs to Send Message-Level Routing Information

In an order integration system, a Java application sends `GetOrderRequest` to a partner's SOAP service. Beyond the payload in `soap:Body`, some contracts require the message to carry **WS-Addressing Message Addressing Properties (MAPs)** in `soap:Header`:

- `wsa:Action` — what action the message describes;
- `wsa:To` — the logical destination of the message;
- `wsa:MessageID` — message identifier for correlation;
- `wsa:ReplyTo` — where responses can be sent;
- `wsa:FaultTo` — where Faults can be sent;
- depending on profile, `wsa:From`, reference parameters, and other fields.

In **Spring Web Services (Spring-WS)**, the class **`org.springframework.ws.soap.addressing.client.ActionCallback`** helps clients generate these WS-Addressing headers for a chosen addressing version. It is typically passed to `WebServiceTemplate.marshalSendAndReceive(...)` or corresponding callback APIs.

If a client adds only HTTP `SOAPAction` while the partner requires `wsa:Action` in the SOAP Header, the request may be rejected for a missing WS-Addressing header or fail to route as intended. Conversely, sending only `wsa:Action` does **not automatically** set the right HTTP `SOAPAction` or guarantee the server supports the same SOAP binding.

This lesson belongs to the **WS-Addressing** chapter of the `SPRING_WEB_SERVICES` module. We place header configuration within the full **contract-first** journey: XSD/WSDL → JAXB → Spring-WS SOAP client → endpoint/routing → SOAP Fault → XML/WS-Security and enterprise interoperability testing. The focus is on **`ActionCallback` and adding addressing headers to client-side requests**, rather than building a complete SOAP broker or asynchronous message bus from scratch.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **WS-Addressing Action** from **HTTP SOAPAction**, payload QName, and HTTP URL.
2. Use `ActionCallback` with `WebServiceTemplate` to produce `wsa:Action`, `To`, and `MessageID`.
3. Select WS-Addressing version 1.0 or August 2004 per contract, avoiding mixed namespaces.
4. Configure `ReplyTo`, `FaultTo`, and `From` using `EndpointReference` when genuinely required.
5. Compose `ActionCallback` with `SoapActionCallback` and business SOAP Headers in a **single** `WebServiceMessageCallback`.
6. Understand the limits of `MessageID`, `ReplyTo`, and `FaultTo` regarding correlation, asynchrony, and security.
7. Test headers using QName/XPath with `MockWebServiceServer`, followed by real HTTP/TLS and WSDL verification.
8. Diagnose missing/conflicting actions, wrong namespaces, routing errors, WS-Security failures, and SOAP Faults.

## 2. Where Does WS-Addressing Live in a SOAP Request?

An illustrative SOAP 1.1 request:

```http
POST /ws/orders HTTP/1.1
Host: partner.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1:GetOrder"

<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action soap:mustUnderstand="1">
            urn:example:orders:v1:GetOrder
        </wsa:Action>
        <wsa:To soap:mustUnderstand="1">
            https://partner.example.org/ws/orders
        </wsa:To>
        <wsa:MessageID>
            urn:uuid:550e8400-e29b-41d4-a716-446655440000
        </wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>
                http://www.w3.org/2005/08/addressing/anonymous
            </wsa:Address>
        </wsa:ReplyTo>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

The XML is wrapped across lines for readability. A serializer may pick different prefixes and include or omit certain headers depending on configuration, addressing version, and profile. This example **does not claim `ActionCallback` always emits every line shown above**; inspect actual wire requests via tests.

### 2.1. Each Identifier Answers One Question

| Signal | Where does it live? | Question it answers |
| --- | --- | --- |
| HTTP URL `https://partner.example.org/ws/orders` | Transport connection | Which host/path does the client physically connect to? |
| HTTP `SOAPAction` (SOAP 1.1) | HTTP request header | What action does the SOAP/HTTP binding declare? |
| `wsa:Action` | SOAP Header | What is the message-level action under WS-Addressing? |
| `wsa:To` | SOAP Header | What is the logical destination address of the message? |
| `wsa:MessageID` | SOAP Header | What identifier does this message carry for referencing? |
| `wsa:ReplyTo` | SOAP Header | What is the reply endpoint reference per addressing policy? |
| `wsa:FaultTo` | SOAP Header | What is the fault endpoint reference per addressing policy? |
| `ord:GetOrderRequest` | SOAP Body | What is the request payload's QName? |

HTTP `SOAPAction` is **not** a child of `soap:Header`. `wsa:Action` is **not** a Java method name. `wsa:To` does **not** automatically open a socket to the header URL; the message sender transmits the request to the transport URI configured on `WebServiceTemplate`.

### 2.2. SOAP Header Blocks Must Be Identified by QName

In WS-Addressing 1.0:

```text
{http://www.w3.org/2005/08/addressing}Action
{http://www.w3.org/2005/08/addressing}To
{http://www.w3.org/2005/08/addressing}MessageID
{http://www.w3.org/2005/08/addressing}ReplyTo
{http://www.w3.org/2005/08/addressing}FaultTo
{http://www.w3.org/2005/08/addressing}From
```

`wsa` is an arbitrary prefix. The following XML represents the **exact same QName** as `<wsa:Action>`:

```xml
<x:Action xmlns:x="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</x:Action>
```

An unnamespaced `<Action>` element or `<a:Action xmlns:a="urn:vendor:custom">` is **not** a WS-Addressing 1.0 Action, even though the local name matches.

### 2.3. Action URI Is the **Value**, Not the Block's QName

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</wsa:Action>
```

Two layers must be checked:

- The element's QName: `{http://www.w3.org/2005/08/addressing}Action`.
- The Action value: `urn:example:orders:v1:GetOrder`.

Do not infer from matching text content that the element's namespace is right. A spoofed header with the same text under a different namespace is still a different block.

## 3. What Does `ActionCallback` Do?

The class:

```java
org.springframework.ws.soap.addressing.client.ActionCallback
```

is an implementation of **`WebServiceMessageCallback`**. Spring-WS invokes the callback after the message is created and before it is sent over transport. `ActionCallback` uses an addressing version to populate addressing properties on the SOAP message.

In the Spring-WS 4.x API, useful constructors include:

```java
new ActionCallback(String action)
new ActionCallback(URI action)
new ActionCallback(URI action, AddressingVersion version)
new ActionCallback(URI action, AddressingVersion version, URI to)
```

With constructors taking only action, the default version is **`Addressing10`**, and `To` comes from the connection URI per API behavior. Passing `URI` rather than `String` validates URI syntax early and avoids the checked `URISyntaxException` on certain `String` constructors.

### 3.1. `MessageID` Is Also Generated

`ActionCallback` uses a **`MessageIdStrategy`** to generate `wsa:MessageID`; by default this is a UUID strategy (`UuidMessageIdStrategy` in Spring-WS). This creates message-level identifiers, but:

- It is not equivalent to a business transaction ID.
- It does not automatically prevent duplicate submissions of side-effecting operations.
- It does not automatically turn on replay protection on the server.
- It does not prove caller identity.
- It does not guarantee the client checks `RelatesTo` on responses unless the application adds appropriate checks.

For systems with `PayOrder` or `CancelOrder`, an application/contract-designed idempotency key is still required.

### 3.2. Key Configuration Points

| API | Purpose |
| --- | --- |
| `new ActionCallback(URI action)` | Sets Action using the default version |
| `new ActionCallback(action, version)` | Selects WS-Addressing version |
| `new ActionCallback(action, version, to)` | Sets an explicit logical `To` |
| `setReplyTo(EndpointReference)` | Sets the endpoint reference receiving replies |
| `setFaultTo(EndpointReference)` | Sets the endpoint reference receiving Faults |
| `setFrom(EndpointReference)` | Sets `From` if required by profile |
| `setMessageIdStrategy(MessageIdStrategy)` | Overrides MessageID generation strategy |
| `setShouldInitializeTo(boolean)` | Controls `To` initialization on API versions that support it |
| `doWithMessage(WebServiceMessage)` | Callback method that actually writes addressing headers |

Do not set every property just because setters exist. **Sender and receiver must agree on the message exchange pattern, WS-Addressing version, and security policy** before setting `ReplyTo`/`FaultTo` to any URL.

### 3.3. Distinguishing Two Similarly Named Callbacks

```java
// WS-Addressing Action: SOAP Header <wsa:Action>
import org.springframework.ws.soap.addressing.client.ActionCallback;

// SOAPAction of the SOAP/HTTP binding
import org.springframework.ws.soap.client.core.SoapActionCallback;
```

| Callback | Primary effect |
| --- | --- |
| `ActionCallback` | Adds WS-Addressing headers to the SOAP message |
| `SoapActionCallback` | Sets the `SOAPAction` value per SOAP binding |

**`ActionCallback` must not be treated as an alias for `SoapActionCallback`.** Both actions may carry the same URI in a given profile, yet they live in **two different places** and may be checked by different server mechanisms.

## 4. Minimal Example with `WebServiceTemplate`

Suppose the project already has a `WebServiceTemplate` with a matching JAXB marshaller/unmarshaller and an `ObjectFactory` generated by XJC from the orders XSD:

```java
import java.net.URI;
import jakarta.xml.bind.JAXBElement;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

public final class OrdersSoapGateway {

    private static final String ACTION =
        "urn:example:orders:v1:GetOrder";

    private final WebServiceTemplate template;
    private final ObjectFactory factory = new ObjectFactory();

    public OrdersSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(String orderId) {
        GetOrderRequestType request = new GetOrderRequestType();
        request.setOrderId(orderId);

        JAXBElement<GetOrderRequestType> root =
            factory.createGetOrderRequest(request);

        return template.marshalSendAndReceive(
            root,
            new ActionCallback(URI.create(ACTION))
        );
    }
}
```

This illustrates the **sending side**:

- `GetOrderRequestType` and `ObjectFactory` are assumed JAXB-generated types; import them from your project's actual package.
- `template` already has default URI, SOAP message factory, JAXB context, and HTTP sender configured.
- `ACTION` is an example URI; check it against the partner's WS-Addressing metadata/profile.
- The example returns `Object`; production code should inspect the JAXB root QName and convert to a contractual response model.
- `ActionCallback` adds addressing metadata **before sending**, yet does not configure HTTP authentication, WS-Security tokens, or client certificates.

When specifying a concrete URL at call time:

```java
Object result = template.marshalSendAndReceive(
    "https://partner.example.org/ws/orders",
    root,
    new ActionCallback(
        URI.create("urn:example:orders:v1:GetOrder")
    )
);
```

This snippet assumes `template` and `root` are already created. With the default constructor, `To` is normally taken from this call's **connection URI**. If a reverse proxy requires a logical `To` different from the physical HTTP URI, see Section 6.

## 5. Inspecting SOAP Headers Generated by `ActionCallback`

In WS-Addressing 1.0, a message might carry:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Action soap:mustUnderstand="1">
        urn:example:orders:v1:GetOrder
    </wsa:Action>
    <wsa:To soap:mustUnderstand="1">
        https://partner.example.org/ws/orders
    </wsa:To>
    <wsa:MessageID>
        urn:uuid:550e8400-e29b-41d4-a716-446655440001
    </wsa:MessageID>
</soap:Header>
```

This is an **illustrative header sample**, not a fixed serializer snapshot. Spring-WS may also add default `ReplyTo`, vary prefix/namespace placement, or use SOAP-version-appropriate attributes; generated `MessageID` values will differ across invocations.

### 5.1. Do Not Assert Raw XML Byte-for-Byte

Two messages can be semantically identical even when:

- `wsa` is written as `a`;
- `xmlns` declarations sit on `Envelope` instead of `Header`;
- header blocks appear in a different order;
- `MessageID` holds a different UUID;
- XML whitespace or attribute ordering differs.

Therefore, write tests against **QNames, namespace-aware XPath, contractual values, and block cardinality**, not byte-for-byte Envelope string comparisons.

### 5.2. `mustUnderstand` Belongs to the SOAP Namespace, Not the WSA QName

`wsa:Action soap:mustUnderstand="1"` is an `Action` header block carrying a `mustUnderstand` attribute in the SOAP Envelope namespace. When a targeted node does not understand a mandatory header, SOAP processing can raise a `MustUnderstand` Fault per version.

`mustUnderstand` does **not** prove the action URI matches an operation or that the caller is authorized; the server must still validate action/profile, payload, and authorization per contract.

## 6. Setting `To`: Logical Address and HTTP Address Can Differ

`wsa:To` is the **message-level destination address**. In simple setups, it matches the URI `WebServiceTemplate` connects to. In larger systems, however, you may have:

```text
Client HTTP transport URI:
    https://gateway.partner.example.org/soap/orders

Logical WS-Addressing To:
    urn:partner:orders:service:v1
```

If the partner publishes a separate logical `To` in its profile, sending the transport URL in `To` can cause the server's WS-Addressing validator to report a destination mismatch. Conversely, inventing a URN for `To` when the server expects the HTTP endpoint URL can also be rejected.

### 6.1. Constructor Accepting `To`

```java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

URI action = URI.create("urn:example:orders:v1:GetOrder");
URI logicalTo = URI.create("urn:partner:orders:service:v1");

ActionCallback addressing = new ActionCallback(
    action,
    new Addressing10(),
    logicalTo
);

Object result = webServiceTemplate.marshalSendAndReceive(
    "https://gateway.partner.example.org/soap/orders",
    requestRoot,
    addressing
);
```

This is a **snippet inside a client method**; `webServiceTemplate` and `requestRoot` must be defined by the caller. It shows two independent paths:

- `marshalSendAndReceive(transportUri, ...)` decides **where the client physically connects**.
- `ActionCallback(..., to)` decides **the contents of the `wsa:To` header**.

In practice `To` may be an HTTP(S) URI or a logical URI, depending on WS-Addressing version and agreement. **Never pick a URI just because it “looks reasonable”**; confirm the partner's exact policy.

### 6.2. When `To` Is Omitted

```java
ActionCallback addressing = new ActionCallback(
    URI.create("urn:example:orders:v1:GetOrder")
);
```

In the standard Spring-WS API, the callback defaults `To` to the **connection URI**. When requests go through a gateway, the client-visible connection URI may differ from the internal endpoint address. That is not inherently wrong—it is only wrong if the partner contract demands a different `To`.

### 6.3. `setShouldInitializeTo(false)` and API Versions

Some Spring-WS 4.x releases expose `ActionCallback.setShouldInitializeTo(boolean)` to control automatic `To` initialization. This API serves specialized integrations, **not as a blanket fix** for destination errors.

Before changing it:

1. Check your Spring-WS version and confirm whether the setter exists.
2. Verify whether the message genuinely needs `wsa:To` under the profile.
3. Avoid leaving a server-required header missing or emitting two `To` headers from two callbacks.
4. Test wire-level XML and Faults for missing or conflicting headers.

### 6.4. `To` Does Not Replace DNS or the HTTP Sender URL

Changing `wsa:To` will **not** fix:

- Unresolvable transport host DNS;
- TLS server certificate hostname mismatches;
- HTTP 404 from servlet mappings or proxy rewrites;
- HTTP 502/504 from gateways;
- mTLS or HTTP authentication failures.

Those failures occur at transport/security ahead of or outside WS-Addressing message routing.

## 7. Setting `ReplyTo`, `FaultTo`, and `From` Using `EndpointReference`

WS-Addressing describes message-receiving endpoints using an **Endpoint Reference (EPR)** rather than a bare URL string. In Spring-WS:

```java
org.springframework.ws.soap.addressing.core.EndpointReference
```

A simple EPR can be constructed from a `URI`.

### 7.1. Configuration Example

```java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.core.EndpointReference;

ActionCallback callback = new ActionCallback(
    URI.create("urn:example:orders:v1:SubmitOrder")
);

callback.setReplyTo(new EndpointReference(
    URI.create("https://client.example.org/soap/order-replies")
));

callback.setFaultTo(new EndpointReference(
    URI.create("https://client.example.org/soap/order-faults")
));

callback.setFrom(new EndpointReference(
    URI.create("https://client.example.org/soap")
));
```

**This is a metadata example, not a complete asynchronous system.** The `client.example.org` addresses are hypothetical. If sent to a partner without an out-of-band reply agreement, the server may:

- Reject it due to an incompatible message exchange pattern.
- Ignore or process it per addressing policy.
- Attempt to send responses to `ReplyTo` while the client has no live SOAP callback endpoint able to receive and authenticate messages.

### 7.2. `ReplyTo` Does Not Launch an HTTP Listener

Setting:

```java
callback.setReplyTo(new EndpointReference(
    URI.create("https://client.example.org/soap/order-replies")
));
```

does **not** automatically:

- Create a client-side Spring-WS `@Endpoint`.
- Open an HTTP port or register a servlet.
- Provision TLS certificates or trust configuration.
- Persist correlation state.
- Execute callback transactions.
- Make `marshalSendAndReceive` wait for a response posted to another URL.

If asynchronous/callback responses are needed, design **two exchange paths**: outbound requests and inbound SOAP messages at the callback endpoint. The system also needs authentication/authorization, WS-Security, routing, queueing/retries, timeout/correlation handling, and monitoring.

### 7.3. Anonymous `ReplyTo` in WS-Addressing 1.0

Typical anonymous endpoint URI:

```text
http://www.w3.org/2005/08/addressing/anonymous
```

It represents a special addressing endpoint for replies in a compatible message exchange pattern, **not a network URL a user opens in a browser**.

Example header:

```xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        http://www.w3.org/2005/08/addressing/anonymous
    </wsa:Address>
</wsa:ReplyTo>
```

When a client calls `marshalSendAndReceive` synchronously and the partner profile expects replies on the **current request's HTTP response**, an anonymous reply is usually compatible. Still, do not manually force `ReplyTo` if the callback/version defaults already handle it properly; inspect the actual wire request first.

### 7.4. `FaultTo` Routes Faults; It Does Not Turn Faults into Success

A non-anonymous `FaultTo` can instruct a partner to send Faults to a different endpoint than normal replies. This complicates the client:

- The callback endpoint must recognize SOAP Faults and verify `RelatesTo`.
- You cannot rely solely on `SoapFaultClientException` from synchronous calls to catch all out-of-band Faults.
- Pending request state and expiration policies must be persisted.
- Never trust a Fault callback solely because it carries the expected MessageID or transaction ID.

Unless genuinely required by contract, **do not expose and set a public `FaultTo`** just to experiment with the feature.

### 7.5. `EndpointReference` May Contain Reference Parameters

Beyond a URI, EPRs in certain versions/profiles can include **reference parameters**. A partner may use them to identify a logical endpoint/resource. When required:

1. Read the partner's exact WSDL/addressing metadata.
2. Use the version-appropriate EPR schema/namespace.
3. Never inject arbitrary reference parameters via unescaped XML strings.
4. Ensure any fields affecting routing/authorization are protected per security policy.

For this lesson, `new EndpointReference(URI)` suffices to understand basic addressing fields. Complex reference parameters require dedicated testing with the partner.

## 8. WS-Addressing 1.0 vs. August 2004: Do Not Mix Namespaces

Spring-WS provides the `AddressingVersion` abstraction with implementations such as `Addressing10` and `Addressing200408`.

| Version | MAPs XML namespace | Notes |
| --- | --- | --- |
| WS-Addressing 1.0 | `http://www.w3.org/2005/08/addressing` | W3C Recommendation, common in modern integrations |
| WS-Addressing August 2004 | `http://schemas.xmlsoap.org/ws/2004/08/addressing` | Older submission version, still found in legacy stacks |

### 8.1. Selecting the Version in the Callback

```java
import java.net.URI;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;
import org.springframework.ws.soap.addressing.version.Addressing200408;

URI action = URI.create("urn:example:orders:v1:GetOrder");

ActionCallback modern =
    new ActionCallback(action, new Addressing10());

ActionCallback legacy =
    new ActionCallback(action, new Addressing200408());
```

**Never apply both `modern` and `legacy` to write addressing headers onto the same request.** Doing so easily creates duplicate `Action`/`To`/`MessageID` blocks across two namespaces and violates the server's WS-Addressing policy.

### 8.2. Different Namespace Means Different QName

```text
{http://www.w3.org/2005/08/addressing}Action
{http://schemas.xmlsoap.org/ws/2004/08/addressing}Action
```

These are **two different QNames**, even though the local name `Action` and the action URI text may be identical. A server supporting only version 1.0 may treat 2004 headers as unsupported extensions or raise a Fault.

Do not simply rename prefix `wsa` to `wsa04` while keeping the same namespace URI: prefixes are purely syntactic. To switch versions, select the **matching `AddressingVersion` and corresponding semantics**.

### 8.3. The Anonymous Address Also Depends on Version

WS-Addressing 1.0 and 2004 use different special URIs for anonymous, faulting, and endpoint concepts. Never copy `http://www.w3.org/2005/08/addressing/anonymous` into a 2004 request without checking the profile.

### 8.4. SOAP 1.1/1.2 Is Independent of WS-Addressing 2004/1.0

These are **two independent version axes**:

| Axis | Controls |
| --- | --- |
| SOAP version | Envelope namespace, media type, Fault XML, processing rules |
| WS-Addressing version | QName namespace and semantics of MAPs/Endpoint References |

For instance, a service may combine SOAP 1.1 + WS-Addressing 1.0. Never infer the WS-Addressing version from the SOAP version; read the WSDL/policy and test against the partner.

## 9. `MessageID`, `RelatesTo`, and Correlation

A request using WS-Addressing may include:

```xml
<wsa:MessageID
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:uuid:550e8400-e29b-41d4-a716-446655440001
</wsa:MessageID>
```

The matching response may contain:

```xml
<wsa:RelatesTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:uuid:550e8400-e29b-41d4-a716-446655440001
</wsa:RelatesTo>
```

The basic meaning: the response **references the request's MessageID**. This underpins message-level correlation, especially when replies/faults return on a separate channel.

### 9.1. Generating `MessageID`: Default and Custom

Per the Spring-WS API, `ActionCallback` provides:

```java
callback.getMessageIdStrategy();
callback.setMessageIdStrategy(customStrategy);
```

`customStrategy` must be a suitable `MessageIdStrategy` declared in the application. By default Spring-WS uses a UUID strategy. Never hardcode a constant `urn:uuid:fixed` for all requests; that breaks correlation uniqueness and can break replay/deduplication mechanisms.

### 9.2. `MessageID` Is Not a Business Idempotency Key

A client retrying `CancelOrderRequest` with a **new MessageID** can still be requesting the same business action. Conversely, resending the exact same MessageID does not guarantee the server will skip a duplicate transaction unless the server implements deduplication.

To prevent duplicate side effects:

- Use the idempotency/transaction ID declared in the business contract (Body or business header).
- Have the server persist and check processing status by that key.
- Have the client query status if a request times out after transmission.
- WS-A `MessageID` can still be logged for message/transport correlation.

### 9.3. Explicitly Verify `RelatesTo` When Required by Contract

Merely calling `new ActionCallback(...)` on the request **does not prove** the response carries a valid `RelatesTo` or that the client checks it. If the integration mandates correlation, write tests and code to:

1. Verify the response contains `wsa:RelatesTo` in the **correct WS-A version namespace**.
2. Verify `RelatesTo` matches the sent request's `MessageID`.
3. Handle missing, mismatched, or duplicate `RelatesTo`.
4. Test responses/Faults arriving at the callback endpoint if out-of-band.
5. Never treat `RelatesTo` as authentication proof: the sender must still be authenticated and messages integrity-protected per policy.

### 9.4. Business Correlation ID Can Coexist with `MessageID`

Example:

```xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:meta="urn:example:meta:v1">
    <wsa:MessageID>urn:uuid:550e8400-e29b-41d4-a716-446655440001</wsa:MessageID>
    <meta:CorrelationId>corr-42</meta:CorrelationId>
</soap:Header>
```

`wsa:MessageID` follows WS-Addressing; `meta:CorrelationId` is an application/tracing header agreed upon by both sides. They do not stay synchronized automatically and must not be swapped without an explicit rule.

## 10. WSDL/XSD and Where `Action` Values Come From in Contract-First Design

In **contract-first** Spring-WS integrations, never invent Action values from Java method names. Obtain them from:

1. Published WSDL and SOAP bindings;
2. WS-Addressing WSDL metadata, policies, or integration profiles;
3. Partner documentation specifying addressing version and `Action`/`To` values;
4. Sample requests confirmed by both parties;
5. Interoperability tests executed against the target environment's endpoint.

### 10.1. XSD Defines Request and Response Elements

Suppose `orders.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="xs:string"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="ord:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="ord:GetOrderResponseType"/>
</xs:schema>
```

This XSD defines the **QNames of SOAP Body elements**, not all WS-Addressing Action URIs. For example:

```text
Body request QName:
  {urn:example:orders:v1}GetOrderRequest

Body response QName:
  {urn:example:orders:v1}GetOrderResponse

WS-Addressing request Action (chosen by contract/profile):
  urn:example:orders:v1:GetOrder

WS-Addressing response Action (chosen by contract/profile):
  urn:example:orders:v1:GetOrderResponse
```

The Action URIs here are **illustrative conventions**, not mandatory derivations from the XSD `localPart`.

### 10.2. WSDL 1.1: `SOAPAction` vs. WS-Addressing Action Metadata

A WSDL 1.1 excerpt with addressing metadata might read:

```xml
<!-- Excerpt: assumes declarations for:
     xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
     xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
     xmlns:wsam="http://www.w3.org/2007/05/addressing/metadata"
     xmlns:tns="urn:example:orders:v1"
     plus imported XSD and matching wsdl:message definitions. -->

<wsdl:portType name="OrdersPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input
            message="tns:GetOrderInput"
            wsam:Action="urn:example:orders:v1:GetOrder"/>
        <wsdl:output
            message="tns:GetOrderOutput"
            wsam:Action="urn:example:orders:v1:GetOrderResponse"/>
    </wsdl:operation>
</wsdl:portType>

<wsdl:binding name="OrdersSoap11Binding"
              type="tns:OrdersPortType">
    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetOrder">
        <soap:operation
            soapAction="urn:example:orders:v1:GetOrder"/>
        <wsdl:input>
            <soap:body use="literal"/>
        </wsdl:input>
        <wsdl:output>
            <soap:body use="literal"/>
        </wsdl:output>
    </wsdl:operation>
</wsdl:binding>
```

This is **not a standalone runnable WSDL**: it omits `wsdl:definitions`, `types`, `messages`, `service/port`, and related binding details. The excerpt highlights the difference between:

- `soap:operation/@soapAction`: SOAP 1.1 HTTP binding action.
- `wsam:Action`: WS-Addressing Action metadata on input/output messages.

Both attributes use the `GetOrder` URI on input in this example, yet **that is a contract choice**, not one property automatically synchronizing the other. Another profile may use different URIs or express action metadata differently.

### 10.3. Having a WSDL Does Not Mean WS-Addressing Is Enabled

`DefaultWsdl11Definition` can generate WSDL 1.1 from XSD in Spring-WS. That **does not automatically guarantee**:

- The WSDL contains WS-Addressing metadata for every operation;
- The server registers a WS-Addressing `EndpointMapping`;
- The client automatically adds `wsa:Action`;
- `ReplyTo`, `FaultTo`, and `RelatesTo` are enforced as required by profile;
- Headers are signed and authenticated per WS-Security.

Configure and test each piece independently. In particular, if clients are generated via JAX-WS `wsimport` or another tool, **generated code and runtime addressing behavior may differ from Spring-WS `WebServiceTemplate`**.

### 10.4. Reply and Fault Actions Matter Too

A profile may specify:

```text
Request Action:
  urn:example:orders:v1:GetOrder

Normal response Action:
  urn:example:orders:v1:GetOrderResponse

Fault Action:
  URI per WS-Addressing default fault or fault contract
```

Clients should not verify only the request `wsa:Action` while ignoring response action/`RelatesTo` if required by profile. However, **`ActionCallback` on the request does not turn `WebServiceTemplate` into a full response-addressing-policy validator**.

## 11. Creating `WebServiceTemplate` and JAXB Client for the Example

A Spring configuration using `Jaxb2Marshaller`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class OrdersSoapClientConfiguration {

    @Bean
    public Jaxb2Marshaller ordersJaxbMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.orders.jaxb");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersJaxbMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersJaxbMarshaller);
        template.setUnmarshaller(ordersJaxbMarshaller);
        template.setDefaultUri(
            "https://partner.example.org/ws/orders"
        );
        return template;
    }
}
```

`org.example.orders.jaxb` and the URL are examples. The application needs:

- Spring-WS/OXM and JAXB runtime matching the Spring/Java versions.
- JAXB models generated from the exact XSD/WSDL contract; modern projects may use `jakarta.xml.bind`, while older stacks may use `javax.xml.bind`.
- A SOAP message factory matching the SOAP version.
- An HTTP sender with appropriate TLS/mTLS, timeouts, and authentication.
- WS-Security/`ClientInterceptor` beans when required by policy.

**`ActionCallback` does not replace any of this configuration.** It acts on the SOAP message only when the callback runs.

### 11.1. Why Use `ObjectFactory`/`JAXBElement`?

Suppose XJC generates `GetOrderRequestType` from a named complex type and global element `GetOrderRequest`. The named type class may lack `@XmlRootElement`. You need:

```java
GetOrderRequestType value = new GetOrderRequestType();
value.setOrderId("ORD-100");

JAXBElement<GetOrderRequestType> requestRoot =
    new ObjectFactory().createGetOrderRequest(value);
```

`requestRoot` carries the **global element's QName**, keeping the SOAP Body faithful to the contract. `ActionCallback` cannot “fix” a wrong JAXB root: WS-A headers and the XML Body are separate parts.

### 11.2. Inspecting the JAXB Response

The return value of `marshalSendAndReceive` may be a `JAXBElement<GetOrderResponseType>` or a class directly annotated with `@XmlRootElement`, depending on the generator. Never cast blindly:

```java
Object response = template.marshalSendAndReceive(
    requestRoot, addressingCallback
);

if (response instanceof JAXBElement<?> wrapped) {
    if (!new QName(
            "urn:example:orders:v1",
            "GetOrderResponse"
        ).equals(wrapped.getName())) {
        throw new IllegalStateException(
            "Unexpected SOAP response root QName"
        );
    }
}
```

This is a **code fragment** requiring `template`, `requestRoot`, `addressingCallback`, and imports for `QName`/`JAXBElement`. When the client receives a SOAP Fault, fault resolvers normally run before JAXB response unmarshalling; an unexpected response QName can raise a mapping error rather than a SOAP Fault.

## 12. Combining `ActionCallback`, `SoapActionCallback`, and Business SOAP Headers

A practical integration case: a partner requires **all three**—WS-Addressing headers, transport `SOAPAction`, and an application-defined `meta:CorrelationId` header.

Since `marshalSendAndReceive(...)` accepts only one `WebServiceMessageCallback`, you can **compose all steps into a single callback** rather than searching for a three-callback overload.

### 12.1. XSD for the Business Header

Example `meta.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:meta="urn:example:meta:v1"
    targetNamespace="urn:example:meta:v1"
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

XJC can generate `org.example.meta.jaxb.ObjectFactory.createCorrelationId(String)` or a matching factory/root binding. Never marshal a raw `String` without a defined root QName.

### 12.2. A Composed Callback

```java
import java.net.URI;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class OrdersMessageCallbacks {

    private static final String ACTION =
        "urn:example:orders:v1:GetOrder";

    private final Jaxb2Marshaller metadataMarshaller;
    private final org.example.meta.jaxb.ObjectFactory metaFactory =
        new org.example.meta.jaxb.ObjectFactory();

    public OrdersMessageCallbacks(
            Jaxb2Marshaller metadataMarshaller) {
        this.metadataMarshaller = metadataMarshaller;
    }

    public WebServiceMessageCallback getOrder(
            String correlationId) {

        if (correlationId == null ||
                !correlationId.matches("[A-Za-z0-9._:-]{1,64}")) {
            throw new IllegalArgumentException(
                "Invalid correlation ID"
            );
        }

        ActionCallback addressing =
            new ActionCallback(URI.create(ACTION));

        SoapActionCallback bindingAction =
            new SoapActionCallback(ACTION);

        return (WebServiceMessage message) -> {
            if (!(message instanceof SoapMessage soap)) {
                throw new IllegalStateException(
                    "Expected a SOAP message"
                );
            }

            // 1. WS-Addressing Action/To/MessageID...
            addressing.doWithMessage(message);

            // 2. SOAPAction at the SOAP/HTTP binding.
            bindingAction.doWithMessage(message);

            // 3. Add business header with the global element QName.
            metadataMarshaller.marshal(
                metaFactory.createCorrelationId(correlationId),
                soap.getSoapHeader().getResult()
            );
        };
    }
}
```

This illustrates **client-side composition**; in production, register `metadataMarshaller` with the JAXB classes generated from `meta.xsd`. In another generator/version, the factory method might take a different type or produce a different root class; adapt to your generated API.

**Points to ensure:**

1. Both `ActionCallback` and `SoapActionCallback` take Action URIs from the **contract**. Here they match, while another profile might require two different URIs.
2. Each request should run addressing setup **once**. Never call a second callback that also writes `wsa:Action`/`To`, causing duplicates.
3. `CorrelationId` is validated before marshalling. Wire-level JAXB/XSD validation is still needed when mandated by contract.
4. Callbacks execute before transport send; they do **not** configure HTTP auth, TLS/mTLS, or WS-Security in place of dedicated components.
5. If the SOAP message is signed, order processing so **all protected headers are created before signing**, avoiding edits to signed regions after WS-Security processing.

### 12.3. Sending with the Composed Callback

```java
WebServiceMessageCallback callback =
    ordersMessageCallbacks.getOrder("corr-42");

Object response = webServiceTemplate.marshalSendAndReceive(
    "https://partner.example.org/ws/orders",
    requestRoot,
    callback
);
```

`ordersMessageCallbacks`, `webServiceTemplate`, and `requestRoot` are pre-configured application objects. `marshalSendAndReceive` uses the SOAP callback to customize the **current outbound message**, not as an asynchronous callback for receiving `ReplyTo`.

### 12.4. Common Composition Pitfalls

| Mistake | Problem |
| --- | --- |
| Calling two `ActionCallback` instances on one message | Can duplicate WS-Addressing MAPs and `MessageID` |
| Adding headers after XML signature creation | Breaks integrity and violates signed-parts policy |
| Using only `SoapActionCallback` | Does not guarantee `wsa:Action` |
| Using only `ActionCallback` | Does not guarantee HTTP `SOAPAction` satisfies binding |
| Building `meta:CorrelationId` via unescaped XML string concatenation | Risk of XML injection / malformed XML |
| Marshalling meta header without its namespace in JAXB context | Conversion error before sending |
| Sharing one fixed `MessageID` across all calls | Breaks correlation uniqueness and risks replay/dedup conflicts |
| Manually adding `wsa:ReplyTo` alongside `ActionCallback.setReplyTo` | Can emit duplicate header blocks |

## 13. Why Not Hand-Write All WS-Addressing XML When `ActionCallback` Exists?

Manually concatenating:

```java
String xml = "<wsa:Action>" + userAction + "</wsa:Action>";
```

carries many hazards:

- Missing `wsa` namespace declaration or wrong version.
- Unescaped XML values.
- Missing `MessageID`, `To`, or default EPR semantics.
- Wrong `mustUnderstand` attribute or SOAP namespace.
- Duplicate headers if an interceptor also adds WS-A.
- No support for reference parameters or complex profiles.

Use `ActionCallback` to emit **standard library-supported MAPs**, then verify with tests. When adding non-WS-A business headers, use JAXB or `SoapHeader` APIs rather than patching the framework's WS-A strings.

### 13.1. When Lower-Level XML Is Still Necessary

Some partners define custom SOAP Header extensions or policies not directly covered by `ActionCallback`. In that case:

1. Define an XSD/WSDL or profile for the extension.
2. Use safe namespace-aware/JAXB/DOM/StAX APIs.
3. Do not mutate MAPs created by the callback without explicit reason and tests.
4. Test XML canonicalization/signatures and WS-Security interoperability.
5. Never let externally supplied header values drive arbitrary network destinations.

### 13.2. Guarding Against Duplicate Headers

A SOAP message can accidentally end up with two `{http://www.w3.org/2005/08/addressing}Action` blocks if manual code adds one and `ActionCallback` adds another. Partners may return `InvalidAddressingHeader` or fail processing. When debugging, check **cardinality per QName**, not just “at least one Action exists.”

## 14. WS-Addressing and SOAP Server Routing Are Not a Single Automatic Step

On the server side, Spring-WS provides WS-Addressing `EndpointMapping` implementations when configured. On the client side, `ActionCallback` generates addressing metadata, yet **cannot force every server** to route by `wsa:Action`.

Example:

```text
Request:
  Body root = {urn:example:orders:v1}GetOrderRequest
  wsa:Action = urn:example:orders:v1:CancelOrder
  SOAPAction = urn:example:orders:v1:GetOrder
```

A server might:

- Select the endpoint by **Body root QName**;
- Select the endpoint by **WS-Addressing Action**;
- Select the endpoint by **SOAPAction**;
- Or enforce a policy requiring **all signals to agree**.

Behavior depends on server mappings, precedence, and validation. **Merely putting `@PayloadRoot` and an action annotation together does not necessarily create an automatic logical AND.** Never let a client-asserted Action URI replace business authorization.

### 14.1. Invariant Table to Agree Upon with Partners

| Body root QName | WS-A Action | SOAPAction | Example policy |
| --- | --- | --- | --- |
| `GetOrderRequest` v1 | `GetOrder` | `GetOrder` | Accept after authentication/validation |
| `CancelOrderRequest` v1 | `CancelOrder` | `CancelOrder` | Accept after authentication/validation |
| `GetOrderRequest` v1 | `CancelOrder` | `GetOrder` | Reject mismatch |
| `GetOrderRequest` v1 | Missing | `GetOrder` | Reject if WS-A is mandatory |
| Unknown QName | `GetOrder` | `GetOrder` | Reject non-contractual payload |

`GetOrder`/`CancelOrder` in the table are abbreviations of the sample action URIs; real configurations must compare the **full URI values**, not just suffixes.

### 14.2. Rejection Due to Action Mismatch Is Not a Transport Failure

If the server returns a SOAP Fault such as `InvalidAddressingHeader` or an application fault citing action mismatch, check `wsa:Action`, addressing namespace, `To`, WSDL/policy, and Body QName. Never tweak DNS, TLS truststores, or timeouts to fix a wrong Action URI.

## 15. Synchronous vs. Asynchronous: Limits of `marshalSendAndReceive`

### 15.1. Standard Synchronous Case

```mermaid
sequenceDiagram
    participant C as Spring-WS Client
    participant S as SOAP Server
    C->>S: HTTP POST + wsa:Action/MessageID/ReplyTo anonymous
    S-->>C: HTTP response + SOAP response or Fault
    Note over C: WebServiceTemplate reads response on current connection
```

When `ReplyTo` is omitted or set to anonymous per profile, the response normally arrives on the HTTP response tied to the request. `WebServiceTemplate.marshalSendAndReceive` fits this call model.

### 15.2. Out-of-Band Reply Case

```mermaid
sequenceDiagram
    participant C as Spring-WS Client (sender)
    participant S as SOAP Server
    participant R as Client SOAP Callback Endpoint
    C->>S: SOAP request with ReplyTo=https://client/callback
    S-->>C: HTTP acknowledgement/transport response per profile
    S->>R: Separate SOAP response + RelatesTo
    R-->>S: Transport acknowledgement
    Note over C,R: System needs a state store to correlate the two exchanges
```

Implementing out-of-band replies requires, beyond `ActionCallback`:

1. Defining the message exchange pattern and response Action per WSDL/policy.
2. Running an endpoint capable of receiving SOAP replies/Faults at `ReplyTo`/`FaultTo`.
3. Authenticating the sender and verifying WS-Security signatures/trust and TLS.
4. Using `MessageID`/`RelatesTo` to correlate requests with callbacks.
5. Storing pending/expired/duplicate state plus retry/deduplication mechanisms.
6. Monitoring timeouts/backpressure and managing business transaction state.

**`ActionCallback.setReplyTo(...)` does not build any of the steps above.** Setting a non-anonymous `ReplyTo` in a client that only waits synchronously will cause the integration to misbehave.

## 16. WS-Security, TLS, and Risks When Adding Addressing Headers

WS-Addressing solves **message identification and addressing**; by itself it is **neither authentication nor authorization**. An unauthenticated caller can still send XML looking like:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:CancelOrder
</wsa:Action>
```

Valid QNames and Action URIs show only what the caller **claims**, not that the caller is authorized to cancel orders.

### 16.1. Security Layering

| Layer | What it protects | Does WS-A do this automatically? |
| --- | --- | --- |
| TLS/HTTPS | Confidentiality and integrity of the connection to the server via trust/hostname | No |
| mTLS | Transport-level client certificate authentication | No |
| HTTP authentication | Identity at HTTP/gateway | No |
| WS-Security Signature | Integrity/authenticity of signed XML parts per policy | No |
| WS-Security Timestamp | Freshness per time/replay policy | No |
| Business authorization | Is the caller allowed to perform the operation on the resource? | No |
| WS-Addressing | Addressing, action, inter-message correlation | Yes, within MAP scope |

If security policy requires protecting WS-A `Action`/`To`/`MessageID`, configure XML Signature to **cover those exact header elements**. Never assume signing the SOAP Body also protects all SOAP Headers or HTTP `SOAPAction`.

### 16.2. Callback Ordering and WS-Security Signing

A sound outbound processing order:

```text
JAXB marshal SOAP Body
    -> Populate WS-Addressing MAPs
    -> Add business headers
    -> Finish any required XML transforms
    -> WS-Security signing/encryption per policy
    -> Send SOAP/HTTP(S)
```

This is a **logical processing goal**, not a guaranteed default order across all `ClientInterceptor` beans. Test the final serialized SOAP message; if code alters `wsa:To` or `wsa:Action` **after signing**, the signature will break.

On the inbound path, verify signatures/trust/timestamps per policy **before trusting** addressing fields for business authorization or callback dispatch.

### 16.3. `ReplyTo`/`FaultTo` Can Cause Server-Side Request Forgery

If a SOAP server blindly trusts `wsa:ReplyTo`/`FaultTo` from external clients and sends outbound HTTP requests to that address, an attacker can steer connections toward internal networks or unauthorized endpoints.

Therefore both client and server should:

- Use only **approved/allowlisted** callback addresses.
- Authenticate and establish trust for both request senders and callback receivers.
- Block loopback, link-local, metadata endpoints, and disallowed internal ranges in outbound policy.
- Restrict schemes, hostnames, ports, DNS rebinding, and redirects.
- Verify signatures/security policies on routing-sensitive headers.
- Enforce quotas/rate limiting, timeouts, and safe logging.

Never let a raw `ReplyTo` string from user input dictate the organization's outbound network destinations.

### 16.4. `MessageID` Does Not Prove a Request Was Not Replayed

A UUID `MessageID` helps correlation, whereas replay protection requires server-side state, timestamps, signatures, nonces, and duplicate policies. Comparing UUIDs without a trusted source and expiration window still permits replay.

A business `idempotencyKey` also requires verifying the key owner and transaction content—not blindly trusting matching strings.

### 16.5. Header Marked `mustUnderstand` When Server Lacks Support

If a server does not understand or configure WS-Addressing yet receives `wsa:Action soap:mustUnderstand="1"` targeted at it, a SOAP `MustUnderstand` Fault is the protocol-compliant response.

Do not remove `mustUnderstand` arbitrarily before reading the profile: the server may actually rely on addressing to route operations. Verify server mapping/WS-A policy and compatible versions.

## 17. Testing the Client with `MockWebServiceServer`

`MockWebServiceServer` in `org.springframework.ws.test.client` simulates the receiving side for `WebServiceTemplate`, letting you inspect the **actual generated SOAP request** without opening an HTTP socket to a partner.

Key goals for this lesson's tests:

- Request payload root QName matches XSD.
- `wsa:Action` exists in the exact WS-Addressing version namespace.
- `wsa:Action` holds the contractual URI value.
- `wsa:To` matches the expected logical or connection URI.
- `wsa:MessageID` appears once and is not accidentally fixed.
- `wsa:ReplyTo`/`FaultTo` presence/absence matches the profile.
- HTTP `SOAPAction` is set independently when required by binding.
- Business callback `meta:CorrelationId` does not overwrite MAPs.

### 17.1. Using `soapHeader(QName)` and a Custom Matcher for WS-A Values

JUnit 5 example using a configured `WebServiceTemplate` and the `GetOrder` helper from Section 4:

```java
import java.util.Iterator;
import javax.xml.namespace.QName;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import org.junit.jupiter.api.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Node;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.ws.test.client.RequestMatcher;
import org.springframework.xml.transform.StringSource;

import static org.springframework.ws.test.client.RequestMatchers.*;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import static org.junit.jupiter.api.Assertions.*;

class WsAddressingClientTest {

    private static final String URL =
        "https://partner.example.org/ws/orders";

    private static final String ACTION =
        "urn:example:orders:v1:GetOrder";

    @Test
    void sendsWsAddressingActionToAndMessageId() {
        WebServiceTemplate template =
            TestSoapClientFactory.createTemplate(URL);

        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource response = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        server.expect(connectionTo(URL))
              .andExpect(payload(request))
              .andExpect(soapHeader(new QName(
                  "http://www.w3.org/2005/08/addressing",
                  "Action"
              )))
              .andExpect(addressingHeaders(ACTION, URL))
              .andRespond(withPayload(response));

        OrdersSoapGateway gateway = new OrdersSoapGateway(template);
        Object result = gateway.getOrder("ORD-100");

        assertNotNull(result);
        server.verify();
    }

    private static RequestMatcher addressingHeaders(
            String expectedAction, String expectedTo) {

        return (uri, message) -> {
            SoapMessage soap = assertInstanceOf(
                SoapMessage.class, message
            );

            String ns = "http://www.w3.org/2005/08/addressing";
            QName actionName = new QName(ns, "Action");
            QName toName = new QName(ns, "To");
            QName idName = new QName(ns, "MessageID");

            int actions = 0;
            int destinations = 0;
            int messageIds = 0;

            Iterator<SoapHeaderElement> it =
                soap.getSoapHeader().examineAllHeaderElements();

            while (it.hasNext()) {
                SoapHeaderElement block = it.next();
                if (actionName.equals(block.getName())) {
                    actions++;
                    assertEquals(expectedAction, textOf(block));
                } else if (toName.equals(block.getName())) {
                    destinations++;
                    assertEquals(expectedTo, textOf(block));
                } else if (idName.equals(block.getName())) {
                    messageIds++;
                    assertFalse(textOf(block).isBlank());
                }
            }

            assertEquals(1, actions, "Expected one WS-A Action");
            assertEquals(1, destinations, "Expected one WS-A To");
            assertEquals(1, messageIds, "Expected one WS-A MessageID");
        };
    }

    private static String textOf(SoapHeaderElement element) {
        try {
            DOMResult result = new DOMResult();
            TransformerFactory.newInstance()
                .newTransformer()
                .transform(element.getSource(), result);

            Node node = result.getNode();
            if (node instanceof Document document) {
                node = document.getDocumentElement();
            }
            return node.getTextContent().trim();
        } catch (Exception ex) {
            throw new AssertionError(
                "Cannot inspect SOAP header element", ex
            );
        }
    }
}
```

**Prerequisites to run the test:** requires `spring-ws-test`, JUnit, the right Jakarta/legacy JAXB stack version, generated classes, and a project-defined `TestSoapClientFactory`. The example assumes `TestSoapClientFactory.createTemplate(URL)` returns a template with a SOAP 1.1 message factory, JAXB marshaller/unmarshaller, and right URL; `OrdersSoapGateway` is the class from Section 4.

`MockWebServiceServer` **does not use real HTTP/TLS**, so the test validates message structure and callbacks, not certificates, proxies, or DNS.

**Important:** Spring-WS's `RequestMatchers.xpath(...)` evaluates against the **payload source**, not the entire SOAP Envelope. Thus an XPath like `/env:Envelope/env:Header/wsa:Action` passed directly to that matcher will **not** inspect headers as intended. The example uses `soapHeader(QName)` plus a custom `RequestMatcher` iterating `SoapHeaderElement`; if you want XPath on headers, run a namespace-aware parser over the **full Envelope** inside a custom matcher rather than the payload matcher.

`textOf(...)` here decodes simple WS-A header blocks **generated by the test client itself**; in production code parsing untrusted XML, harden transformers/parsers against XXE/external entity access and enforce resource limits.

### 17.2. Checking `SOAPAction` Separately

Because HTTP `SOAPAction` and WS-A Action are distinct, add a custom `RequestMatcher`:

```java
import org.springframework.ws.soap.SoapMessage;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

server.expect((uri, message) -> {
    SoapMessage soap = assertInstanceOf(
        SoapMessage.class, message
    );
    assertEquals(
        "urn:example:orders:v1:GetOrder",
        soap.getSoapAction()
    );
}).andRespond(withPayload(response));
```

This is a **matcher snippet for a separate test** where `server` and `response` are declared. To test the composed callback, invoke `OrdersMessageCallbacks.getOrder(...)` or the client method using it—**do not reuse `OrdersSoapGateway` with only `ActionCallback` from Section 4 and expect `SOAPAction` to be set automatically**.

Depending on SOAP version/message implementation, `SOAPAction` representation (such as HTTP quoting) may be normalized. Verify both the API return value and the wire header in integration tests when strict matching is required.

### 17.3. Checking the 2004 Version Namespace

If the client uses `new Addressing200408()`, switch the QName namespace in the custom matcher:

```java
String wsA2004 = "http://schemas.xmlsoap.org/ws/2004/08/addressing";
QName action2004 = new QName(wsA2004, "Action");
QName messageId2004 = new QName(wsA2004, "MessageID");
```

Then verify `Action` and `MessageID` use the 2004 namespace. A negative test can assert `{http://www.w3.org/2005/08/addressing}Action` is **absent** in the legacy request. If writing XPath across the full Envelope, use a **custom matcher inspecting the complete SOAP XML**, not payload-only `RequestMatchers.xpath`.

### 17.4. Never Assert `MessageID` Against a Hardcoded UUID

Without a custom `MessageIdStrategy`, `MessageID` is generated dynamically. Assert:

- Exactly one `wsa:MessageID` exists with the version QName.
- The value is a valid URI per profile.
- Two separate invocations produce distinct identifiers under normal conditions.

Do not write:

```java
// Anti-pattern: UUID generated by callback changes on every call.
assertEquals("urn:uuid:550e8400-e29b-41d4-a716-446655440000",
             actualMessageId);
```

If you need a deterministic value to test `RelatesTo`, use a **test-only `MessageIdStrategy`** or capture the request `MessageID` and construct the response dynamically; never ship a constant-ID strategy to production.

### 17.5. Assert No Duplicate Action

An XPath:

```xpath
count(/env:Envelope/env:Header/wsa:Action)
```

must evaluate to **1** when the profile expects a single `wsa:Action`. When combining multiple callbacks/interceptors, cardinality checks are just as important as checking “Action is present.”

### 17.6. Testing `ReplyTo` and `FaultTo`

When configuring a non-anonymous EPR on the client, verify the structure:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        https://client.example.org/soap/order-replies
    </wsa:Address>
</wsa:ReplyTo>
```

In tests, run XPath `/env:Envelope/env:Header/wsa:ReplyTo/wsa:Address` over the **full SOAP Envelope** in a custom matcher, or inspect `SoapHeaderElement` and unmarshal the EPR per schema. Do the same for `FaultTo`. For EPRs with reference parameters, verify namespaces and contents per profile.

### 17.7. Testing Response `RelatesTo`

A thorough correlation test:

1. Capture the request `MessageID` created by the callback.
2. Have the mock response return `wsa:RelatesTo` with that value.
3. Verify client code enforces correlation if required by contract.
4. Send responses with wrong, missing, or duplicate `RelatesTo` and assert failure/flagging behavior.

**`ActionCallback` alone does not guarantee steps 3–4.** When building a client adapter, you may need a custom `ClientInterceptor`, response extractor, or dedicated async handler.

## 18. HTTP/SOAP Integration Testing with Partners

A `MockWebServiceServer` test can pass while the live environment still fails. Cover these cases:

| Case | Input | What is verified |
| --- | --- | --- |
| T01 | SOAP 1.1 + WS-A 1.0 + valid Action | Server accepts and routes properly |
| T02 | Valid HTTP `SOAPAction`, missing `wsa:Action` | Server accepts or reports missing header per profile |
| T03 | Wrong `wsa:Action` with valid Body | Does not invoke wrong operation |
| T04 | `wsa:To` violates endpoint policy | Clear destination mismatch Fault/behavior |
| T05 | WS-A 2004 header to 1.0-only service | Version mismatch detected |
| T06 | Two duplicate `wsa:Action` headers | Ambiguous mapping rejected |
| T07 | Anonymous `ReplyTo` | Response returns over HTTP per MEP |
| T08 | Non-anonymous `ReplyTo` | Callback endpoint receives, authenticates, correlates |
| T09 | Non-anonymous `FaultTo` | Fault reaches expected endpoint per contract without loss |
| T10 | Wrong response `RelatesTo` | Client/callback consumer detects mismatch |
| T11 | HTTP 401/403 before SOAP | Not misattributed to WS-A |
| T12 | Bad TLS/mTLS certificate | Fails at transport; no SOAP Fault required |
| T13 | Missing/invalid WS-Security signature on WS-A headers | Security policy detects and rejects |
| T14 | Proxy rewrites host/path | `To` chosen properly as logical vs. transport URI |
| T15 | SOAP 1.2 with WS-A 1.0 | Correct message factory, Content-Type, and Fault handling |
| T16 | Timeout after `CancelOrder` request | Does not blindly retry side effect without idempotency |

### 18.1. Sending SOAP 1.1 with `curl` to Inspect Headers

Save `get-order-with-addressing.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action soap:mustUnderstand="1">
            urn:example:orders:v1:GetOrder
        </wsa:Action>
        <wsa:To soap:mustUnderstand="1">
            http://localhost:8080/ws
        </wsa:To>
        <wsa:MessageID>
            urn:uuid:550e8400-e29b-41d4-a716-446655440001
        </wsa:MessageID>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send to a **sandbox/local server with WS-Addressing support enabled**:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order-with-addressing.xml
```

`localhost:8080` is an example, not a pre-running service. The command uses Bash syntax; in Windows PowerShell use `curl.exe` and adjust quoting/line continuation.

**Never use XML with a static `MessageID` to test production replay/deduplication.** This XML illustrates structure only; real messages should use fresh identifiers and comply with security policies.

### 18.2. Comparing the Spring-WS Client Against `curl`

`curl` reveals HTTP status/body and confirms the server handles a **manual message**. However, `ActionCallback` in Java may emit different header ordering, prefixes, or default EPRs. To inspect the real client:

1. Use a sandbox test logger/wire tap with **redaction**.
2. Compare QNames, values, versions, cardinality, and `Content-Type`.
3. Do not require prefixes or attribute ordering to match the sample XML file.
4. Verify Action URI and `To` come from the same contract.
5. Verify callbacks and actual server-side routing.

### 18.3. SOAP 1.2 Requires Its Own Request Format

When testing SOAP 1.2, update:

```text
Envelope namespace:
    http://www.w3.org/2003/05/soap-envelope

HTTP Content-Type:
    application/soap+xml; charset=utf-8
```

and handle actions per SOAP 1.2 binding/profile. Never change only `Content-Type` on SOAP 1.1 XML and treat it as a valid SOAP 1.2 test.

### 18.4. Public WSDL vs. Public TLS URL

If a WSDL publishes an internal HTTP `soap:address` instead of the public HTTPS endpoint, default `ActionCallback` may set `To` unexpectedly or `WebServiceTemplate` may connect to the wrong URL. Check:

- The public WSDL the partner actually downloads;
- `soap:address`/transport URI used for sending;
- Logical `wsa:To` mandated by the profile;
- TLS certificate SAN/hostname and trust;
- Reverse proxy rewrite/forwarded headers;
- Server WS-Addressing endpoint mapping.

**Do not edit XSD namespaces** to fix a wrong transport hostname or `wsa:To`; those belong to different layers.

## 19. Troubleshooting `ActionCallback` Issues

### 19.1. Common Scenarios Table

| Symptom | Likely cause | What to inspect |
| --- | --- | --- |
| Server reports missing `wsa:Action` | Client used only `SoapActionCallback` | Add `ActionCallback`; inspect SOAP Header QName |
| Server reports unsupported action | Wrong Action URI for profile/operation | Compare WSDL metadata and partner contract |
| `wsa:Action` present, wrong QName namespace | Selected WS-A 2004 instead of 1.0 or vice versa | Verify actual `AddressingVersion` |
| Server reports invalid addressing header | Duplicate MAPs, wrong `To`/Action/EPR or profile | Inspect all Headers, cardinality, QNames |
| HTTP `SOAPAction` right, server misroutes | Server routes by WS-A or Body root | Test mappings and Action/Body invariant |
| WS-A Action right, HTTP `SOAPAction` wrong | Configured only `ActionCallback` | Add `SoapActionCallback`/binding if required |
| `wsa:To` is gateway URL, server wants logical URI | Default callback took connection URI | Pass explicit `To` to constructor per contract |
| `To` differs from transport URI causing connection error? | Confusing the two address layers | DNS/TLS depend on transport URL, not directly `To` |
| `MessageID` missing | Callback did not run or message is not SOAP | Check overload, message factory, callback path |
| Two `MessageID` headers on one request | Two callbacks or manual code adding same field | Keep a single owner for WS-A headers |
| Response `RelatesTo` mismatches | Broken server/profile/client correlation | Capture request MessageID; inspect response |
| Non-anonymous `ReplyTo`, client hangs | Missing async callback endpoint/workflow | Build callback receiver, correlation, and ACK |
| Server fails sending Fault to URL | Wrong `FaultTo` or network/security block | Check approved callback endpoint, TLS/trust/routing |
| SOAP `MustUnderstand` Fault | Node lacks support for mandatory MAPs | WS-A config, header role/namespace/version |
| SOAP `VersionMismatch` Fault | SOAP 1.1/1.2 mismatch | Message factory, Envelope namespace, Content-Type |
| JAXB unexpected element | Wrong Body root QName/schema | Check `ObjectFactory`/`JAXBElement`, XSD |
| TLS handshake failure | Bad certificate/truststore/SNI/mTLS | Fix TLS, do not alter `wsa:Action` |
| HTTP 404 | Wrong transport URL/servlet mapping | Check public WSDL `soap:address` |
| HTTP 502/504 | Gateway/upstream unavailable | Proxy logs, sender timeouts, retry budget |
| `InvalidAddressingHeader` Fault after adding business header | Duplicate, namespace, or header processing conflict | Test composed callback and wire-level XML |
| Invalid WS-Security signature | Header altered post-signing or bad coverage | Check interceptor order / signed parts |
| User supplies arbitrary `ReplyTo` | SSRF/open relay risk if server trusts blindly | Destination allowlist, authn/authz, outbound policy |
| Logs have request ID but no `MessageID` | Conflated business correlation and WS-A | Keep two distinct IDs; correlate per contract |
| Mock tests pass, production fails | Mocks skip DNS/TLS/proxy and real server mapping | HTTP/TLS integration + partner interop tests |

### 19.2. Layer-by-Layer Fault Isolation

A sound investigation order:

```text
1. Is there an HTTP/TLS connection to the right URI?
       no -> DNS/TLS/proxy/HTTP sender
       yes
2. Are SOAP version and Envelope namespace right?
       no -> message factory/binding
       yes
3. Does SOAP Header have WS-A Action with right QName/value/version?
       no -> ActionCallback/version/contract
       yes
4. Are To/MessageID/ReplyTo/FaultTo compliant with profile/cardinality?
       no -> callback composition/EPR policy
       yes
5. Are Body payload QName and schema valid?
       no -> JAXB/XSD
       yes
6. Is there a SOAP Fault? What are its fault code/detail?
       yes -> classify protocol/security/business
       no
7. Are JAXB response + RelatesTo + transaction state valid?
       no -> response mapping/correlation/outcome
```

Do not try to fix every error in `ActionCallback`; many issues originate entirely in HTTP/TLS, JAXB, or partner business logic.

### 19.3. Distinguishing Four Easily Confused URIs

Suppose an application has:

```text
Transport URI:
  https://gateway.partner.example.org/soap/orders

WS-A To:
  urn:partner:orders:service:v1

WS-A Action:
  urn:example:orders:v1:GetOrder

SOAPAction:
  urn:example:orders:v1:GetOrder
```

Only WS-A Action and HTTP `SOAPAction` **happen to match** in this sample contract. `To` specifies the logical destination, while transport URI determines where the client connects. Comparing the wrong pair can trigger false “invalid action” complaints or misdirected config changes.

### 19.4. Safe Correlation Logging

Sample metadata log format:

```text
requestId=req-42
operation=GetOrder
wsAddressingVersion=1.0
wsaAction=urn:example:orders:v1:GetOrder
wsaTo=urn:partner:orders:service:v1
wsaMessageId=urn:uuid:550e8400-e29b-41d4-a716-446655440001
endpointAlias=partner-orders
outcome=SOAP_RESPONSE
durationMs=85
```

This is an application-designed illustrative format, not automatic Spring-WS output. Avoid logging raw SOAP Headers containing `wsse:Security`, bearer tokens, passwords, signatures, personal data, or private keys.

`MessageID` has very high cardinality; never turn per-request IDs into metric labels. For logs, validate/truncate partner-supplied values before writing.

## 20. Practice Exercises with Answers

### Exercise 1. How Does `SOAPAction` Differ from WS-Addressing Action?

A client called:

```java
new SoapActionCallback("urn:example:orders:v1:GetOrder");
```

Yet the server reports missing WS-Addressing `Action`.

**Answer:** `SoapActionCallback` sets the action at the SOAP/HTTP binding; it does not emit `wsa:Action` in the SOAP Header. Use `org.springframework.ws.soap.addressing.client.ActionCallback` and verify header namespace/version per contract.

### Exercise 2. Which Callback Has a Similar Name?

The task requires importing the class that adds `wsa:Action`.

**Answer:** Import `org.springframework.ws.soap.addressing.client.ActionCallback`, **not** `org.springframework.ws.soap.client.core.SoapActionCallback`.

### Exercise 3. Which Version Does the Default Constructor Pick?

```java
new ActionCallback(
    URI.create("urn:example:orders:v1:GetOrder")
);
```

**Answer:** In the standard Spring-WS API, this constructor uses `Addressing10` (WS-Addressing 1.0) and sets `To` from the connection URI unless overridden. Verify the actual wire message in your version.

### Exercise 4. Does Changing the Prefix Invalidate the Action?

XML A:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</wsa:Action>
```

XML B:

```xml
<x:Action
    xmlns:x="http://www.w3.org/2005/08/addressing">
    urn:example:orders:v1:GetOrder
</x:Action>
```

**Answer:** No. Both share the exact QName `{http://www.w3.org/2005/08/addressing}Action` and value. Prefixes are XML syntax, not contractual identity.

### Exercise 5. Two Different Action Namespaces

A client sends:

```xml
<wsa:Action
    xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing">
    urn:example:orders:v1:GetOrder
</wsa:Action>
```

The server requires WS-Addressing 1.0.

**Answer:** The header QName belongs to the **2004 version**, not `http://www.w3.org/2005/08/addressing`. Configure `Addressing10` per contract rather than renaming prefixes or relying on local names.

### Exercise 6. Must `To` Always Be an HTTP URI?

A partner requires `wsa:To=urn:partner:orders:service:v1`, while the client connects to an HTTPS gateway.

**Answer:** `To` is the logical address per WS-Addressing contract and can differ from the transport URI if permitted by profile. Use `ActionCallback(action, version, logicalTo)` and keep the real transport URL in `marshalSendAndReceive(transportUri, ...)`. Check partner profile rather than guessing.

### Exercise 7. Can Changing `wsa:To` Alone Fix a TLS Handshake Failure?

**Answer:** No. TLS checks the host/certificate of the **transport connection**, not `To`. Inspect CA/truststore, hostname/SAN, SNI, mTLS, and the real endpoint URI.

### Exercise 8. Is a WS-A `MessageID` Created Automatically?

A client uses the default `ActionCallback`.

**Answer:** The API includes a default UUID-based `MessageIdStrategy` to generate `MessageID`. Tests should verify the block exists with the right QName and differs across calls—never hardcode a UUID. It is not a business idempotency key.

### Exercise 9. Reusing One `MessageID` for Every Transaction

A developer writes a custom strategy always returning `urn:uuid:fixed`.

**Answer:** Violates correlation requirements and causes message identity collisions / replay confusion. Use a separate business key for idempotency; never emit a constant `MessageID` across production requests.

### Exercise 10. Non-Anonymous `ReplyTo`

A client sets:

```java
callback.setReplyTo(new EndpointReference(
    URI.create("https://client.example.org/soap/replies")
));
```

and expects `marshalSendAndReceive` to receive the response at that URL automatically.

**Answer:** `setReplyTo` only writes addressing metadata. You need a **real SOAP callback receiver**, authentication, correlation, state storage, and async exchange rules. Synchronous `marshalSendAndReceive` does not start a listener at `ReplyTo`.

### Exercise 11. Does `FaultTo` Mean Every Fault Becomes `SoapFaultClientException` at the Caller?

**Answer:** No. Faults may be dispatched out-of-band to another EPR per profile. They must then be handled at the callback receiver and correlation store; a synchronous caller may receive only a transport acknowledgement or time out depending on the MEP.

### Exercise 12. `MessageID` and `RelatesTo`

Request has:

```text
wsa:MessageID = urn:uuid:550e8400-e29b-41d4-a716-446655440001
```

Response has:

```text
wsa:RelatesTo = urn:uuid:550e8400-e29b-41d4-a716-446655440009
```

**Answer:** The response references a different ID, so it does not match this request under normal correlation rules. If the contract mandates strict correlation, the client/callback receiver must reject or flag the mismatch. Sending via `ActionCallback` does not prove automatic verification.

### Exercise 13. Mixing Two `ActionCallback` Instances

A client creates a 2004 `ActionCallback` and a 1.0 `ActionCallback` and applies both to one SOAP message.

**Answer:** Produces duplicate or cross-version WS-A blocks in the same request, causing ambiguity/Faults. Keep a single owner for addressing setup and choose one contractual version.

### Exercise 14. Composing Business Headers

A partner requires `wsa:Action`, `SOAPAction`, and `meta:CorrelationId`.

**Answer:** Use one composed `WebServiceMessageCallback` invoking `ActionCallback.doWithMessage`, `SoapActionCallback.doWithMessage`, and JAXB marshalling of the global header element into `SoapHeader.getResult()`. Verify QNames, cardinality, escaping/validation, and security ordering.

### Exercise 15. Right Header, Wrong Body QName

`wsa:Action=GetOrder` while the payload root is `{urn:example:orders:v2}GetOrderRequest` and the server supports only v1.

**Answer:** WS-A Action does not transform the XML Body/QName. Align XSD/WSDL/JAXB versions; the server must validate payloads and routing policy. Never treat matching Action URIs as making an invalid request valid.

### Exercise 16. Conflict Between Action and Body

The Body is `GetOrderRequest`, yet `wsa:Action` is `CancelOrder`.

**Answer:** This is a contract mismatch that can misroute when the server routes by WS-A Action. Services requiring consistency must reject before side effects; tests should verify `OrderService.cancel(...)` is never called.

### Exercise 17. Does an XML Signature Mean All Headers Are Protected?

The server verifies a signature covering only the SOAP Body, leaving `wsa:To` and `ReplyTo` outside signed parts.

**Answer:** You cannot assume all addressing headers are protected. If policies use those fields for routing/callbacks, enforce signed-parts coverage, identity/trust, and anti-tampering per security requirements.

### Exercise 18. Why Is Passing User Input Directly into `ReplyTo` Dangerous?

An API accepts a user-supplied `replyToUrl` and copies it verbatim into a WS-Addressing EPR for partner callbacks.

**Answer:** Risks redirecting responses or server-side requests to unauthorized targets (SSRF/open relay). Enforce endpoint allowlists, authorization, HTTPS/trust, outbound restrictions, and callback authentication.

### Exercise 19. SOAP 1.2 and WS-A 1.0

A client uses SOAP 1.2 Envelopes with WS-Addressing 1.0. Is this conceptually valid?

**Answer:** Valid whenever supported by WSDL/binding/profile. SOAP version and WS-Addressing version are independent axes; ensure matching SOAP 1.2 Envelope/`Content-Type`, 1.0 WS-A QNames, and partner policy.

### Exercise 20. Which Test Needs No Real Network?

You need to verify `wsa:Action` has the right URI, `wsa:To` matches, and one `MessageID` is present.

**Answer:** Use `MockWebServiceServer` with `RequestMatchers.soapHeader(QName)` and a custom `RequestMatcher` iterating `SoapHeaderElement` to verify URIs and cardinality. Standard `RequestMatchers.xpath` reads only the payload, so header XPath checks require passing the **full Envelope** to a custom parser. No HTTP socket is required to verify SOAP Header generation, though HTTP/TLS integration tests remain essential for production.

## 21. Enterprise Checklist for Deploying `ActionCallback`

| Check group | Question to confirm |
| --- | --- |
| Contract | Do real WSDL/XSD and addressing metadata/profile publish input/output Actions? |
| WS-A version | `Addressing10` or `Addressing200408`? Are QName namespaces right? |
| SOAP version | Are SOAP 1.1/1.2 Envelope, media type, and message factory consistent? |
| Payload | Does request root QName from JAXB `ObjectFactory`/`JAXBElement` match XSD? |
| Action | Does `ActionCallback` receive the **exact** Action URI rather than inferring from method names? |
| SOAPAction | Is a separate `SoapActionCallback` required by binding, and how must the two URIs relate? |
| To | Does default connection URI match the partner's required logical `To`? |
| MessageID | Is there one valid ID per message, never constant across requests? |
| ReplyTo | Synchronous anonymous or non-anonymous callback? Is a real receiver endpoint deployed? |
| FaultTo | Where are Faults received, with routing, correlation, and expiration handled? |
| From | If required by profile, does the EPR have the right identity/address? |
| Business headers | Do they have their own XSD/JAXB, right QName, and right cardinality? |
| Duplicates | Are multiple callbacks prevented from writing `Action`/`To`/`MessageID` twice? |
| Interceptors | Is the order of header creation, signing/encryption, logging, and sending tested on the wire? |
| Security | Do signed parts cover critical WS-A MAPs? Do TLS/mTLS/WS-Security match policy? |
| SSRF | Can `ReplyTo`/`FaultTo` or reference parameters trigger unauthorized outbound calls? |
| Authorization | Are permissions checked by caller/resource rather than trusting Action URI alone? |
| Correlation | Are response/Fault `RelatesTo` values verified when required by contract? |
| Retries | Is `MessageID` distinct from business idempotency key, with duplicate transaction protection? |
| Logging | Does metadata logging scrub raw `wsse:Security`/PII/credentials? |
| Mock tests | Do tests verify Action QName/value, `To`, `MessageID` count, version, and business headers? |
| HTTP tests | Are routing, proxies, TLS, HTTP `SOAPAction`, SOAP Faults, and async callbacks tested for real? |
| Interoperability | Tested against the partner's actual stack and deployed WSDL/policy? |

### 21.1. Rollout Order When Adding WS-Addressing to an Existing Client

A low-risk rollout plan:

1. **Lock the contract:** confirm WS-A version, request/response/fault Action URIs, logical `To`, and `ReplyTo` rules.
2. **Stabilize client config:** standardize `WebServiceTemplate`, JAXB models, SOAP version, and transport URI.
3. **Add one `ActionCallback`:** avoid adding extra headers initially so behavior is easy to inspect.
4. **Write mock tests:** verify QNames, URIs, `MessageID`, and zero duplicates.
5. **Combine `SOAPAction` and business headers:** use a composed callback; test callback order and WS-Security.
6. **Run sandbox integration tests:** test real HTTP/TLS, real server mapping, and Fault paths.
7. **Run negative tests:** wrong Action, wrong `To`, legacy namespace, missing/duplicate headers, security violations.
8. **Complete monitoring:** log correlation, error categories, and latency without leaking sensitive XML.
9. **Verify side effects:** post-send timeouts must not trigger duplicate `PayOrder`/`CancelOrder` retries.
10. **Lock regression suite:** re-run whenever updating WSDL, Spring-WS, JAXB, HTTP senders, or security libraries.

### 21.2. Minimum Acceptance Criteria

Do not check only whether “a SOAP request succeeded.” Acceptance should answer:

```text
Outbound request:
  right SOAP version?
  right Body QName/XSD?
  right WS-A version, Action, To?
  exactly one MessageID?
  right SOAPAction binding?
  right security and business headers?

Inbound response/Fault:
  right response Action/RelatesTo per profile?
  right JAXB response/Fault schema?
  right authentication/integrity policy?
  errors/timeouts properly classified?
  unknown outcomes handled by lookup/idempotency workflow?
```

Without verifying these points, a single happy-path `marshalSendAndReceive` test does not prove enterprise readiness.

## 22. Summary

- Spring-WS `ActionCallback` is a **client-side `WebServiceMessageCallback`** for adding WS-Addressing metadata to SOAP messages.
- `wsa:Action` is a **SOAP Header block**, distinct from **HTTP `SOAPAction`**, payload QName, and transport URI. `SoapActionCallback` sets only binding-level `SOAPAction`.
- The single-Action-URI default callback uses **WS-Addressing 1.0**, can derive `To` from the connection URI, and generates `MessageID` using a UUID strategy.
- Constructors taking version and `To` align clients with profiles where logical destinations differ from HTTP gateway URIs.
- `ReplyTo`/`FaultTo`/`From` can be set via `EndpointReference`, yet **do not automatically build an asynchronous callback server, security, or correlation workflow**.
- WS-A 1.0 and WS-A August 2004 use **different QName namespaces**. XML prefixes do not determine QNames; never mix the two versions.
- `MessageID`/`RelatesTo` support correlation, yet **do not provide authentication, replay protection, or business idempotency**.
- To send WS-A, `SOAPAction`, and business headers together, **compose a single `WebServiceMessageCallback`** and use JAXB for extension headers.
- Servers may route by payload QName, `SOAPAction`, WS-A Action, or combined checks. **`ActionCallback` does not guarantee all signals stay consistent.**
- When WS-Security requires it, ensure signatures cover routing-sensitive headers and avoid altering XML post-signing. `ReplyTo`/`FaultTo` create SSRF risks unless destinations are restricted.
- **`MockWebServiceServer` can verify headers/messages.** Because `RequestMatchers.xpath` reads only the payload, assert WS-Addressing Headers via `soapHeader(QName)` and a custom header matcher or full-Envelope parser.
- Production readiness still requires testing HTTP/TLS, WS-Security, WSDLs, SOAP Faults, timeouts, asynchronous callbacks, and partner interoperability.

Mental model:

```text
XSD/WSDL + WS-Addressing profile
   |
   v
JAXB request root -> WebServiceTemplate
   |
   +-- ActionCallback
   |      -> wsa:Action
   |      -> wsa:To
   |      -> wsa:MessageID
   |      -> ReplyTo/FaultTo/From when configured
   |
   +-- SoapActionCallback (if required by binding)
   |      -> SOAPAction
   |
   +-- Custom/JAXB header callback
   |      -> CorrelationId / metadata contract
   |
   +-- WS-Security (when required by policy)
   |
   v
HTTP(S) sender -> SOAP server routing/validation
   |
   v
Normal SOAP response or SOAP Fault / callback
   |
   v
JAXB + fault processing + correlation + business logic
```

**Core point:** `ActionCallback` equips a SOAP message with proper **WS-Addressing routing semantics**. A reliable client must still verify the **entire contract, security, responses, and recovery behavior**—not merely the presence of `wsa:Action` on the wire.

### References

- [Spring-WS 4.1.4 — ActionCallback API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/addressing/client/ActionCallback.html).
- [Spring-WS 4.1.4 — EndpointReference API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/core/EndpointReference.html).
- [Spring-WS 4.1.4 — AddressingVersion API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/version/AddressingVersion.html).
- [Spring-WS 4.1.4 — RequestMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatchers.html).
- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/).
- [W3C — Web Services Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/).
- [W3C — Web Services Addressing 1.0 SOAP Binding](https://www.w3.org/TR/ws-addr-soap/).
- [W3C — Web Services Addressing 1.0 Metadata](https://www.w3.org/TR/ws-addr-metadata/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP Version 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
