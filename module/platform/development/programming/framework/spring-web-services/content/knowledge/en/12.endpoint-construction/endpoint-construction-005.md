# Methods Without a Response Payload and the Meaning of `void`

## 1. The Problem to Solve

In **Spring Web Services (Spring-WS)**, many SOAP endpoints return a JAXB object as the SOAP response payload. Yet some operations only need to accept an incoming message: recording an event, sending a status notification, ingesting an audit entry, or receiving a batch job request. For such operations, the sender may **not require any business data returned**.

Spring-WS allows an `@Endpoint` handler method to declare a `void` return type. This carries a specific meaning at the endpoint boundary: **the method provides no value for Spring-WS to construct a SOAP response message**. By itself, it does not mean "asynchronous", "the server persisted successfully", "there is no HTTP response", "errors cannot happen", or "no WSDL contract is needed".

In a **contract-first** architecture, the decision whether to return a payload must originate from the **XSD/WSDL contract and business requirements**, and only then be reflected in the Java return type. Never pick `void` simply to skip designing a response.

This lesson belongs to the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module, continuing the progression across XSD/WSDL design, JAXB, marshalling/unmarshalling, endpoints, SOAP clients, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing.

After this lesson, you will be able to:

1. Explain accurately what `void` means in a Spring-WS endpoint and the role of `@ResponsePayload`.
2. Distinguish between **no Java return value**, **no SOAP response**, **an empty SOAP Body**, **WSDL one-way**, and **HTTP acknowledgement**.
3. Design a one-way operation using XSD and document/literal WSDL 1.1.
4. Decide when a structured response is needed to acknowledge acceptance or return business outcomes.
5. Handle errors, timeouts, idempotency, retries, and asynchronous processing without making assumptions from `void`.
6. Test both the endpoint and the SOAP client according to the published message-exchange pattern.

## 2. Concepts Commonly Confused

| Concept | Exact Meaning | What Cannot Be Inferred |
| --- | --- | --- |
| `void` in Java | The method completes without returning an object. | Does not prove business success or background execution. |
| No `@ResponsePayload` | No return value is designated as the SOAP response payload. | Does not automatically alter the published WSDL. |
| No SOAP response message | The server creates no SOAP message to return for the operation. | Does not mean the HTTP connection lacks a response/status. |
| SOAP response with `<soap:Body/>` | A SOAP Envelope is returned, though the Body has no business child element. | Different from having no SOAP Envelope at all. |
| Response with an empty element `<ack/>` | There is an XML payload and a public QName. | An empty element is still contract output, not "no response". |
| WSDL one-way | A WSDL 1.1 operation has only an input message and no output message. | Does not guarantee asynchronous processing, exactly-once delivery, or successful delivery. |
| HTTP 2xx | An HTTP transport-level response. | Insufficient to prove the message was validated, committed, or processed. |
| Fire-and-forget | Informal term meaning the sender does not wait for business results. | Not inherently a reliable delivery guarantee. |

These concerns sit at **different architectural layers**. In contract design, the key question is not simply "does the method return something?" but "**what does the caller need to know after sending the message, and where is that expressed?**"

## 3. How Does Spring-WS Interpret `void`?

Spring-WS uses `@Endpoint` to identify endpoint beans, `@PayloadRoot` to route by the QName of the root element in the SOAP Body, and `@RequestPayload` to bind the incoming payload to a handler parameter.

An endpoint with no response can be written as:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;

@Endpoint
public class ShipmentEventEndpoint {
    private static final String NS = "urn:example:shipment-events:v1";

    private final ShipmentEventUseCase useCase;
    private final ShipmentEventMapper mapper;

    public ShipmentEventEndpoint(
            ShipmentEventUseCase useCase,
            ShipmentEventMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "NotifyShipmentEventRequest")
    public void notify(
            @RequestPayload NotifyShipmentEventRequest request) {

        ShipmentEventCommand command = mapper.toCommand(request);
        useCase.accept(command);
    }
}
```

`NotifyShipmentEventRequest`, `ShipmentEventMapper`, and `ShipmentEventUseCase` are example components; the request class represents a JAXB model generated from the XSD in the next section. Actual signatures depend on the XSD structure, JAXB version, and project endpoint argument resolvers; some schemas may require `JAXBElement<T>`.

Here:

- `@PayloadRoot` selects the operation by QName `{urn:example:shipment-events:v1}NotifyShipmentEventRequest`.
- `@RequestPayload` tells Spring-WS to bind the Body element to the handler parameter via a supported mechanism.
- `void` indicates the handler **returns no object for a SOAP response message**.
- `@ResponsePayload` is omitted because there is no return value to attach to the Body.
- `useCase.accept(...)` executes in **the same request handling thread** unless the application explicitly hands off work asynchronously.

The Spring-WS reference documentation on endpoint method return types lists `void` for **when no response message is required**, supported by default; for methods returning a payload, `@ResponsePayload` binds the return value to the response Body.

### 3.1. A `void` Handler Can Still Fail

If `mapper.toCommand(...)` or `useCase.accept(...)` throws an exception, endpoint processing does not complete normally. Spring-WS has exception resolvers and can emit a SOAP Fault depending on policy, configuration, and message-exchange pattern; however, clients **should not rely on receiving typed SOAP Faults** when the contract is WSDL one-way.

Ensure exceptions are categorized, logged safely, and routed to an appropriate system error-handling path. For one-way tasks, failures occurring after the server accepts the message need monitoring/recovery mechanisms **outside the same-call response**.

### 3.2. A `void` Method Is Not `@Async`

```java
@PayloadRoot(namespace = NS,
             localPart = "NotifyShipmentEventRequest")
