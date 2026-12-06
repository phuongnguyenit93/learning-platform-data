# Action, To, MessageID, ReplyTo, FaultTo, and RelatesTo

**WS-Addressing** adds **addressing, semantic intent, and inter-message relationship** information to the SOAP Header. Rather than looking only at the HTTP URL where a request is posted, integrating parties can determine **which action** the request intends (`Action`), **where it is logically addressed** (`To`), **which message it is** (`MessageID`), **where replies and faults should be sent** (`ReplyTo`/`FaultTo`), and **which message a response answers** (`RelatesTo`).

This lesson belongs to the **WS-Addressing** chapter of the `SPRING_WEB_SERVICES` module. In a **contract-first** architecture using XSD/WSDL, JAXB, `@Endpoint`, and `WebServiceTemplate`, WS-Addressing does not replace the business payload: it adds metadata at the SOAP layer for routing and correlating exchanges—especially when gateways, queues, asynchronous callbacks, or multi-platform partner systems are involved. SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing still need separate organization while coordinating with the addressing policy.

This lesson uses **WS-Addressing 1.0 (W3C, namespace `http://www.w3.org/2005/08/addressing`)** as the primary reference standard, Spring-WS 4.1.x, and Java 17+. **WS-Addressing August 2004** has a different namespace, different cardinality/defaults, and a different compatibility model; never combine headers from both versions in one SOAP Envelope. Java snippets are structural where XSD-generated classes or application beans are required.

## Learning Objectives

After this lesson, you will be able to:

1. Read and explain the six headers: `wsa:Action`, `wsa:To`, `wsa:MessageID`, `wsa:ReplyTo`, `wsa:FaultTo`, and `wsa:RelatesTo`.
2. Distinguish **WS-Addressing Action**, HTTP `SOAPAction`, payload QName, and WS-Addressing reply action.
3. Explain that `ReplyTo`/`FaultTo` contain an **Endpoint Reference (EPR)** rather than just an arbitrary URL string.
4. Describe the request → reply → fault flow and how `MessageID` and `RelatesTo` perform correlation, including anonymous and non-anonymous replies.
5. Use `ActionCallback` in a Spring-WS client and `@Action`/`@Address` with `AnnotationActionEndpointMapping` on the server.
6. Avoid confusing message identifiers with an **idempotency key** or an authenticated user identity.
7. Recognize risks such as **SSRF**, callback injection, data leakage, version namespace mismatches, and WS-Security/XML Signature issues.
8. Build an interoperability test matrix covering SOAP 1.1/1.2, WS-Addressing 1.0/2004, WSDL, and Java/.NET clients.

## 1. Why Does SOAP Need WS-Addressing?

A SOAP client might send a request like this:

~~~text
POST https://partner.example.test/ws/orders
Content-Type: application/soap+xml

SOAP Envelope
  Header: Action, To, MessageID, ReplyTo, FaultTo
  Body:   SubmitOrderRequest
~~~

The **HTTP endpoint URL** specifies where the message is currently transported. **WS-Addressing** attaches message metadata that SOAP intermediaries, gateways, and processors can interpret when forwarding, replying, or issuing Faults.

For example, suppose a partner operates a single gateway receiving all operations at `/ws/orders`:

- Both `SubmitOrder` and `GetOrderStatus` are POSTed to the same URL.
- `wsa:Action` distinguishes message semantics; `wsa:To` identifies the logical destination the message targets.
- `wsa:MessageID` identifies the request so the receiver knows which message it is; the response uses `wsa:RelatesTo` to point back to it.
- `wsa:ReplyTo` specifies where normal responses go; `wsa:FaultTo` chooses the destination for Faults if any occur.
- In a typical synchronous scenario, `ReplyTo=anonymous` allows the response to return over the **same HTTP request-response exchange**.

Without WS-Addressing, SOAP can still perform many request-response calls via SOAP Body, SOAPAction, and WSDL bindings. Thus WS-Addressing is an **additional capability layer** that must be agreed upon with the partner, not a mandatory feature of every SOAP service.

### 1.1. Three Distinct Questions in a SOAP Call

| Question | Answered by | Example |
| --- | --- | --- |
| **Where is the network connecting?** | Transport URL / message sender | `https://partner.example.test/ws/orders` |
| **Which logical target is the message aimed at?** | `wsa:To` | `https://partner.example.test/ws/orders` or a contractual logical destination URI |
| **What does the message mean?** | `wsa:Action` (and payload/WSDL) | `urn:example:orders:v1:SubmitOrder` |

In simple applications, the transport URL and `wsa:To` may match. Behind a proxy/gateway, they can differ because one is the physical transport address and the other is the configured logical address. Do **not** blindly assume a difference is valid or invalid: define a routing/addressing policy and test with the gateway.

## 2. Six Core Message Addressing Properties

WS-Addressing 1.0 defines abstract **message addressing properties** and represents them as SOAP Headers.

| Header | Data | Meaning | Example |
| --- | --- | --- | --- |
| `wsa:Action` | Absolute IRI | Identifies message semantics/type | `urn:example:orders:v1:SubmitOrder` |
| `wsa:To` | Target IRI | Logical address of the message | `https://partner.example.test/ws/orders` |
| `wsa:MessageID` | Identifier IRI | Unique identifier of the **message** | `urn:uuid:11111111-2222-4333-8444-555555555555` |
| `wsa:ReplyTo` | Endpoint Reference | Destination for a **normal reply** | EPR whose Address is the `anonymous` URI |
| `wsa:FaultTo` | Endpoint Reference | Destination for a **SOAP Fault** related to the request | EPR whose Address is a callback URI |
| `wsa:RelatesTo` | IRI + `RelationshipType` | Current message relates to a previous message | Response containing the request's MessageID |

### 2.1. Cardinality in WS-Addressing 1.0

Distinguish **abstract properties** from the **XML elements representing them**:

- `Action` is a **mandatory** property of an addressed message; the `wsa:Action` header represents it.
- `To` may be **omitted in XML**; WS-Addressing 1.0 defines the default destination as the `anonymous` URI. In real HTTP client-server exchanges, writing `To` explicitly is usually preferable for routing auditability and policy compatibility.
- `MessageID` is **optional** in cardinality, but must be supplied when a reply with `RelatesTo` is required under the WS-Addressing request/reply model. Many stacks/policies mandate `MessageID` on all request-response calls; follow the binding and partner agreement.
- `ReplyTo` may be omitted in the SOAP Header; the **default reply endpoint** in 1.0 is an EPR at the `anonymous` URI.
- `FaultTo` may be omitted; for fault responses, destination selection uses `FaultTo` if present, otherwise falling back to the reply endpoint per specification rules.
- `RelatesTo` is repeatable to express relationships to multiple messages; for a **normal reply**, link the originating request using `RelatesTo` when participating in a WS-Addressing reply MEP.

**Do not memorize mechanically** that all six headers must always appear. WSDL metadata, WS-Addressing version, message exchange pattern (MEP), gateway/security policies, and partner rules decide which fields are required in a given case.

### 2.2. These Are IRIs, Not Java Method Names

