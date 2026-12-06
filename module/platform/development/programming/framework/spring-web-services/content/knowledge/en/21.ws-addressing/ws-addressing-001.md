# WS-Addressing Adds Addressing and Correlation Information to SOAP

A typical SOAP client sends an HTTP POST to a URL and waits for the HTTP response on the same connection. In that simple model, the server address and the relationship between request and response appear to be handled by HTTP. However, when an integration system goes through a **SOAP gateway, message broker, or intermediary**, uses **asynchronous callbacks**, or has multiple calls awaiting results, the questions become more complex: which logical service is this message intended for, which operation does it represent, where should the reply be sent, and which request does this reply correspond to?

**WS-Addressing (Web Services Addressing)** adds a set of **routing and correlation properties at the SOAP message level**, typically represented as elements in the SOAP Header. Instead of relying solely on the HTTP URL, a message can carry information such as `wsa:To`, `wsa:Action`, `wsa:MessageID`, `wsa:ReplyTo`, and `wsa:RelatesTo`. This is especially useful when messages are routed across multiple components or when request and response are no longer tightly bound to a synchronous HTTP POST/response pair.

This lesson belongs to the **WS-Addressing** chapter of the **SPRING_WEB_SERVICES** module. We place WS-Addressing within **contract-first** SOAP development with Spring Web Services (Spring-WS): from XSD/WSDL and JAXB to endpoints, SOAP clients, interceptors, SOAP Faults, XML security, WS-Security, certificates, and enterprise interoperability testing. The goal is not merely to “add a few XML headers,” but to **understand addressing semantics, message relationships, the role of WSDL, and trust boundaries during routing**.

In this lesson, URIs under the `example.org` domain and order IDs are examples. The main sections use **WS-Addressing 1.0 (2005/08 namespace)** with SOAP 1.1. Some legacy partners may use the 2004/08 WS-Addressing version; do not mix the two versions. The Spring-WS snippets use Java 17+ and the Jakarta namespace for JAXB/SAAJ; JAXP packages such as `javax.xml.transform.*` remain part of Java SE.

## 1. The Problem WS-Addressing Solves

Consider two exchange patterns:

```mermaid
flowchart TB
    subgraph S["Synchronous SOAP request–response"]
      C1["Client"] -->|"HTTP POST SOAP"| E1["SOAP endpoint"]
      E1 -->|"HTTP SOAP response"| C1
    end
    subgraph A["SOAP with routing/callback"]
      C2["Client A"] -->|"SOAP + WS-A MessageID, ReplyTo"| G["Gateway / intermediary"]
      G -->|"SOAP + WS-A To, Action"| E2["SOAP service"]
      E2 -.->|"Response to logical/callback address"| CB["Callback receiver"]
      CB -.->|"RelatesTo references MessageID"| C2
    end
```

In the first diagram, the HTTP response is already tied to the request by the HTTP connection and processing flow. In the second diagram, the system must know the **reply address** and the **relationship between independent messages**. WS-Addressing defines the properties to support this.

| Question | If relying only on HTTP | Relevant WS-Addressing information |
| --- | --- | --- |
| Which logical endpoint is the message for? | HTTP target URL | `To`, and possibly EPR/reference parameters |
| What is the operation/meaning of the message? | SOAPAction/binding/Body | `Action` |
| How is each specific message distinguished? | System-specific request ID | `MessageID` |
| Which request does the response relate to? | Same HTTP exchange | `RelatesTo` referencing `MessageID` |
| Where should the result be sent? | Synchronous HTTP response | `ReplyTo` |
| Where should a Fault be sent? | Synchronous HTTP response | `FaultTo` |
| Who sent the message? | Transport/session/authentication | `From` specifies the logical source address, **not proof of authentication** |

**WS-Addressing does not replace HTTP, WSDL, XSD, or WS-Security.** It adds a **SOAP message** metadata layer that can be carried across different transports. Client and server still need an actual transport mechanism to send bytes, a valid schema for the business payload, and appropriate authentication/authorization mechanisms.

### 1.1. Core Distinction: Logical Address vs. Transport Address

Suppose an HTTP request is sent to:

```text
POST https://gateway.example.org/soap/orders
```

The SOAP Header contains:

```xml
<wsa:To xmlns:wsa="http://www.w3.org/2005/08/addressing">
    https://orders.example.org/services/ordering
</wsa:To>
```

The two addresses can differ when a **gateway routes to a logical endpoint** according to a deployment agreement. However, that difference does not mean every Spring-WS endpoint accepts arbitrary differing addresses by default. Nodes, proxies, policies, and routing rules must **agree on the semantics of `To`**; some configurations may require `To` to match the published endpoint address or reject mismatches.

In particular, never use a `wsa:To` supplied arbitrarily by an external client to issue an HTTP request to just any URL. That can be an **SSRF/open proxy** vulnerability.

## 2. Versions and Namespaces Must Match Across the Entire Message

Two version families are commonly encountered:

| WS-Addressing Version | SOAP header namespace | Notes |
| --- | --- | --- |
| **WS-Addressing 1.0 (2005/08)** | `http://www.w3.org/2005/08/addressing` | Used for the main examples in this lesson |
| **Legacy WS-Addressing (2004/08)** | `http://schemas.xmlsoap.org/ws/2004/08/addressing` | Seen in legacy systems; requires matching configuration |

These are **two different namespaces**, not merely two XML prefixes. An endpoint handling `{http://www.w3.org/2005/08/addressing}Action` will not automatically treat `{http://schemas.xmlsoap.org/ws/2004/08/addressing}Action` as the same QName.

Beyond the namespace of **message addressing headers**, metadata/WSDL documents may use other namespaces, such as WS-Addressing Metadata `http://www.w3.org/2007/05/addressing/metadata`. The metadata namespace **does not replace** the 2005/08 namespace of `wsa:Action`/`wsa:To` elements on the message.

### 2.1. SOAP 1.1 and SOAP 1.2 Are Independent Choices