public void notify(@RequestPayload NotifyShipmentEventRequest request) {
    useCase.accept(mapper.toCommand(request));
}
```

If `accept` takes 400 ms to validate and write to the database, the handler still executes that work before returning. Using `void` does not queue work, separate transactions, reduce latency, or turn the operation into a background worker.

Likewise, slapping `@Async` onto an endpoint does not automatically provide reliable delivery, transaction safety, or sound error handling. If asynchronous handoff is required, design **durable acceptance**, a queue/inbox/outbox, and an explicit processing lifecycle as covered in section 11.

## 4. Four Message Exchange Patterns to Distinguish

### 4.1. WSDL One-Way: Input Message Only

```mermaid
sequenceDiagram
    participant Client as SOAP Client
    participant Transport as HTTP Transport
    participant Service as Spring-WS Endpoint
    Client->>Transport: SOAP request
    Transport->>Service: SOAP Body
    Note over Service: Handler is void, produces no SOAP output
    Transport-->>Client: HTTP transport response (no SOAP Envelope)
```

WSDL 1.1 one-way describes an operation accepting one input message, with no output message and no typed faults declared in that operation's `portType`.

### 4.2. Request-Response: Output Payload Present

```mermaid
sequenceDiagram
    participant Client as SOAP Client
    participant Server as Spring-WS Endpoint
    Client->>Server: NotifyShipmentEventRequest
    Server-->>Client: NotifyShipmentEventResponse {receiptId, status}
```

In this pattern, the handler should return a JAXB response with `@ResponsePayload`; returning `void` fails to provide the output promised by the WSDL.

### 4.3. SOAP Envelope Present with Empty Body

A response like:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
  <soapenv:Body/>
</soapenv:Envelope>
```

is **an actual SOAP response message**. It differs from an HTTP response with no entity-body. Do not treat this as a universal replacement for WSDL one-way. Under **WS-I Basic Profile 1.1**, an HTTP response for a one-way operation **must not contain a SOAP Envelope**.

If a legacy system uses request-response with an empty Body, inspect the actual WSDL, profile, and client tooling; do not arbitrarily convert it to one-way merely because neither carries business data.

### 4.4. Output Present with Minimal Content

```xml
<sh:NotifyShipmentEventResponse
    xmlns:sh="urn:example:shipment-events:v1">
  <sh:eventId>EVT-1042</sh:eventId>
  <sh:receiptId>RCT-1042</sh:receiptId>
  <sh:state>ACCEPTED</sh:state>
</sh:NotifyShipmentEventResponse>
```

This payload makes an **explicit public commitment**: the server accepted the message under the contract's `ACCEPTED` semantics. It is a strong option when callers need a receipt ID for status lookups or confirmation of durable persistence.

Note: `ACCEPTED` should normally mean only "accepted as defined by the contract"; **it does not automatically imply downstream work has finished**.

## 5. Designing an XSD for a One-Way Operation

Suppose a shipment management system receives shipment state-change events from partners. The contract lets partners send `NotifyShipmentEventRequest` without requiring a response payload in the same exchange.

Example file `shipment-event-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:evt="urn:example:shipment-events:v1"
    targetNamespace="urn:example:shipment-events:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="NonBlankIdType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="NotifyShipmentEventRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="eventId" type="evt:NonBlankIdType"/>
        <xs:element name="shipmentId" type="evt:NonBlankIdType"/>
        <xs:element name="newState" type="xs:string"/>
        <xs:element name="occurredAt" type="xs:dateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Key points:

1. **Global element** `NotifyShipmentEventRequest` lets document/literal WSDL reference a stable QName directly.
2. `elementFormDefault="qualified"` places child elements in namespace `urn:example:shipment-events:v1`.
3. `NonBlankIdType` uses `xs:token` to normalize whitespace along with `minLength`/`maxLength`; further ID rules still require business validation.
4. `occurredAt` uses `xs:dateTime`. Specify that values must carry a timezone/offset, e.g., `2026-11-27T02:00:00Z`; XSD 1.0 does not automatically require an offset on `xs:dateTime`.
5. `newState` is a string because the example assumes the status catalog may grow; an `xs:enumeration` could cause older clients to reject new status codes.
6. No response element is declared because this contract **intentionally chooses one-way**. If acknowledgements are needed, that is a separate contract requiring explicit design.

### 5.1. Sample SOAP Request

```http
POST /ws/events HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:shipment-events:v1/NotifyShipmentEvent"
```

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:evt="urn:example:shipment-events:v1">
  <soapenv:Header/>
  <soapenv:Body>
    <evt:NotifyShipmentEventRequest>
      <evt:eventId>EVT-1042</evt:eventId>
      <evt:shipmentId>SHP-51042</evt:shipmentId>
      <evt:newState>IN_TRANSIT</evt:newState>
      <evt:occurredAt>2026-11-27T02:00:00Z</evt:occurredAt>
    </evt:NotifyShipmentEventRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

The `SOAPAction` and endpoint URI are illustrative; both parties must match the actual WSDL/binding. This is SOAP 1.1, using its Envelope namespace and `Content-Type: text/xml`. SOAP 1.2 uses a different namespace and media type.

## 6. Publishing a True One-Way WSDL 1.1

The XSD describes data elements; the WSDL defines the **message exchange pattern**. Below is a document/literal WSDL 1.1 sample for an input-only operation:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:shipment-events:v1"
    targetNamespace="urn:example:shipment-events:v1"
    name="ShipmentEventService">

  <wsdl:types>
    <xs:schema>
      <xs:import
          namespace="urn:example:shipment-events:v1"
          schemaLocation="shipment-event-v1.xsd"/>
    </xs:schema>
  </wsdl:types>

  <wsdl:message name="NotifyShipmentEventInput">
    <wsdl:part
        name="parameters"
        element="tns:NotifyShipmentEventRequest"/>
  </wsdl:message>

  <wsdl:portType name="ShipmentEventPortType">
    <wsdl:operation name="NotifyShipmentEvent">
      <wsdl:input message="tns:NotifyShipmentEventInput"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding
      name="ShipmentEventSoap11Binding"
      type="tns:ShipmentEventPortType">

    <soap:binding
        style="document"
        transport="http://schemas.xmlsoap.org/soap/http"/>

    <wsdl:operation name="NotifyShipmentEvent">
      <soap:operation
          soapAction="urn:example:shipment-events:v1/NotifyShipmentEvent"/>
      <wsdl:input>
        <soap:body use="literal"/>
      </wsdl:input>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="ShipmentEventService">
    <wsdl:port
        name="ShipmentEventSoap11Port"
        binding="tns:ShipmentEventSoap11Binding">
      <soap:address
          location="https://soap.example.invalid/ws/events"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
```