A valid `Action` is a meaningful IRI identifier in the contract, for example:

~~~text
urn:example:orders:v1:SubmitOrder
~~~

Do not use an unnamespaced, unversioned `"submitOrder"` in a long-lived cross-organization contract. Likewise, do not infer Action from the local part `SubmitOrderRequest` if the WSDL publishes a different URI. The `Action` value is compared as an identifier under specification rules, **not as a URL required to be reachable over HTTP**.

## 3. Example SOAP Request with Action, To, MessageID, ReplyTo, and FaultTo

A SOAP 1.2 request invoking `SubmitOrder`, expecting both reply and fault on the **same HTTP exchange**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<s:Envelope
    xmlns:s="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <s:Header>
    <wsa:Action s:mustUnderstand="true">urn:example:orders:v1:SubmitOrder</wsa:Action>
    <wsa:To s:mustUnderstand="true">https://partner.example.test/ws/orders</wsa:To>
    <wsa:MessageID>urn:uuid:11111111-2222-4333-8444-555555555555</wsa:MessageID>
    <wsa:ReplyTo>
      <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
    </wsa:ReplyTo>
    <wsa:FaultTo>
      <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
    </wsa:FaultTo>
  </s:Header>
  <s:Body>
    <ord:SubmitOrderRequest>
      <ord:requestId>REQ-01</ord:requestId>
      <ord:orderId>ORD-42</ord:orderId>
    </ord:SubmitOrderRequest>
  </s:Body>
</s:Envelope>
~~~

This is **illustrative WS-Addressing XML**, assuming the `SubmitOrderRequest` XSD defines `requestId` and `orderId` in this order. That schema must be defined in the application; XML alone does not form a contract without XSD/WSDL. IRI values inside headers are written **on a single line** to avoid unintended whitespace in simple content; in real applications, use a framework serializer.

**`s:mustUnderstand="true"`** is a SOAP 1.2 attribute. It requires the SOAP node in the target role to understand/process the header; enabling it when the server lacks WS-Addressing configuration can trigger a `MustUnderstand` fault. In SOAP 1.1, the Envelope namespace and the value/representation of `mustUnderstand` differ. **Do not** mix a SOAP 1.1 Envelope with SOAP 1.2 rules.

### 3.1. What Is Payload vs. Metadata?

~~~text
SOAP Envelope
├── Header
│   ├── wsa:Action        → identifies intent / message type
│   ├── wsa:To            → destination URI
│   ├── wsa:MessageID     → request message ID
│   ├── wsa:ReplyTo       → normal response EPR
│   └── wsa:FaultTo       → fault EPR
└── Body
    └── ord:SubmitOrderRequest
        ├── requestId     → business idempotency key
        └── orderId       → business data
~~~

**Key point:** `wsa:MessageID` (identifying a message) and `ord:requestId` (identifying a business intent for deduplication if applicable) solve **two different problems**. A request can be resent with a new MessageID while still representing the same business intent.

## 4. Action: Message Type, Not an HTTP URL

`wsa:Action` is an absolute IRI **identifying message semantics**. For example, a contract may publish:

| Message | WS-Addressing Action |
| --- | --- |
| Input `SubmitOrderRequest` | `urn:example:orders:v1:SubmitOrder` |
| Output `SubmitOrderResponse` | `urn:example:orders:v1:SubmitOrderResponse` |
| Fault `OrderFault` | `urn:example:orders:v1:OrderFault` |

These are **contract-chosen values**, not a rule that every WSDL uses these suffixes. Input, output, and fault actions can differ; never assume the client sends the same Action across every message of an MEP.

### 4.1. Three Easily Confused Concepts

| Component | Location | Meaning |
| --- | --- | --- |
| `wsa:Action` | XML SOAP Header, QName `{http://www.w3.org/2005/08/addressing}Action` | WS-Addressing message semantics |
| HTTP `SOAPAction` | HTTP header in SOAP 1.1 binding | Transport-level intent/action hint; has synchronization rules with WS-A |
| Payload root QName | Root element in SOAP Body | Contract-first XML object read by adapter/JAXB |

A Spring-WS server can route via `@PayloadRoot`, `@SoapAction`, or `@Action` depending on configured `EndpointMapping` beans and their order. **Matching `wsa:Action` does not prove the payload conforms to XSD**; conversely, a **valid payload QName** does not prove the WS-Addressing Action matches the WSDL.

### 4.2. SOAP 1.1 HTTP SOAPAction and wsa:Action

Under the **WS-Addressing 1.0 SOAP Binding**, when using **SOAP 1.1/HTTP** with WS-Addressing:

- The HTTP `SOAPAction` field must be present per the binding.
- Permitted values are **`wsa:Action` enclosed in double quotes** or the **empty string `""`** under specification conditions.
- A `SOAPAction` differing from `wsa:Action` violates the binding and can trigger an `ActionMismatch`/`InvalidAddressingHeader` Fault.

Therefore, do not assume “HTTP SOAPAction and wsa:Action can be set arbitrarily differently”; if the WSDL/partner selects the 1.0 binding policy, you must comply with it. With SOAP 1.2/HTTP, the action is typically conveyed in `Content-Type: application/soap+xml` via the `action` parameter per the SOAP binding; check the policy and consistency requirements with `wsa:Action`.

### 4.3. Action Used for Endpoint Mapping

On a Spring-WS server, `AnnotationActionEndpointMapping` can select a method via `@Action`. An `Action` mismatch among client, gateway, and endpoint can result in **no handler found** even when the XML Body is valid. Check the input message URI published in the WSDL, the WS-A namespace, and the `@Action` mapping before blaming JAXB.

## 5. To: Where the Message Wants to Go

`wsa:To` is the **destination property** of an addressed message:

~~~xml
<wsa:To xmlns:wsa="http://www.w3.org/2005/08/addressing">
  https://partner.example.test/ws/orders
</wsa:To>
~~~

A Spring-WS client using `ActionCallback` typically sets `To` to reflect the **connection URI** unless specified otherwise. However, WS-Addressing is transport-neutral: in systems with reverse proxies or gateways, `To` may also be a logical URI defined by the partner's policy.

### 5.1. To Is Neither ReplyTo Nor Transport URL

~~~mermaid
flowchart LR
    C["Client HTTP sender"] -->|"POST /ws/orders"| G["SOAP Gateway"]
    G -->|"Forward per policy"| S["Order service"]
    C -. "wsa:To = logical URI" .-> G
    G -. "Destination validation" .-> S
~~~

- **Transport URI:** where the sender actually opens the connection.
- **`wsa:To`:** the destination the message asserts it is targeting.
- **`wsa:ReplyTo`:** where **replies** go, not the request destination.
- **`wsa:FaultTo`:** where **faults** go, which may differ from `ReplyTo`.

If a client sends HTTP to gateway A while `wsa:To` names backend B, that is **only valid when gateway and backend have an explicit routing agreement**. Never alter `To` casually to bypass address validation.

### 5.2. Why Must To Be Policy-Checked?

