# Request–Response Exchange and One-Way Messages

In **Spring Web Services (Spring-WS)**, SOAP is an XML-based message exchange protocol between systems. For the same business element, the exchange pattern can differ: a client sends a request and immediately receives a result, or it sends a notification where the receiver returns no corresponding business message. This distinction affects the WSDL contract, how endpoints and SOAP clients are written, error handling, timeouts, retry behavior, and reliability in enterprise integrations.

In the **contract-first** approach, the development team must decide on the **Message Exchange Pattern (MEP)** upfront, declare it in the WSDL, and define payload structures with XSD. Spring-WS and JAXB then implement that exact contract. This lesson focuses on the two most common patterns—**request–response** and **one-way**—while distinguishing them from asynchronous processing.

## Learning Objectives

After this lesson, you will be able to:

- Read and describe SOAP request–response and one-way flows at both the application message level and the HTTP level.
- Distinguish the SOAP Envelope, payload, business response, SOAP Fault, and transport-layer acknowledgments.
- Identify the exchange pattern of a `wsdl:operation` in WSDL 1.1.
- Design Spring-WS endpoints and SOAP clients aligned with the defined exchange pattern.
- Evaluate timeouts, retries, duplicate messages, synchronous/asynchronous behavior, and status reconciliation.
- Propose tests to ensure stable SOAP integrations.

## 1. SOAP Messages and Message Exchange Patterns

A **SOAP message** is an XML document with an `Envelope` root element. It may carry a `Header` and must contain a `Body`. The direct business element inside `Body` is typically the primary data Spring-WS uses to route to an endpoint.

Example SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

The Envelope namespace above is **SOAP 1.1**. SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope`; the two versions differ in HTTP bindings and Fault formats. Examples in this lesson primarily use SOAP 1.1 for consistency.

A **Message Exchange Pattern (MEP)** describes the directions in which messages can flow and the relationships between them. An MEP answers questions such as:

- Does an operation require a business response message?
- Which request does a response correlate to?
- Are errors returned in the same call or reported via another mechanism?
- When can the sender conclude that the work is finished?

MEP is **distinct from the transport protocol**. SOAP can travel over HTTP, JMS, or other transports if the system supports the corresponding binding. HTTP is a request–response protocol at the transport level even when **the SOAP operation is declared one-way**.

## 2. The Two Main Exchange Patterns

| Criterion | Request–Response | One-Way |
|---|---|---|
| Business meaning | Sends a request and expects a response message back. | Sends a single message with no business response defined for the same operation. |
| WSDL 1.1 `portType` | Both `input` and `output`. | Only `input`. |
| SOAP Body from receiver | Typically contains a response payload or a SOAP Fault on error. | No business response payload under the one-way contract. |
| HTTP | Has an HTTP response carrying the result or Fault, depending on binding and error. | HTTP may still return a status code or empty response to acknowledge receipt at the transport level. |
| Common uses | Data lookups, condition checks, requests needing an immediate result. | Sending events, change notifications, commands fed into a decoupled processing flow. |
| Design risks | Timeouts, blocking calls, uncertain outcome when a response is lost. | Sender does not know the final processing outcome without a separate tracking mechanism. |

Understand this accurately: **one-way does not mean "zero bytes returned."** An HTTP call still receives a status line and may receive headers/response body at the protocol layer. One-way simply states that the operation contract contains no corresponding **business output message**.

### Flow Diagrams

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as SOAP endpoint
    C->>S: GetOrderStatusRequest (SOAP)
    S->>S: Read data, process
    S-->>C: GetOrderStatusResponse (SOAP)
```

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as SOAP endpoint
    participant Q as Processing system
    C->>S: NotifyShipmentEvent (SOAP)
    S->>Q: Accept / hand off processing
    S-->>C: HTTP acknowledgement (e.g., 202)
    Note over C,Q: No business SOAP output for NotifyShipmentEvent
```

The second diagram illustrates an architecture with a queue or separate processing system; **a queue is not a mandatory component** of one-way messaging. An endpoint may also process synchronously within the same thread while still returning no business output.

## 3. Request–Response: Direct Relationship Between Request and Response

A request–response exchange typically proceeds as follows:

1. The client builds a SOAP Envelope containing the request, attaches the proper QName per XSD, and sends it to the endpoint.
2. The endpoint reads the payload, validates the data, and executes business logic.
3. The endpoint constructs a SOAP response carrying the result, or a SOAP Fault when it cannot fulfill the request per contract or due to a processing error.
4. The client decodes the response, checks for Faults, and uses the result.

The request example in section 1 may receive the following SOAP response:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:GetOrderStatusResponse>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:status>SHIPPED</ord:status>
        </ord:GetOrderStatusResponse>
    </soap:Body>
</soap:Envelope>
```