The defining difference lies in `wsdl:portType/wsdl:operation`:

```xml
<wsdl:operation name="NotifyShipmentEvent">
  <wsdl:input message="tns:NotifyShipmentEventInput"/>
</wsdl:operation>
```

**There is no `wsdl:output`**, nor is `wsdl:fault` declared for a one-way operation in WSDL 1.1. Typed faults belong to request-response operations when defined by the contract.

This WSDL illustrates a SOAP 1.1 document/literal one-way operation. When publishing, bundle `shipment-event-v1.xsd` alongside it and ensure imports resolve cleanly in partner toolchains. Making a Java method return `void` does not update an already published WSDL or fix the structure of a dynamically generated WSDL.

### 6.1. One-Way WSDL and Java `void` Must Align

| WSDL Contract | Matching Handler | Client Expectation |
| --- | --- | --- |
| `wsdl:input` only | `public void notify(...)` | No SOAP output message. |
| `wsdl:input` and `wsdl:output` with global response element | Method returns JAXB object with `@ResponsePayload` | Output payload per WSDL. |
| Request-response with typed `wsdl:fault` | Handler returns response or resolver emits typed Fault | Client relies on output/Fault branches per contract. |

**Never leave a required `NotifyShipmentEventResponse` in the WSDL while the endpoint returns `void`.** Server and client would then follow two different contracts; a client generated from the WSDL will expect an output body and fail even when HTTP status succeeds.

### 6.2. Do Not Conflate the Concept with Automatic WSDL Generation

Spring-WS can generate dynamic WSDLs from XSDs—for example via `DefaultWsdl11Definition` and `Request`/`Response` suffix conventions. When you need a one-way operation, **inspect the actual generated WSDL**: does the operation have only an input, does the SOAP binding match the right version, and is no unintended output emitted?

When the contract must be exact or involves custom policies, publish a tested static WSDL. One-way design lives in the **public contract**; you cannot merely "change the return type to void" and expect all clients to figure it out.

## 7. HTTP Transport Still Replies Even Without SOAP Output

This is the most critical distinction for one-way over HTTP: **no SOAP response** does not mean **no HTTP response/status line**.

An illustrative HTTP exchange:

```http
HTTP/1.1 202 Accepted
Content-Length: 0
```

This is an **example of an empty-body transport acknowledgement**, not a promise that Spring-WS always returns HTTP 202 specifically. Actual status codes and headers depend on the servlet container, framework, transport configuration, and partner policy; verify them in integration tests.

Per **WS-I Basic Profile 1.1**, for one-way operations:

- The HTTP response entity-body **must not contain a SOAP Envelope**.
- Clients must ignore a SOAP Envelope if a non-compliant system sends one.
- An HTTP 2xx response **does not guarantee** that the message was valid or that the receiver will process it.

Thus, transport can indicate that the HTTP exchange was accepted at some level, yet it **creates no business receipt or processing status**.

### 7.1. Three Cases Clients Must Distinguish

| Observation | What the Client Knows | What the Client Cannot Assert |
| --- | --- | --- |
| Receives HTTP 2xx, empty body | A 2xx transport response arrived. | Business work committed, finished, or event durably stored. |
| Receives HTTP error or connection/TLS failure | Failure occurred at a transport or pre-endpoint/endpoint stage. | That the event was definitely not processed on the server. |
| Timeout after sending SOAP request | No final response arrived within the timeout window. | Whether the request failed or the server already processed it. |

For SOAP 1.1 request-response, HTTP 500 can carry a SOAP Fault per binding. However, **do not invoke that rule to require a WS-I Basic Profile one-way operation to return a SOAP Fault Envelope**. If clients need structured business errors in the same call, design a request-response operation.

### 7.2. Why Not Return `<soap:Body/>` for One-Way?

Because a response containing a SOAP Envelope is **a SOAP message**, even with no child elements. That forces receivers to decide whether it is a WSDL output or an invalid reply.

For a one-way contract that must comply with WS-I Basic Profile, the HTTP response may require an empty body. If you need a body containing `<ack/>` or a SOAP Fault with `detail`, choose a request-response contract and test with partners.

## 8. When Should You Choose `void`?

Appropriate use cases include:

### 8.1. Sending Events or Notifications Requiring No Business Reply

For example, Party A periodically sends `NotifyShipmentEventRequest` to Party B; B only needs to accept, record, and process it later. Both sides already have separate observability/query channels, so an immediate response payload adds no value.

**Prerequisite:** have protocols for duplicates, failures, lost messages, and out-of-band status checks when the business requires them. Never use `void` to mask reliable-delivery requirements.

### 8.2. Ingesting Data or Telemetry Without Application-Level Acknowledgements

For example, monitoring telemetry sent in batches to an ingestion gateway where the sender tolerates reprocessing or later backfill. If partial data loss is unacceptable, still add count-verification and reconciliation strategies.