An untrusted request may set `wsa:To` to an external hostname or use a value that causes confusion between gateway and endpoint. Verify that the target URI belongs to an allowed service scope, validate against the routing contract/`@Address` if used, and prevent other components from opening new connections to unvetted URIs.

WS-Addressing 1.0 defines `To` as **optional on the wire**, defaulting to the anonymous destination when absent. Yet in systems requiring exact address matching, omitting `To` may be rejected by policy. **“Syntactically optional” does not mean “the partner service must accept it.”**

## 6. MessageID: Identifies a Message, Does Not Provide Business Deduplication

Example:

~~~xml
<wsa:MessageID xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:11111111-2222-4333-8444-555555555555
</wsa:MessageID>
~~~

The value is an **absolute IRI**, commonly formatted as `urn:uuid:...`. When present, the sender is responsible for generating a unique ID per message according to WS-Addressing policy. When a response must be correlated to a request, the response places the request MessageID in `RelatesTo`.

### 6.1. MessageID and requestId Are Not Interchangeable

| Concept | `wsa:MessageID` | Business `requestId` |
| --- | --- | --- |
| Protocol layer | WS-Addressing SOAP Header | XML Body / application contract |
| Identifies | One message instance/identity | One **business intent** |
| Uniqueness generation | Client/message-id strategy | Client + DB unique constraint per policy |
| Used to link responses | `wsa:RelatesTo` | Can be used to query idempotency status |
| Guarantees exactly-once? | **No** | **Not automatically either**; requires server-side enforcement |
| Can change on retry? | Per retransmission policy; spec allows retransmission with same MessageID | Should **remain constant for the same intent** |

WS-Addressing 1.0 **does not define receiver behavior** when two messages share a MessageID in a way sufficient to guarantee business exactly-once semantics. Never use `MessageID` as the “sole unique key” of an order unless the partner has agreed on duplicate detection and persistence semantics.

### 6.2. Retries, Timeouts, and Ambiguous Outcomes

Suppose `SubmitOrder` commits to the DB, but the response is lost:

~~~text
Request A: wsa:MessageID = urn:uuid:A
           Body.requestId  = REQ-01
Server:    Commit order ORD-42
Network:   Response lost
Client:    Timeout
Retry B:   wsa:MessageID = urn:uuid:B  (may be a new message)
           Body.requestId  = REQ-01   (preserves original intent)
~~~

The server must maintain idempotency storage / a unique constraint on `REQ-01` by business identity to avoid creating another order, regardless of whether a retry reuses or changes the WS-Addressing MessageID. An implementation may choose to keep the same MessageID on protocol retransmission; that policy **does not replace** a business deduplication store.

## 7. ReplyTo: Endpoint Reference for Normal Responses

`wsa:ReplyTo` is not a bare URL text string:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>http://www.w3.org/2005/08/addressing/anonymous</wsa:Address>
</wsa:ReplyTo>
~~~

It is an **Endpoint Reference (EPR)**. An EPR contains an `Address`, and depending on the model, can include **reference parameters** to identify a logical resource/instance at the destination. In Spring-WS, `org.springframework.ws.soap.addressing.core.EndpointReference` represents an EPR; do not reduce it to a plain String and discard reference parameters if the contract needs them.

### 7.1. Anonymous: Returning Over the Same Request-Response Exchange

WS-Addressing 1.0 defines the address:

~~~text
http://www.w3.org/2005/08/addressing/anonymous
~~~

For standard SOAP request-response over HTTP, `ReplyTo=anonymous` implies using the same HTTP response channel for the reply. When `ReplyTo` is omitted in WS-A 1.0, the default reply endpoint is an EPR with Address `anonymous`. This fits synchronous SOAP clients using `WebServiceTemplate.marshalSendAndReceive(...)`.

**Anonymous does not mean an HTTP URL `/anonymous`**. It is a **well-known semantic IRI** defined by WS-Addressing, not a destination you can arbitrarily POST to.

### 7.2. Non-Anonymous: Routing Replies Over Another Channel

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>https://client.example.test/callback/orders</wsa:Address>
</wsa:ReplyTo>
~~~

This is an independent response destination. If the binding/partner supports **out-of-band replies**, the server can send the SOAP response to the callback URI via a new exchange. However, **sending the Header does not automatically create a callback server**:

- The client must expose an HTTPS endpoint to receive callbacks, authenticate the sender, and parse SOAP.
- The server must have an appropriate message sender/delivery mechanism.
- The message exchange pattern/WSDL and timeout/callback policies must permit it.
- The response typically carries `RelatesTo` so the client can match it to the original request.
- Durable correlation state is needed if callbacks arrive later or across service restarts.
- Do not assume a client's synchronous `marshalSendAndReceive(...)` will receive a callback sent later on a separate HTTP request.

**Never treat `ReplyTo` as a caller-chosen URL that the server blindly POSTs to** without security controls; that creates a severe **SSRF** risk (see Section 14.2).

### 7.3. WS-Addressing `none` Differs from `anonymous`

WS-A 1.0 also defines the IRI:

~~~text
http://www.w3.org/2005/08/addressing/none
~~~

`none` describes an EPR that does not receive messages according to EPR delivery rules. It is **not synonymous with** `anonymous`; `anonymous` uses the appropriate channel of the current message exchange. If the contract requires no-response/one-way behavior or callback suppression, design the MEP and `none` semantics properly rather than swapping URIs by guesswork.


## 8. FaultTo: Where SOAP Faults Are Sent

`wsa:FaultTo` is the **Endpoint Reference (EPR)** used for Faults related to the request:

~~~xml
<wsa:FaultTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>https://client.example.test/callback/faults</wsa:Address>
</wsa:FaultTo>
~~~

For example, an integration might route normal replies to `/callback/orders` but SOAP Faults to `/callback/faults`. `ReplyTo` and `FaultTo` can differ; both destinations must be safely controlled and the server must support **out-of-band messaging**.

### 8.1. Selecting Destinations for Replies and Faults

According to WS-Addressing 1.0:

- For a **normal reply**, choose the `ReplyTo` EPR; if no `ReplyTo` header is present, default to `anonymous`.
- For a **fault reply**, choose the `FaultTo` EPR if present; otherwise fall back to the reply endpoint per Core rules.
- With `anonymous` over a suitable HTTP request-response exchange, the reply/fault can return on the **same HTTP exchange**.
- With a **non-anonymous** address, a separate outbound channel is needed if the binding supports it; do not assume every Spring-WS application supports callbacks.
- `none` is not an HTTP URL to POST to; targeting a `none` EPR means no message is dispatched per Core semantics.

`FaultTo` specifies only the **destination for the Fault**, not whether the fault code is `Sender`/`Receiver` or `Client`/`Server`. Error codes, causes, details, destinations, and security policies are separate decisions.

### 8.2. Action for Faults

Under the WS-Addressing 1.0 SOAP Binding, an action identifying a WS-Addressing Fault is:

~~~text
http://www.w3.org/2005/08/addressing/fault
~~~

