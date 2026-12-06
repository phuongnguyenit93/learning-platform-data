# Same-Channel Replies, Out-of-Band Replies, and Version-Based Support Scope

## 1. The Problem: Where Does the SOAP Response Return?

In Spring Web Services (Spring-WS), SOAP services are typically built **contract-first**: XSD/WSDL defines message structures and operations, JAXB/OXM handles XML–Java binding, and `@Endpoint` and `WebServiceTemplate` handle server and client roles. In enterprise integrations, messages must also follow SOAP Fault rules, interceptors, WS-Security, certificates, and bilateral interoperability rules.

Standard HTTP request–response has a very straightforward flow:

~~~text
Client --HTTP POST SOAP request--> Server
Client <--HTTP response SOAP Body-- Server
~~~

However, some systems accept a request and return the result to a **different callback address**:

~~~text
Client --HTTP POST request--> Server
Client <--HTTP 202 Accepted-- Server

Client callback listener <--HTTP POST SOAP result-- Server
Client callback listener --HTTP acknowledgment--> Server
~~~

Both patterns involve **WS-Addressing**, specifically the `ReplyTo` and `FaultTo` addresses in the SOAP Header. Yet WS-Addressing provides only **routing and message-correlation metadata**; it does not turn `WebServiceTemplate` into a callback-receiving server, create a durable queue, or guarantee that a callback will arrive.

This lesson belongs to the **WS-Addressing** chapter, covering **“Same-Channel Replies, Out-of-Band Replies, and Version-Based Support Scope.”** The focus is on distinguishing the two transport patterns, defining support scope in a concrete Spring-WS deployment, and avoiding confusion between WS-Addressing revisions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **same-channel reply** from **out-of-band reply**.
2. Read `To`, `Action`, `MessageID`, `ReplyTo`, `FaultTo`, and `RelatesTo` in their proper namespaces.
3. Understand `anonymous` versus non-anonymous callback addresses without confusing them with HTTP SOAP endpoints.
4. Map WS-Addressing 1.0 (W3C 2005/08) and the 2004/08 version using namespace/URI tables.
5. Know the boundaries between WS-Addressing Headers, SOAP 1.1/1.2 HTTP bindings, and framework capabilities.
6. Organize Spring-WS clients/servers to receive or send correlated callbacks.
7. Verify WS-Addressing actions, routing, reply/fault channels, security, and compatibility.
8. Design tests for success responses, SOAP Faults, late callbacks, duplicates, and wrong versions.

## 2. What Information Does WS-Addressing Define?

WS-Addressing is a specification suite adding **message addressing properties (MAPs)** and **endpoint references (EPRs)** to SOAP. It lets a message describe:

- **Where** it is sent?
- **Which action/operation** it represents?
- Does it carry a **unique identifier**?
- When a result is returned, **where should it go**?
- On error, **where should the Fault go**?
- Which **request** does a response relate to?

Commonly used properties:

| WS-Addressing property | Typical SOAP Header | Meaning |
|---|---|---|
| Destination | `wsa:To` | Logical destination of the current message |
| Action | `wsa:Action` | Action URI identifying message semantics |
| Message ID | `wsa:MessageID` | Message identifier for correlation/deduplication |
| Reply endpoint | `wsa:ReplyTo` | Endpoint reference receiving replies |
| Fault endpoint | `wsa:FaultTo` | Endpoint reference receiving Faults |
| Relationship | `wsa:RelatesTo` | Links reply/Fault to a prior message |
| From | `wsa:From` | Logical source, when used by contract/policy |

Not every property is mandatory in every MEP and every revision. **Actual mandatory requirements** depend on WS-Addressing Core, SOAP binding, WSDL/policy, action mappings, and response style.

### 2.1. An Endpoint Reference Is Not Just a URL String

A `ReplyTo` is typically an **EPR**:

~~~xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        https://client.example.test/soap/callbacks/orders
    </wsa:Address>
</wsa:ReplyTo>
~~~

An EPR may also carry **reference parameters** and metadata depending on revision/contract. Therefore, never build a parser that takes the text content of the entire `ReplyTo` element and assumes it is just a URL; read `Address` properly along with policies governing accompanying parameters.

### 2.2. SOAP Envelope and WS-Addressing Headers Are Different Namespaces

SOAP 1.1 example:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action>urn:example:orders:action:GetOrder</wsa:Action>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

There are three QName layers:

1. SOAP Envelope/Body: `http://schemas.xmlsoap.org/soap/envelope/`.
2. WS-Addressing MAPs: `http://www.w3.org/2005/08/addressing`.
3. Business payload: `urn:example:orders:v1`.

Renaming prefix `wsa` to `a` while keeping the namespace URI unchanged only changes representation, not QName. Changing the namespace from WS-Addressing 1.0 to 2004/08, however, **switches protocol revisions** and must never be treated like a simple prefix edit.

## 3. Terminology: Channel, Connection, Endpoint, and Operation

In this lesson:

| Concept | How to understand it |
|---|---|
| **Same-channel** | Reply returns in the HTTP response of the **current request** |
| **Different-channel / out-of-band** | Reply is sent as a **new SOAP message** to another endpoint, usually via a new HTTP POST |
| **Anonymous ReplyTo** | Reply endpoint representing the same-channel response path per supported binding rules |
| **Non-anonymous ReplyTo** | Reply endpoint with an explicit address such as an HTTPS callback URL |
| **FaultTo** | Logical address receiving Faults; may differ from `ReplyTo` per policy |
| **MEP** | Message Exchange Pattern: message interaction pattern, e.g., request–response |
| **Callback listener** | Client-side service receiving incoming SOAP replies on a separate connection |
| **Correlation** | Matching response/Fault to request via `MessageID` and `RelatesTo` |
| **Business async** | Long-running business processing via jobs/queues; does not automatically imply out-of-band replies |

**Channel** here means the relationship between HTTP/SOAP request and response, not a RabbitMQ or JMS channel. An out-of-band response typically uses a new HTTP connection rather than the TCP socket opened by the caller for the initial request.

### 3.1. Same-Channel Replies Can Still Be Handled Asynchronously Inside the Server

A server can use a thread pool to process a request and still return the HTTP response over the original connection. From the client's perspective, that remains a **same-channel reply**.

Conversely, a server that accepts a request, returns HTTP 202, and sends a callback 10 seconds later is a **different-channel reply**. That requires a callback-receiving endpoint and dedicated correlation state.

### 3.2. HTTP 202 Does Not Prove Asynchronous Processing Succeeded

`202 Accepted` is often used in one-way or accepted-for-later-delivery patterns, yet:

- It does not prove the server succeeded in business processing.
- It does not prove the callback will ever arrive.
- It does not prove the message was durably persisted.
- It is not equivalent to a SOAP success payload.
- It can also appear in other transport patterns depending on contract.

Applications must distinguish **“request accepted for processing”** from **“business operation completed.”**

## 4. Same-Channel: Anonymous `ReplyTo`

In WS-Addressing 1.0, the standard anonymous address is:

~~~text
http://www.w3.org/2005/08/addressing/anonymous
~~~

When a request–response exchange uses the anonymous reply endpoint, the SOAP reply returns over the transport's **existing reply channel**. For HTTP, that is the HTTP response to the POST request.

~~~mermaid
sequenceDiagram
    participant C as Spring-WS SOAP client
    participant S as SOAP server
    C->>S: HTTP POST + SOAP Request / wsa:ReplyTo anonymous
    S->>S: Validate XSD, run business logic
    S-->>C: HTTP response + SOAP Response / wsa:RelatesTo
    C->>C: JAXB unmarshal and check correlation
~~~

### 4.1. Illustrative SOAP Request

Example in WS-Addressing **1.0** with a SOAP 1.1 Envelope:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:To>
            https://partner.example.test/ws/orders
        </wsa:To>
        <wsa:Action>
            urn:example:orders:action:GetOrder
        </wsa:Action>
        <wsa:MessageID>
            urn:uuid:9ef4cf3a-8ab7-4e27-8f36-252ed852b581
        </wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>
                http://www.w3.org/2005/08/addressing/anonymous
            </wsa:Address>
        </wsa:ReplyTo>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

`wsa:To` is the logical address of the request; the URI inside `wsa:ReplyTo/wsa:Address` is a special anonymous token, **not** an HTTP URL the client should try to POST to.

Do not interpret anonymous as “no sender” or “unauthenticated.” It governs **transport-bound reply addressing**, not authentication.

### 4.2. The Response Normally Rides Inside the HTTP Response

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action>
            urn:example:orders:action:GetOrderResponse
        </wsa:Action>
        <wsa:RelatesTo>
            urn:uuid:9ef4cf3a-8ab7-4e27-8f36-252ed852b581
        </wsa:RelatesTo>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