| Dimension | Illustrative value |
| --- | --- |
| SOAP version | SOAP 1.1 or SOAP 1.2 |
| WS-Addressing version | 2005/08 or legacy version per contract |
| Payload namespace | `https://example.org/ordering/v1` |
| WSDL operation/action | `urn:example:ordering:GetOrderRequest` |

You cannot automatically upgrade WS-Addressing simply by changing the SOAP Envelope namespace. SOAP version, SOAP Fault, Content-Type, binding, and WS-A version must be configured compatibly on **both sides**.

**Contract-first principle:** take the version, action, and required headers from the **partner's WSDL/policy/agreement**, rather than guessing just because a product name contains “SOAP” or “WS-Addressing.”

## 3. Key Addressing and Correlation Properties

In WS-Addressing 1.0, several **message addressing properties (MAPs)** are represented as SOAP Header blocks:

| SOAP Header / MAP | Purpose | Question answered |
| --- | --- | --- |
| `wsa:Action` | Semantic/action identifier of the message | “What operation does this message represent?” |
| `wsa:To` | Logical destination address | “Which endpoint is this message sent to?” |
| `wsa:MessageID` | Unique identifier of the message | “Which message is this?” |
| `wsa:RelatesTo` | Relationship to another message | “Which message does this message relate to?” |
| `wsa:ReplyTo` | Endpoint reference receiving the response | “Where should the reply go?” |
| `wsa:FaultTo` | Endpoint reference receiving a Fault | “Where should errors be sent?” |
| `wsa:From` | Endpoint reference of the logical source | “Where does the message declare it originated?” |
| Reference parameters | Metadata inside an endpoint reference for routing/identification | “Which reference parameters does the target node need?” |

This is not a list of business fields inside the `GetOrderRequest` XSD. The `wsa:*` QNames belong to the **SOAP Header**, distinct from elements inside the SOAP Body.

### 3.1. `Action` Is Not a Java Method Name

`Action` is an **IRI**/contract action identifier value, for example:

```xml
<wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:ordering:GetOrderRequest
</wsa:Action>
```

It does not have to match the local name `GetOrderRequest`, does not automatically become a network-accessible URL, and does not automatically generate a response payload. The server can use the action to **route to a handler** if a matching mapping exists; the contract must still specify the input/output schema for the operation.

### 3.2. `MessageID` Identifies a Message, Not a Transaction

Example:

```xml
<wsa:MessageID
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:uuid:5a70f99a-40b8-4bf5-a203-bc93c918e6c9
</wsa:MessageID>
```

A common convention is `urn:uuid:<UUID>`. Its meaning is a **unique ID for a single message**; the system must ensure generation/maintenance is sufficiently distinct within the exchange scope. Do not reuse the same `MessageID` across different messages without an explicit policy reason.

Do not conflate `MessageID` with:

- **Business order ID:** `ORD-1001` is a business entity.
- **Idempotency key:** `clientRequestId` may apply across multiple resends of a *logical command*, if the partner guarantees duplicate handling.
- **Distributed trace ID:** can be linked in tracing, but does not automatically replace every trace/span context.
- **Authentication token:** a UUID does not prove identity or access rights.

When a client retries, each **new message** typically needs a new MessageID, while the **business idempotency key** is kept the same if it is a retry of the same command under the contract.

### 3.3. `RelatesTo` Expresses the Relationship Between Messages

A response typically sets:

```xml
<wsa:RelatesTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:uuid:5a70f99a-40b8-4bf5-a203-bc93c918e6c9
</wsa:RelatesTo>
```

This value points to the **`MessageID` of the original request**. As a result, a client/callback receiver can match the response to a pending request, even when the two messages travel over different connections.

WS-Addressing allows expressing relationship types, with the reply relationship being the most common semantic. Some workflows involve relationships more complex than a single request–response pair; in those cases the system must clearly define **relationship type, cardinality, timeout, and late-message handling**.

## 4. Example SOAP 1.1 Request with WS-Addressing

Suppose a SOAP endpoint provides the `GetOrder` operation. A request might carry:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="https://example.org/ordering/v1">
    <s:Header>
        <wsa:Action s:mustUnderstand="1">urn:example:ordering:GetOrderRequest</wsa:Action>
        <wsa:MessageID>urn:uuid:5a70f99a-40b8-4bf5-a203-bc93c918e6c9</wsa:MessageID>
        <wsa:To s:mustUnderstand="1">https://orders.example.org/services/ordering</wsa:To>
        <wsa:ReplyTo>
            <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
        </wsa:ReplyTo>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

Reading in order:

1. **Envelope/Body** follows SOAP 1.1; Body contains the business payload described by XSD.
2. **`Action`** indicates message semantics and can also participate in endpoint mapping.
3. **`MessageID`** identifies the request so the response can reference it.
4. **`To`** is the targeted logical endpoint.
5. **`ReplyTo`** is an **endpoint reference (EPR)**, here using the anonymous URI to represent the standard reply mechanism under the SOAP request-response binding.
6. **`mustUnderstand="1"`** requires the targeted SOAP node to understand and process the corresponding Header blocks; it **does not by itself make Action or To trustworthy for security**.

**URI/IRI values must be exact.** Accidental leading/trailing whitespace or whitespace inside a URI can cause the action/address to fail to match the contract, depending on how the processor normalizes data. Therefore, the request example puts values on the same line as the corresponding WS-A tags; when generating real SOAP, use an appropriate WS-A API/serializer rather than manually concatenating XML strings.

### 4.1. SOAP Body Keeps the Business XSD Unchanged

Example `ordering.xsd`:

```xml
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="https://example.org/ordering/v1"
           elementFormDefault="qualified">
    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

Do not add `MessageID` or `ReplyTo` to `GetOrderRequest` just so the server receives metadata. They are WS-Addressing **message-level properties** with a different lifecycle and semantics than an order ID.

## 5. Response Uses `RelatesTo` to Match the Request

A SOAP response can carry its **own MessageID** and **`RelatesTo` pointing back to the request**:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="https://example.org/ordering/v1">
    <s:Header>
        <wsa:Action s:mustUnderstand="1">urn:example:ordering:GetOrderResponse</wsa:Action>
        <wsa:MessageID>urn:uuid:1a187b29-9c3d-48bd-8a25-af1ec7de1f5c</wsa:MessageID>
        <wsa:RelatesTo>urn:uuid:5a70f99a-40b8-4bf5-a203-bc93c918e6c9</wsa:RelatesTo>
    </s:Header>
    <s:Body>
        <o:GetOrderResponse>
            <o:orderId>ORD-1001</o:orderId>
            <o:status>CONFIRMED</o:status>
        </o:GetOrderResponse>
    </s:Body>
</s:Envelope>
```

Here:

- `wsa:MessageID` of the **response** differs from the `MessageID` of the **request**.
- `wsa:RelatesTo` on the **response** points to the `MessageID` of the request.
- `wsa:Action` of the response holds the **output action**, not the request action.
- The response SOAP Body still conforms to the `GetOrderResponse` XSD.

A client handling multiple concurrent calls can store:

```text
pending[request MessageID] = request context / completion handler

When response arrives:
  relatedId = response.wsa:RelatesTo
  pendingRequest = pending.remove(relatedId)
  if absent → handle orphan/late/unexpected response per policy
  if present → verify Action, payload QName, security, then complete request
```

This is a **conceptual model** for a callback receiver; it is not a built-in map API of `WebServiceTemplate`. For synchronous HTTP request–response, the template can correlate the response to the waiting call via the connection; the application does not always need to implement a `pending` table manually. However, if the contract requires WS-A correlation, you must **verify `RelatesTo` is accurate**, rather than relying solely on a valid Body.

### 5.1. Distinguishing Technical Correlation from Business Correlation

Suppose a client resends a command due to a timeout:

| Attempt | `wsa:MessageID` | `clientRequestId` in Body | Meaning |
| --- | --- | --- | --- |
| Attempt 1 | `urn:uuid:msg-A` | `REQ-1001` | First message of a business command |
| Attempt 2 | `urn:uuid:msg-B` | `REQ-1001` | Second message, possibly a retry of the **same command** |
| Response for attempt 2 | `urn:uuid:msg-C` | `REQ-1001` (if in contract) | `RelatesTo=urn:uuid:msg-B` |

WS-A correlation identifies **which message a response belongs to**. It **does not by itself prevent creating two orders**. Idempotency must be guaranteed by the partner and business logic according to a specific key and validity window.

## 6. `ReplyTo`, `FaultTo`, and Reply Patterns

`wsa:ReplyTo` and `wsa:FaultTo` contain **endpoint references**, not just a simple URL string:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
</wsa:ReplyTo>
```

### 6.1. Anonymous: Replying Over the Request–Response Channel

The anonymous endpoint is the typical choice for synchronous SOAP request–response over HTTP. The service returns the SOAP response/Fault according to the normal transport binding; it does not have to make a separate HTTP POST to a client-supplied callback URL.

WS-A 1.0 anonymous address:

```text
http://www.w3.org/2005/08/addressing/anonymous
```

**Note:** the anonymous address belongs to the WS-A 1.0 namespace. Systems using WS-Addressing 2004/08 have a different address convention; do not copy the 2005/08 URI into legacy messages.

### 6.2. Non-Anonymous: Dedicated Callback Endpoint

Example:

```xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://client.example.org/callback/orders</wsa:Address>
</wsa:ReplyTo>
```

This can express the intent to **send the response to a different receiver**. However, **adding a non-anonymous `ReplyTo` does not automatically turn a synchronous Spring-WS HTTP endpoint into a callback system**. Truly supporting it requires:

1. Agreement on the message exchange pattern and WS-Addressing policy.
2. A callback receiver with its own URL, WSDL/XSD, security, and independent availability.
3. A system storing correlation state, timeouts, retries, and handling late responses.
4. A mechanism to send outbound SOAP from the service to the receiver, with appropriate TLS/WS-Security.
5. Controls on `ReplyTo` to prevent SSRF, private network access, and unauthorized disclosure of sensitive data.

Do not treat an HTTP `202 Accepted` or closed connection as proof that business processing succeeded. The completion level must be specified in the **async contract**.

### 6.3. `FaultTo` Specifies Where Errors Are Sent

A request can state a destination address for Faults:

```xml
<wsa:FaultTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>https://client.example.org/callback/orders/faults</wsa:Address>
</wsa:FaultTo>
```

This separates the **normal response address** from the **Fault address** when supported by policy/transport. When `FaultTo` is omitted, WS-A defines default rules linking to the reply endpoint; however, exact behavior must follow the WS-A version, binding, and policy. Never automatically send every Fault to an unverified URL just because `FaultTo` appears in the XML.

### 6.4. `none` and One-Way Semantics

WS-Addressing 1.0 defines the URI:

```text
http://www.w3.org/2005/08/addressing/none
```

It represents an address not used for receiving messages under WS-A semantics, commonly associated with one-way exchange patterns or rules specifying no message is sent via a reply endpoint. **Do not infer that `ReplyTo=none` necessarily means the HTTP request receives no response/status whatsoever**; HTTP completion, SOAP Faults, and other constraints are governed by the binding and exchange pattern.

## 7. An Endpoint Reference (EPR) Is More Than a URL

WS-Addressing defines an **endpoint reference** to describe a communication target; in addition to `wsa:Address`, it can contain **reference parameters** and system-defined extensions.

Example:

```xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:r="https://example.org/routing/v1">
    <wsa:Address>https://client.example.org/callback/orders</wsa:Address>
    <wsa:ReferenceParameters>
        <r:ChannelKey>partner-42</r:ChannelKey>
    </wsa:ReferenceParameters>