SOAP-defined faults and application-defined faults may use distinct Actions per the specification/WSDL. Do not attach the same Action to all faults if the partner publishes a different policy. Fault responses should still reference the request via `RelatesTo` when generated under WS-A reply rules.

## 9. RelatesTo: Linking Replies and Faults to Requests

`wsa:RelatesTo` indicates **which prior message the current message relates to**. A reply typically contains:

~~~xml
<wsa:RelatesTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:11111111-2222-4333-8444-555555555555
</wsa:RelatesTo>
~~~

This is the `MessageID` of the **original request**, not the reply's new MessageID and not the business `requestId`.

### 9.1. Three Distinct IDs

| Field | Request | Reply |
| --- | --- | --- |
| `wsa:Action` | `...:SubmitOrder` | `...:SubmitOrderResponse` |
| `wsa:MessageID` | `urn:uuid:11111111-2222-4333-8444-555555555555` | May carry `urn:uuid:aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee` |
| `wsa:RelatesTo` | Typically absent | `urn:uuid:11111111-2222-4333-8444-555555555555` |
| Body `requestId` | `REQ-01` | May echo `REQ-01` |
| Body `orderId` | Command data | Business result |

Sample SOAP 1.2 reply:

~~~xml
<s:Envelope
    xmlns:s="http://www.w3.org/2003/05/soap-envelope"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
  <s:Header>
    <wsa:Action>urn:example:orders:v1:SubmitOrderResponse</wsa:Action>
    <wsa:To>http://www.w3.org/2005/08/addressing/anonymous</wsa:To>
    <wsa:MessageID>urn:uuid:aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee</wsa:MessageID>
    <wsa:RelatesTo>urn:uuid:11111111-2222-4333-8444-555555555555</wsa:RelatesTo>
  </s:Header>
  <s:Body>
    <ord:SubmitOrderResponse>
      <ord:requestId>REQ-01</ord:requestId>
      <ord:orderId>ORD-42</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:SubmitOrderResponse>
  </s:Body>
</s:Envelope>
~~~

`wsa:To=anonymous` in this reply suits a request-response exchange using the same HTTP connection. With a non-anonymous `ReplyTo`, the reply's `To` typically carries the callback address. The reply's `MessageID`, if present, **is a new ID**; `RelatesTo` holds the request ID.

### 9.2. RelationshipType in WS-A 1.0

~~~xml
<wsa:RelatesTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    RelationshipType="http://www.w3.org/2005/08/addressing/reply">
  urn:uuid:11111111-2222-4333-8444-555555555555
</wsa:RelatesTo>
~~~

`RelationshipType` in WS-Addressing 1.0 is an **absolute IRI**; omitting the attribute means the default relationship type `http://www.w3.org/2005/08/addressing/reply`. A message may include multiple `RelatesTo` elements if other relationship types must be expressed.

**Do not use** the August 2004 QName style `RelationshipType="wsa:Reply"` in a WS-A 1.0 message.

### 9.3. Callbacks May Arrive Out of Order

~~~mermaid
sequenceDiagram
    participant C as Callback receiver
    participant S as SOAP Partner
    C->>S: A MessageID=A
    C->>S: B MessageID=B
    C->>S: C MessageID=C
    S-->>C: Reply C RelatesTo=C
    S-->>C: Fault B RelatesTo=B
    S-->>C: Reply A RelatesTo=A
~~~

Letters A/B/C in the diagram are merely **shorthand labels**, not URIs to put on the wire. The client needs a correlation store `MessageID → request state`, TTLs, deduplication, unknown-ID handling, and restart recovery. `RelatesTo` does not authenticate the callback sender; use TLS/mTLS/WS-Security and dedicated policies.

## 10. Synchronous and Asynchronous Request-Response Flows

### 10.1. Anonymous ReplyTo and FaultTo

~~~mermaid
sequenceDiagram
    participant C as WebServiceTemplate
    participant S as Spring-WS Server
    C->>S: Request Action=SubmitOrder, MessageID=req-1
    Note over C,S: ReplyTo=anonymous / FaultTo=anonymous
    alt Success
        S-->>C: HTTP SOAP Reply / RelatesTo=req-1
    else Error
        S-->>C: HTTP SOAP Fault / RelatesTo=req-1
    end
~~~

This model fits `WebServiceTemplate.marshalSendAndReceive(...)`: the client receives the response over the same HTTP exchange.

### 10.2. Out-of-Band Response and Fault

~~~mermaid
sequenceDiagram
    participant C as SOAP Client sender
    participant S as SOAP Server
    participant R as Reply callback
    participant F as Fault callback
    C->>S: Request / MessageID=req-1
    Note over C,S: ReplyTo=R / FaultTo=F
    S-->>C: Transport acknowledgment if binding allows
    alt Success
        S->>R: SOAP Reply / RelatesTo=req-1
        R-->>S: Transport acknowledgment
    else Error
        S->>F: SOAP Fault / RelatesTo=req-1
        F-->>S: Transport acknowledgment
    end
~~~

The initial HTTP acknowledgment **is not equivalent to `SubmitOrderResponse`**. You need a dedicated receiver, callback security, durable state, retry/idempotent consumer support, and MEP agreement. A client waiting synchronously on `marshalSendAndReceive` will not automatically receive a callback delivered later via a separate HTTP request.

### 10.3. Correlation Is Not Exactly-Once

`MessageID`/`RelatesTo` link messages; they are not a transaction mechanism or exactly-once delivery guarantee. For a side-effecting `SubmitOrder`, you need a business `requestId` + unique constraint, outbox/workflow handling, and bounded retries. Never generate a new business `requestId` whenever a client sees a timeout.


## 11. Spring-WS Client: `ActionCallback`

Spring-WS provides `org.springframework.ws.soap.addressing.client.ActionCallback`, a `WebServiceMessageCallback` that sets WS-Addressing headers. Its API offers constructors for `Action`, `AddressingVersion`, and `To`, plus setters for `ReplyTo`/`FaultTo` and the `MessageID` generation strategy.

### 11.1. Sending a Synchronous Request with ActionCallback

Assuming JAXB classes generated from XSD and a `WebServiceTemplate` bean configured with `Jaxb2Marshaller`:

~~~java
import java.net.URI;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.version.Addressing10;

public final class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object submit(SubmitOrderRequest request) {
        URI endpoint = URI.create(
            "https://partner.example.test/ws/orders");
        URI action = URI.create(
            "urn:example:orders:v1:SubmitOrder");

        ActionCallback addressing = new ActionCallback(
            action, new Addressing10(), endpoint);

        return template.marshalSendAndReceive(
            endpoint.toString(),
            request,
            addressing);
    }
}
~~~

`SubmitOrderRequest` is assumed to be a JAXB root or binding-supported `JAXBElement`. `WebServiceTemplate` must have an appropriate marshaller/unmarshaller/sender, and the application must handle SOAP Faults and timeouts separately. The `ActionCallback(URI, AddressingVersion, URI)` constructor belongs to Spring-WS 4.1.x. If `To` is omitted, the callback defaults to the **connection URI**; if `AddressingVersion` is omitted, it defaults to `Addressing10`.

Do not confuse:

- `ActionCallback` (package `soap.addressing.client`) creates WS-Addressing message headers.
- `SoapActionCallback` (package `soap.client.core`) sets SOAPAction at the SOAP transport layer.
- With SOAP 1.1 and WS-Addressing 1.0, the HTTP `SOAPAction` header has binding constraints tied to `wsa:Action`. Inspect actual wire headers under your project's sender/message-factory configuration.

### 11.2. Setting ReplyTo and FaultTo with EndpointReference

~~~java
import java.net.URI;

import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.soap.addressing.core.EndpointReference;
import org.springframework.ws.soap.addressing.version.Addressing10;

URI action = URI.create("urn:example:orders:v1:SubmitOrder");
URI to = URI.create("https://partner.example.test/ws/orders");

ActionCallback callback = new ActionCallback(
    action, new Addressing10(), to);

// Only when an out-of-band MEP and receiver are already designed:
callback.setReplyTo(new EndpointReference(
    URI.create("https://client.example.test/callback/orders")));
callback.setFaultTo(new EndpointReference(
    URI.create("https://client.example.test/callback/faults")));
~~~

`EndpointReference(URI)` creates an EPR with an address; if the partner uses reference parameters or metadata, use appropriate EPR bindings so they are not dropped. These URLs are examples only.

Do **not** enable a non-anonymous `ReplyTo` just because the setter exists in the API. The server must have a message sender/transport for out-of-band replies; the client needs an HTTPS endpoint to receive callbacks, authenticate the sender, and persist durable correlation state if required.

### 11.3. MessageID Strategy

`ActionCallback` provides `setMessageIdStrategy(MessageIdStrategy)`; by default Spring-WS uses `UuidMessageIdStrategy`. That produces convenient message IDs for correlation, **not** business idempotency keys.

A custom strategy for testing or partner requirements must ensure uniqueness, valid IRI format, and thread safety; never reuse a constant MessageID across invocations. Because the callback has setters and is mutable, **create a new callback per invocation** rather than letting threads mutate `ReplyTo`/`FaultTo` on a shared instance.

## 12. Spring-WS Server: `@Action` and `@Address`

`org.springframework.ws.soap.addressing.server.AnnotationActionEndpointMapping` selects an endpoint method by `wsa:Action`. An endpoint can use:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;
import org.springframework.ws.soap.addressing.server.annotation.Address;

@Endpoint
@Address("https://partner.example.test/ws/orders")
public class SubmitOrderEndpoint {
    private final SubmitOrderUseCase useCase;

    public SubmitOrderEndpoint(SubmitOrderUseCase useCase) {
        this.useCase = useCase;
    }

    @Action(
        value = "urn:example:orders:v1:SubmitOrder",
        output = "urn:example:orders:v1:SubmitOrderResponse",
        fault = "urn:example:orders:v1:OrderFault")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        return useCase.submitSoap(request);
    }
}
~~~

`SubmitOrderUseCase`, `submitSoap`, and the JAXB classes are illustrative application types; production endpoints should map JAXB → application command → transactional use case → response DTO. `@Action.value` is the **input Action**; `output` and `fault` specify response/fault Actions when emitted by the mapping.

`@Address` on the class, if declared, matches against the **WS-Addressing destination/`To`**, **not** the Spring MVC servlet URL mapping. When deploying behind a gateway/reverse proxy, align logical and transport addresses so `To` satisfies the policy.

### 12.1. Requirements for `@Action` to Work

Merely adding the annotation **does not guarantee** the dispatcher uses it. Spring-WS must have `AnnotationActionEndpointMapping` and the corresponding WS-Addressing infrastructure active. Configuration depends on how `@EnableWs`, the message dispatcher, Spring Boot, and bean mappings are set up; verify in a test context.

If the application also has `@PayloadRoot` or `@SoapAction` handlers, review **EndpointMapping ordering** and routing conflicts. The mapping selects the method from addressing headers; `EndpointAdapter`/JAXB still reads the Body per the contract. A valid `Action` does not guarantee that the Body QName or content is valid.

~~~text
SOAP Header wsa:Action, wsa:To
      │
      ▼
AnnotationActionEndpointMapping    ← selects method
      │
      ▼
EndpointAdapter / JAXB/OXM         ← XML Body → Java contract DTO
      │
      ▼
@Endpoint                          ← mapper → application service
      │
      ▼
JAXB response / SOAP Fault         ← response action, RelatesTo
~~~

### 12.2. Reading Properties via Typed API

Spring-WS `AddressingVersion` provides an API to read `MessageAddressingProperties` from a `SoapMessage`:

~~~java
import java.net.URI;

import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.soap.addressing.core.EndpointReference;
import org.springframework.ws.soap.addressing.core.MessageAddressingProperties;
import org.springframework.ws.soap.addressing.version.Addressing10;
import org.springframework.ws.soap.addressing.version.AddressingVersion;

// Assumes soapMessage comes from a valid WS-A 1.0 processing flow:
AddressingVersion version = new Addressing10();
MessageAddressingProperties props =
    version.getMessageAddressingProperties(soapMessage);

URI action = props.getAction();
URI to = props.getTo();
URI messageId = props.getMessageId();
EndpointReference replyTo = props.getReplyTo();
EndpointReference faultTo = props.getFaultTo();
URI relatesTo = props.getRelatesTo();
~~~

This is an **illustrative fragment** inside a class/method that already has `soapMessage`, not standalone top-level Java code. `getRelatesTo()` on `MessageAddressingProperties` represents the reply relationship supported by this abstraction; WS-A 1.0 permits multiple relationships, so if an application must process extended relationships, inspect the corresponding XML/binding model.

Do not read `wsa:ReplyTo` as a raw URL string from XML and pass it directly to an HTTP client: both the EPR and outbound policy must be validated separately.

## 13. WSDL/WS-Policy: Publishing Message Actions

Contract-first spans multiple layers:

| Layer | What does it define? |
| --- | --- |
| XSD | `SubmitOrderRequest/SubmitOrderResponse` payloads, fault detail data |
| WSDL | Operations, input/output/fault, SOAP binding, and endpoint |
| WS-Addressing Metadata | `Action` for each input/output/fault |
| WS-Policy and partner agreement | Mandatory WS-Addressing, anonymous/non-anonymous rules, security |
| Spring-WS runtime | `@Action`/`ActionCallback`/mappings/interceptors/senders |

Under W3C WS-Addressing 1.0 Metadata, WSDL 1.1 can use `wsam:Action` in the namespace `http://www.w3.org/2007/05/addressing/metadata`:

~~~xml
<!-- WSDL 1.1 fragment; tns and messages are defined externally. -->
<wsdl:operation name="SubmitOrder"
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:wsam="http://www.w3.org/2007/05/addressing/metadata">
  <wsdl:input message="tns:SubmitOrderInput"
              wsam:Action="urn:example:orders:v1:SubmitOrder"/>
  <wsdl:output message="tns:SubmitOrderOutput"
               wsam:Action="urn:example:orders:v1:SubmitOrderResponse"/>
  <wsdl:fault name="OrderFault"
              message="tns:OrderFaultMessage"
              wsam:Action="urn:example:orders:v1:OrderFault"/>