**Do not identify requests or responses by tag name alone.** The contract decides which element is input and which is output. Naming them `GetOrderStatusRequest` and `GetOrderStatusResponse` is a readable convention; a WSDL can still use other names as long as valid QNames are declared.

Example of a SOAP 1.1 exchange over HTTP (headers are illustrative):

```http
POST /ws/orders HTTP/1.1
Host: api.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "https://example.org/actions/GetOrderStatus"

[SOAP Envelope of GetOrderStatusRequest]
```

```http
HTTP/1.1 200 OK
Content-Type: text/xml; charset=utf-8

[SOAP Envelope of GetOrderStatusResponse]
```

With SOAP 1.1 over HTTP, successful responses normally use HTTP 200, while SOAP Faults normally use HTTP 500 per the SOAP 1.1 binding. With SOAP 1.2, the media type is typically `application/soap+xml` and status code behavior follows that version's binding; do not blindly apply SOAP 1.1 HTTP rules to every transport or SOAP version.

### SOAP Fault Is an Error Response, Not a Successful Response

When an order is not found or a request is invalid, the service may return a Fault. SOAP 1.1 example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order identifier is invalid</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

A SOAP error is represented by the `Fault` element inside the SOAP Body; it is not equivalent to returning a business response with `status=FAILED`. Use SOAP Faults for message-level, contract, security, or execution errors defined as faults by the API; valid business states, such as an order being `CANCELLED`, should usually be returned as data in a normal response.

A SOAP Fault can contain appropriate error details inside `detail`; never expose stack traces, secret keys, or sensitive data in public responses.

### Request–Response Does Not Mean "All Processing Must Be Synchronous"

A client may receive an `Accepted` response with a transaction ID while a long-running business process continues executing. In that case, the initial SOAP exchange is still **request–response** because it has a business output, yet the response only confirms receipt and may require a subsequent status-polling operation.

```text
SubmitOrderRequest
    -> SubmitOrderResponse(transactionId="TX-88", state="ACCEPTED")
    -> [background processing]
    -> GetTransactionStatusRequest(transactionId="TX-88")
    -> GetTransactionStatusResponse(state="COMPLETED")
```

This pattern is useful when the caller needs confirmation that the request was accepted without holding the connection open until full processing finishes.

## 4. One-Way: Sending a Message Without a Business Output

A one-way operation defines **an input message** sent to the service with **no output message** returned in the same operation.

Example of a sales system sending a shipment delivery notification:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:NotifyShipmentEvent>
            <ord:eventId>EVT-20261127-001</ord:eventId>
            <ord:orderId>ORD-1024</ord:orderId>
            <ord:shipmentId>SHP-774</ord:shipmentId>
            <ord:eventType>DELIVERED</ord:eventType>
        </ord:NotifyShipmentEvent>
    </soap:Body>