</wsa:ReplyTo>
```

In the WS-Addressing 1.0 SOAP binding, reference parameters have representation rules when the EPR is used as a destination: the associated parameter elements can appear as **SOAP Header blocks** on messages sent to that node, marked with `wsa:IsReferenceParameter` per the binding rules. They are not business SOAP Body fields, nor necessarily HTTP query parameters.

**Important warnings:**

- An EPR is not inherently an authorized connection target: enforce allowlists, trust policies, and DNS/TLS controls.
- Reference parameters are **not authentication tokens** unless the contract/security policy explicitly defines and protects them as such.
- Do not log raw reference parameters if they may contain sensitive data.
- Do not invent extra reference parameters in responses to “remember session state” if the client/partner does not understand the contract.
- When routing through an intermediary, specify which node consumes, forwards, or signs these headers.

## 8. WSDL and Action Metadata in Contract-First

In contract-first development, XSD describes the **Body payload**, while WSDL/binding and policies describe **operations, actions, endpoints, and WS-Addressing requirements**. A contract can describe actions bound to input/output/fault using WS-Addressing Metadata.

Example WSDL 1.1 fragment:

```xml
<!-- Fragment: wsam is WS-Addressing Metadata 2007/05.
     Prefixes wsdl, tns, o are declared on wsdl:definitions. -->

<wsdl:portType name="OrderingPortType">
    <wsdl:operation name="GetOrder">
        <wsdl:input
            message="tns:GetOrderInput"
            wsam:Action="urn:example:ordering:GetOrderRequest"/>
        <wsdl:output
            message="tns:GetOrderOutput"
            wsam:Action="urn:example:ordering:GetOrderResponse"/>
        <wsdl:fault
            name="ServiceError"
            message="tns:ServiceErrorMessage"
            wsam:Action="urn:example:ordering:ServiceError"/>
    </wsdl:operation>
</wsdl:portType>
```

Metadata namespace required in the complete WSDL:

```xml
xmlns:wsam="http://www.w3.org/2007/05/addressing/metadata"
```

`wsdl:message`/`wsdl:types`/`wsdl:binding`/`wsdl:service` elements are omitted in this fragment; to run codegen or validate the contract, you must produce a **complete and valid** WSDL.

### 8.1. `Action` Across Layers Must Be Consistent

| Source | Example | Scope |
| --- | --- | --- |
| WS-A Header `wsa:Action` | `urn:example:ordering:GetOrderRequest` | WS-Addressing message semantics |
| WSDL metadata `wsam:Action` | `urn:example:ordering:GetOrderRequest` | Contract declaring input action |
| WSDL SOAP 1.1 `soap:operation soapAction` | URI specified by SOAP binding | Metadata of SOAP-over-HTTP binding |
| HTTP `SOAPAction` | Value sent by client per binding | HTTP header, **not the `wsa:Action` XML element** |

Partners may require WS-A action and SOAPAction to be consistent under the applicable profile/binding. **Do not assume the two values stay synchronized automatically when you configure only one.** If the server maps by `wsa:Action`, a correct HTTP SOAPAction with a wrong `wsa:Action` Header can still be rejected.

### 8.2. Where Is WS-Addressing Declared as Required?

Beyond `wsam:Action`, profiles may use **policy assertions** or WS-Addressing-related extensions to indicate that the service requires WS-A and which exchange patterns are supported. Representation can vary across partner WSDL/policy generations.

When receiving a WSDL:

1. Check the SOAP version and binding.
2. Locate WS-Addressing metadata/actions/policies, including policy references.
3. Determine whether `MessageID`, `To`, `ReplyTo`, `FaultTo`, or reference parameters are required.
4. Determine synchronous reply, callback, or one-way behavior; do not guess from the name `ReplyTo`.
5. Check typed SOAP Faults and Fault actions.
6. Determine how to verify WS-Security, TLS, signatures, and callback authorization.

Do not assume a WSDL generator from XSD will **automatically produce all WS-Addressing policies**. For complex integration contracts, storing a validated, versioned static WSDL is a common approach.

## 9. Server-Side Spring-WS: Routing with `@Action`

Spring-WS provides WS-Addressing support in versions/configurations that include the corresponding WS-A module. Alongside endpoint mapping by SOAP Body root `@PayloadRoot`, you can use the **`@Action`** annotation to map a **WS-A action** to an endpoint method when the relevant endpoint mapping is enabled.

Example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class OrdersEndpoint {
    private final OrderService orders;

    public OrdersEndpoint(OrderService orders) {
        this.orders = orders;
    }

    @Action(
        value = "urn:example:ordering:GetOrderRequest",
        output = "urn:example:ordering:GetOrderResponse")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orders.getOrder(request.getOrderId());
    }
}
```

Here `GetOrderRequest` and `GetOrderResponse` are JAXB classes generated from XSD; `OrderService` is the business service to implement. `@Action` binds to the **WS-Addressing Action SOAP Header**, not HTTP `SOAPAction`. For `@Action` routing to work, the application must have the **right Spring-WS version, endpoint mapping, SOAP message factory, and WS-A configuration**. Do not assume the annotation works simply because the source code compiles.

### 9.1. Comparing Mapping Strategies

| Annotation / mechanism | Routes by | Best suited for |
| --- | --- | --- |
| `@PayloadRoot` | QName of payload root in SOAP Body | Common SOAP document/literal contract-first services |
| `@SoapAction` | SOAPAction in SOAP binding/transport | Contracts based on SOAP 1.1-style action |
| `@Action` | WS-Addressing `wsa:Action` | Contracts requiring WS-A action |

Multiple mappings can coexist in one application, each with its **own precedence/configuration**. Do not define overlapping actions across handlers and rely on incidental ordering. Test:

- Correct `wsa:Action` header, correct Body QName.
- Correct Action, but Body QName does not match contract.
- Incorrect or missing Action; does the service reject properly?
- Same operation when a client omits WS-A, if the contract allows that case.

**Do not use `Action` as a substitute for XSD validation.** A valid action does not guarantee that the Body is schema-valid XML or that the caller is authorized to invoke the operation.