### 8.3. Synchronous Work With No Data Needed Back

Sometimes the server completes work directly inside the endpoint and no return value is needed. `void` can still fit both Java and a one-way contract, though partners **cannot verify business completion from the call's output alone**. If they need proof of completion, use request-response with an explicit status.

## 9. When Should You Avoid `void`?

| Business Requirement | Why `void` Falls Short | Design to Consider |
| --- | --- | --- |
| Client needs to know the created record ID | No ID/result returned. | Response containing resource ID and state. |
| Rejection codes like `LIMIT_EXCEEDED` needed | One-way provides no typed business fault output in the same exchange. | Response with `accepted/rejected` branch or typed SOAP Fault via request-response. |
| Client needs a receipt for reconciliation | HTTP 2xx is not a business receipt. | Response with `receiptId` after durable persistence. |
| Payment actions with duplication risk | Timeout leaves outcome unknown. | Request ID, idempotency, and lookup operation; usually with a response. |
| Partner protocol mandates WSDL output | Returning `void` violates the contract. | Method with `@ResponsePayload` and JAXB response. |
| Must distinguish `QUEUED`, `COMPLETED`, `REJECTED` | Nowhere to express status in the same response. | Structured response or formal status/callback mechanism. |

There is no rule saying "write operations must return void" or "asynchronous operations cannot return a response". A command can be **accepted asynchronously and still return an immediate response** with `receiptId` and `ACCEPTED`. This is often far easier to operate when clients require tracking.

## 10. Alternative: Returning a Structured Acknowledgement

If the design requires a business receipt code, add a global XSD response element:

```xml
<xs:element name="NotifyShipmentEventResponse">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="eventId" type="evt:NonBlankIdType"/>
      <xs:element name="receiptId" type="evt:NonBlankIdType"/>
      <xs:element name="acceptanceState" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

Add this to the XSD in namespace `urn:example:shipment-events:v1` from section 5 when **switching to a request-response contract**. The WSDL must include the matching output message and binding output:

```xml
<wsdl:message name="NotifyShipmentEventOutput">
  <wsdl:part
      name="parameters"
      element="tns:NotifyShipmentEventResponse"/>
</wsdl:message>

<wsdl:portType name="ShipmentEventPortType">
  <wsdl:operation name="NotifyShipmentEvent">
    <wsdl:input message="tns:NotifyShipmentEventInput"/>
    <wsdl:output message="tns:NotifyShipmentEventOutput"/>
  </wsdl:operation>
</wsdl:portType>
```

This is a replacement excerpt—**do not paste it into the one-way WSDL from section 6** without updating the binding accordingly.

Endpoint returning an object:

```java
@PayloadRoot(
    namespace = NS,
    localPart = "NotifyShipmentEventRequest")
@ResponsePayload
public NotifyShipmentEventResponse notify(
        @RequestPayload NotifyShipmentEventRequest request) {

    EventReceipt receipt = useCase.accept(mapper.toCommand(request));
    return mapper.toResponse(receipt);
}
```

The signature updates `useCase.accept(...)` to return `EventReceipt`. The mapper builds the XSD-compliant JAXB response. If `ACCEPTED` is returned, the contract must define **when an event is considered accepted**: before or after durable storage, which transaction/queue guarantees apply, and how clients query receipts.

### 10.1. Distinguishing `acknowledged` from `completed`

```mermaid
flowchart LR
    A[SOAP request] --> B[Validate and authenticate]
    B --> C[Durably persist to inbox/queue]
    C --> D[Return receipt ACCEPTED]
    D --> E[Worker processes]
    E --> F[COMPLETED or FAILED]
```

The `ACCEPTED` response should only be emitted after the **durable persistence step promised by the contract**. `COMPLETED` occurs only once business processing genuinely finishes. If clients need the final outcome, provide a `GetEventStatus` operation or an agreed callback/event mechanism.

## 11. One-Way Does Not Provide Asynchronous Processing on Its Own

A practical design can use a **durable inbox**:

```mermaid
flowchart TD
    A[SOAP one-way request] --> B[Transport/TLS and WS-Security]
    B --> C[XSD validation]
    C --> D[Endpoint void]
    D --> E[Application checks permissions and event ID]
    E --> F[Persist inbox inside transaction]
    F --> G[Endpoint returns]
    F --> H[Worker picks up inbox record]
    H --> I[Execute business logic]
    I --> J[Mark COMPLETED/FAILED]
```

If `@Endpoint` returns `void` after durably persisting to the inbox, subsequent work can run off the request thread. Yet **durable persistence is enforced by the application/infrastructure**, not by `void`.

### 11.1. Business Boundary Example

```java
public record ShipmentEventCommand(
        String eventId,
        String shipmentId,
        String newState,
        String occurredAt) {}