</soap:Envelope>
```

A one-way call over HTTP may finish with:

```http
HTTP/1.1 202 Accepted
Content-Length: 0
```

**HTTP 202 is an example of an HTTP-layer acknowledgment; it is not a default guarantee for every SOAP one-way call.** Depending on the binding and implementation, another status code or HTTP error may occur. In particular, 202 only indicates that the receiver accepted the request in whatever sense the server defines; it **does not prove** that the event was processed successfully or persisted durably.

Another option is for the endpoint to receive the content, process it within the same call, and finish without sending a business payload. It remains one-way at the WSDL contract level.

### Important Boundaries of One-Way

| What Can Be Concluded | What Cannot Be Automatically Concluded |
|---|---|
| The client handed the request to the transport successfully. | The partner finished executing the business logic. |
| The client received an HTTP status from the server. | The target system updated its database properly. |
| The WSDL declares no operation output. | That network, XML parsing, or security errors cannot occur. |
| Asynchronous processing can be designed on the receiver side. | That delivery automatically guarantees exactly-once execution. |

One-way calls can still produce error responses due to binding or implementation behavior, such as refused connections, HTTP 4xx/5xx, or Faults in specific cases. Even so, **do not design a client that depends on receiving business output or application SOAP Faults from a one-way operation**, because WSDL does not specify an output as in request–response.

To know the eventual outcome reliably, define a **query operation**, a **callback**, or an independent notification channel with a clear contract.

## 5. Representing Both Patterns in WSDL 1.1

For contract-first Spring-WS projects, XSD defines payload elements and WSDL 1.1 describes operations. Inside `wsdl:portType`, the order and presence of `wsdl:input`/`wsdl:output` indicate the exchange pattern.

Condensed example:

```xml
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:tns="https://example.org/contracts/order/service/v1"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/service/v1">

    <wsdl:message name="GetOrderStatusInput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusRequest"/>
    </wsdl:message>
    <wsdl:message name="GetOrderStatusOutput">
        <wsdl:part name="parameters"
                   element="ord:GetOrderStatusResponse"/>
    </wsdl:message>
    <wsdl:message name="NotifyShipmentInput">
        <wsdl:part name="parameters"
                   element="ord:NotifyShipmentEvent"/>
    </wsdl:message>

    <wsdl:portType name="OrderPortType">
        <wsdl:operation name="GetOrderStatus">
            <wsdl:input message="tns:GetOrderStatusInput"/>
            <wsdl:output message="tns:GetOrderStatusOutput"/>
        </wsdl:operation>

        <wsdl:operation name="NotifyShipment">
            <wsdl:input message="tns:NotifyShipmentInput"/>
        </wsdl:operation>
    </wsdl:portType>
</wsdl:definitions>
```

This is an **excerpt of messages and portType**, not a complete deployable WSDL: you must add or import the XSD containing the `ord:*` elements, along with `wsdl:binding` and `wsdl:service` to specify transport, SOAP action, endpoint address, and other binding details.

In WSDL 1.1:

- `GetOrderStatus` is **request–response**, because the operation has both `input` and `output`.
- `NotifyShipment` is **one-way**, because the operation has only `input`.
- WSDL 1.1 also describes `solicit–response` and `notification` abstractly, though they are rarely used in Spring-WS's common client-calls-server SOAP/HTTP model.
- `wsdl:message` and `wsdl:part` link the operation to the QName of the XSD element. The `ord` prefix in WSDL is merely an alias for the namespace URI.

Do not confuse **SOAPAction** with the payload QName. SOAPAction belongs to the SOAP HTTP binding, whereas Spring-WS typically routes via `@PayloadRoot` using the payload element's namespace URI and local part. They should be consistent with the contract, yet they are not the same value.

### Separating Future Result Queries into an Independent Operation

If a partner requires confirmation of batch processing after an hour, a one-way `NotifyShipment` operation cannot magically turn into request–response an hour later. Design an additional operation such as:

```text
NotifyShipment (one-way)
  input: NotifyShipmentEvent

GetShipmentProcessingStatus (request–response)
  input: GetShipmentProcessingStatusRequest
  output: GetShipmentProcessingStatusResponse
```

This makes the API contract explicit and enables proper SOAP client generation.

## 6. Spring-WS Endpoints Implementing the Right Exchange Pattern

In Spring-WS, `@Endpoint` marks a class that handles SOAP payloads. `@PayloadRoot` selects a method based on the QName of the business element inside the SOAP Body.

### Request–Response Endpoint

Assuming JAXB classes have been generated from XSD, yielding `GetOrderStatusRequest` and `GetOrderStatusResponse` compatible with marshalling configuration:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderQueryEndpoint {
    private static final String NS =
        "https://example.org/contracts/order/v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderStatusRequest")
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {
        GetOrderStatusResponse response = new GetOrderStatusResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus("SHIPPED");
        return response;
    }
}
```

This illustrative example uses pre-existing JAXB classes and assumes Spring-WS is configured to marshal/unmarshal them. In real applications, generated code may require `JAXBElement<T>` or `ObjectFactory` depending on the XSD and JAXB version; annotations may come from `javax.xml.bind` or `jakarta.xml.bind` depending on the Spring generation.

The core point is that **the method returns an output and is annotated with `@ResponsePayload`** so Spring-WS writes a SOAP response payload.

### One-Way Endpoint

For notifications requiring no business output, the method can return `void` and omit `@ResponsePayload`:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.w3c.dom.Element;