### 9.2. Reading WS-Addressing Information During Message Processing

An endpoint can accept `MessageContext` if infrastructure interaction is needed:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.WebServiceMessage;

public void observeInbound(MessageContext context) {
    WebServiceMessage message = context.getRequest();
    if (!(message instanceof SoapMessage soap)) {
        throw new IllegalStateException("SOAP message expected");
    }

    // SOAP Header may contain WS-A Header blocks.
    // Parse using an appropriate WS-A support API / interceptor,
    // not from the Body JAXB object.
    var iterator = soap.getSoapHeader().examineAllHeaderElements();
    while (iterator.hasNext()) {
        var element = iterator.next();
        // Compare QName {http://www.w3.org/2005/08/addressing}MessageID,
        // RelatesTo, To... and check role/mustUnderstand as needed.
    }
}
```

This is an **illustrative helper**, unnecessary inside `@Endpoint` if the application already has a WS-A processor/endpoint mapping handling metadata. When reading manually:

- Compare **QName using namespace URI and local name**, not prefix.
- Do not consume a Header stream in a way that prevents subsequent security/interceptors from reading it.
- Respect `mustUnderstand`, SOAP actor/role, and headers targeted to the current node.
- Do not treat successfully parsing `MessageID`/`To` as having authenticated them.

WS-A metadata used for routing/correlation should generally be handled in an **adapter/interceptor** rather than complicating business services.

## 10. Client-Side Spring-WS: `ActionCallback`

Spring-WS provides `org.springframework.ws.soap.addressing.client.ActionCallback` to add WS-Addressing headers to outbound messages according to the API/support of the version in use.

Example using `WebServiceTemplate` and JAXB:

```java
import java.net.URI;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

public final class OrdersSoapClient {
    private static final URI INPUT_ACTION = URI.create(
            "urn:example:ordering:GetOrderRequest");

    private final WebServiceTemplate template;
    private final String endpointUri;

    public OrdersSoapClient(
            WebServiceTemplate template, String endpointUri) {
        this.template = template;
        this.endpointUri = endpointUri;
    }

    public GetOrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);

        ActionCallback callback = new ActionCallback(INPUT_ACTION);
        Object payload = template.marshalSendAndReceive(
                endpointUri, request, callback);

        if (!(payload instanceof GetOrderResponse response)) {
            throw new IllegalStateException(
                    "Unexpected SOAP response payload");
        }
        return response;
    }
}
```

**Preconditions for this example:**

1. `WebServiceTemplate` has a `Marshaller` and `Unmarshaller` (such as `Jaxb2Marshaller`) matching the XSD.
2. `GetOrderRequest`/`GetOrderResponse` have appropriate JAXB root annotations; if generated bindings use `JAXBElement<?>`, wrap/unwrap properly via `ObjectFactory`.
3. HTTP sender, SOAP version, WS-A version, and endpoint are properly configured.
4. The `ActionCallback` in use must support the WS-A version required by the WSDL/policy. Check the constructor/overload API of your actual Spring-WS version.
5. If the contract requires `MessageID`, `To`, `ReplyTo`, or a custom EPR, configure and test that the **serialized SOAP message actually contains the required Header blocks**. Do not assume from the callback name that every field appears automatically.

`ActionCallback` is a **WS-Addressing callback**. It is not equivalent to `SoapActionCallback`:

```java
// SOAP 1.1 HTTP action/binding:
new org.springframework.ws.soap.client.core.SoapActionCallback(
        "urn:example:ordering:GetOrderRequest");

// WS-Addressing Action in SOAP Header:
new org.springframework.ws.soap.addressing.client.ActionCallback(
        URI.create("urn:example:ordering:GetOrderRequest"));
```

The two may relate to the same business value, but they operate on **two different locations** in the message. If the binding requires both, integration configuration must ensure they **share the same contract and do not produce duplicate or conflicting headers**. Do not manually add a `wsa:Action` via DOM to a message whose Action is already created by `ActionCallback` unless there is an explicit rule.

### 10.1. Generating a Dedicated MessageID and Verifying the Response

In systems requiring strict correlation:

```java
import java.net.URI;
import java.util.UUID;

URI requestMessageId = URI.create(
        "urn:uuid:" + UUID.randomUUID());