~~~

This response carries `wsa:RelatesTo` pointing to the request `MessageID`. When a response must be correlated, never rely solely on `orderId` or an HTTP connection ID to prove which request it answers.

### 4.3. Advantages and Limitations

**Advantages:**

- Easy integration with `WebServiceTemplate.marshalSendAndReceive(...)`.
- Client does not need to expose an HTTP listener for callbacks from the Internet.
- SOAP Faults travel on the same HTTP response.
- Operations, TLS egress, and proxy setups are simpler.

**Limitations:**

- Caller waits for the response throughout server processing.
- Prone to response/read timeouts on long-running operations.
- A synchronous call ties up a thread/connection until completion.
- Cannot handle “accept work now, return results hours later” without changing the MEP/protocol.

### 4.4. Is an Omitted `ReplyTo` Always Equivalent to Anonymous?

In WS-Addressing 1.0 Core, for a request–response exchange, an omitted `ReplyTo` has a contextual default of the anonymous endpoint. However, **never rely on that rule when WSDL/policy or a specific stack requires the Header explicitly**. Some integration gateways strictly validate the MAP set and mandate an explicit `ReplyTo`.

Omitting the header, using the 1.0 anonymous URI, or using the 2004/08 anonymous URI are **three forms that must be checked against revision/policy**, not assumed universally equivalent across all partners.

## 5. Same-Channel SOAP Fault: Still a Reply, Just an Error

Same-channel does not require the response to carry a successful business payload. If the server finds the request violates the contract, it can return a SOAP Fault over the current HTTP response.

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <soap:Header>
        <wsa:Action>
            http://www.w3.org/2005/08/addressing/fault
        </wsa:Action>
        <wsa:RelatesTo>
            urn:uuid:9ef4cf3a-8ab7-4e27-8f36-252ed852b581
        </wsa:RelatesTo>
    </soap:Header>
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid GetOrderRequest</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
~~~

This is an **illustrative Fault** for WS-Addressing 1.0 with SOAP 1.1. In production systems, the error's `Action` must match the Fault type and WS-A/WSDL/binding rules; never assume all SOAP Faults across all services share one action if specific Fault actions are declared.

SOAP 1.2 Faults use `Code`, `Reason`, and different syntax. Never feed a SOAP 1.1 Fault XML to a client accepting only SOAP 1.2 and conclude WS-Addressing is broken.

### 5.1. `FaultTo` Can Affect Error Destinations

If a request carries an explicit, valid `FaultTo`, contract/policy may route Faults there instead of `ReplyTo`. If `FaultTo` is absent, WS-A defines default fallback rules to the reply endpoint per revision. Therefore, **never assume errors always go to the same destination as success replies**.

On a Spring-WS client, `FaultMessageResolver` and `ClientInterceptor.handleFault` handle Faults **received on `WebServiceTemplate`'s channel**. When Faults are delivered via an out-of-band callback, a dedicated **receiver endpoint** is required—you cannot expect the original `marshalSendAndReceive` call to receive them.

## 6. Different-Channel: `ReplyTo` with a Callback URL

In a request requiring out-of-band delivery, the client may send:

~~~xml
<wsa:ReplyTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        https://client.example.test/ws/callback/orders
    </wsa:Address>
</wsa:ReplyTo>
~~~

This is a **non-anonymous reply endpoint**. In a model genuinely supporting callbacks, the server dispatches the SOAP response as a new message to that URL, usually via a new HTTP POST.

~~~mermaid
sequenceDiagram
    participant A as Requesting client
    participant S as Partner SOAP server
    participant Q as Job store / queue
    participant C as Client callback SOAP endpoint
    A->>S: POST GetOrderRequest / MessageID / callback ReplyTo
    S->>Q: Persist job and correlation
    S-->>A: HTTP 202 / acknowledgment per contract
    Q-->>S: Processing complete
    S->>C: POST GetOrderResponse / RelatesTo MessageID
    C->>C: Authenticate, correlate, process result
    C-->>S: HTTP acknowledgment
~~~

**This diagram depicts one viable architecture, not a built-in automatic feature triggered merely by putting `ReplyTo` in the SOAP Header.** Many Spring-WS installations operate strictly anonymous/same-channel request–response; non-anonymous replies require extra routing software, HTTP listeners, and security policies.

### 6.1. Illustrative Request

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:To>
            https://partner.example.test/ws/orders
        </wsa:To>
        <wsa:Action>
            urn:example:orders:action:ProcessOrder
        </wsa:Action>
        <wsa:MessageID>
            urn:uuid:4073d98d-47da-4ff6-b8a0-5d509f60f594
        </wsa:MessageID>
        <wsa:ReplyTo>
            <wsa:Address>
                https://client.example.test/ws/callback/orders
            </wsa:Address>
        </wsa:ReplyTo>
        <wsa:FaultTo>
            <wsa:Address>
                https://client.example.test/ws/callback/faults
            </wsa:Address>
        </wsa:FaultTo>
    </soap:Header>
    <soap:Body>
        <ord:ProcessOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:ProcessOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

`ProcessOrderRequest` and the action URIs here are only a **hypothetical contract for this scenario**. Real projects must define them clearly in XSD/WSDL; never tack a callback `ReplyTo` onto `GetOrder` if the partner supports only same-channel replies.

### 6.2. Illustrative Callback Response

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:To>
            https://client.example.test/ws/callback/orders
        </wsa:To>
        <wsa:Action>
            urn:example:orders:action:ProcessOrderResponse
        </wsa:Action>
        <wsa:RelatesTo>
            urn:uuid:4073d98d-47da-4ff6-b8a0-5d509f60f594
        </wsa:RelatesTo>
        <wsa:MessageID>
            urn:uuid:8c707bb5-22a4-4273-b7c6-b0b016768090
        </wsa:MessageID>
    </soap:Header>
    <soap:Body>
        <ord:ProcessOrderResponse>
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:status>COMPLETED</ord:status>
        </ord:ProcessOrderResponse>
    </soap:Body>
</soap:Envelope>
~~~

For this XML to be **schema-valid**, the XSD must declare `ProcessOrderResponse` and its child elements with exact QNames/types, which cannot be inferred from the `GetOrder` example in Section 4.

**Correlation core:** the callback response's `wsa:RelatesTo` holds the **request's MessageID**, not the response's MessageID. The response's own `MessageID` identifies that response message for tracking/deduplication per policy.

### 6.3. The Callback Receiver Sits on the “Client” Side, Yet Acts as a SOAP Server

The application initiating the request may simultaneously need to **expose a SOAP endpoint**:

~~~text
Application A:
   Outbound: WebServiceTemplate -> Partner B
   Inbound:  MessageDispatcherServlet/@Endpoint <- Partner B callback
~~~

In terms of roles, A is the **consumer of `ProcessOrder`** and the **provider of the callback endpoint**. Neither role springs into existence automatically from a single `WebServiceTemplate` bean.

If the callback listener is unreachable from the partner (firewall/NAT/DNS/TLS), Server B cannot deliver results even though the outbound request was accepted.

## 7. Same-Channel vs. Different-Channel: Decision Matrix

| Criterion | Same-channel | Different-channel |
|---|---|---|
| `ReplyTo` | Anonymous per revision/contract | Non-anonymous URL/EPR |
| Initial HTTP response | Contains SOAP response or Fault | May be only an acknowledgment (e.g., 202) |
| Who opens the connection receiving the result? | Client already opened the HTTP request | Server/partner opens a new connection to the callback |
| Callback listener required? | No | Yes, if callbacks run over HTTP |
| Correlation | May use `MessageID`/`RelatesTo` | **Essential**, linking time-separated request and callback |
| Long processing times | Caller waits or times out | Easy to return early acknowledgment |
| Firewall/NAT | Mainly needs outbound connectivity | Needs inbound callback reachability |
| TLS/security | HTTPS on the shared request/response channel | Authenticates/protects **both connections** |
| SOAP Fault | Typically returned on the HTTP response | May be sent to a separate `FaultTo` |
| Retry capability | Needs idempotency for side effects | Needs both callback retries and deduplication |
| Spring-WS | Fits standard `marshalSendAndReceive` | Requires verified extra infrastructure; no automatic callbacks |
| Operational observability | Single HTTP exchange easy to measure | Multiple messages, queues/jobs, and correlation over time |

Neither model is universally “superior.” If business logic responds in 100 ms, simple same-channel request–response is usually better. If processing takes 30 minutes and clients cannot keep sockets open, callbacks or polling/job-status APIs are usually more suitable.

## 8. `MessageID` and `RelatesTo`: Stitching Two-Way Exchanges Together

WS-Addressing typically uses the pair:

~~~text
Request:  wsa:MessageID = urn:uuid:req-123...
Response: wsa:RelatesTo = urn:uuid:req-123...
Response: wsa:MessageID = urn:uuid:res-456...
~~~

Do not confuse them:

- `MessageID` in the request: identifies the request message.
- `MessageID` in the response: identifies the separate **response message**.
- `RelatesTo` in the response: points back to the original request.
- `orderId`: business identifier; may repeat across requests and never replaces `MessageID`.
- HTTP request ID or TCP connection ID: transport metadata; cannot correlate callbacks arriving on a new connection.

### 8.1. Persisting Pending State Before Sending the Request

A callback-based design needs a state table similar to:

| Field | Example | Purpose |
|---|---|---|
| `request_message_id` | `urn:uuid:4073...` | Lookup key for `RelatesTo` |
| `business_key` | `ORD-2048` | Locates domain operation |
| `expected_action` | `...:ProcessOrderResponse` | Validates callback type |
| `contract_version` | `wsa-1.0; orders-v1` | Prevents version mixing |
| `callback_endpoint` | `/ws/callback/orders` | Policy routing |
| `state` | `PENDING`/`COMPLETED`/`FAILED` | Lifecycle |
| `expires_at` | Application deadline | Handles late callbacks |
| `idempotency_key` | Stable ID if present | Deduplication / side-effect control |
| `error_code` | Normalized error code | Audit/support |

Persist state **durably** if callbacks can arrive after a client process restarts. An in-memory singleton `HashMap` works for demos, not long-lived integrations.

### 8.2. Verifying Correlation and Authorization Together

A callback whose `RelatesTo` matches a request satisfies **correlation, not authentication**. An untrusted sender can spoof values if transport/message security is weak.

A callback-receiving workflow should:

1. Verify TLS/mTLS or WS-Security per policy before trusting any content.
2. Parse SOAP/WS-A Headers with a namespace-aware API.
3. Validate `To`/`Action`/revision and contract version.
4. Look up `RelatesTo` against an existing pending request.
5. Verify authorization and expected partner identity.
6. Validate payload XSD, state, and business consistency.
7. Execute idempotent completion and record the processed callback.

Never update a transaction merely because `RelatesTo` “looks like a UUID.”

### 8.3. Callback Arriving Before the Caller Saves Pending State

A race condition can occur if the server responds extremely quickly:

~~~text
Client sends SOAP request
Partner receives and immediately fires callback
Callback hits listener
Client saves pending record afterward
~~~

To prevent this, **create and commit pending state plus `MessageID` before sending the request**. In systems using a transactional outbox/queue, dispatch the message only after the pending record commits.

## 9. `FaultTo`: Should Errors Travel Same-Channel or Out-of-Band?

WS-Addressing permits specifying a Fault destination distinct from the success reply endpoint. Example:

~~~xml
<wsa:ReplyTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        https://client.example.test/ws/callback/orders
    </wsa:Address>
</wsa:ReplyTo>
<wsa:FaultTo
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    <wsa:Address>
        https://client.example.test/ws/callback/faults
    </wsa:Address>
</wsa:FaultTo>
~~~

When a service supports non-anonymous `FaultTo`, errors can be emitted as a **new SOAP Fault message** to the fault receiver.

### 9.1. Two Callback Branches

~~~mermaid
flowchart TD
    A["ProcessOrder request"] --> B["Server processes asynchronously"]
    B --> C{"Outcome"}
    C -->|"Success"| D["SOAP response to ReplyTo"]
    C -->|"Error"| E["SOAP Fault to FaultTo"]
    D --> F["Client callback handler"]
    E --> G["Client fault callback handler"]
    F --> H["Match RelatesTo / update state"]
    G --> H
~~~

This is the flow when both parties **already support and agree on** callback routing. It does not claim arbitrary `ReplyTo` or `FaultTo` values work on every SOAP endpoint.

### 9.2. What If `FaultTo` Is Omitted?

Never assume mechanically that all errors always return on the initial HTTP response. WS-Addressing revisions and bindings have default reply/fault endpoint rules; additionally, WSDLs/policies and frameworks may restrict allowed addresses.

Every concrete contract should specify:

- Is `FaultTo` permitted?
- If `FaultTo` is omitted, where do errors go?
- Can errors occurring before job persistence return same-channel?
- Are errors occurring after HTTP 202 delivered via Fault callback or exposed via status polling?
- If a Fault callback fails, does the server retry or move it to a DLQ?

### 9.3. HTTP 202 Cannot Retroactively Carry a Promised Callback Result

Once the server returns `202 Accepted` and closes the initial HTTP exchange, a subsequent business error cannot materialize in that already-finished HTTP response. It must be communicated via callback, a status resource, a queue/event, or another agreed mechanism. Clients must never mark an operation **COMPLETED** just upon receiving 202.

## 10. WS-Addressing ≠ Asynchronous Business Jobs

Distinguish three cases:

1. **Synchronous business logic, same-channel reply:** the server computes the result before sending the HTTP response.
2. **Background processing, still same-channel reply:** the server accepts the job and returns an `AcceptedResponse` in the HTTP response; the client polls status later. `ReplyTo` can still be anonymous.
3. **Out-of-band reply:** the server posts a SOAP response/Fault to a non-anonymous callback endpoint once ready.

WS-Addressing describes message destinations and relationships, not how the server persists jobs. A system wanting “async” without exposing inbound HTTPS can choose **submit + query status/polling**. Never force non-anonymous `ReplyTo` where firewalls, security policies, and frameworks prohibit callbacks.

### 10.1. Choosing a Pattern Based on Operational Constraints

| Condition | Design to consider |
|---|---|
| Results ready within a few hundred ms | Same-channel |
| Minutes of processing, client has a public endpoint | Non-anonymous `ReplyTo` + callback |
| Long processing, client sits on an outbound-only network | Submit + polling |
| Partner requires guaranteed event integration | Job/queue + callback with retries/DLQ |
| Client may restart before result arrives | Durable pending state + retries/dedup |
| High reliability needed for payments/orders | Idempotency, reconciliation, and audit outside WS-A |

Never choose solely because you want to return HTTP 202; evaluate operational topology, contracts, and result-delivery guarantees.

## 11. Two Revisions: WS-Addressing 2004/08 vs. WS-Addressing 1.0

SOAP integrations commonly encounter **two different XML namespace families** for WS-Addressing. This is a protocol revision difference, not a prefix preference.

| Property | 2004/08 Version (legacy) | WS-Addressing 1.0 (W3C 2005/08) |
|---|---|---|
| Namespace of `Action`, `To`, `ReplyTo`, etc. | `http://schemas.xmlsoap.org/ws/2004/08/addressing` | `http://www.w3.org/2005/08/addressing` |
| Standard anonymous reply address | `http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous` | `http://www.w3.org/2005/08/addressing/anonymous` |
| 1.0 special `none` URI | Do not infer from 1.0 | `http://www.w3.org/2005/08/addressing/none` |
| SOAP Header QName | In 2004/08 namespace | In 2005/08 namespace |
| Binding rules | Legacy submission rules | W3C Core / SOAP Binding / Metadata |
| Automatic interoperability | No | No |

Example of two elements with the same local name `Action` yet **different QNames**:

~~~xml
<a:Action
    xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
    urn:example:orders:action:GetOrder
</a:Action>
~~~

~~~xml
<a:Action
    xmlns:a="http://www.w3.org/2005/08/addressing">
    urn:example:orders:action:GetOrder
</a:Action>
~~~

If a partner supports 2004/08, a client sending `Action`/`ReplyTo` in the 1.0 namespace may be rejected or ignored. **Changing prefix `a` to `wsa` does not fix a revision mismatch.**

### 11.1. Anonymous `ReplyTo` by Revision

WS-Addressing 2004/08:

~~~xml
<a:ReplyTo
    xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing">
    <a:Address>
        http://schemas.xmlsoap.org/ws/2004/08/addressing/role/anonymous
    </a:Address>
</a:ReplyTo>
~~~

WS-Addressing 1.0:

~~~xml
<a:ReplyTo
    xmlns:a="http://www.w3.org/2005/08/addressing">
    <a:Address>
        http://www.w3.org/2005/08/addressing/anonymous
    </a:Address>
</a:ReplyTo>
~~~

Both anonymous URIs are **special address tokens**, not URLs a client POSTs to. You cannot “upgrade” 2004/08 messages to 1.0 by raw XML string replacement; you must also verify EPRs/reference parameters, Fault actions, SOAP bindings, and WSDL/policies.

### 11.2. Never Claim a Framework Supports All Revisions Automatically