public interface ShipmentEventUseCase {
    void accept(ShipmentEventCommand command);
}
```

Design-level implementation:

```java
@Service
public class ShipmentEventApplicationService
        implements ShipmentEventUseCase {

    private final InboxRepository inbox;
    private final ShipmentAuthorization authorization;

    public ShipmentEventApplicationService(
            InboxRepository inbox,
            ShipmentAuthorization authorization) {
        this.inbox = inbox;
        this.authorization = authorization;
    }

    @Override
    @Transactional
    public void accept(ShipmentEventCommand command) {
        authorization.requirePermissionToPublish(
                command.shipmentId());

        inbox.insertIfAbsentOrValidateSameContent(command);
        // Worker processes after transaction commits.
    }
}
```

`InboxRepository` and `ShipmentAuthorization` are illustrative application interfaces; properly implement uniqueness constraints, transactional persistence, and duplicate/payload-mismatch policies. In production, derive sender identity from the authenticated security context rather than trusting an unverified event ID or sender string supplied by the client.

**Example limitation:** If the application requires guaranteed callbacks/receipts, one-way alone does not satisfy that; add query/callback channels or use request-response.

### 11.2. Avoid "Fire-and-Forget" with an Unbacked In-Memory Executor

```java
public void notify(NotifyShipmentEventRequest request) {
    executor.execute(() -> process(request));
}
```

This makes the method return quickly, but if the JVM crashes after returning and before the worker executes, data is lost. A durably backed queue/inbox with retry and dead-letter/recovery policies is usually far better when enterprise processing guarantees matter.

Never call an in-memory executor "reliable messaging" just because the handler is `void`.

## 12. Idempotency and Retries Without a Response Payload

With one-way, clients easily hit **unknown outcome states**: the request reached the server and was saved or processed, yet the connection dropped before the sender received a transport signal.

### 12.1. Idempotency Key for an Event

`eventId` can serve as an idempotency key, scoped appropriately—for example `(authenticatedProducerId, eventId)`. The server stores a fingerprint of the payload or critical fields.

| Scenario | Safe Behavior |
| --- | --- |
| New Event ID | Validate, authorize, record in inbox, and await processing. |
| Duplicate Event ID, identical content | Treat as equivalent outcome without executing side effects twice. |
| Duplicate Event ID, different content | Record conflict and apply policy; requires an error channel since one-way lacks a business reply. |
| Timeout, unknown if server saved | Retry with the same `eventId` and same payload per agreed rules, or query status. |
| Transient worker failure | Bounded retry with backoff and state tracking; avoid uncontrolled duplicate processing. |

If events flow through an at-least-once queue, workers themselves must handle duplicate events safely. Never assume exactly-once semantics from SOAP, HTTP, WSDL, or an inbox row if downstream side effects are unprotected.

### 12.2. Why HTTP-Level Retries Alone Are Insufficient

An HTTP client may time out after the server already committed; retrying with a newly generated event ID defeats duplicate detection. Preserve the same idempotency key and assume a write may have succeeded even when the caller got no response.

**Rule:** retries are an explicit application behavior published per operation, not an inherent property of `void`.

## 13. Errors and SOAP Faults with One-Way WSDLs

This is critical in enterprise integrations.

### 13.1. Request-Response Has Faults; One-Way Has Limits

In WSDL 1.1, a request-response operation can declare `wsdl:fault`, such as:

```xml
<wsdl:operation name="CreateShipment">
  <wsdl:input message="tns:CreateShipmentInput"/>
  <wsdl:output message="tns:CreateShipmentOutput"/>
  <wsdl:fault
      name="ShipmentValidationFault"
      message="tns:ShipmentValidationFaultMessage"/>
</wsdl:operation>
```

By contrast, WSDL 1.1 one-way has only `wsdl:input` and **declares no typed fault output on the operation**. WS-I Basic Profile 1.1 specifies that the HTTP response entity-body for one-way must contain no SOAP Envelope; therefore, you cannot rely on a SOAP Fault in a one-way exchange to report business errors to clients in a profile-compliant manner.

Spring-WS can still catch exceptions, run exception resolvers, or execute configured error behavior. However, for a one-way contract, the system must design **error reporting and observability channels outside the same-call SOAP reply**.

### 13.2. Error Classification and Handling Locations

| Error | Example | Preferred Handling |
| --- | --- | --- |
| Transport | DNS, TLS, timeout, HTTP proxy rejection | Transport logging/metrics; client recovers per policy. |
| SOAP protocol | Wrong Envelope version, unsupported `mustUnderstand` header | Reject in SOAP stack; never enter business logic. |
| XSD/contract | Wrong QName, missing `eventId`, wrong element order | Validate before use; record error per policy. |
| Security | Bad signature, expired certificate, invalid token | Reject at security boundary without executing business logic. |
| Business validation | Event forbidden for shipment or invalid state transition | Persist rejected/failure status and expose lookup/callback when needed. |
| Background processing | Downstream temporarily unavailable | Worker/inbox retries, backoff, dead-letter queue, alerts. |

**Never use `void` to swallow exceptions** or make tests pass by ignoring failures. Systems need structured logs, metrics, event state tracking, auditing, dead-letter handling, and intentional remediation paths.

### 13.3. When Clients Need Immediate Error Codes, Change the Contract

If the requirement is "the sender must immediately know `ACCOUNT_BLOCKED` or `INVALID_STATE` on the call," design a request-response operation with:

- A response featuring an `accepted/rejected` branch and structured business error codes; or
- A SOAP Fault whose `detail` is defined in XSD and `wsdl:fault` if errors follow fault semantics.

Then let the endpoint return a `@ResponsePayload` model or use a compatible Fault resolver. You cannot satisfy this requirement merely by logging on the server inside a `void` method.

## 14. `void` vs. Other Return Types in Spring-WS

| Endpoint Signature | Typical Meaning | Notes |
| --- | --- | --- |
| `public void handle(@RequestPayload Request req)` | No Java return value and no response message produced by the method. | No `@ResponsePayload` needed. |
| `@ResponsePayload public Response handle(...)` | Returns a JAXB/OXM object as the SOAP Body payload. | WSDL should publish matching output. |
| `@ResponsePayload public Source handle(...)` | Returns an XML `Source` as payload. | Must emit valid QName/XSD; does not apply to `void`. |
| `@ResponsePayload public Element handle(...)` | Returns a DOM element as payload. | Requires safe parser handling and contract alignment. |
| `public Response handle(...)` without `@ResponsePayload` | Unclear whether the adapter binds the return value to payload. | Do not use to silently drop output; make config/code explicit. |
| `public Response handle(...) { return null; }` | Returns `null` from a method declaring a response type. | Not equivalent to `void`; adapter behavior depends on configuration. |

When there is no reply, express it explicitly with `void` and a one-way contract. When returning a payload, publish the output and annotate with `@ResponsePayload`. Never switch from a response object to `void` just to dodge a JAXB marshalling error: fix the root type, `JAXBElement`, JAXB context, QName, or WSDL.

### 14.1. `void` Does Not Exclude Technical Parameters

A `void` endpoint can still receive SOAP header details or other adapter-supported parameters:

```java
@PayloadRoot(
    namespace = NS,
    localPart = "NotifyShipmentEventRequest")