```

This only generates the **value**. How it is attached to `ActionCallback` or the outbound WS-A message depends on the API, version, and policy in use. Use **Spring-WS's WS-A API when available**, or a tested dedicated callback to write `wsa:MessageID` matching the SOAP version. Do not assume `marshalSendAndReceive` exposes an internally generated MessageID to application code; if the application must compare `RelatesTo`, proactively design storage for the request ID.

When the response arrives:

1. Extract `RelatesTo` (if required by the contract).
2. Compare against the sent MessageID, not just the business ID.
3. Verify that the response action and Body QName match the WSDL.
4. If WS-Security is enabled, verify signatures/signed parts before trusting headers for sensitive routing or matching.
5. Handle responses with missing or mismatched `RelatesTo` per policy; do not blindly match a response to the most recent request when the client has concurrent calls.

In a simple synchronous flow, the template returns the response to the waiting HTTP call. WS-A correlation remains a **contract constraint that may need assertion**, not always something the application must map manually.

## 11. `MessageID`, `RelatesTo`, and Callbacks Do Not Replace Tracing or Idempotency

Enterprise systems may use multiple ID types simultaneously:

```text
Trace ID:          trace-7ff1...       (observability)
WS-A MessageID:    urn:uuid:msg-001     (one SOAP message)
WS-A RelatesTo:    urn:uuid:msg-001     (related message)
Business command:  REQ-1001             (one business command)
Order ID:          ORD-9001             (actual order)
HTTP request ID:   http-req-887         (one HTTP hop)
```

They can be linked in logs, but **must not be conflated**:

- One business command can generate multiple messages due to retries.
- One message can traverse multiple HTTP hops/gateways.
- One distributed trace can span multiple SOAP messages or services.
- Receiving a response for a message is not proof that a business transaction committed.
- Externally supplied correlation IDs must be validated/sanitized to prevent log injection.

When placing a request into a pending table or queue:

| Property | Management rule |
| --- | --- |
| `MessageID` | Unique per policy, retained long enough to match the response |
| `RelatesTo` | Match against pending requests; handle unknown/already-completed IDs |
| TTL/deadline | Prevent holding pending state forever |
| Duplicate response | Have an idempotent consumption strategy |
| Late response | Record or reconcile; never accidentally update a new request |
| Tenant/identity | Match against authenticated caller, not just a UUID |
| Retry | New Message ID, business idempotency key per contract |
| Cleanup | Remove state and resources even on timeout/Fault |

Correlation IDs serve **message matching**, not as a replacement for a transaction manager or message delivery guarantees. A callback with a matching `RelatesTo` but an **invalid signature or wrong tenant** must still be rejected under security policy.

## 12. `mustUnderstand`, SOAP Actor/Role, and WS-Addressing Faults

WS-A SOAP Headers may set `mustUnderstand`. This requires the targeted node to **truly understand and process** the mandatory headers. It does not merely mean “saw the string `wsa:Action`.”

Example:

```xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    s:mustUnderstand="1">urn:example:ordering:GetOrderRequest</wsa:Action>
```

When a SOAP node does not understand a mandatory Header block targeted at it, SOAP defines the **`MustUnderstand`** protocol fault. However, when a node **understands WS-Addressing** and detects an invalid `Action`, mismatched `To`, or missing required header per policy, it may emit **other addressing faults** per the specification/binding rather than lumping everything into `MustUnderstand`.

Some meaningful WS-A fault categories include:

| Category | Example cause | Handling direction |
| --- | --- | --- |
| Invalid WS-A header | Malformed or conflicting `MessageID`/`To` content | Addressing fault per SOAP version/policy |
| Missing required addressing header | Contract requires `Action`/metadata omitted by request | Missing metadata fault per profile |
| Unsupported `Action` | Well-formed action that does not map to an operation | Check WSDL action and endpoint mapping |
| Invalid destination | `To` is not an allowed logical endpoint | Check routing/addressing policy |
| Unmatched `RelatesTo` | Response does not relate to any pending request | Reject/flag as orphan; investigate correlation |
| Unprocessed header with MU=true | SOAP node does not handle Header block | SOAP `MustUnderstand` |

Fault code/subcode names and Fault structure must be verified against the **exact WS-A/SOAP version and policy**. Never hard-code a SOAP 1.1 `faultcode` and reuse it directly for SOAP 1.2.

### 12.1. SOAP 1.1 `actor` and SOAP 1.2 `role`

If a message passes through an intermediary, SOAP 1.1 uses `actor` and SOAP 1.2 uses `role` to identify which node is responsible for Header blocks. Not every header in `<Header>` is meant for the ultimate receiver. A gateway may have to process its own headers and forward others according to SOAP rules.

**Do not write an interceptor with `understands(...) { return true; }` for all headers** just to suppress Faults. Especially for `wsa:*` and `wsse:Security`, only a processor that truly understands and enforces the semantics/policy should claim to handle them.

## 13. Security Boundaries of WS-Addressing

WS-Addressing metadata can influence routing and correlation, so it must be treated as **untrusted data until verified**:

| Field | Risk | Mitigation |
| --- | --- | --- |
| `To` | Used to force a gateway to send to internal/unknown hosts | Logical endpoint allowlist, routing policy, disallow arbitrary URL fetches |
| `ReplyTo` | Callback SSRF or exfiltrating data to an attacker | Receiver allowlist, TLS identity, outbound egress policy |
| `FaultTo` | Leaking Faults/tokens to the wrong address | Send only per policy; restrict public details |
| `From` | Spoofing sender identity | Do not use for authentication; verify principal/signature |
| `MessageID` | Replay, duplicates, log injection | Format/length limits, duplicate/TTL policy, security checks |
| `RelatesTo` | Matching response to wrong request/tenant | Match pending request with identity and signed message policy |
| Reference parameters | Injecting sensitive metadata into routing/logs | Schema, signing when needed, redaction, allowlist |
| `Action` | Invoking unauthorized operations | Endpoint mapping plus independent **authorization** |

### 13.1. WS-Security Protects the Message and Must Not Be Bypassed

Enterprise integrations may require:

- **XML Signature:** sign the SOAP Body and/or WS-A headers per the **signed-part policy**. If `To`, `ReplyTo`, or `Action` affects security/routing, evaluate whether they require integrity protection.
- **Timestamp and replay controls:** prevent old messages from being re-accepted per policy; `MessageID` alone does not guarantee replay protection.
- **Token/credential:** establish the true principal; do not trust self-declared `From` or `clientId`.
- **XML Encryption:** protect sensitive parts when required.
- **TLS/mTLS:** protect the channel, hostname verification, and trust chain; distinct from SOAP message integrity across multiple hops.

If an interceptor modifies WS-A Headers **after signing**, the signature may become invalid. If you parse to DOM and process a different element than the one that was signed, there is a risk of XML Signature wrapping. Use a proper security framework (typically WSS4J in the Spring-WS ecosystem) and explicitly test **signed parts**, rather than merely checking for the presence of `wsse:Security`.

### 13.2. Securing Non-Anonymous Callbacks

Callbacks introduce additional requirements:

1. Send only to configured or permitted URLs/hostnames; never trust raw `ReplyTo`.
2. Enforce DNS rebinding checks, private IP/network range blocks, and egress redirect policies.
3. TLS must validate server certificates, hostnames, and client certificates if required.
4. Do not forward private security headers/PII to callbacks outside the contract.
5. Protect the callback receiver with authentication/authorization and anti-replay controls.
6. Bound queues/deadlines/retries to prevent unbounded responses or overload.
7. Write correlation logs with proper redaction and retention.

WS-Addressing is an **addressing and correlation protocol**, not a built-in callback authorization policy.

## 14. Testing WS-Addressing in Spring-WS

A test that only asserts the JAXB SOAP Body is correct **does not prove WS-A works**. You must verify **SOAP Headers on the wire**, endpoint mapping, responses/Faults, and routing safety.

### 14.1. Unit Testing That `ActionCallback` Produces the Header

Depending on your Spring-WS version, you can create a SOAP message with `SaajSoapMessageFactory`, apply the callback, and inspect the QName:

```java
import java.net.URI;
import java.util.Iterator;
import javax.xml.namespace.QName;
import org.junit.jupiter.api.Test;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