A Spring-WS release may offer APIs for WS-Addressing 1.0 and/or legacy revisions, yet configuration, method overloads, and runtime behavior can vary across releases and dependencies. When preparing an integration, document:

- Exact Spring-WS client/server version in use.
- WS-A revision required by the partner.
- Active SOAP 1.1/1.2 message factory and binding.
- Exact MAP headers and anonymous/non-anonymous routes **actually tested**.

Saying “Spring-WS supports WS-Addressing” is not enough to prove **different-channel replies** or 2004/08 interoperability.

## 12. Omitted `ReplyTo`, `anonymous`, Non-Anonymous, and `none`

In WS-Addressing 1.0, distinguish these cases:

| `ReplyTo` | Reply endpoint semantics | Expected client behavior |
|---|---|---|
| Omitted | Defaults to anonymous per WS-A Core in fitting MEPs; WSDL/policy may still require explicit header | Verify actual contract |
| Anonymous | Reply on the transport's response channel | HTTP SOAP response/Fault |
| Non-anonymous HTTPS EPR | Reply to a dedicated callback endpoint if supported by binding/server | Callback listener and correlation |
| `none` (1.0) | Special address indicating no reply endpoint | Do not expect a normal success response like anonymous |

Special `none` address:

~~~text
http://www.w3.org/2005/08/addressing/none
~~~

**It is not an HTTP URL** and not a way to “enable callbacks.” Under a request–response contract, using `ReplyTo=none` must match the MEP/binding/policy; a normal `marshalSendAndReceive` caller will not receive a final business response.

### 12.1. Omitted `ReplyTo` Is Not Always Equivalent to Explicit Anonymous in Production

WS-Addressing 1.0 defines a contextual anonymous default, yet:

- A WSDL/WS-Policy may mandate an explicit header.
- A gateway may strictly require `ReplyTo` and `MessageID`.
- WS-Security may require signing specific headers.
- The 2004/08 revision has its own URIs and binding rules to check separately.

Maintain XML fixtures for both **omitted `ReplyTo`** and **explicit anonymous `ReplyTo`** if partners advertise both; never assume all representations behave identically.

### 12.2. `ReplyTo=none` Does Not Mean HTTP 202

`none` is WS-Addressing reply-routing metadata. `202 Accepted` is an initial HTTP response status. A server can return 202 when accepting a job with a non-anonymous `ReplyTo`; HTTP 202 does not signify `none`. Likewise, never use `FaultTo=none` as an excuse to drop error handling.

## 13. SOAP 1.1 and SOAP 1.2 Are Another Version Axis

Manage **two independent axes**:

1. SOAP Envelope/binding version.
2. WS-Addressing revision of MAP headers.

| Property | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical `Content-Type` | `text/xml` | `application/soap+xml` |
| Transport action | HTTP `SOAPAction` | `action` parameter when used by binding |
| Fault structure | `faultcode`/`faultstring` | `Code`/`Reason`/`Detail` |
| WS-Addressing Header | Revision-matched WS-A namespace | Revision-matched WS-A namespace |
| Anonymous/non-anonymous routing | Per MEP, binding, and policy | Per MEP, binding, and policy |

### 13.1. WS-A Action Differs from `SOAPAction`

Example:

~~~text
WS-A Action:
  urn:example:orders:action:GetOrder

SOAP 1.1 HTTP SOAPAction:
  "urn:example:orders:action:GetOrder"
~~~

- `wsa:Action` is a SOAP Header in the WS-A namespace.
- `SOAPAction` is SOAP 1.1 HTTP-level metadata.
- SOAP 1.2 uses the `action` parameter on `application/soap+xml` if required by binding.

Values may need to align per the SOAP WS-A binding/policy. **Do not assume** `SoapActionCallback` sets `wsa:Action` or that a WS-A callback populates all HTTP action metadata for every binding without testing.

A server may reject or emit an Addressing `ActionMismatch` Fault when action headers and bindings disagree. Inspect Header, media type, `SOAPAction`, and WSDL action metadata together.

### 13.2. Valid Body QName with Wrong WS-A Revision Can Still Fail

A client may send `GetOrderRequest` in `urn:example:orders:v1`, while its WS-A Headers sit in the 2004/08 namespace instead of 1.0. The server may fail to recognize Action/`ReplyTo` and reject due to `mustUnderstand` or policy.

All three must align simultaneously:

~~~text
Business payload QName + SOAP binding + WS-Addressing revision
~~~

Never conclude “XSD payload validation passed” means the entire SOAP integration is compatible.

## 14. WSDL and WS-Addressing Metadata/Policy

XSD specifies only the XML business payload. WSDL and WS-Policy can also specify:

- Input/output messages and SOAP bindings.
- Action URIs for requests, responses, and Faults.
- Required WS-Addressing revision.
- Whether anonymous `ReplyTo` is required, allowed, or prohibited.
- Whether non-anonymous callbacks are supported by the server.
- Whether `FaultTo` can differ from `ReplyTo`.
- Header signatures and TLS/mTLS requirements.
- Whether the initial response is the SOAP business result or merely an acknowledgment.

### 14.1. Example of Action Metadata in WSDL

A WSDL 1.1 contract may use `wsam:Action` from WS-Addressing Metadata 1.0:

~~~xml
<!-- Illustrative fragment, not a complete WSDL. -->
<wsdl:operation name="GetOrder">
    <wsdl:input
        message="tns:GetOrderInput"
        wsam:Action="urn:example:orders:action:GetOrder"/>
    <wsdl:output
        message="tns:GetOrderOutput"
        wsam:Action="urn:example:orders:action:GetOrderResponse"/>
</wsdl:operation>
~~~

Metadata 1.0 namespace:

~~~text
http://www.w3.org/2007/05/addressing/metadata
~~~

**Do not conflate** the WSDL metadata extension namespace with the runtime WS-A 1.0 SOAP Header namespace `http://www.w3.org/2005/08/addressing`. Extensions like `wsaw:UsingAddressing`, WS-Policy assertions, and `Anonymous` metadata also depend on exact WSDL/WS-A versions.

### 14.2. Binding Anonymous Restrictions Override Client Wishes

If the contract mandates anonymous replies, a client cannot force a non-anonymous `ReplyTo` merely by putting a URL there. If the binding requires non-anonymous replies, the client must genuinely receive callbacks; standard `marshalSendAndReceive` waiting on the HTTP response is likely unsuitable.

One port may support SOAP 1.1 + WS-A 1.0 anonymous-only, while another permits non-anonymous callbacks. Always read the exact WSDL port/binding rather than guessing from operation names.

### 14.3. Layers That Must Be Verified Independently

~~~text
XSD payload QName and types
  + WSDL operation/binding
  + WS-A revision, Action, ReplyTo, FaultTo
  + SOAP 1.1/1.2, Content-Type, transport action
  + Security policy, certificates, mustUnderstand
  + Runtime callback/reliability topology
~~~

A WSDL carrying WS-A action metadata **does not prove** the server knows how to send out-of-band replies. That requires an operational HTTP callback sender and receiver.

## 15. Spring-WS Support Scope: Header APIs vs. Callback Runtime

Spring-WS provides WS-Addressing components for compatible versions, but keep these distinct:

| Capability | Where to verify |
|---|---|
| Generating `wsa:Action` on outbound requests | Client addressing callback/API |
| Selecting endpoints by WS-A Action | Addressing endpoint mapping / annotation support |
| Reading `MessageID`/`ReplyTo`/`FaultTo` | Revision-matched WS-A Header parser |
| Same-channel replies | `WebServiceTemplate` and SOAP endpoint adapters |
| Non-anonymous callbacks | Application/pipeline with outbound callback sender + inbound callback listener |
| Correlation across restarts | Application-implemented durable store/queue |
| Callback Fault processing | Callback listener and SOAP Fault handling |
| WS-Security for callbacks | WSS4J/TLS, trust, signed parts |
| Revision support | Spring-WS dependency/APIs and partner stack |
| WSDL policy compliance | Contract tests with the partner |

**Avoid false claims:** putting a non-anonymous `ReplyTo` in the SOAP Header **does not** cause `WebServiceTemplate` to open an HTTP POST callback listener or hold a pending future for hours.

### 15.1. Checking Support Along Three Dimensions

When asked “is this version supported?”, specify:

1. Exact **Spring-WS version**, including modules/major dependencies.
2. **WS-A revision**: 2004/08 or W3C 1.0.
3. **SOAP version**: 1.1 or 1.2, plus same-channel vs. non-anonymous classification.

Never record a single boolean `supportsWsAddressing=true` and assume all 2×2×2 combinations work.

### 15.2. Common Extension Points

Relevant API names across modern Spring-WS lines include:

- `org.springframework.ws.soap.addressing.client.ActionCallback`.
- WS-Addressing version/endpoint-reference APIs (exact signatures vary by release).
- `@Action` or action-based endpoint mapping on the server when configured.
- `WebServiceTemplate` for standard SOAP send/receive.
- `MessageDispatcherServlet` and `@Endpoint` to build callback listeners.
- `ClientInterceptor`/`EndpointInterceptor` and WS-Security integration.
- `Jaxb2Marshaller`/DOM/Source for XML payload handling.

Never guess setters, enum constants, or default revisions from an article on another version. Verify against your release's exact dependencies/APIs and **assert actual XML headers** in tests.

### 15.3. Support Matrix to Verify

| Combination | What to test |
|---|---|
| WS-A 1.0 + SOAP 1.1 + anonymous | Reply in HTTP response with right Action/QName |
| WS-A 1.0 + SOAP 1.2 + anonymous | `Content-Type`, action, and SOAP 1.2 Faults |
| WS-A 2004/08 + SOAP 1.1 + anonymous | Legacy namespace and anonymous URI |
| WS-A 1.0 + non-anonymous `ReplyTo` | HTTP 202/ack and callback POST |
| WS-A 1.0 + non-anonymous `FaultTo` | Fault callback and correlation |
| Non-anonymous + mTLS/Signature | TLS, message signature, and authorization |

This table is a **test plan**, not a claim that every Spring-WS release supports every combination out of the box.

## 16. Spring-WS Client: Using `ActionCallback` for WS-Addressing

For SOAP client calls, Spring-WS typically provides `ActionCallback` to emit WS-Addressing headers in supported versions.

Simple example:

~~~java
import java.net.URI;

import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;

ActionCallback addressing = new ActionCallback(
    URI.create("urn:example:orders:action:GetOrder")
);

Object raw = template.marshalSendAndReceive(
    "https://partner.example.test/ws/orders",
    jaxbRequestRoot,
    addressing
);
~~~

Snippet assumptions:

- `template` has `Jaxb2Marshaller` and the right SOAP message factory/binding configured.
- `jaxbRequestRoot` carries the XSD global element QName, possibly wrapped in `JAXBElement<T>`.
- Your Spring-WS version's `ActionCallback` supports this API.
- The Action URI comes from WSDL/policy, never guessed from a Java method name.

**Callback defaults do not cover every revision.** Test outbound SOAP Headers to inspect the exact `wsa:Action`, `wsa:To`, `wsa:ReplyTo`, and `wsa:MessageID` emitted, and whether they use the 2004/08 or 1.0 namespace.

### 16.1. Anonymous Request–Response Normally Fits `marshalSendAndReceive`

When a request specifies anonymous `ReplyTo` or relies on an anonymous binding default, `marshalSendAndReceive` receives the SOAP response over the HTTP response and unmarshals JAXB data. If the response is a SOAP Fault, `FaultMessageResolver`/`ClientInterceptor.handleFault` handles it per configuration.

When a partner mandates an explicit anonymous EPR, do not assume `ActionCallback` emits it in the exact contractual shape without checking your API version and testing the Header.

### 16.2. Non-Anonymous `ReplyTo` Requires Multiple Components

Sending a `ReplyTo` callback URL involves logic (pseudocode) like:

~~~java
// PSEUDOCODE: helper/method names are not Spring-WS APIs.
//
// String id = generateUniqueMessageId();
// savePending(id, expectedResponseAction, businessId);
//
// ActionCallback callback = addressingCallbackFor(
//     addressingRevision,
//     processOrderAction
// );
//
// callback.setReplyTo(callbackEndpointReference);
// callback.setFaultTo(faultEndpointReference);
// callback.setMessageId(id);
//
// sendInitialSoapRequest(requestRoot, callback);
//
// // Callback handling runs in a separate SOAP @Endpoint.
// // It reads wsa:RelatesTo=id and completes the pending state.
~~~

To be clear: `ActionCallback` and endpoint reference constructor/setter names vary across framework versions; **do not copy pseudocode as runnable code**. Use exact APIs and verify actual headers.

Even with the right EPR sent, the client still needs a **callback listener** to accept later replies. Synchronous `WebServiceTemplate.marshalSendAndReceive` does not automatically return a future resolved by an HTTP POST callback arriving 15 seconds later.

### 16.3. Never Use Raw XML Strings to Swap Action or `ReplyTo`

Do not construct Headers via SOAP XML string concatenation followed by search-and-replace on `wsa:` prefixes; doing so can:

- Drop namespace declarations or reference parameters.
- Break XML escaping.
- Produce mixed WS-A revisions.
- Accidentally alter signed elements and invalidate signatures.
- Introduce XML Injection if untrusted input is interpolated.

Use namespace-aware SOAP/WS-A APIs or a dedicated XML handler validated by XSD/WS-A tests.

## 17. Spring-WS Server: Action Mapping and Same-Channel Replies

`@PayloadRoot` routes endpoints by payload QName; Spring-WS also provides WS-Addressing Action mappings when configured.

Endpoint skeleton:

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.addressing.server.annotation.Action;

@Endpoint
public class GetOrderAddressingEndpoint {

    private final OrderService service;

    public GetOrderAddressingEndpoint(OrderService service) {
        this.service = service;
    }

    @Action("urn:example:orders:action:GetOrder")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        return service.getOrder(request);
    }
}
~~~

This is an **architectural illustration**. `OrderService` and the JAXB types are application-defined; `@Action` mapping requires registration and packages/APIs matching your Spring-WS version. If XJC produces named types without `@XmlRootElement`, method signatures must use proper JAXB wrappers/bindings.

### 17.1. Mapping by Action Does Not Mean Callbacks Are Supported

The endpoint above returns a Java object that the server marshals into the current HTTP response. Adding `@Action` **does not mean** the server automatically defers replies to a non-anonymous `ReplyTo`.

A server supporting different-channel replies must also add:

- Validation and acceptance rules for `ReplyTo`/`FaultTo`.
- Job and `MessageID` persistence.
- Initial HTTP acknowledgment.
- Background business worker.
- Outbound SOAP client sending callback responses to valid EPRs.
- Retries/DLQ, XSD/WSDL validation, and WS-Security on callbacks.

Enabling WS-A parsing/mapping covers only part of the inbound request path.

### 17.2. When Both `@Action` and `@PayloadRoot` Are Present

Understand which endpoint mappings Spring-WS prioritizes and test when Action/headers contradict the payload root QName. A request with `Action=ProcessOrder` and Body `CancelOrderRequest` must never trick the server into invoking the wrong handler or skipping validation/authorization.

For `mustUnderstand` SOAP Headers, a real processor/addressing handler must understand the header; merely having endpoint annotations does not guarantee mandatory headers were handled properly.

## 18. Organizing a Client-Side SOAP Callback Receiver

A client application receiving callbacks must expose a dedicated HTTP SOAP endpoint—either a `MessageDispatcherServlet`/`@Endpoint` inside the same application or a separate service whose URL is shared with the partner.

~~~mermaid
flowchart TD
    A["Partner HTTP POST callback"] --> B["TLS / WS-Security verification"]
    B --> C["SOAP and WS-A header checks"]
    C --> D["Callback endpoint mapping"]
    D --> E["Payload XSD validation"]
    E --> F["Correlate RelatesTo with pending store"]
    F --> G{"Known request / allowed state?"}
    G -->|"Yes"| H["Idempotent completion transaction"]
    G -->|"No"| I["Reject or quarantine/audit"]
    H --> J["Persist result and receipt"]
    J --> K["HTTP acknowledgment"]
~~~

This diagram shows **required responsibilities**, not a rigid execution order guaranteed in every Spring-WS version. Ensure unauthenticated callbacks can never trigger side effects.

### 18.1. The Callback Receiver Is a Separate SOAP Server

Each incoming callback HTTP POST has its own components:

- SOAP Envelope and business callback root QName.
- Callback response's WS-A `Action`.
- WS-A `RelatesTo` pointing to the earlier request `MessageID`.
- Its own HTTP `Content-Type` and SOAP version.
- A new TLS/mTLS connection.
- WS-Security tokens/signatures/timestamps per callback policy.
- Callback operation XSD/WSDL.

Never expect the `WebServiceTemplate` that initiated the request to “catch” this callback.

### 18.2. Pending Store and Durable Inbox

A robust design:

1. Before sending the initial SOAP request, generate `MessageID` and **persist pending state**.
2. Send the request to the partner with contractual `ReplyTo`/`FaultTo`.
3. Callback listener authenticates the source and reads `Action`/`RelatesTo`.
4. Verify `RelatesTo` matches an active pending record, the right partner, and expected Action.
5. Save the message to a deduplicated inbox and update pending state transactionally.
6. Acknowledge only after durable persistence per contract.
7. Trigger outbox/events to continue domain work if needed.