public void notify(
        @RequestPayload NotifyShipmentEventRequest request,
        SoapHeader soapHeader) {

    // Read metadata per contract/policy when genuinely required.
    useCase.accept(mapper.toCommand(request));
}
```

`SoapHeader` here is a Spring-WS type; this snippet only illustrates accepting a supported header parameter. **Never trust** an unverified header as identity or authorization. With WS-Security, the security stack must validate tokens/signatures/timestamps and populate a trusted security context before business logic runs.

## 15. SOAP Clients Calling Operations Without a Response

A SOAP client must be configured according to the WSDL's message-exchange pattern. If a client uses an API that always expects a JAXB response, it may fail or receive `null` when the peer follows a one-way contract.

### 15.1. Illustrating with `WebServiceTemplate`

In Spring-WS, `WebServiceTemplate` offers `sendAndReceive(...)` overloads accepting callbacks to build the request and (if present) handle the SOAP response. For a one-way message, an example is:

```java
import org.springframework.oxm.Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapMessage;

public final class ShipmentEventSoapGateway {
    private final WebServiceTemplate template;
    private final Marshaller marshaller;
    private final String endpointUri;

    public ShipmentEventSoapGateway(
            WebServiceTemplate template,
            Marshaller marshaller,
            String endpointUri) {
        this.template = template;
        this.marshaller = marshaller;
        this.endpointUri = endpointUri;
    }