import static org.junit.jupiter.api.Assertions.*;

class AddressingCallbackTest {
    @Test
    void writesWsAddressingActionHeader() throws Exception {
        SaajSoapMessageFactory factory = new SaajSoapMessageFactory();
        factory.afterPropertiesSet();

        SoapMessage outbound = factory.createWebServiceMessage();
        ActionCallback callback = new ActionCallback(
                URI.create("urn:example:ordering:GetOrderRequest"));

        callback.doWithMessage(outbound);

        QName expected = new QName(
                "http://www.w3.org/2005/08/addressing", "Action");

        boolean found = false;
        Iterator<SoapHeaderElement> headers =
                outbound.getSoapHeader().examineAllHeaderElements();
        while (headers.hasNext()) {
            if (expected.equals(headers.next().getName())) {
                found = true;
                break;
            }
        }
        assertTrue(found, "Expected WS-Addressing Action header");
    }
}
```

This test verifies the **presence of the Action Header with the expected QName**, not yet the action text, `To`/`MessageID`, SOAPAction binding, `ReplyTo`, or security. Expand assertions according to actual serialization, SOAP version, and policy; never assume every `ActionCallback` emits all MAPs by default. If the project uses a message factory other than SAAJ, test that implementation as well.

### 14.2. Verifying Client Request and Response

With `MockWebServiceServer`, you can mock the SOAP payload through `WebServiceTemplate` to verify client mapping. For full WS-A testing, add a request matcher that **reads the SOAP Header** (or captures the serialized SOAP Envelope) and asserts:

```text
Request:
  Envelope namespace = agreed SOAP version
  wsa:Action = input action from WSDL
  wsa:To = allowed logical endpoint
  wsa:MessageID = valid format, unique per policy
  wsa:ReplyTo = anonymous or agreed EPR

Response:
  wsa:Action = output action from WSDL
  wsa:RelatesTo = request MessageID
  Body QName = GetOrderResponse

Fault:
  Contractual SOAP Fault code/detail
  Correct WS-A action/relation if required by profile
```

A matcher that checks only the Body will miss the most common WS-A bugs: **wrong Action or `RelatesTo` not pointing to the right request**.

### 14.3. Behavioral Test Matrix

| Case | Expectation |
| --- | --- |
| Request has valid `Action`, `To`, `MessageID` | Endpoint handles according to contract |
| `wsa` prefix changes while namespace URI remains the same | WS-A Header QName is still recognized properly |
| Header uses WS-A 2004/08 namespace when server expects 2005/08 | Reject or handle via explicit compatibility policy; do not treat as the same QName |
| WS-A Action is valid but Body QName is wrong | Do not execute wrong operation; validation/mapping blocks it |
| Body is valid but Action is unknown | Fault/action mapping error per profile |
| `To` is not an allowed logical endpoint | Reject / do not route to external hosts |
| Duplicate `MessageID` | Apply duplicate/replay policy if required by system |
| Response `RelatesTo` does not match | Do not mismatch to a pending request |
| Response missing `RelatesTo` under mandatory contract | Report compatibility/correlation error |
| Callback receiver gets a late response | Apply timeout/reconciliation; do not update wrong request |
| Non-anonymous `ReplyTo` to private IP | Block per egress/callback policy |
| `FaultTo` points to disallowed host | Do not leak Fault to that host |
| SOAP 1.2 sent to SOAP 1.1 binding | Detect version/transport mismatch |
| Unhandled mandatory WS-A header | SOAP `MustUnderstand` per node/role |
| WS-A header modified after signing | Signature fails if header is in signed parts |
| Spoofed/unverified signed WS-A Header | Do not trust data if security policy fails verification |
| Multiple concurrent requests | Correlation map does not leak across tenants/requests |
| Retry of same business command | New MessageID; idempotency key preserved per policy |
| SOAP Fault with `RelatesTo` | Client matches to right request and classifies Fault |

### 14.4. Integration Testing Over Real Transport

Mock tests alone cannot verify:

- Exact HTTP SOAPAction, Content-Type, and WSDL binding on the wire.
- Reverse proxy handling of `To` and logical routing.
- TLS/mTLS, certificate chain, hostname, and truststore.
- WS-Security signature/timestamp/signed parts on outbound/inbound messages.
- Asynchronous callbacks actually receiving messages at an authorized URL.
- Correlation surviving queues, retries, timeouts, or service restarts.

Maintain a **contract test** using saved SOAP request and response fixtures (without real secrets), plus an end-to-end test against the partner/test harness to verify the entire path.

## 15. Diagnosing Common WS-Addressing Failures

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Server reports unsupported Action | Wrong `wsa:Action`, missing mapping, or WSDL action mismatch | Compare request, output, Fault actions and endpoint mapping |
| `@Action` is not invoked | WS-A mapping not enabled, missing header, or wrong version | Inspect Spring-WS configuration and `wsa:Action` QName |
| HTTP SOAPAction is right but WS-A mapping still fails | HTTP action and `wsa:Action` are two separate things | Capture SOAP Envelope and HTTP headers |
| Server sees `MessageID` but no `ReplyTo` | Client callback does not emit header or contract relies on default | Inspect serialized message/policy; do not infer from API |
| Response cannot match request | Wrong `RelatesTo`, lost request MessageID, or expired pending state | Inspect request–response ID pair |
| Correlation mixes up two tenants | Lookup by ID alone without identity check, or shared state bug | Add identity/signed message verification to matching |
| Gateway sends to unexpected host | Trusting raw `To`/`ReplyTo` or unrestricted redirects | Configure allowlist/outbound egress rules |
| SOAP Fault `MustUnderstand` | Node does not understand mandatory header or WS-A not enabled | Check SOAP version, role/actor, handlers |
| SOAP 1.2 response fails to parse | Message factory is configured for SOAP 1.1 | Check Envelope namespace and Content-Type |
| WS-Security signature fails after adding WS-A | Header modified post-signing or wrong signed parts policy | Check callback/interceptor ordering and signature |
| Callback never arrives | Receiver unpublished/unreachable/unauthorized | Check TLS, URL, firewall, queue, retries |
| Mock tests pass but production fails | Mock asserts only Body, skipping WS-A/transport/security | Add Header assertions and E2E tests |
| Retry creates two orders | Confusing `MessageID` with idempotency key | Verify business idempotency semantics |
| Legacy WSDL uses WS-A 2004/08 | Namespace/action/policy mismatch | Confirm exact version before configuring |

**Useful troubleshooting workflow:** (1) capture the HTTP request and SOAP Envelope with secrets redacted; (2) identify the SOAP version; (3) check WS-A namespace/QName and `Action`; (4) check `To`, `ReplyTo`/`FaultTo`; (5) match `MessageID`–`RelatesTo`; (6) inspect WSDL metadata, security, and routing. Do not edit JAXB/XSD Body definitions when the real cause is a missing `wsa:Action` or broken response correlation.

## 16. Self-Check Exercises

**Q1.** A SOAP request was sent via HTTP POST to the right URL. Is `wsa:To` always redundant?

**Answer:** No. WS-A defines the logical address of the message, which can matter through proxies/intermediaries or when required by the contract. In direct synchronous scenarios it may match the transport URL, yet still must obey policy.

**Q2.** Is `wsa:Action` the same as the HTTP `SOAPAction` header?

**Answer:** No. `wsa:Action` is a SOAP Header element; `SOAPAction` belongs to the SOAP 1.1 HTTP binding. They may be related or required to match by a profile, but they are not automatically the same wire data.

**Q3.** A client sends `MessageID=urn:uuid:A`; the response contains `MessageID=urn:uuid:B` and `RelatesTo=urn:uuid:A`. Does this make sense?

**Answer:** Yes. The response is a separate message so it has a different MessageID, while `RelatesTo` points back to the request.

**Q4.** Can `MessageID` be used as an idempotency key to prevent duplicate orders without any other server logic?

**Answer:** No. MessageID identifies a **message**, whereas idempotency is an application rule for multiple submissions of a logical command. The server/partner must enforce an idempotent mechanism per the contract.

**Q5.** What does `ReplyTo=anonymous` mean in SOAP request-response over HTTP?

**Answer:** It represents the anonymous reply endpoint under the WS-A binding, typically tied to returning the response over the existing request-response channel. It is not a separate client HTTP callback URL.

**Q6.** A client sends `ReplyTo=https://attacker.example.org/callback`. Should the server automatically POST order data there?