If a callback arrives before pending state commits, the listener may fail to locate the request. That is why correlation state must be persisted **before sending**. If callbacks arrive after an application restart, durable storage still allows matching.

### 18.3. Callbacks Need Not Arrive in Initial Request Order

~~~text
T0: Send request A (MessageID A)
T1: Send request B (MessageID B)
T2: Receive callback for B (RelatesTo B)
T3: Receive callback for A (RelatesTo A)
~~~

Never match by FIFO or “most recently sent request.” Match using `RelatesTo`, expected Action, and authorization—especially when multiple SOAP operations for the same `businessId` are in flight concurrently.

### 18.4. Callback Acknowledgment Differs from the Initial Business Response

When the listener receives a callback, it may return HTTP 200/202 or a SOAP acknowledgment per WSDL/binding. That responds to the **callback HTTP call**, not the initial `ProcessOrder` HTTP request that already closed earlier.

Never create an infinite callback loop by putting `ReplyTo` on every callback acknowledgment.

## 19. Security: `ReplyTo` and `FaultTo` Can Be an SSRF Surface

A server that reads a client-supplied `ReplyTo` URL and automatically HTTP POSTs results there can be exploited for **SSRF** or sensitive data exfiltration unless the URL is strictly controlled.

Server-side controls:

- Accept only pre-registered callback URLs or those matching an allowlist/host policy.
- Authenticate caller identity and verify authorization to use that callback destination.
- Block loopback, link-local, metadata endpoints, and disallowed internal ranges.
- Guard against DNS rebinding and redirects via route policies/egress controls.
- Validate TLS server certificates, plus mTLS if required by contract.
- Never dispatch SOAP responses/tokens to untrusted URLs.
- Bound callback attempts, rate, size, and timeouts.
- Audit callback routing and partner-level anomalies.

Never treat an EPR as “trusted” merely because it sat inside a syntactically valid SOAP Envelope.

### 19.1. WS-Security Must Protect Critical Addressing Headers

A SOAP message signed only over the Body leaves `To`, `ReplyTo`, `FaultTo`, and `MessageID` unprotected. If an attacker can tamper with routing headers, replies can be redirected in threat models lacking end-to-end integrity.

WS-Security policies should specify **signed parts**, certificate/trust checks, and callback URI authorization rules.

Even a `ReplyTo` validly signed by a trusted client does not prove that client is **authorized** to send responses to arbitrary HTTPS URLs. An allowlist or pre-registration is still required.

### 19.2. Securing the Client-Side Callback Listener

When a client exposes an inbound HTTPS endpoint:

- Enable TLS/mTLS with certificate trust and hostname policies.
- Verify WS-Security signatures, timestamps, and replay protection as required.
- Accept only published Actions, QNames, and contract versions.
- XSD-validate callback payloads and Faults.
- Block XXE, DTDs, external entities, and untrusted schema lookups.
- Limit SOAP body size, XML depth, request rate, and concurrency.
- Validate `RelatesTo`, state transitions, and idempotency.
- Never log raw SOAP payloads, tokens, private keys, or personal data.

`RelatesTo` is a correlation field, **not** a credential. An unguessable UUID never substitutes for authentication.

## 20. WS-Addressing Does Not Provide Reliable Delivery Automatically

WS-A properties do not implement:

- Exactly-once processing.
- Durable queues or pending stores.
- Retry backoff or dead-letter queues.
- Distributed transactions.
- Reconciliation for lost callbacks.
- Business operation idempotency.
- Guaranteed callback delivery before a deadline.
- Authentication/authorization for callback URIs.

Any non-anonymous reply system must supply those mechanisms itself or rely on mutually agreed reliable transport platforms/protocols.

### 20.1. Three Distinct Failure Moments

| Moment | Event | Handling |
|---|---|---|
| Before initial acknowledgment | Invalid XSD, unauthorized | SOAP Fault / HTTP error per binding |
| After initial 202, during job execution | Business failure | Fault callback, status polling, or event per contract |
| After result is ready, during callback delivery | Listener down, TLS failure, timeout | Notification retries and DLQ/reconciliation |

**Retrying a callback does not mean re-running the business operation.** For payments or order creation, the business work may already have succeeded; retry **result delivery**, not payment execution.

### 20.2. Callbacks May Be Redelivered

If the callback listener saves the result yet the HTTP acknowledgment is lost, the partner may retry. A general algorithm:

~~~text
if callback MessageID was already processed:
    acknowledge again safely

else if RelatesTo matches an active pending operation
    and action/version/partner are valid:
    validate and commit completion idempotently
    record callback identity
    acknowledge

else:
    reject / quarantine / audit per policy
~~~

A partner may resend with the **same `MessageID`** or generate a new `MessageID` with the same `RelatesTo` depending on their protocol. Thus, deduplication should combine message ID, correlation, expected action, and **business state**—never a single UUID alone.

### 20.3. Lost or Post-Timeout Callbacks

When no callback arrives by the deadline:

- Mark the pending operation `TIMED_OUT`/`UNKNOWN` per policy.
- Never assume the business operation did not happen.
- Query/reconcile status with the partner if supported by contract.
- Retain enough correlation state for late callbacks.
- Define explicit rules for late/duplicate callbacks.
- Monitor queue age, DLQ depth, fault rates, and callback delivery attempts.

**Waiting past a timeout does not prove the original job failed.** This is especially critical for side-effecting operations like `SubmitPayment`.

## 21. Testing Same-Channel Calls with Spring-WS Client

With anonymous `ReplyTo`, `MockWebServiceServer` tests the **SOAP client** without needing a real HTTP server. It intercepts requests from `WebServiceTemplate` and returns simulated SOAP responses/Faults.

### 21.1. Testing a Simple Round-Trip