</wsdl:operation>
~~~

This is **not a complete WSDL**; `tns`, `wsdl:message`, `wsdl:types`/XSD, and binding/service/port declarations must be present. `wsam:Action` is metadata; **declaring it alone does not force every client to send WS-A headers**. Requiring WS-A needs a WS-Policy/addressing assertion or equivalent agreement.

### 13.1. Do Not Guess Action from Java Method Names

W3C Metadata defines **default Action** rules when omitted; the resulting string can depend on `targetNamespace`, `portType`, and message labels. Do not invent a value from `SubmitOrderRequest` or `submit` and treat it as the WSDL contract.

Inspect the published WSDL, compare `wsam:Action` for input/output/fault with `@Action` and wire headers. For SOAP 1.1, also check HTTP `SOAPAction` and `soap:operation/@soapAction` in the binding.

### 13.2. WS-Addressing 1.0 and August 2004 Are Two Different Versions

| Aspect | WS-A 1.0 | August 2004 |
| --- | --- | --- |
| Namespace | `http://www.w3.org/2005/08/addressing` | `http://schemas.xmlsoap.org/ws/2004/08/addressing` |
| Anonymous URI | `http://www.w3.org/2005/08/addressing/anonymous` | `http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous` |
| `RelatesTo/@RelationshipType` | Absolute IRI, defaults to `.../reply` | QName, defaults to `wsa:Reply` |
| Header cardinality/defaults | Per WS-A Core 1.0 + MEP | Per 2004/08 submission |
| Spring-WS version class | `Addressing10` | `Addressing200408` |

Do not switch versions merely by editing the `wsa` prefix or pasting a new namespace: you need the matching `AddressingVersion` class, anonymous URI, relationship type, MEP/binding semantics, and tests. `AnnotationActionEndpointMapping` can support multiple versions depending on configuration, while a partner may support only one.


## 14. WS-Addressing Faults, Security, and Safe Error Disclosure

### 14.1. Key Addressing Faults

The WS-Addressing 1.0 SOAP Binding defines specific fault conditions for Addressing properties, represented as SOAP 1.1 or SOAP 1.2 Faults depending on the binding:

| Condition | Cause | Safe diagnostic step |
| --- | --- | --- |
| Missing mandatory header per binding/MEP | `Action` or required metadata omitted | Check WSDL policy/headers, not just payload |
| `InvalidAddressingHeader` | Malformed header structure or value | Compare WS-A namespace, EPR type, duplicate headers |
| `ActionMismatch` | `wsa:Action` inconsistent with `SOAPAction` per binding | Compare HTTP `SOAPAction` with actual `wsa:Action` |
| `InvalidCardinality` | Multiple headers exceeding allowed cardinality | Check duplicate `Action`/`To`/`MessageID` |
| `DuplicateMessageID` | MessageID treated as duplicate by addressing policy | Do not equate with business idempotency |
| `MessageAddressingHeaderRequired` | Required property is missing | Check MEP, `ReplyTo`, `MessageID` |
| `OnlyAnonymousAddressSupported` | Server supports only anonymous reply endpoints | Use anonymous `ReplyTo` or switch binding |
| `OnlyNonAnonymousAddressSupported` | Profile supports only out-of-band callbacks | Needs callback receiver and policy |
| Valid Action, wrong payload QName | XML contract mismatch | Check XSD/JAXB validation; not just WS-A |
| `wsa:To` mismatches endpoint address | Wrong logical target | Check `@Address`/gateway routing |
| WS-A 1.0 client sends 2004 namespace | Two different versions | Choose the right `AddressingVersion` |

Not every failure produces the **exact same SOAP Fault QName** across all versions or stacks. Requests may be rejected by a gateway/transport **before** the Spring-WS handler runs. During testing, capture **actual wire XML**, SOAP version, subcode, and HTTP status to classify failures.

### 14.2. Untrusted ReplyTo and FaultTo: SSRF Risk

Suppose an attacker sends:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  <wsa:Address>http://127.0.0.1:8080/admin</wsa:Address>
</wsa:ReplyTo>
~~~

If the server opens an HTTP connection to a caller-supplied URI without validation, it can access internal resources, metadata endpoints, or leak data/credentials externally. **WS-Addressing is not a destination authentication mechanism.**

In Spring-WS **4.1.4**, the reference documentation covers **out-of-band destination** controls on HTTP message senders. Senders perform default checks against certain literal loopback/link-local/private IPs and invalid hosts; however, **ordinary hostnames may not be DNS-resolved in the default check** for performance reasons. Consequently, a malicious hostname resolving to an internal IP might bypass literal-IP checks alone.

Apply **defense in depth**:

1. Allow only safe **schemes** (typically HTTPS) and approved hosts/ports.
2. Configure a **`DestinationPolicy` allowlist** on the appropriate message sender when supporting out-of-band replies; do not rely solely on default IP checks.
3. Enforce DNS resolution / DNS rebinding defenses and block internal IP ranges per your threat model; also validate targets after redirects or disable redirects if unnecessary.
4. Require caller authentication and authorization to use a callback URL/profile; never trust `ReplyTo`/`FaultTo` merely because the SOAP XML is schema-valid.
5. Use **per-partner keys/credentials**; never send WS-Security tokens or sensitive data to a callback belonging to another party.
6. Bound timeouts, retry counts, response sizes, and concurrency, and log normalized hosts.
7. Verify reference parameters (if present) do not contain control payloads or untrusted tokens.
8. Emit telemetry when a callback destination is rejected, while ensuring public faults do not disclose internal topology.

An illustrative **policy description**:

~~~text
allowed callback schemes: https
allowed callback hosts: callbacks.partner-a.example, callbacks.partner-b.example
allowed ports: 443
redirects: deny unless explicitly reviewed
private / loopback / link-local destinations: deny
max callback attempts: bounded, with backoff
sender credentials: per partner profile
~~~

Do not mistake this for a concrete `DestinationPolicy` Java API implementation; implement and register policies according to your actual Spring-WS sender rather than guessing setter names. Allowlists should be independent of SOAP input; if callers are allowed to register dynamic callback URLs, require an explicit verification/activation workflow.

### 14.3. WS-Security and Addressing Headers

WS-Addressing specifies **where to send and how to correlate**; it does not provide integrity or authentication on its own. An attacker could modify:

- `wsa:Action` → route to another operation if headers are unprotected;
- `wsa:To` → alter destination routing;
- `wsa:ReplyTo`/`wsa:FaultTo` → redirect responses containing data elsewhere;
- `wsa:MessageID`/`wsa:RelatesTo` → spoof correlation or bind messages falsely.

In environments using WS-Security (e.g., `Wss4jSecurityInterceptor`), verify signatures, timestamps, and tokens per policy. Ensure **critical addressing headers and the SOAP Body are integrity-protected per your threat model**, and ensure endpoints consume the **exact XML nodes that were verified** to avoid XML Signature wrapping.