**Answer:** No. Only accept authenticated/authorized callbacks with an appropriate egress policy. Receiving a WS-A EPR is not authorization to send data to an arbitrary URL.

**Q7.** Why is `From` not proof of identity?

**Answer:** It is a logical address declared by the message. Authentication and authorization must rely on verified TLS/WS-Security/principals, not raw XML metadata.

**Q8.** The server uses the WS-A 2005/08 namespace, and the client sends `Action` in the 2004/08 namespace with the same local name. Will it match automatically?

**Answer:** No. The QNames have different namespace URIs. Interoperability requires explicit configuration/version negotiation per the contract; never mix the two namespace families.

**Q9.** Does `@Action` in Spring-WS route based on the `GetOrderRequest` JAXB class or based on the WS-A Header?

**Answer:** It routes based on the **WS-Addressing Action** when the appropriate WS-A endpoint mapping is enabled. The Body must still conform to the contract and may be XSD-validated separately.

**Q10.** Is a matching `RelatesTo` enough to trust that a response belongs to the current customer?

**Answer:** Not yet. You must verify security, principal/tenant, signed parts, and pending request state. A matching UUID in XML does not guarantee origin or integrity.

**Q11.** Why is `MockWebServiceServer` checking only the Body insufficient for WS-A?

**Answer:** It misses Header blocks such as `Action`, `MessageID`, `RelatesTo`, `ReplyTo`, `To`, and WS-Security signatures. You need SOAP Header matchers/captures and real integration tests.

**Q12.** If a SOAP callback arrives after a timeout has removed the pending request, should it be assigned to the newest request?

**Answer:** No. Handle orphan/late responses according to a retention/reconciliation policy rather than misassigning by timestamp or operation name.

## Key Takeaways

- **WS-Addressing adds logical addressing and correlation to SOAP messages**, especially useful with gateways, intermediaries, or asynchronous callbacks; it does not replace the transport.
- **`Action` and `To` describe message semantics/destination; `MessageID` identifies each message; `RelatesTo` links responses/Faults to requests**. `ReplyTo`/`FaultTo` are endpoint references.
- **`wsa:Action` is not HTTP `SOAPAction`**, the 2005/08 WS-A namespace is not 2004/08, and SOAP 1.1 is not SOAP 1.2.
- **XSD describes the Body, WSDL/action metadata/policy describe exchange behavior**, and Spring-WS supports mapping/callbacks via appropriate APIs such as `@Action` and `ActionCallback` when configured.
- **Message correlation is neither authentication nor idempotency.** Dedicated WS-Security/TLS/authorization and business retry policies are still required.
- **Non-anonymous EPRs are critical trust boundaries**: control callback URLs, egress, certificates, and transmitted data to prevent SSRF/secret leakage.
- **Test SOAP Headers on the wire**, verifying namespaces, Action, MessageID–RelatesTo, reply/fault routing, security, and Fault handling—not merely successful JAXB Body tests.