@Endpoint
public class ShipmentEventEndpoint {
    private static final String NS =
        "https://example.org/contracts/order/v1";

    private final ShipmentEventService service;

    public ShipmentEventEndpoint(ShipmentEventService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "NotifyShipmentEvent")
    public void notifyShipment(@RequestPayload Element payload) {
        service.accept(payload); // validate and accept notification
    }
}
```

`ShipmentEventService` in this example is a custom project business component; accepting may mean persisting data or enqueueing a message. `Element` only illustrates receiving a DOM payload and does not mandate DOM in practice: you can use JAXB once matching contract classes are generated.

**Do not treat returning `void` as sufficient to guarantee end-to-end one-way behavior.** WSDL, SOAP binding, client behavior, error handling, and acknowledgment mechanisms must also be designed to match. If processing takes a long time and the client times out, the sender will not automatically know whether the request was accepted.

## 7. Spring-WS SOAP Client: Choosing Calls Matching the Contract

`WebServiceTemplate` is the standard API for creating and sending SOAP messages in Spring-WS. For request–response, clients typically use `marshalSendAndReceive`:

```java
GetOrderStatusRequest request = new GetOrderStatusRequest();
request.setOrderId("ORD-1024");

GetOrderStatusResponse response =
    (GetOrderStatusResponse) webServiceTemplate.marshalSendAndReceive(
        "https://api.example.org/ws/orders",
        request
    );

System.out.println(response.getStatus());
```

This snippet assumes request/response objects can be directly marshalled and unmarshalled by a `WebServiceTemplate` configured with a `Marshaller`/`Unmarshaller`. If JAXB generates `JAXBElement` or uses multiple mapping options, adjust input and return types per the actual contract.

For one-way operations, use send APIs **that do not expect a SOAP response payload**, such as `sendSource`:

```java
import javax.xml.transform.Source;
import org.springframework.xml.transform.StringSource;

String xml =
    "<ord:NotifyShipmentEvent " +
    "xmlns:ord='https://example.org/contracts/order/v1'>" +
    "<ord:eventId>EVT-001</ord:eventId>" +
    "<ord:orderId>ORD-1024</ord:orderId>" +
    "<ord:shipmentId>SHP-774</ord:shipmentId>" +
    "<ord:eventType>DELIVERED</ord:eventType>" +
    "</ord:NotifyShipmentEvent>";

Source payload = new StringSource(xml);

webServiceTemplate.sendSource(
    "https://api.example.org/ws/orders",
    payload
);
```

`sendSource` illustrates sending an XML payload; production code must configure transport, security, logging, timeouts, and exception handling. Returning from the send method **does not prove** that all business processing steps on the receiver side have completed.

For complex APIs, `WebServiceMessageCallback` can be used to add SOAP Headers, SOAPAction, or WS-Addressing per contract. If security data such as signatures or tokens must be sent, interceptors and WS-Security configurations must be applied consistently on both client and server.

### Timeouts in Request–Response Can Leave State Unknown

Suppose a client sends an order-creation request, the server saves the order successfully, and then the connection drops before the client receives the response. In that situation:

```text
Client                       Server
  |--- CreateOrderRequest ---->|
  |                             | Order committed
  |<-- connection lost --------X|
  |                             |
  |  Client sees timeout        | Order already exists
```

The client **cannot infer that business execution failed** from a timeout alone. Retrying without deduplication can create two orders. Standard mitigations include a stable `requestId`/idempotency key, duplicate-request checks, and providing a reconciliation operation.

The same risk occurs in one-way messaging: failing to receive an HTTP acknowledgment could mean the request never arrived, or that it was received and processed while the transport acknowledgment was lost.

## 8. Synchronous, Asynchronous, and One-Way Are Different Design Dimensions

The three terms "request–response", "one-way", and "asynchronous" are frequently conflated, yet they are not the same:

| Design | SOAP Output in Initial Operation? | How Is the Outcome Known? |
|---|---|---|
| Immediate request–response | Yes. | Response payload / Fault within the initial call. |
| Request–response returning `Accepted` | Yes, but only acknowledges receipt. | Tracked via transaction ID, polling, or callback. |
| One-way over SOAP/HTTP | No. | No business output; a separate mechanism is needed to learn the outcome. |
| One-way sent to a queue | No. | Check processing status via queue, logs, callback, or an independent operation. |
| Asynchronous callback | Initial send operation may be one-way or request–response. | Receiver actively invokes a **different** operation on the original sender. |

With callbacks, the future notification message is an independent SOAP exchange requiring its own contract, endpoint, authentication, and correlation ID. WS-Addressing can assist in routing replies to an address other than the initial HTTP channel, yet it **does not automatically create** a callback mechanism or durable message storage.

Example callback design:

```mermaid
sequenceDiagram
    participant A as System A
    participant B as System B
    A->>B: SubmitBatchRequest (request–response)
    B-->>A: SubmitBatchResponse(jobId=J-12, ACCEPTED)
    B->>B: Process batch later
    B->>A: BatchFinishedEvent(jobId=J-12) (callback operation)
    A-->>B: HTTP acknowledgement