**The presence of a WS-Security Header does not mean the signature is valid.** TLS/mTLS secures the transport channel and validates certificates at the transport layer, but does not carry XML signatures across SOAP intermediaries. Choosing transport security, message security, or both depends on the message path and security requirements.

### 14.4. MessageID Is Neither a Credential Nor Automatic Anti-Replay

`MessageID` typically uses a UUID URI for correlation. It is **not a session token, password, authorization grant, or certificate**. A request can be replayed with the same MessageID or a new MessageID; if replay protection is needed, enforce dedicated policies covering signatures, timestamps, nonces, time windows, duplicate detection, and durable state. If an operation has side effects, **server-side idempotency** remains a separate layer.

### 14.5. SOAP Faults Must Disclose Safely

When `wsa:Action` is invalid or `To` is rejected, the public SOAP Fault should give the client enough information to fix configuration, without exposing:

- stack traces, Java class names, or SQL;
- private keys, tokens, or SOAP signatures;
- internal hostnames/IPs or blocked admin URLs;
- full XML Headers/Bodies containing sensitive data.

Use standard SOAP/WS-A fault codes, WSDL/XSD-published fault details if needed by partners, and harmless correlation IDs. For TLS/HTTP-layer failures before the SOAP parser, there may be **no SOAP Fault**; clients must handle transport errors separately.

## 15. Testing and Debugging WS-Addressing

### 15.1. Mandatory Test Matrix

| Test case | Expectation | What is verified |
| --- | --- | --- |
| Valid input Action + valid payload QName | Maps to `@Action` handler | Action mapping + JAXB |
| Valid input Action, wrong payload root | Rejected by XSD/adapter | Not confusing Action with Body |
| Change Action URI, keep payload | Does not route to wrong operation | EndpointMapping |
| Change To, keep Action | Rejected or routed per gateway policy | `@Address`/destination |
| Omitted To in mandatory profile | Fault/rejection per policy | Optional syntax ≠ required MEP |
| Request MessageID with valid URI | Response `RelatesTo` matches ID | Correlation |
| Response carries new MessageID | Does not overwrite request ID | Two distinct IDs |
| Omitted ReplyTo (WS-A 1.0) | Defaults to anonymous per policy | Default reply endpoint |
| Anonymous ReplyTo | Reply returns on same exchange | HTTP request-response |
| Non-anonymous ReplyTo | Out-of-band when supported | Callback transport |
| Non-anonymous FaultTo | Fault goes to right receiver | Fault routing |
| Omitted FaultTo | Falls back to ReplyTo per rules | Default fault endpoint |
| ReplyTo none | Not dispatched as normal callback | EPR `none` semantics |
| Wrong/unknown RelatesTo ID | Not mismatched to a request | Correlation store |
| Missing RelatesTo on response when required | Validation/test failure | MEP compliance |
| Default 1.0 RelationshipType | Valid reply IRI | Not using 2004 QName |
| WS-A 2004 header to 1.0-only server | Properly rejected | Namespace/version |
| SOAP 1.1 SOAPAction mismatches Action | ActionMismatch/invalid addressing behavior | Binding compliance |
| SOAP 1.2 action parameter mismatches | Handled per binding/policy | SOAP 1.2 action consistency |
| Loopback/private callback URL | Blocked | SSRF defaults/policy |
| Callback host redirects to private IP | Blocked per threat model | Redirect/DNS policy |
| Callback lacks valid signature/token | Business logic not executed | WS-Security/TLS |
| Two callbacks arrive out of order | Correct request correlated | Multi-request consistency |
| Java and .NET clients | Consistent Action/To/RelatesTo | Interoperability |
| SOAP Fault after DB commit | Client retry causes no duplicate effect | Idempotency |

### 15.2. Testing the Server with Spring-WS Test

`MockWebServiceClient` passes payloads through the dispatcher in the test context and is suitable for verifying `@Action` mapping when the request creator attaches WS-Addressing Headers to the `SoapMessage`. A sound conceptual test skeleton:

~~~java
// Pseudocode test setup:
MockWebServiceClient client =
    MockWebServiceClient.createClient(applicationContext);

// 1. Create SubmitOrderRequest XML payload.
// 2. In RequestCreator/callback, attach
//    wsa:Action, wsa:To, wsa:MessageID for WS-A 1.0.
// 3. Send via client.sendRequest(requestCreator).
// 4. Expect SOAP success or Fault per policy.
// 5. Use a SOAP-aware ResponseMatcher to verify
//    wsa:RelatesTo equals request MessageID and output Action.
~~~

This skeleton uses comments rather than supplying a complete `RequestCreator`; avoid copying non-existent mock APIs. Standard `withPayload(...)` describes only the Body payload; **never** conclude WS-Addressing Headers were generated if the test did not actually add them. When mappings, adapters, or validators differ, the test context configuration must match the production server.

### 15.3. Testing the Spring-WS Client with MockWebServiceServer

`MockWebServiceServer` can verify that `WebServiceTemplate` with `ActionCallback` marshals the Body and adds the expected headers. For tests inspecting SOAP Headers:

- Verify exact `wsa:Action` QName and text URI.
- Verify `wsa:To` matches the connection URI or override.
- Verify `wsa:MessageID` is an absolute URI and uniquely generated.
- Verify `ReplyTo`/`FaultTo` EPR Addresses per profile.
- Return an XML response with `RelatesTo` and verify correlation.
- Produce a WS-A Fault and verify the client classifies the SOAP Fault instead of forcing a JAXB success DTO.

A mock server running sequential checks does not prove multithreaded callback dispatchers or HTTP sender safety. For asynchronous callbacks, test a real HTTP receiver, SSL, allowlists, workers/queues, restarts, and retries.

### 15.4. Write QName/Namespace-Aware Tests, Not Raw Prefix Checks

Do not write:

~~~java
// Fragile: serializer may rename prefix wsa to ns4.
assertTrue(xml.contains("<wsa:RelatesTo>urn:uuid:..."));
~~~

Parse the SOAP XML with a safe parser, match the QName `{http://www.w3.org/2005/08/addressing}RelatesTo`, verify the IRI text, and verify that each `wsa:ReplyTo`/`wsa:FaultTo` contains the expected `wsa:Address`. In WS-A 1.0, `RelationshipType` must be an absolute IRI per the spec; do not parse it as a 2004 QName.

### 15.5. Diagnostic Steps in Order

1. Verify **SOAP Envelope version**, Content-Type, and HTTP `SOAPAction`.
2. Check whether the namespace is **WS-Addressing 1.0 or August 2004**.
3. Read input `wsa:Action` and compare against WSDL metadata/`@Action`.
4. Read `wsa:To` and compare against endpoint URI/`@Address`/gateway policy.
5. Verify `wsa:MessageID` presence and format per MEP.
6. Check `ReplyTo`, `FaultTo`, anonymous/none/non-anonymous, and receiver capability.
7. On failure, inspect the SOAP Fault/subcode, but **do not** infer DB rollback.
8. If a reply fails to match, compare `wsa:RelatesTo` with the request MessageID.
9. Check WS-Security signatures/timestamps/certificates and callback policies.
10. Compare raw wire XML (with secrets redacted), Java/.NET tests, and the actual WSDL.