    public void publish(NotifyShipmentEventRequest request) {
        boolean soapResponseReceived = template.sendAndReceive(
            endpointUri,
            message -> {
                marshaller.marshal(
                    request, message.getPayloadResult());

                if (message instanceof SoapMessage soap) {
                    soap.setSoapAction(
                        "urn:example:shipment-events:v1/NotifyShipmentEvent");
                }
            },
            message -> {
                // Under the one-way contract, no SOAP response is expected.
                throw new IllegalStateException(
                    "Unexpected SOAP response to one-way operation");
            }
        );

        if (soapResponseReceived) {
            throw new IllegalStateException(
                "One-way operation returned a SOAP response");
        }
    }
}
```

This illustrates the client boundary, assuming XJC generated `NotifyShipmentEventRequest` with a matching JAXB root. If the root requires `JAXBElement<T>`, the adapter must wrap it with the proper QName. `Marshaller` here is Spring OXM's `org.springframework.oxm.Marshaller`; `WebServiceTemplate` needs compatible message factory, transport, timeouts, TLS/mTLS, interceptors, and policies.

**Do not interpret `soapResponseReceived == false` as "the event was processed successfully".** It only indicates no SOAP response message was received at the framework level. Connection/protocol failures may throw exceptions before any boolean is returned.

Checking for an unexpected response is an illustrative way to catch contract drift; in production you might log or emit metrics rather than throwing, depending on interoperability policy. Under WS-I one-way, the server should not include a SOAP Envelope in the HTTP response.

### 15.2. Why Not Use `marshalSendAndReceive` Blindly?

`marshalSendAndReceive` is convenient when callers marshal a request and unmarshal an expected SOAP response object. When the contract **has no output**, never write logic assuming this API returns a response object. Depending on the overload/stack, no SOAP response may return `null`, yet receiving `null` **is not a business acknowledgement**.

Choose APIs per pattern and test with your partner's actual SOAP 1.1/1.2 version, transport, HTTP statuses, and Fault policies. When the contract has a response, using `marshalSendAndReceive` and validating the JAXB type makes sense.

### 15.3. Do Not Let a Client `void` Return Type Mask Retry Safety

A client method `void publish(...)` can hide uncertain state after a timeout. Design the client adapter to surface transport failures as observable, recoverable conditions, preserving the same `eventId` for retries instead of fabricating fresh IDs.

## 16. Schema Validation, Interceptors, and WS-Security

With a `void` endpoint, every request must still pass through required checkpoints; having no response payload **does not relax authentication, authorization, or XML protection obligations**.

| Control | Where | Why Still Necessary |
| --- | --- | --- |
| TLS/mTLS | HTTP transport/server | Secures the channel and authenticates peers per policy. |
| SOAP version and `mustUnderstand` | SOAP message stack | Rejects messages/headers violating the binding. |
| Safe XML parsing | Parser/message factory/validation | Mitigates XXE, entity expansion, oversized payloads. |
| XSD validation | Interceptor/OXM/contract boundary | Blocks invalid QNames, types, ordering, and missing required fields. |
| WS-Security | SOAP security interceptor | Verifies signatures, timestamps, tokens, encryption per profile. |
| Authorization | Application/security service | Permission to publish events for specific shipments/accounts. |
| Replay/idempotency | Application/inbox | Prevents duplicate side effects from retransmissions. |
| Observability | Metrics/logs/audit | Surfaces failing events despite having no business reply. |

Spring-WS supports interceptors like `PayloadValidatingInterceptor` and WSS4J integration for WS-Security in appropriate configurations. **They must be declared and tested**; `@Endpoint` or `void` does not enable them automatically.

### 16.1. Headers Must Be Understood or Rejected Per SOAP Rules

If a message carries a `mustUnderstand` SOAP header, the processing node must enforce the active SOAP version's rules. A `void` endpoint is no excuse to ignore mandatory headers. With WS-Security, never mutate signed parts after signature verification in ways that invalidate the signed content.

### 16.2. Enforce Authorization and Prevent Data Exposure

Never treat a `producerId` or `accountId` inside the SOAP payload as sole authentication. Trusted identity must come from the verified transport/security boundary; the application service enforces authorization on `shipmentId`. For one-way operations, permission failures should be recorded and surfaced through administrative or contract-defined error channels.

## 17. Testing a `void` Endpoint Properly

An adequate test must verify **the absence of a response** as well as **business side effects**. Do not merely assert that the method returned without throwing.

### 17.1. Unit Testing the Endpoint Method

```java
@Test
void dispatchesValidEventWithoutCreatingResponseObject() {
    NotifyShipmentEventRequest request =
            new NotifyShipmentEventRequest();
    request.setEventId("EVT-1042");
    request.setShipmentId("SHP-51042");
    request.setNewState("IN_TRANSIT");

    ShipmentEventCommand command =
            new ShipmentEventCommand(
                "EVT-1042", "SHP-51042",
                "IN_TRANSIT", "2026-11-27T02:00:00Z");

    when(mapper.toCommand(request)).thenReturn(command);

    endpoint.notify(request);

    verify(useCase).accept(command);
}
```

This JUnit/Mockito test outline assumes mocks for endpoint, mapper, and use case, plus matching setters on the JAXB request. It verifies **the endpoint dispatches without creating a response object**; verifying there is no SOAP Envelope requires boundary integration tests. Because the schema marks `occurredAt` required, pure unit tests bypass JAXB/XSD validation; XML contract tests in section 17.2 must supply a valid timestamp.

### 17.2. Testing SOAP Integration and HTTP Responses

Boot a production-like Spring-WS runtime and send real SOAP requests over the HTTP/SOAP stack. Verify:

- Requests with the `NotifyShipmentEventRequest` QName route to the handler.
- Schema-invalid XML payloads are blocked before the use case per configuration.
- A valid request **produces no SOAP output message**.
- For WS-I-compliant one-way, the HTTP response entity-body **contains no SOAP Envelope**.
- Record the actual HTTP status produced by your server/transport configuration; do not hardcode `202` if your stack behaves differently.
- No unexpected `NotifyShipmentEventResponse` or SOAP Fault body is generated inadvertently.
- Invalid WS-Security signatures, untrusted certificates, and unauthorized accounts are handled per security policy with zero side effects.

Spring-WS test utilities such as `MockWebServiceClient` can test mapping and interceptors at the application context level; however, verifying **exact HTTP status codes and absence of an HTTP entity-body** requires transport-level integration tests or a client inspecting raw messages/bytes. Standard mock payload matchers alone may not verify this.

### 17.3. Testing WSDL and Client Codegen

| Scenario | Expectation |
| --- | --- |
| WSDL 1.1 parse/validate | `NotifyShipmentEvent` has only `wsdl:input` and binding input. |
| Java client generated from WSDL | Recognizes one-way operation; does not expect a JAXB response. |
| .NET / cross-platform client | Expects no typed business output; handles transport clearly. |
| SOAP 1.1 and `SOAPAction` | Namespace, HTTP content type, action, and request element match binding. |
| No SOAP Envelope response | Complies with the agreed one-way profile. |
| Duplicate `eventId` request | Causes no duplicate side effect. |
| Timeout after inbox commit | Retries with same ID or queries status per contract. |
| Worker processes after endpoint return | Emits status metrics and supports recovery/dead-letter. |
| Business error after acceptance | Observable via query/callback/monitoring rather than lost in unmanaged logs. |

Not all SOAP client libraries interpret one-way identically. For enterprise integrations, test using **real clients generated from the published WSDL**, especially across .NET, Java/JAXB, ESBs, and partner toolchains.

## 18. Common Misconceptions

### 18.1. "The Method Returns `void`, So HTTP Sends No Response"

Wrong layer. HTTP transport always exchanges a status response; omitting SOAP output does not eliminate the HTTP exchange. Measure your stack's actual HTTP response and never mistake it for business confirmation.

### 18.2. "HTTP 2xx Means the Event Finished Processing"

False for WSDL one-way, particularly under WS-I Basic Profile. If callers need confirmation of completion, provide a receipt, status query, callback, or a structured request-response contract.

### 18.3. "`void` Means Asynchronous"

A `void` method executes synchronously until it returns. True asynchronous durability requires an explicit handoff, persistent queue/inbox, and separate worker with recovery semantics.

### 18.4. "If an Exception Happens, the One-Way Client Will Definitely Receive a SOAP Fault"

WSDL 1.1 one-way declares no typed fault output; WS-I one-way returns no SOAP Envelope. Log errors internally and design separate error-notification mechanisms if required.

### 18.5. "The WSDL Has an Output, But a `void` Endpoint Is Fine"

That is a contract mismatch. Clients generated from the WSDL may wait for an output element the server never sends. Either update the endpoint to return `@ResponsePayload`, or update the contract via proper versioning and partner coordination.

### 18.6. "No Response Came Back, So Generate a Fresh Event ID and Resend"

This easily creates duplicate events; a timeout never proves the server missed the request. Keep a stable idempotency key and follow clear lookup/retry procedures.

### 18.7. "Remove `@ResponsePayload` to Silence Marshalling Errors"

If output is required, the defect lies in the JAXB model/root QName, marshaller, WSDL, or adapter. Never use `void` to cover up contract errors.

### 18.8. "One-Way Does Not Need WS-Security or XML Validation Tests"

One-way messages can still be malicious or unauthorized. XSD validation, WS-Security, parser hardening, and authorization must still be tested thoroughly.

## 19. Endpoint Design Decision Framework

```mermaid
flowchart TD
    A[New SOAP operation] --> B{Does client need results in the same call?}
    B -->|Yes| C[Request-response with output payload]
    B -->|No| D{Need proof of durable acceptance?}
    D -->|Yes| E[Request-response with ACCEPTED receipt]
    D -->|No| F{Acceptable to have no business reply?}
    F -->|No| E
    F -->|Yes| G[WSDL one-way + void endpoint]
    G --> H[Idempotency, recovery, and monitoring]
    E --> H
    C --> H
    H --> I[Test WSDL, SOAP client, and transport]