```

When communicating over queues, many calls can be asynchronous even if the SOAP payload is packaged identically. Delivery quality then also depends on queue configuration, persistence, acknowledgments, and retry/DLQ policies; merely declaring one-way in WSDL does not provide delivery guarantees on its own.

## 9. Identification, Correlation, and Deduplication

When exchanging messages between enterprise systems, standardize the following identifiers in the contract or appropriate headers:

| Field | Role |
|---|---|
| `requestId` | Unique identifier of the request; supports idempotency and tracing. |
| `messageId` | Identifies a specific SOAP message; useful for correlation and auditing. |
| `correlationId` | Links messages belonging to the same business processing chain. |
| `eventId` | Event identifier allowing the receiver to deduplicate. |
| `transactionId` / `jobId` | Long-running job identifier used to query outcomes. |

In the SOAP Header, **WS-Addressing** defines standard elements such as `MessageID`, `RelatesTo`, `To`, `Action`, and `ReplyTo` when both parties agree to use that specification. Do not inject headers unilaterally assuming the partner understands them; confirm the WS-Addressing version, namespace, and header-processing policy in the contract.

Example one-way reconciliation flow:

1. Sender creates `eventId=EVT-001`, persists `PENDING` status, and sends the SOAP notification.
2. Receiver checks `eventId`. If unseen, it records and processes it; if already seen, it avoids re-executing business side effects.
3. Sender may safely retry with the same `eventId` upon network errors or timeouts.
4. Completion status is reported via callback, a query operation, or a separate operational channel.
5. Unprocessable failures are classified, stored, and routed to a dead-letter queue if the architecture uses queues.

Do not call this exactly-once unless the system proves atomicity across state persistence, message emission, and effect execution. In practice, systems combine **at-least-once delivery** with **idempotent consumption** to prevent duplicates reliably.

## 10. Common Design and Integration Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Client hangs waiting for a SOAP response from one-way | Chose a request–response API for an input-only operation, or incompatible transport config. | Check WSDL and use client call matching the MEP; verify HTTP acknowledgment. |
| Client gets 202 yet target business task did not finish | 202 is only an HTTP acceptance status. | Design final processing confirmation, query operation, or callback. |
| Retry creates two identical records | Request already processed before the client timed out. | Use a stable request/event ID and server-side idempotency. |
| Server returns SOAP Fault yet client reports generic HTTP error | Misconfigured or missing Fault/transport handling, mismatched binding. | Inspect HTTP status, SOAP Envelope, and Fault resolver. |
| SOAP Body has the right element name yet misses the endpoint | Namespace URI or local name differs from `@PayloadRoot`. | Compare actual wire QName against XSD and annotation. |
| "One-way" yet server blocks the request for a long time | Endpoint runs heavy work before returning HTTP acknowledgment. | Offload long processing to a worker/queue if low latency is required; measure latency. |
| Callback never arrives | Wrong callback address, missing network access, mismatched certificates/WS-Security. | Check callback endpoint, routing, TLS, security policy, and correlation ID. |
| Same message processed multiple times | Sender/queue retries while receiver lacks deduplication. | Implement deduplication keyed by a durable business identifier. |

For SOAP Faults, distinguish XML parsing, XSD validation, authentication, business, and transport errors. A Spring-WS interceptor or Fault resolver can translate exceptions into SOAP Faults per policy; however, **a one-way operation should not rely on Faults as the channel for reporting final business status**.

## 11. Testing Request–Response and One-Way

### Request–Response Test Cases

1. Send a valid SOAP request with the right QName, namespace, and SOAP version; verify receiving an XSD-valid SOAP response.
2. Test invalid/not-found business states; confirm whether the API returns a normal response or a Fault per the contract.
3. Send schema-invalid data and verify validation rules, Fault codes, and logs.
4. Simulate a timeout **after the server has processed the request**; ensure retrying with the same `requestId` causes no duplicate effect.
5. Verify SOAPAction/WS-Addressing, certificates, signatures, or tokens if required by the contract.
6. Test different XML prefixes bound to the same namespace URI to catch routing code that mistakenly relies on prefixes.

### One-Way Test Cases

1. Send a valid message; confirm the request reaches the right operation and **does not require a SOAP business output**.
2. Verify HTTP acknowledgment behavior of the agreed binding; measure response time if the receiver runs background work.
3. Resend the same `eventId`; confirm the system does not execute business side effects a second time.
4. Simulate network interruption before/after receiver persistence; verify retry and reconciliation strategies.
5. Simulate background processing failure; confirm observable state, bounded retries, and DLQ routing if queues are used.
6. Evaluate callbacks/query operations, correlation IDs, and authorization on tracking channels.
7. Test security, XML parser, and schema validation errors to ensure invalid messages are rejected or handled per policy.

In Spring-WS projects, **`MockWebServiceClient`** can test endpoints with simulated SOAP payloads, while **`MockWebServiceServer`** can test outgoing client calls and mocked responses. Mock-level tests should be complemented by real transport integration tests to verify HTTP statuses, content types, SOAP version, TLS, authentication, and timeout behavior.

For interoperability test documentation, record **evidence** at each layer: input SOAP Envelope, Body child QName, HTTP status/headers, SOAP output or absence thereof, correlation ID, and final business state. This prevents a one-way behavior from being misdiagnosed as a connection error or response-parser bug.

## 12. Practical Scenario: Choosing an MEP for Shipping Integration

A sales system needs to integrate with a shipping partner across three requirements:

1. **Look up order status** and display the result immediately to staff.
2. **Notify package readiness** to the partner so they ingest the event.
3. **Request shipping label creation** taking several minutes, while users need immediate confirmation that the request was recorded and a way to check progress.

Reference design:

| Requirement | Operation | MEP | Reason |
|---|---|---|---|
| Order lookup | `GetOrderStatus` | Request–response | Needs to return data payload immediately. |
| Package ready notification | `NotifyPackageReady` | One-way | Pure event delivery with no business response needed in the same operation; requires `eventId` for deduplication. |
| Initiate shipping label | `CreateShipmentJob` | Request–response | Quickly returns `jobId` and `ACCEPTED`; background workflow completes later. |
| Check label creation outcome | `GetShipmentJobStatus` | Request–response | Allows reconciling status/error details once background processing finishes. |

The XSD contract must define corresponding inputs/outputs, the WSDL must accurately declare each operation, and Spring-WS endpoints/JAXB must implement the exact QNames and MEPs. If callbacks are used, design a separate callback operation, protect it with TLS/WS-Security as required, and attach `jobId` for correlation.

### Self-Check Questions

1. A SOAP operation is declared one-way and runs over HTTP. Why can the client still receive an HTTP 202 status code?
2. The server committed the transaction successfully, yet the client timed out. How should it retry to avoid creating duplicate records?
3. In WSDL 1.1, what indicator distinguishes request–response from one-way?
4. Why is an operation returning `ACCEPTED` with a `jobId` still request–response even though the job runs in the background?
5. When sending a one-way message, what must be added so the sender can learn the final processing outcome?

**Answer hints:** (1) HTTP still provides a transport-level response; one-way only lacks a business SOAP output. (2) Retry with the same idempotency key and reconcile status. (3) Whether the operation has both `input` and `output`, or `input` only. (4) There is a SOAP output in the initial call. (5) A callback, a query operation, persisted processing state, and correlation/observability mechanisms.

## Summary

In SOAP, **request–response** describes a request paired with a business response message; **one-way** describes an operation with only an input message. Both can use HTTP, yet an HTTP transport response does not imply a SOAP output exists or that business processing has finished.

When building **Spring Web Services** **contract-first**, start from result-delivery requirements and business consistency, select the MEP in WSDL, define QNames and payloads with XSD, and only then write endpoints, SOAP clients, and JAXB mappings. Reliable enterprise integration also demands clear strategies for SOAP Faults, timeouts, idempotency, correlation IDs, XML/WS-Security hardening, and end-to-end testing through to final business state.