## 16. Anti-Patterns and Practice Exercises

### 16.1. Designs to Avoid

| Anti-pattern | Why it is dangerous | Better design |
| --- | --- | --- |
| Treating Action = SOAPAction = payload QName | Three distinct mechanisms | Align with WSDL/binding |
| Matching prefix `wsa` instead of namespace URI | XML serializers renaming prefixes break checks | Match expanded QName |
| Sending WS-A 2004 namespace to a 1.0 endpoint | Incompatible header standards | Configure matching `AddressingVersion` |
| Setting To from untrusted input on every call | Routing confusion, SSRF | Allowlist/gateway policy |
| Allowing arbitrary ReplyTo/FaultTo URLs | SSRF, data exfiltration | `DestinationPolicy` + TLS/auth |
| Treating anonymous as a real HTTP endpoint | Misunderstands special IRI | Use same-MEP response channel |
| Using MessageID as sole business idempotency key | No exactly-once guarantee | Business `requestId` + uniqueness |
| Treating RelatesTo as authenticated identity | Callback spoofing | WS-Security/TLS + correlation store |
| Not persisting state for long-running callbacks | Late replies cannot be recognized | Durable correlation state |
| Choosing non-anonymous ReplyTo while expecting sync response | Client hangs or times out | Design explicit callback MEP |
| Hardcoding same Action for input/output/fault | Misrouting | Define separately in WSDL |
| Adding `@Action` without configuring mapping | Method never gets routed | Test `AnnotationActionEndpointMapping` |
| Assuming ActionCallback configures WS-Security | Signatures/tokens are not added automatically | Dedicated security interceptor/policy |
| Ignoring SOAPAction mismatch | WS-A protocol fault | Enforce SOAP 1.1 binding rules |
| Logging full headers with tokens/PII | Data leakage | Scoped logging with secret redaction |
| Testing only success Body | Misses reply/fault correlation | SOAP-aware + interoperability tests |

### 16.2. Exercises

**Exercise 1 — Action and To.** Two requests hit the same `/ws/orders`, but one uses Action `SubmitOrder` and the other uses `GetOrderStatus`. Explain what Action provides and what To identifies.

**Exercise 2 — MessageID.** A client retries `SubmitOrder` after a timeout and generates a new MessageID. Why must the server still rely on a business `requestId`/idempotency store to prevent duplicate orders?

**Exercise 3 — ReplyTo.** A request sets `ReplyTo=anonymous`. Which channel carries the response? If changed to `https://client.example.test/replies`, what must client and server add?

**Exercise 4 — FaultTo.** When `FaultTo` is absent but `ReplyTo` is present, what rule routes the Fault? Can `FaultTo` change `Sender` into `Receiver`?

**Exercise 5 — RelatesTo.** A request has MessageID `urn:uuid:11111111-2222-4333-8444-555555555555`; the response generates MessageID `urn:uuid:aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee`. What value should the response's `RelatesTo` header carry?

**Exercise 6 — RelationshipType.** Why should `RelationshipType="wsa:Reply"` valid in a 2004/08 profile not be carried over directly into WS-A 1.0?

**Exercise 7 — Spring-WS.** Write an example of `new ActionCallback(URI, new Addressing10(), to)`. Compare it with `SoapActionCallback` and check SOAP 1.1 `SOAPAction` if both are configured.

**Exercise 8 — @Action.** The server routes via `@Action("urn:...:SubmitOrder")`, but a client sends the right payload QName with the wrong Action. Where should the failure be diagnosed?

**Exercise 9 — Callback security.** One client sends `FaultTo=http://169.254.169.254/...` and another sends a DNS hostname resolving to that IP. Why must both be strictly validated?

**Exercise 10 — Fault after commit.** A client receives a SOAP Fault/timeout after `SubmitOrder` and wants to send a new business `requestId`. Why is this dangerous?

### 16.3. Brief Answer Hints

- Exercise 1: Action identifies semantics; To indicates destination. Neither replaces payload QName/XSD.
- Exercise 2: MessageID only identifies a message; the server still needs deduplication state for the business intent.
- Exercise 3: Anonymous uses the appropriate response channel; non-anonymous requires a callback receiver, binding support, security, and durable correlation.
- Exercise 4: Uses the reply endpoint per Core when `FaultTo` is absent; fault codes reflect the error type, independent of destination.
- Exercise 5: `RelatesTo` takes the **request MessageID** `urn:uuid:11111111-2222-4333-8444-555555555555`.
- Exercise 6: Version 1.0 uses an IRI `RelationshipType`; 2004 uses a QName.
- Exercise 7: `ActionCallback` creates WS-Addressing headers; `SoapActionCallback` sets the transport action and must obey the binding.
- Exercise 8: Check WS-A Action, addressing namespace/version, mapping/`@Action`, mapping order, and then Body/XSD.
- Exercise 9: Block both literal IPs and DNS hosts resolving to internal targets; enforce allowlist/redirect/DNS controls.
- Exercise 10: The first request may already have committed; keep the same idempotency key and query status instead of creating a new intent.

## References

- [W3C — WS-Addressing 1.0 Core](https://www.w3.org/TR/ws-addr-core/): six addressing properties, EPR, anonymous/none, reply rules, and `RelatesTo`.
- [W3C — WS-Addressing 1.0 SOAP Binding](https://www.w3.org/TR/ws-addr-soap/): SOAP 1.1/1.2, SOAPAction matching, and addressing faults.
- [W3C — WS-Addressing 1.0 Metadata](https://www.w3.org/TR/ws-addr-wsdl/): `wsam:Action`, WSDL/WS-Policy, and MEPs.
- [WS-Addressing August 2004 Submission](https://www.w3.org/submissions/ws-addressing/): `2004/08` version and namespace differences.
- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): WS-Addressing client/server and out-of-band destination protection.
- [Spring-WS API — ActionCallback](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/client/ActionCallback.html): constructors, `setReplyTo`, `setFaultTo`, and MessageID strategy.
- [Spring-WS API — AnnotationActionEndpointMapping](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/server/AnnotationActionEndpointMapping.html): `@Action`/`@Address` routing.
- [Spring-WS API — @Action](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/server/annotation/Action.html): `value`, `output`, `fault`.
- [Spring-WS API — EndpointReference](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/core/EndpointReference.html): EPR `Address` and reference parameters.
- [Spring-WS API — AddressingVersion](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/addressing/version/AddressingVersion.html): reading/adding Message Addressing Properties by version.

**Key takeaway:** **`Action` states what the message intends to do; `To` states where the message is targeted; `MessageID` identifies the request message; `ReplyTo`/`FaultTo` choose where replies or faults go; `RelatesTo` links replies/faults back to the original request.** Align version namespaces, SOAP bindings, XSD/WSDL, and Spring-WS mappings; control non-anonymous callback destinations via security policies; never treat MessageID as idempotency or authorization; and test success, Fault, timeout, and out-of-band reply paths.