Assuming `ordersTemplate` has JAXB/OXM configured and `requestRoot` is built via `ObjectFactory`:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.addressing.client.ActionCallback;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class OrdersAddressingClientTest {

    private final WebServiceTemplate template;

    OrdersAddressingClientTest(WebServiceTemplate template) {
        this.template = template;
    }

    @Test
    void receivesSameChannelSoapResponse() {
        MockWebServiceServer mock =
            MockWebServiceServer.createServer(template);

        String requestXml = """
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String responseXml = """
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
                <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """;

        mock.expect(payload(new StringSource(requestXml)))
            .andRespond(withPayload(new StringSource(responseXml)));

        // requestRoot is generated from JAXB ObjectFactory
        // for the orders v1 contract.
        Object result = template.marshalSendAndReceive(
            requestRoot,
            new ActionCallback(
                URI.create("urn:example:orders:action:GetOrder")
            )
        );

        // Assert result matches JAXBElement / JAXB response type.
        // Add checks for wsa:Action and wsa:ReplyTo via a
        // custom SOAP Header RequestMatcher.

        mock.verify();
    }
}
~~~

This is a **test skeleton**: `requestRoot` must be created in the test fixture, Spring test configuration must be supplied, and `WebServiceTemplate` needs a marshaller/unmarshaller. Do not copy this as a complete standalone JUnit class.

`MockWebServiceServer` checks XML payloads. To test **WS-Addressing**, add matchers inspecting SOAP Headers and comparing namespace URIs and local names rather than testing only the body.

### 21.2. Required Assertions for Anonymous Replies

- Outbound SOAP Envelope is 1.1 or 1.2 matching the WSDL.
- `wsa:Action` uses the right WS-A namespace/revision.
- `wsa:To` satisfies destination policy.
- `wsa:ReplyTo` has the revision-matched anonymous URI when required explicitly by contract.
- `wsa:MessageID` is present and validly formatted when required by flow/policy.
- SOAP response carries expected `wsa:Action` and `wsa:RelatesTo` if agreed with partner.
- JAXB response root QName matches XSD.
- SOAP Faults enter Fault handling rather than unmarshalling into a business response.
- Different prefixes with identical namespace URIs are still accepted.

Never write a test asserting only the HTTP `SOAPAction` header and assume `wsa:Action` was generated properly. They are two separate fields.

### 21.3. Testing Wrong WS-Addressing Namespaces

Create two SOAP Header fixtures:

~~~xml
<!-- Valid when contract requires WS-Addressing 1.0. -->
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
    urn:example:orders:action:GetOrder
</wsa:Action>
~~~

~~~xml
<!-- Wrong revision when partner accepts only WS-Addressing 1.0. -->
<wsa:Action
    xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing">
    urn:example:orders:action:GetOrder
</wsa:Action>
~~~

Both share the same local name, yet their `QName` differs. In tests, verify the system's Header parser/mapping obeys policy and **does not silently accept an unsupported revision**.

## 22. Testing Non-Anonymous Callbacks Requires Real HTTP Integration

`MockWebServiceServer` simulates client request/response exchanges, yet cannot prove **HTTP callbacks are actually POSTed by the partner to another endpoint**. Different-channel tests must run or simulate **two-way HTTP**:

~~~mermaid
flowchart LR
    A["Test harness"] --> B["Application SOAP client"]
    B --> C["Fake Partner SOAP server"]
    C --> D["Job/notification scheduler"]
    D --> E["Application callback SOAP endpoint"]
    E --> F["Pending state/assertions"]
~~~

A sound test strategy:

1. Point the SOAP client under test to the fake partner's endpoint URL.
2. Fake partner reads WS-A `Action`, `ReplyTo`, and `MessageID`.
3. Fake partner returns initial HTTP 202/acknowledgment per binding.
4. Fake partner dispatches the SOAP response as a **new HTTP POST** to the local callback listener.
5. Callback handler verifies `Action`, `To`, `RelatesTo`, and XSD.
6. Test asserts pending state transitions `PENDING → COMPLETED`.
7. Test asserts callback acknowledgment is returned and duplicate callbacks are handled safely.

Choose exact HTTP statuses and WSDL callback operations from your live contract. Never treat the fake partner returning 202 as proof that the full callback flow works.

### 22.1. Mandatory Callback Test Matrix

| Case | Scenario | Expectation |
|---|---|---|
| C1 | Valid `ReplyTo`, callback has matching `RelatesTo` | Completes successfully |
| C2 | Callback arrives before an earlier request's callback | Matches exact `MessageID`, not FIFO |
| C3 | Callback has wrong `RelatesTo` | Rejected/quarantined; transaction untouched |
| C4 | Callback has wrong `Action` | Rejected per expected Action |
| C5 | Callback has wrong WS-A revision | Namespace never misaccepted |
| C6 | Callback has wrong SOAP version | Binding error; no business processing |
| C7 | Callback payload violates XSD | Rejected/Faulted per contract |
| C8 | Callback arrives twice with same message identity | Idempotent acknowledgment; no duplicate side effects |
| C9 | Duplicate has new `MessageID` but same business result | Idempotency enforced via operation state |
| C10 | Callback arrives past expiration | Handled per late-callback policy; state not corrupted |
| C11 | Callback arrives after process restart | Durable pending/inbox still matches |
| C12 | Callback has invalid TLS certificate | Rejected |
| C13 | Callback WS-Security signature tampered | Content not trusted |
| C14 | Fault goes to `FaultTo` distinct from `ReplyTo` | Fault handler records `FAILED` state |
| C15 | `FaultTo` unreachable | Retries/DLQ/alerting; errors never silently dropped |
| C16 | `ReplyTo` targets localhost/metadata host against policy | Blocked by SSRF controls |
| C17 | Callback listener returns 500 after commit | Retry recognized as duplicate; business work not rerun |
| C18 | Initial HTTP 202, callback never arrives | Timeout/reconciliation; never marked success |

### 22.2. Tracking Initial HTTP Status and Callback Separately

You may track separate metrics:

~~~text
initial_transport_outcome = ACCEPTED
callback_delivery_outcome = FAILED
business_operation_state = PENDING
~~~

Never collapse them into `success=true` upon receiving HTTP 202. Model an explicit operation lifecycle:

~~~text
NEW -> SENT -> ACCEPTED -> PENDING
                          -> COMPLETED
                          -> FAILED
                          -> UNKNOWN / RECONCILE
~~~

State transitions must be idempotent. If a late success callback arrives after `FAILED`, the application needs an explicit reconciliation policy rather than blindly overwriting settled state.

## 23. Version Matrix for Interoperability Testing

Real deployments involve at least three axes: SOAP version, WS-Addressing revision, and reply mode. Build a test case matrix:

| SOAP | WS-Addressing | Reply mode | What to verify |
|---|---|---|---|
| 1.1 | 1.0 | Anonymous | Envelope, `SOAPAction`, `wsa:Action`, HTTP reply |
| 1.2 | 1.0 | Anonymous | Media-type action, SOAP 1.2 Fault/Action |
| 1.1 | 2004/08 | Anonymous | Legacy headers and anonymous URI |
| 1.2 | 2004/08 | Anonymous | Test only if partner/runtime declares support |
| 1.1 | 1.0 | Non-anonymous | HTTP 202, reply POST, `RelatesTo` |
| 1.2 | 1.0 | Non-anonymous | SOAP 1.2 binding + callback POST |
| 1.1 | 1.0 | Separate `FaultTo` | Fault routing, signed headers |
| 1.1 | 2004/08 | Non-anonymous | Support only when verified by contract/implementation |

You do not have to support unused combinations. What matters is **explicitly documenting supported scope** and marking only verified combinations as supported.

### 23.1. WSDL/WS-Policy May Restrict Features Even When the Framework Can Parse Them

For example, a Spring-WS server may parse WS-A 1.0 headers and route by Action, yet the service's WSDL binding **mandates anonymous**. A client sending a non-anonymous `ReplyTo` still violates the contract even though the header is syntactically valid.

Likewise, a runtime may emit WS-A 2004/08 headers when a partner has already retired that revision. Never equate exception-free marshalling/parsing with interoperability.

### 23.2. When Upgrading Spring-WS or Spring Boot

Re-run tests for:

- Default namespaces/revisions of generated headers.
- Action callbacks and endpoint mapping registration.
- SOAP 1.1/1.2 message factories.
- WSDL action metadata and HTTP `SOAPAction`.
- SOAP Fault routing and exception handling.
- WS-Security libraries, certificate trust, and canonicalization.
- Same-channel JAXB responses.
- Non-anonymous callback receivers and retries.
- `MessageID`/`RelatesTo` correlation and duplicate handling.

Never treat one anonymous happy-path test as proof that an upgrade is safe for callback topologies.

## 24. Observability and Timeouts by Phase

Same-channel operations can be measured by one HTTP round-trip. Different-channel operations have multiple distinct durations:

| Metric | Meaning |
|---|---|
| Initial request latency | From POST to HTTP acceptance/ack |
| Callback wait duration | Time from accepted to first callback |
| Business completion latency | From operation creation to final outcome |
| Callback delivery attempts | Number of partner notification attempts |
| Callback validation failures | Invalid signature, Action, QName, XSD, `RelatesTo` |
| Pending operations age | Count and age of unresolved jobs |
| Callback duplicate count | Duplicate delivery rate |
| Dead-letter/reconciliation count | Undelivered or out-of-sync outcomes |
| SOAP Faults by action/version | Errors grouped by message type |
| TLS/WS-Security failures | Certificate/trust/signature anomalies |

### 24.1. Initial HTTP Call Deadline Differs from Job Deadline

Example:

~~~text
Initial HTTP request budget: 3 seconds
Business job deadline: 15 minutes
Callback delivery retry window: 1 hour
Pending/correlation state retention: per policy
~~~

If the initial POST receives 202 in 200 ms, the client closes that HTTP connection. Yet the business operation stays `PENDING` until callback or status check. Never conflate `WebServiceTemplate`'s 3-second read timeout with the job's 15-minute deadline.

If no callback arrives after 15 minutes, status may transition to `UNKNOWN` for reconciliation; emitting a `SOAP Fault` onto the long-closed initial HTTP response is impossible.

### 24.2. Tracing and Correlation Across Two Connections

A trace or operation correlation ID can stitch together:

~~~text
Initial SOAP outbound span
   -> MessageID A
   -> Async job / partner processing
   -> Callback inbound span
   -> RelatesTo A
   -> Domain completion
~~~

Across organizations, distributed tracing context does not automatically propagate through WS-A; it requires explicit header and security policies. `MessageID` aids business correlation, yet neither replaces OpenTelemetry trace IDs nor acts as an authorization credential.

### 24.3. Logging Without Exposing Sensitive Data

Never log raw SOAP requests/responses or Fault Details containing customer info, tokens, private keys, or certificate secrets. Use partner alias, operation, WS-A revision, SOAP version, and normalized outcomes as metric labels. Avoid putting per-request `MessageID`/UUIDs into metric labels due to high cardinality.

## 25. Diagnosing Common Failures

| Symptom | Likely cause | What to inspect |
|---|---|---|
| Server returns `MustUnderstand` Fault | WS-A Header revision/role not processed | Namespace, SOAP Header handling |
| No endpoint matched | Wrong `wsa:Action` or mapping disabled | Action URI, endpoint mapping, WSDL |
| XSD-valid Body yet call fails | WS-A version/binding/action mismatch | Header QName and `SOAPAction` |
| Client hangs after HTTP 202 | Using same-channel API for callback design | MEP, `ReplyTo`, callback listener |
| Callback never arrives | Endpoint unreachable / TLS / firewall / DNS | Callback URL registration, egress/inbound |
| Callback arrives, pending request not found | `RelatesTo` mismatches `MessageID` or pending uncommitted | Correlation store |
| Callback updates wrong order | Matched by business key/FIFO instead of `RelatesTo` | State machine and identity |
| Duplicate callback causes side effects | Missing inbox/deduplication | Message ID + state + idempotency |
| Faults get lost | `FaultTo` unreachable or lacks handler | Fault routing, retries/DLQ |
| Client reports `SOAPAction` mismatch | `wsa:Action` differs from binding action | HTTP header / media type / WSDL |
| 2004/08 namespace rejected | Partner supports only 1.0 | Revision URIs |
| Non-anonymous `ReplyTo` rejected | Binding mandates anonymous | WSDL/WS-Policy capabilities |
| Invalid callback signature | Signed parts, cert, or header modified | WS-Security policy |
| Callback sent to dangerous target | Unchecked `ReplyTo` URL | SSRF allowlist/egress policy |
| SOAP 1.2 Fault misparsed | Client expects SOAP 1.1 format | Message factory, Fault structure |
| Callback arrives after timeout | Slow business job or retries | Reconciliation, late-callback policy |

### 25.1. Troubleshooting a Specific Callback Failure

If a partner reports “we processed the request and sent the callback,” yet your app has no result:

1. Confirm the initial request `MessageID` and HTTP acceptance timestamp.
2. Inspect the full `ReplyTo`/`FaultTo` EPR and namespace revision.
3. Verify the callback URL is network-reachable from the partner.
4. Check TLS/mTLS certificates and WS-Security on the callback POST.
5. Inspect raw SOAP metadata **in a secure environment** without exposing payloads publicly.
6. Check `wsa:RelatesTo` against the expected pending `MessageID`.
7. Check Action/`To`/QName, callback WSDL/XSD, and SOAP version.
8. Verify inbox/pending state commits before returning acknowledgment.
9. Check duplicate/late message handling and error logs.
10. Reconcile business status directly with the partner if indeterminate—never blindly resend a side-effecting operation.

## 26. Practice Lab: `ProcessOrder` with Anonymous and Callbacks

Suppose a system exposes two operations:

~~~text
GetOrder:
  Fast request/response
  WS-Addressing 1.0
  SOAP 1.1
  Anonymous ReplyTo

ProcessOrder:
  Long-running background processing
  WS-Addressing 1.0
  SOAP 1.1
  HTTPS callback ReplyTo
  Separate HTTPS callback FaultTo
~~~

### Implementation Requirements

1. Design XSDs for `GetOrderRequest/Response` and `ProcessOrderRequest/Response`.
2. Write WSDL action metadata, bindings, and response mode rules per operation.
3. Build a `GetOrder` client with `WebServiceTemplate`/`ActionCallback`.
4. Write XML fixtures with 1.0 anonymous `ReplyTo`, `MessageID`, and expected `RelatesTo`.
5. Test same-channel HTTP SOAP responses and SOAP Faults.
6. Create a pending store holding request `MessageID`, expected action, partner identity, TTL, and state.
7. Send an outbound `ProcessOrder` request with policy-compliant non-anonymous `ReplyTo`/`FaultTo`.
8. Simulate a server returning HTTP 202 without `ProcessOrderResponse` on the initial HTTP response.
9. Build a callback receiver using Spring-WS `@Endpoint`/`MessageDispatcherServlet`.
10. Verify callback Action, `To`, `RelatesTo`, XSD, and TLS/WS-Security before updating state.
11. Test success callbacks, Fault callbacks, and late callbacks.
12. Test duplicate callback deliveries and confirm zero duplicate side effects.
13. Test a 2004/08 revision request inside a 1.0-only flow.
14. Test a client sending a SOAP 1.2 Envelope to a SOAP 1.1-only endpoint.
15. Test a non-anonymous `ReplyTo` targeting localhost/disallowed hosts and confirm the server blocks it.
16. Simulate callback listener downtime and test retries/DLQ/reconciliation.
17. Add separate metrics for initial latency and business completion latency.
18. Document the exact support matrix for your Spring-WS/SOAP/WS-A versions.

**Success criteria:** never mistake 202 for business success, never use `marshalSendAndReceive` to await an out-of-band callback, correlate accurately by `RelatesTo`, block wrong revisions/SSRF, and enforce idempotency on duplicate callbacks.

### 26.1. Two Scenario Questions

**Scenario A:** A SOAP client uses WS-A 1.0 with `ReplyTo` anonymous, yet the server returns an empty HTTP 202 and 30 seconds later tries to POST the result to an undeclared URL. Where does the design contradict itself? What must be aligned in the contract and tested?

**Scenario B:** A `ProcessOrderResponse` callback has the exact right `RelatesTo`, yet its WS-Security signature is invalid. May the order be updated to `COMPLETED`? Why does correlation never replace authentication?

## 27. Checklist Before Declaring WS-Addressing Support

- [ ] Explicitly documented WS-A revision (1.0 or 2004/08) for every client/server.
- [ ] Verified SOAP 1.1/1.2 bindings separately from WS-A revision.
- [ ] `wsa:Action`/`To`/`MessageID`/`ReplyTo`/`FaultTo`/`RelatesTo` have right QNames and values.
- [ ] Anonymous URI matches the revision and is not treated as a real HTTP endpoint.
- [ ] WSDL/Policy explicitly declares anonymous required/optional/prohibited where applicable.
- [ ] HTTP `SOAPAction` or media-type action aligns with Action policy.
- [ ] Same-channel request–response tested with both SOAP responses and SOAP Faults.
- [ ] Initial HTTP 202 is never confused with completed business operations.
- [ ] Non-anonymous callbacks have a reachable listener, TLS, and approved URLs.
- [ ] Pending requests/`MessageID` are persisted before sending requests.
- [ ] Callbacks correlate via `RelatesTo`, never FIFO or business ID alone.
- [ ] WS-Security protects integrity-critical addressing headers.
- [ ] Callback handlers authenticate the source and check authorization rather than trusting UUIDs alone.
- [ ] `ReplyTo`/`FaultTo` enforce allowlists/egress policies against SSRF.
- [ ] Callback XSD, Action, SOAP version, and expected contract are validated.
- [ ] Durable inbox, idempotency, and late/duplicate callback handling are in place.
- [ ] `FaultTo` routing, retries/DLQ, or reconciliation exist for callback failures.
- [ ] Verified behavior across restarts and network outages.
- [ ] Maintained a support matrix for Spring-WS version × WS-A revision × SOAP binding × reply mode.
- [ ] Raw SOAP secrets, keys, and sensitive data are never logged.
- [ ] Interoperability tests run against non-Java partner stacks.

## 28. Key Takeaways

- **Same-channel reply** means returning via the HTTP response of the current SOAP request; in WS-A 1.0 this typically uses `ReplyTo` anonymous.
- **Different-channel reply** means the server sends a new SOAP message to a callback EPR; this requires a callback listener and correlation store, not just a Header.
- **`MessageID` identifies a message, and `RelatesTo` links responses/Faults to requests**; never match by HTTP connection or send order.
- **`FaultTo` may differ from `ReplyTo`**, so errors occurring after an initial 202 must be sent/recorded along the agreed path.
- **WS-Addressing 2004/08 and 1.0 differ in both namespaces and anonymous URIs**; prefix edits cannot bridge them.
- **SOAP 1.1/1.2 is a separate version axis** from the WS-Addressing revision.
- **`ActionCallback` and action endpoint mappings are Spring-WS extension points**, not full out-of-the-box asynchronous callback routers, durable delivery engines, or idempotency guarantees.
- **HTTP 202 confirms only contractual request acceptance**, never business success or callback delivery.
- **WS-Security, TLS, authorization, and SSRF protection** are mandatory whenever permitting routing to external `ReplyTo`/`FaultTo` targets.
- **Version-based support must be proven** via WSDL/Policy, SOAP Header/QName checks, and integration tests for every live combination.

**Self-check question:** System A calls SOAP service B using `WebServiceTemplate` and WS-Addressing 1.0 with `ReplyTo=https://a.example.test/ws/callback` and `FaultTo=https://a.example.test/ws/faults`. B returns HTTP 202 after 100 ms, then sends `ProcessOrderResponse` 15 seconds later. A waits on `marshalSendAndReceive` expecting `ProcessOrderResponse` directly and times out. Explain the flaw in A's design, state the roles of `MessageID`/`RelatesTo`, list the components needed to receive callbacks durably, and describe how to test when a callback is redelivered or arrives with the 2004/08 WS-A namespace instead of 1.0.