```

Before finalizing, answer these questions:

1. Does the client need to know the server **received**, **durably stored**, or **finished processing** the message?
2. Does the operation mutate state? If so, what is the idempotency key?
3. After a timeout, how does the client check status?
4. Are immediate structured business error codes needed?
5. Do partners support WSDL one-way and the chosen profile?
6. How does the system handle background failures, dead-letter queues, and replay?
7. Are WS-Security, mTLS, certificate rotation, signed headers, or specific `SOAPAction` values required?
8. Have tests verified both the **XML contract** and the **real HTTP/SOAP exchange**?

If the answers call for business data or immediate faults in the same exchange, a request-response design with output is usually the better fit.

## 20. Implementation Checklist

- [ ] XSD defines the request element with clear QName, namespace, required fields, and version.
- [ ] One-way WSDL declares only input, with no output/fault under WSDL 1.1 one-way `portType`.
- [ ] Spring-WS `@Endpoint` method returns `void` and has no `@ResponsePayload`.
- [ ] JAXB/`@RequestPayload` binds the exact global element or `JAXBElement` when required.
- [ ] Endpoint translates request to command; domain logic and persistence stay outside the endpoint.
- [ ] HTTP transport response verified; WS-I one-way emits no SOAP Envelope.
- [ ] HTTP 2xx is never treated as proof of business completion.
- [ ] If immediate receipts/errors are needed, switched to request-response with JAXB output/Faults.
- [ ] Idempotency key, timeout/retry policy, and status lookup exist for write operations.
- [ ] For background work, messages are durably handed off with worker/recovery/dead-letter handling.
- [ ] XSD validation, XML parser security, WS-Security, and certificate policies are configured and tested.
- [ ] Tested against real Java/.NET/ESB clients generated from the published WSDL.
- [ ] Metrics track accepted, duplicate, rejected, errored, pending, and completed events.
- [ ] Sensitive data and internal exceptions never leak into replies or public logs.
- [ ] Switching between one-way and request-response is treated as a breaking contract change requiring versioning.

## 21. Practice Exercises

### Exercise 1: Interpreting `void`

Write an `@Endpoint` accepting `NotifyShipmentEventRequest` via JAXB. Compare returning `void` versus returning `NotifyShipmentEventResponse` with `@ResponsePayload`. Document the required WSDL changes and how SOAP clients handle each.

### Exercise 2: Inspecting Real HTTP Behavior

Send a valid SOAP 1.1 request to a one-way endpoint over HTTPS. Record the HTTP status, headers, content length, and entity-body. Confirm whether a SOAP Envelope is present and explain why HTTP 2xx alone does not prove event completion.

### Exercise 3: Designing a Durable Inbox

Design an inbox table with producer ID, event ID, payload hash, status, received timestamp, and processed timestamp. Simulate duplicate event IDs with identical payloads, duplicate IDs with altered payloads, and post-commit timeouts; propose recovery handling.

### Exercise 4: Comparing One-Way and Request-Response WSDLs

Starting from the WSDL in section 6, create a request-response variant returning `receiptId` and `ACCEPTED`. Generate clients with two different tools and compare method signatures, response handling, Fault behavior, and interoperability.

### Exercise 5: Testing Security and Errors

Craft XML requests with wrong namespaces, missing `eventId`, invalid WS-Security signatures, or unauthorized callers. Verify each is blocked at the proper boundary without side effects and emits proper observability without relying on a returned SOAP Fault.

## 22. Reference Materials

- [Spring Web Services — Reference, Endpoint handling methods](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): describes `void` as the return type when no response is needed and the role of `@ResponsePayload`.
- [Spring Web Services — WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.0.x/api/org/springframework/ws/client/core/WebServiceTemplate.html): send/receive overloads and handling when no SOAP response arrives.
- [W3C — WSDL 1.1, Port Types](https://www.w3.org/TR/wsdl.html): distinguishes one-way from request-response and input/output/fault elements.
- [WS-I Basic Profile 1.1 — One-Way Operations](https://ws-i.org/Profiles/BasicProfile-1.1.html): constraints on SOAP Envelopes in HTTP responses and the limited meaning of 2xx statuses.

When applying to your project, cross-check the exact Spring-WS, JAXB, SOAP, WSDL, and WS-I profile versions supported by both sides. These links are reference documentation; the signed WSDL/XSD shared with partners remains the authoritative integration contract to test.

## 23. Summary

**`void` in a Spring-WS endpoint means the handler produces no return value and provides no SOAP response message.** With a one-way WSDL contract, the service accepts input without publishing output. Over HTTP, clients still receive a transport status, though that status does not confirm business processing succeeded.

If clients need a receipt, result, or structured error code in the same call, design a **request-response** contract with XSD/WSDL output and an endpoint using `@ResponsePayload`. If you choose one-way, invest in **idempotency, durable acceptance, timeout recovery, status observability, and interoperability testing**. Keeping Java methods, SOAP exchange patterns, HTTP transport, and business logic clearly separated is essential for building safe, maintainable, enterprise-ready contract-first Spring Web Services.
