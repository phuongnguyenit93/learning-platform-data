# Request Identifiers, Correlation Data, and Cross-System Context Propagation

In enterprise systems, a SOAP request rarely travels from one client to one server and stops. An order intake service may call inventory, payment, and shipping services, then publish an event to a queue for asynchronous processing. When a step fails, the critical question is not just **"Which SOAP Fault occurred?"**, but also **"Do these messages, logs, and actions across different systems belong to the same business request?"**

That is the purpose of **request identification**, **correlation context**, and **context propagation**. In **Spring Web Services (Spring-WS)**, this information can appear in SOAP Headers, HTTP headers, WS-Addressing, distributed tracing contexts, and log metadata; **never cram all of it into a field inside the SOAP Body**.

This lesson belongs to the **Headers and Context** chapter, set in a **contract-first** workflow covering XSD/WSDL, JAXB, SOAP endpoints/clients, interceptors, SOAP Faults, XML security, WS-Security, certificates, and interoperability testing. Examples use SOAP 1.1, business namespace `urn:example:orders:v1`, and header namespace `urn:example:context:v1`. All addresses, IDs, and company names are illustrative data.

## 1. Problem Statement: A Request Spanning Multiple Services

Suppose a buyer submits an order creation request via Spring-WS. The order service calls inventory and payment; an async worker sends a notification once the transaction completes.

~~~mermaid
sequenceDiagram
    participant C as Partner Client
    participant G as API Gateway
    participant O as Orders SOAP
    participant I as Inventory SOAP
    participant P as Payment SOAP
    participant Q as Event Broker
    participant N as Notification Worker

    C->>G: POST CreateOrder
    Note over C,G: correlationId = C-27A
    G->>O: SOAP request + correlationId
    O->>I: CheckStock + correlationId
    I-->>O: StockAvailable
    O->>P: ReservePayment + correlationId
    P-->>O: PaymentAccepted
    O->>Q: OrderCreated event + correlationId
    O-->>G: CreateOrderResponse + correlationId
    G-->>C: SOAP response
    Q-->>N: Event carries correlationId
    N->>N: Log and send notification
~~~

If each service generates its own ID without recording relationships, tracing a worker failure back to the client request becomes extremely difficult. Conversely, if every action uses **one single ID**, the system cannot tell apart an individual HTTP request, a SOAP message, a retry attempt, a trace span, or an idempotent business operation.

A sound design typically defines **multiple IDs with distinct scopes and lifecycles**.

## 2. Distinguishing Key Identifiers

| Identifier | Scope | Changes When Calling Another Service? | Primary Purpose |
| --- | --- | --- | --- |
| **Correlation ID** | Entire business flow or tracked chain of tasks. | **Normally preserved** across hops in the same flow. | Searching related logs, SOAP requests/responses, and events. |
| **Request ID** | One inbound HTTP/SOAP invocation at a service. | **Normally generated anew** at each inbound hop. | Distinguishing individual requests even under the same correlation. |
| **Message ID** | One individual SOAP message or event. | **Normally new** per message per applicable standard rules. | Identifying a message, linking responses to requests, and supporting messaging-layer deduplication when designed. |
| **Trace ID** | One distributed trace. | Preserved across spans in the same trace. | Path/latency analysis in a tracing backend. |
| **Span ID** | One unit of work inside a trace. | **Changes** per span. | Establishing parent/child relationships and per-operation timing. |
| **Idempotency key** | One potentially retried business intent. | **Preserved on retries of the same intent**; changed for new actions. | Preventing duplicate order/payment creation when requests are resent. |
| **Business ID** | A business entity, e.g., `orderId`. | Stable across the entity lifecycle. | Querying business state; may not exist before processing. |
| **Attempt ID** | One concrete network/processing attempt. | **New on every retry**. | Distinguishing attempt 1 vs attempt 2 failures, backoff, and diagnostics. |

There is no universal rule that a field named `requestId` means the exact same thing in every organization. Define an **internal/partner contract**: who allocates the ID, uniqueness scope, length limits, lifetime, retry policy, and trust level.

### 2.1. Example with a Retry

A client sends `CreateOrder` the first time and receives no response because the connection drops after the server may already have created the order.

| Value | First Attempt | Retry of Same Intent |
| --- | --- | --- |
| `correlationId` | `corr-27a` | `corr-27a` |
| `idempotencyKey` | `create-order-9b2` | `create-order-9b2` |
| `requestId` at gateway | `req-01` | `req-02` |
| `attemptId` | `try-01` | `try-02` |
| HTTP connection | Connection A | Connection B |
| `orderId` | May already be created | Must look up existing result before creating anew |

**Correlation ID is not an idempotency key.** Preserving the correlation ID only aids tracing; it does not stop the system from creating two orders. When idempotency is required, the server must store/check the key in an appropriate scope, ensure atomicity, and define consistent duplicate responses.

### 2.2. Generating IDs and Keeping Sensitive Data Out of IDs

At the integration layer, you can use random UUIDs or an organization-standardized ID format, for example:

~~~java
import java.util.UUID;

String correlationId = UUID.randomUUID().toString();
String requestId = UUID.randomUUID().toString();
~~~

A random UUID gives low collision probability in many systems, yet **does not confer authentication, authorization, or transactional uniqueness guarantees**. Business uniqueness requires appropriate constraints/storage by design.

Never build correlation IDs from emails, phone numbers, account numbers, access tokens, or SOAP Body contents. Those strings easily leak into logs, headers, trace exports, and monitoring tools; they can also expose data when forwarded across partners.

## 3. Where Should Correlation Context Live?

In a Spring-WS integration, there are four main locations:

| Location | Example | Characteristics |
| --- | --- | --- |
| **SOAP Header** | `<ctx:CorrelationId>...</ctx:CorrelationId>` | SOAP-layer metadata with a namespace; declarable in WSDL/XSD and protectable by WS-Security. |
| **HTTP Header** | `X-Request-ID` or `traceparent` | Transport layer; gateways, proxies, and tracing middleware can read it before SOAP parsing. |
| **WS-Addressing Header** | `wsa:MessageID`, `wsa:RelatesTo`, `wsa:Action` | Standardized semantics for message identity and relationships between SOAP messages when supported by the stack. |
| **Application Internal** | MDC, `MessageContext`, tracing `Context` | Used within processing scope for logs/metrics/traces; does not cross the network automatically. |

Choose the transmission channel based on contract and architecture. **Never conflate** channels: adding `traceparent` to HTTP headers does not make Spring-WS `@SoapHeader` read it automatically, and putting `CorrelationId` in the SOAP Header does not automatically copy it into MDC or event queues.

### 3.1. SOAP Header Carrying Correlation and Request IDs

An illustrative SOAP 1.1 request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
    <ctx:RequestId>req-01</ctx:RequestId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
      <ord:amount>1250000.00</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

In SOAP, **Header and Body have separate responsibilities**:

- Header describes processing/routing/coordination metadata, such as `CorrelationId` and `RequestId`.
- Body holds the `CreateOrderRequest` business request per XSD; Spring-WS can use `@PayloadRoot` to select the method from this QName.
- HTTP headers carry transport metadata, such as `Content-Type`, `SOAPAction` (SOAP 1.1), or `traceparent` when agreed.

Namespace URI `urn:example:context:v1` is the logical identifier for header elements. Prefix `ctx` is merely an XML alias and can change while preserving the QName. **Never parse SOAP Headers by searching for the literal string `"<ctx:CorrelationId>"`**, as prefixes, whitespace, and serialization vary.

### 3.2. SOAP Headers Are Not Mandatory by Default

In SOAP 1.1, `soap:mustUnderstand="1"` requires an appropriate recipient to understand and process that header; otherwise it may emit a SOAP `MustUnderstand` Fault. In SOAP 1.2, values/definitions and roles differ in namespace and interpretation.

Example:

~~~xml
<ctx:CorrelationId
    xmlns:ctx="urn:example:context:v1"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    soap:mustUnderstand="1">corr-27a</ctx:CorrelationId>
~~~

Do not enable `mustUnderstand` merely because a "header is important". If partners or message processors have not registered SOAP-semantic handling for it, XML-valid messages will still be rejected. When a contract mandates a correlation header, specify what the SOAP processor must do, which node is the recipient, behavior on missing/invalid headers, and the corresponding Fault.

**An unauthenticated correlation ID is untrusted metadata.** Never use it to determine tenant, user, scope, or transaction rights; those decisions belong to authentication/authorization and WS-Security/TLS.

## 4. Designing XSD and WSDL for Custom Correlation Headers

In a **contract-first** model, if partners must send a correlation header, documenting "just send a header" is insufficient. Specify exact namespaces, element names, types, limits, and which SOAP bindings use the header.

### 4.1. XSD for Header Metadata

Illustrative `context.xsd`, self-contained XSD 1.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:context:v1"
           xmlns:ctx="urn:example:context:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="IdentifierType">
    <xs:restriction base="xs:token">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
      <xs:pattern value="[A-Za-z0-9][A-Za-z0-9._:-]*"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="CorrelationId" type="ctx:IdentifierType"/>
  <xs:element name="RequestId" type="ctx:IdentifierType"/>
</xs:schema>
~~~

This rule accepts illustrative IDs like `corr-27a` or UUIDs, rejects blank/non-matching strings, and lowers log-injection risk. It **does not replace** HTTP size limits, Unicode/encoding checks at application boundaries, sender authentication, or sensitive-data filtering.

If strict UUID formatting is desired, agree on the standard, casing, presence/absence of `urn:uuid:`, and implement a matching validator. Never assume every trace ID is a UUID: W3C trace IDs have their own format.

### 4.2. WSDL 1.1 Declaring Header Message and SOAP Binding

WSDL 1.1 can declare a `wsdl:message` for the header and reference it from `soap:header` in `wsdl:binding`. An **excerpt** assuming the full document declares `tns` for service, `ctx` for header, and imports/includes the required schemas:

~~~xml
<wsdl:message name="CorrelationHeaderMessage">
  <wsdl:part name="correlation"
             element="ctx:CorrelationId"/>
</wsdl:message>

<wsdl:binding name="OrdersSoapBinding" type="tns:OrdersPortType">
  <soap:binding
      style="document"
      transport="http://schemas.xmlsoap.org/soap/http"/>
  <wsdl:operation name="CreateOrder">
    <soap:operation soapAction="urn:example:orders:v1/CreateOrder"/>
    <wsdl:input>
      <soap:body use="literal"/>
      <soap:header
          message="tns:CorrelationHeaderMessage"
          part="correlation"
          use="literal"/>
    </wsdl:input>
    <wsdl:output>
      <soap:body use="literal"/>
      <soap:header
          message="tns:CorrelationHeaderMessage"
          part="correlation"
          use="literal"/>
    </wsdl:output>
  </wsdl:operation>
</wsdl:binding>
~~~

This snippet is not a standalone WSDL: it omits `definitions`, `types`, request/response messages, `portType`, `service`, and namespace declarations. It illustrates **where headers are declared in the binding**. A `RequestId` header can be added with its own `wsdl:message/part` and `soap:header` if required by contract.

When using `DefaultWsdl11Definition` to generate WSDL from XSDs, do not assume the generator infers every custom SOAP Header and WS-Policy from request/response schemas. When contracts have complex headers/bindings/policies or partner sign-off, use a version-controlled static WSDL and test client code generation.

### 4.3. Requests and Responses Do Not Necessarily Use Different Request IDs

A common design is:

- `CorrelationId` stays stable across request/response pairs, even when the backend calls multiple services.
- `RequestId` identifies **an inbound request** issued by a gateway/service and can be echoed in the response so callers can look up logs.
- When a service calls downstream, it mints a **new** request ID for downstream, optionally carrying `ParentRequestId` if defined by contract.

Thus, there is no SOAP rule requiring Request ID to change in the response. Contract and field semantics dictate it; avoid mixing WS-Addressing `responseMessageId` with log-layer request IDs.

## 5. WS-Addressing: MessageID, RelatesTo, and Action

**WS-Addressing** is a specification using standardized SOAP Headers to describe message identity, destination, action, and message relationships. Common elements use namespace:

~~~text
http://www.w3.org/2005/08/addressing
~~~

An illustrative SOAP Header:

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ctx="urn:example:context:v1">
  <wsa:Action>urn:example:orders:v1/CreateOrder</wsa:Action>
  <wsa:To>https://api.example.test/ws</wsa:To>
  <wsa:MessageID>urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321</wsa:MessageID>
  <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
</soap:Header>
~~~

This snippet only illustrates the headers. Using WS-Addressing must match **WSDL, policy, binding, and SOAP client/server capabilities**; do not assume adding `wsa:MessageID` makes Spring-WS and partners automatically handle full WS-Addressing.

| WS-Addressing Element | Meaning | Equivalent to Correlation ID? |
| --- | --- | --- |
| `wsa:MessageID` | Identifies a specific message. | **No**; distinct SOAP messages normally get their own IDs. |
| `wsa:RelatesTo` | Links a message to another, typically response to request. | **No**; message-level relation, not necessarily a whole workflow. |
| `wsa:Action` | URI identifying action/message semantics. | **No**; may participate in dispatch/binding. |
| `wsa:To` | Message destination per WS-Addressing. | **No**; must align with routing and transport. |
| `wsa:ReplyTo` | Destination for replies in applicable patterns. | **No**; used for response routing. |
| `wsa:FaultTo` | Destination for SOAP Faults when supported. | **No**; used for error routing. |

### 5.1. Response Has Its Own MessageID and RelatesTo Pointing to Request

Request carries `MessageID`:

~~~xml
<wsa:MessageID xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
</wsa:MessageID>
~~~

Response may carry:

~~~xml
<wsa:MessageID xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:547b192a-ae0a-4b9f-8f6b-24882e12f457
</wsa:MessageID>
<wsa:RelatesTo xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:uuid:3d2d8d01-a914-4f25-a63f-c7400825f321
</wsa:RelatesTo>
~~~

Characteristics:

- Response has a **different MessageID** from the request.
- `RelatesTo` indicates which request `MessageID` the response correlates with.
- Custom `CorrelationId` can remain `corr-27a` across request, response, downstream calls, and events.

If partners already use official WS-Addressing, leverage standard fields per their semantics. However, **WS-Addressing does not replace distributed tracing, idempotency, or authorization**.

### 5.2. When Is a Custom MessageID Unnecessary?

If the only goal is pairing a SOAP response with its request and partners already use WS-Addressing, `MessageID`/`RelatesTo` can fulfill that need. When linking **multiple sequential or parallel requests across systems**, a workflow-scoped correlation ID or trace context remains valuable.

Never put the exact same UUID into `MessageID`, `CorrelationId`, `RequestId`, and `trace-id` just for simplicity. Doing so destroys the ability to distinguish **messages, invocations, workflows, and distributed traces**.

## 6. W3C Trace Context and HTTP Headers: Not SOAP Headers

Many observability platforms carry **distributed tracing context** over HTTP. W3C Trace Context's `traceparent` header has the general format:

~~~text
version-traceid-parentid-flags
~~~

Example:

~~~http
POST /ws HTTP/1.1
Host: api.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Request-ID: req-01
~~~

In version `00`:

- `00` is the version; `4bf92f3577b34da6a3ce929d0e0e4736` is a 32-hex-character trace ID.
- `00f067aa0ba902b7` is a 16-hex-character parent/span ID.
- `01` is trace flags (including the sampled bit per W3C spec).
- Neither trace ID nor parent ID may be all zeros per `traceparent` validity rules.

`tracestate` is an optional header conveying vendor-specific tracing data per spec; `baggage` can carry explicitly permitted cross-hop metadata. Never put PII, tokens, passwords, certificates, or unbounded values into `baggage`/`tracestate`.

### 6.1. One Trace Can Span Many Requests and Spans

~~~text
Gateway receives HTTP traceparent
  → OpenTelemetry/instrumentation creates server span
  → Orders SOAP calls Inventory SOAP: creates new client span
  → Injects traceparent into outbound HTTP
  → Inventory extracts context, creates server span
  → Trace backend links spans sharing the trace
~~~

Across spans in the same trace, **trace ID normally stays constant**, while **span ID changes**. This differs from application request IDs and business correlation IDs.

Never assume `WebServiceTemplate` automatically copies HTTP `traceparent` from inbound requests to outbound SOAP calls. Use supported instrumentation/propagators for your Spring-WS message sender/transport and application version. If implementing manually, follow format rules, sampling, and trust boundaries rather than blindly echoing raw external client strings without validation.

### 6.2. Channels Can Coexist

~~~text
HTTP traceparent       = distributed trace-id / parent-id
HTTP X-Request-ID      = request-id used by gateway (by convention)
SOAP ctx:CorrelationId = workflow correlation-id
SOAP wsa:MessageID     = WS-Addressing message-id
~~~

They serve distinct goals and do not need to be forced into one field. When crossing to a message broker (non-HTTP), metadata must travel in event headers or event envelopes; HTTP headers do not survive into queues automatically. When tracing shifts from synchronous to asynchronous processing, continuing the trace vs starting a linked trace with **span links** depends on policy and your tracing backend's support.

## 7. Reading Correlation Headers in a Spring-WS Endpoint

In Spring-WS, `@RequestPayload` maps the **SOAP Body**, while `@SoapHeader` can extract an element from the SOAP Header by QName. For annotation-based endpoints, an illustrative signature:

~~~java
import java.util.regex.Pattern;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.server.endpoint.annotation.SoapHeader;

@Endpoint
public class OrdersEndpoint {
    private static final String ORDER_NS = "urn:example:orders:v1";
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9._:-]{0,63}");

    private final OrderApplicationService orderService;

    public OrdersEndpoint(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PayloadRoot(namespace = ORDER_NS,
                 localPart = "CreateOrderRequest")
    @ResponsePayload
    public CreateOrderResponse create(
        @RequestPayload CreateOrderRequest request,
        @SoapHeader("{urn:example:context:v1}CorrelationId")
        SoapHeaderElement correlationHeader) {

        String correlationId = correlationHeader.getText();

        if (correlationId == null
                || !SAFE_ID.matcher(correlationId).matches()) {
            throw new InvalidCorrelationContextException(
                "Invalid correlation identifier");
        }

        return orderService.createOrder(request, correlationId);
    }
}
~~~

**Scope:** `CreateOrderRequest` and `CreateOrderResponse` are hypothetical JAXB DTOs generated from XSD; `OrderApplicationService` and `InvalidCorrelationContextException` are application-defined. This snippet shows the signature, not a standalone Spring Boot app. Verify `@SoapHeader`, argument resolvers, missing-header behavior, and JAXB adapters for your **actual Spring-WS version**.

The three annotations have distinct roles:

1. `@PayloadRoot` selects the method by QName `{urn:example:orders:v1}CreateOrderRequest` in the SOAP Body.
2. `@RequestPayload` binds Body business data to a JAXB object.
3. `@SoapHeader` extracts the `{urn:example:context:v1}CorrelationId` header.

`@SoapHeader` is **not** Spring MVC's `@RequestHeader` and never reads HTTP `X-Request-ID`/`traceparent`. When a header is optional and an ID must be generated if missing, an **interceptor** running before the method is usually more flexible than a mandatory method parameter.

### 7.1. QName Is Independent of XML Prefix

These two headers share the same QName:

~~~xml
<ctx:CorrelationId xmlns:ctx="urn:example:context:v1">corr-27a</ctx:CorrelationId>
~~~

~~~xml
<c:CorrelationId xmlns:c="urn:example:context:v1">corr-27a</ctx:CorrelationId>
~~~

A header with the same local name yet a different namespace, such as `urn:untrusted:context`, is **not** the contract correlation header. Never look up `CorrelationId` by raw string or `localName` alone: always compare full QNames (namespace URI and local name).

### 7.2. Missing, Duplicate, and Invalid Headers

If a client sends two `CorrelationId` headers with the same QName, the system needs a clear policy: **reject ambiguity** or follow an explicit contract rule; never pick first/last arbitrarily.

If the header is missing, a trusted gateway or service may generate a correlation ID and echo it; if it contains control characters, newlines, exceeds max length, or violates the pattern, reject or replace it per published policy. **Never trust a client-sent ID to decide tenant, user, or transaction rights.**

## 8. Interceptors and MessageContext: Preserving IDs Within One Request

Spring-WS provides `MessageContext` to access SOAP request/response messages and store properties within the **scope of one processing cycle**. An `EndpointInterceptor` fits shared cross-cutting logic like reading/generating correlation IDs, populating logging context, and echoing into responses.

### 8.1. Example Interceptor Generating/Echoing CorrelationId

The code below illustrates an interceptor handling a scalar SOAP header:

~~~java
import java.util.Iterator;
import java.util.UUID;
import java.util.regex.Pattern;
import javax.xml.namespace.QName;

import org.slf4j.MDC;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationInterceptor
        implements EndpointInterceptor {

    public static final String CONTEXT_KEY =
        "com.example.soap.correlationId";

    private static final QName CORRELATION = new QName(
        "urn:example:context:v1", "CorrelationId", "ctx");

    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9._:-]{0,63}");

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        SoapMessage request = (SoapMessage) context.getRequest();
        String incoming = findUnique(
            request.getSoapHeader(), CORRELATION);

        String id;
        if (incoming == null) {
            id = UUID.randomUUID().toString();
        } else if (SAFE_ID.matcher(incoming).matches()) {
            id = incoming;
        } else {
            throw new IllegalArgumentException(
                "Invalid correlation identifier");
        }

        context.setProperty(CONTEXT_KEY, id);
        MDC.put("correlationId", id);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        echoIfPresent(context);
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        echoIfPresent(context);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        MDC.remove("correlationId");
    }

    private static String findUnique(
            SoapHeader header, QName name) {

        String result = null;
        Iterator<SoapHeaderElement> it =
            header.examineAllHeaderElements();

        while (it.hasNext()) {
            SoapHeaderElement item = it.next();
            if (name.equals(item.getName())) {
                if (result != null) {
                    throw new IllegalArgumentException(
                        "Duplicate correlation header");
                }
                result = item.getText();
            }
        }
        return result;
    }

    private static void echoIfPresent(MessageContext context) {
        if (!context.hasResponse()) {
            return;
        }
        Object value = context.getProperty(CONTEXT_KEY);
        if (!(value instanceof String id)) {
            return;
        }
        SoapMessage response = (SoapMessage) context.getResponse();
        SoapHeaderElement element =
            response.getSoapHeader().addHeaderElement(CORRELATION);
        element.setText(id);
    }
}
~~~

**Limitations of this example:** register the interceptor in Spring-WS config (e.g., via `WsConfigurer#addInterceptors`), define ordering relative to security/validation interceptors, and configure an exception resolver for malformed headers. The code assumes both request and response are `SoapMessage`, this interceptor is the sole component echoing `CorrelationId`, and the JDK/runtime supports the syntax used. If other code already added the header, handle duplicates instead of appending another.

`handleResponse` and `handleFault` allow returning correlation IDs on both successful replies and Faults **when the framework has created a SOAP response and invoked the interceptor**. There is no guarantee the interceptor can add headers to HTTP errors occurring **before** Spring-WS creates a SOAP message (e.g., TLS handshakes, proxy rejections, malformed transport).

If `handleRequest` throws an exception, the interceptor chain may not complete as on a happy path. Production designs must verify MDC cleanup on error paths as well, potentially via an HTTP-boundary filter with `try/finally` or managed context scoping, especially with thread reuse.

### 8.2. Do Not Store IDs in Mutable Interceptor Fields

Spring interceptor beans are typically shared across **multiple concurrent requests**. Never declare fields like:

~~~java
// Wrong: another request can overwrite this data.
private String currentCorrelationId;
~~~

`MessageContext#setProperty(...)` scopes values to the message context; `MDC` scopes metadata to the execution context/thread; local method variables are isolated per call. To pass into business services, read the property in the endpoint or pass the ID as a method argument. Never retain `MessageContext` in fields or pass it to workers after the HTTP request ends.

### 8.3. Registering the Interceptor and Processing Order

Sample Spring-WS configuration:

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class WsConfig implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(new CorrelationInterceptor());
    }
}
~~~

This is a minimal instructional config. A real application may inject the interceptor as a bean rather than calling `new`, alongside other interceptors (security, validation, logging). Registration order determines when data is read/verified and which values are safe for logs. **Never place user/tenant trust logic inside a correlation interceptor running before authentication.**

## 9. Spring-WS Client: Adding Correlation Headers When Calling Downstream

When the Orders service calls Inventory or Payment via `WebServiceTemplate`, it must **inject** the verified correlation ID into the new SOAP message. Meanwhile, each downstream call should receive a fresh request ID per agreed convention.

### 9.1. WebServiceMessageCallback to Write SOAP Headers

Illustrative call with a JAXB request object:

~~~java
import java.util.UUID;
import javax.xml.namespace.QName;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

String correlationId = trustedCorrelationId;
String downstreamRequestId = UUID.randomUUID().toString();

WebServiceTemplate template = inventoryTemplate;

Object result = template.marshalSendAndReceive(
    "https://inventory.example.test/ws",
    inventoryRequest,
    new WebServiceMessageCallback() {
        @Override
        public void doWithMessage(WebServiceMessage message) {
            SoapMessage soap = (SoapMessage) message;
            soap.setSoapAction(
                "urn:example:inventory:v1/CheckStock");

            SoapHeader header = soap.getSoapHeader();

            header.addHeaderElement(new QName(
                "urn:example:context:v1", "CorrelationId", "ctx"
            )).setText(correlationId);

            header.addHeaderElement(new QName(
                "urn:example:context:v1", "RequestId", "ctx"
            )).setText(downstreamRequestId);
        }
    }
);
~~~

**Assumptions:** `inventoryTemplate` is configured with the SOAP message factory, marshaller/unmarshaller, HTTP sender, and security; `inventoryRequest` has JAXB root metadata compatible with WSDL/XSD; `trustedCorrelationId` was previously created or validated. The URI and SOAPAction are illustrative, not live endpoints.

The callback modifies the **SOAP Header** and `SOAPAction`; never add such metadata as fields in the JAXB SOAP Body unless specified by the contract. `SOAPAction` must match the WSDL binding, never guessed from a Java method name.

### 9.2. What Else Is Needed Beyond the Callback?

When the client must propagate distributed tracing over HTTP, a callback adding SOAP Headers **does not automatically inject** `traceparent` into the HTTP request. That belongs to instrumentation or transport connections compatible with your `WebServiceTemplate`/message sender.

When the client must send WS-Security UsernameToken/signatures/certificates, use an appropriate **security interceptor/runtime**. Correlation headers do not replace security policies. If a header must be signed, insert the metadata **before the signing step** and include it within the agreed signed-parts policy/references; adding or editing headers post-signing can invalidate signatures.

Across many calls, implement a shared client interceptor to inject correlation context instead of repeating callbacks on every operation. However, client-side `ClientInterceptor` differs from server-side `EndpointInterceptor`: verify `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion` semantics for your API version.

## 10. Context Propagation Across Systems and Asynchronous Tasks

A correlation ID is useful only when **every receiving and forwarding step follows explicit rules**. Propagation design should separate layers:

~~~mermaid
flowchart LR
    A["Client / Gateway"] --> B["Orders SOAP"]
    B --> C["Inventory SOAP"]
    B --> D["Payment SOAP"]
    B --> E["OrderCreated event"]
    E --> F["Notification Worker"]
    F --> G["Email/SMS service"]

    A -. "corr-27a" .-> B
    B -. "corr-27a" .-> C
    B -. "corr-27a" .-> D
    B -. "corr-27a" .-> E
    E -. "corr-27a" .-> F
    F -. "corr-27a" .-> G
~~~

Each hop should execute these steps in order:

1. **Extract**: read metadata from SOAP/HTTP/event envelopes at the inbound boundary.
2. **Validate**: check QName, length, characters, cardinality, and trust boundaries; never trust security claims just because an ID exists.
3. **Resolve**: adopt a trusted correlation ID per policy, or mint a new one if absent; generate a separate request ID for the current hop.
4. **Store locally**: keep in `MessageContext`, request-scoped metadata/tracing context, or explicit parameters.
5. **Use**: attach to logs/metrics/traces per data-protection policies.
6. **Inject**: forward correlation ID into outgoing SOAP Headers/HTTP/event metadata; generate appropriate request/message IDs for outgoing hops.
7. **Clean up**: clear MDC/thread-local context once the request completes; never retain stream references or contexts past their lifecycle.

### 10.1. Per-Hop Value Table

| Hop | Correlation ID | Request ID | Message ID/Attempt | Notes |
| --- | --- | --- | --- | --- |
| Client → Gateway | `corr-27a` | `req-client-1` | `msg-client-1` | External untrusted boundary; gateway validates. |
| Gateway → Orders | `corr-27a` | `req-gw-1` | `msg-gw-1` | Gateway may issue new request/message IDs. |
| Orders → Inventory | `corr-27a` | `req-inv-1` | `msg-inv-1` | Separate trace span for the Inventory call. |
| Orders → Payment | `corr-27a` | `req-pay-1` | `msg-pay-1` | Never reuse the Inventory request's ID. |
| Orders → event broker | `corr-27a` | `req-pub-1` | `event-1` | Event identifier may require separate deduplication. |
| Broker → Notification | `corr-27a` | `req-worker-1` | separate delivery attempt | Worker creates a new execution context. |

The strings in this table are readable illustrative labels, not a mandatory format. Real systems should define explicit ID formats and versioning. `requestId` may be issued by a gateway and preserved in the request-response pair; when a service initiates downstream requests, give each hop a new ID for precise tracing.

### 10.2. Propagation via Message Brokers

When processing `OrderCreated` via queues/topics, correlation metadata can travel in **broker message headers** or an explicit event envelope, e.g.:

~~~json
{
  "eventId": "event-1",
  "eventType": "OrderCreated",
  "correlationId": "corr-27a",
  "causationId": "msg-gw-1",
  "occurredAt": "2026-11-27T02:00:00Z",
  "payload": {
    "orderId": "ORD-000184",
    "status": "ACCEPTED"
  }
}
~~~

This is an **illustrative event schema**, not a default format of JMS/Kafka/RabbitMQ. `causationId`, if adopted by an organization, typically points to the message/event/command that directly caused the current event; document the referenced entity clearly. `eventId` is usually unique per event to aid deduplication and duplicate-delivery investigations.

When the worker consumes the event, it can:

- Read `correlationId` and `eventId`, validate them, and populate the logging context.
- Generate a fresh execution/request ID for this processing run.
- Continue tracing context if validly propagated and supported by propagators; otherwise start a new trace linked via available metadata.
- Handle processing idempotently if the broker provides at-least-once delivery or handlers may retry.
- Clean up metadata upon completion; never inherit ThreadLocal/MDC from a previous event.

**Never serialize raw `MessageContext` or `SoapMessage` objects onto a broker**: those belong to the original Spring-WS request and can hold streams, XML trees, sensitive metadata, and incompatible lifecycles. Forward only fields permitted by the event schema/contract.

### 10.3. Fan-Out and Parallel Branches

Orders calls Inventory and Payment concurrently. Both keep `correlationId=corr-27a`, yet each branch gets its own request ID. Under distributed tracing, the two branches spawn child spans under the same trace ID with proper parent/span links.

Searching logs solely by correlation ID returns both branches mixed together. Analyzing **ordering and root cause** requires timestamps, service names, operations, request/message IDs, span IDs, outcomes, and parent/causation relationships; correlation ID alone cannot express dependency graphs.

## 11. Retries, Timeouts, and Idempotency: Which IDs Stay, Which Change?

This is a common pitfall when a SOAP client times out: **a timeout does not prove the server never processed the request**. The client might drop the connection after the payment service committed the transaction yet before the response arrived.

### 11.1. Order Creation Retry Example

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders SOAP
    participant DB as Database

    C->>O: CreateOrder, key=op-9b2, corr=corr-27a, attempt=1
    O->>DB: Persist order with key=op-9b2
    DB-->>O: ORD-000184
    Note over C,O: Network timeout, client misses response
    C->>O: Retry, same key=op-9b2, corr=corr-27a, attempt=2
    O->>DB: Look up idempotency key
    DB-->>O: ORD-000184 already exists
    O-->>C: Contract-compliant result, no duplicate order created
~~~

A common rule:

| Data | On Retry of Same Action | Why |
| --- | --- | --- |
| `correlationId` | Usually preserved | Links all attempts belonging to the same workflow. |
| `idempotencyKey` | **Preserved** | Lets the server recognize the same business intent. |
| `requestId`/attempt ID | Generated anew | Distinguishes individual transmissions and transport errors. |
| `wsa:MessageID` | Per agreed addressing/retransmission rules | Clarifies whether resending the exact message or creating a new message. |
| `traceId` | May continue existing trace or start a linked trace | Depends on timing, sampling, and tracing model. |
| `orderId` | Not regenerated if idempotency finds an existing record | Preserves business state. |

Never use `CorrelationId` as the sole deduplication key to prevent duplicate payments: one workflow can legitimately contain multiple distinct operations. **Idempotency keys must be properly scoped**, e.g., by tenant + operation + business action, with retention windows, atomicity, mismatch handling for changed payloads, and consistent replay responses.

### 11.2. Idempotency vs WS-Security Replay Protection

WS-Security timestamps, nonces, and signatures support replay detection at the message/credential layer. However, a legitimate business retry may use a new SOAP message, fresh security headers, and the same idempotency key.

Conversely, a valid WS-Security signature **does not prevent** duplicate orders if the client invokes `CreateOrder` multiple times. Both layers must be addressed by design.

## 12. Security and Trust for Correlation Metadata

A correlation header looks harmless because it is just an ID string, yet it flows into logs, API gateways, tracing backends, and may be echoed back to clients. Treat it as **untrusted boundary input**.

### 12.1. Operational Principles

| Risk | Mitigation |
| --- | --- |
| Header injection / log forging via newlines | Restrict charset and length; never log raw unescaped headers. |
| External caller intentionally sends another customer's correlation ID | Never use correlation ID for access decisions; protect log queries with authorization. |
| Flooding thousands of duplicate headers | Bound total header/message size; reject duplicates per contract. |
| ID contains PII, tokens, or secrets | Never derive IDs from sensitive data; mask/redact in logs. |
| Client-chosen ID causes collisions | Define allocation/trust boundaries, mint server IDs when needed; never use as a secure DB key. |
| SOAP Header altered by intermediaries | TLS protects transport hops; WS-Security signatures/policies when end-to-end protection is needed. |
| Oversized baggage across hops | Allowlist keys/values, cap size/depth, never carry secrets. |
| Using correlation to bypass tenant checks | Derive tenant/user/scope strictly from verified identity. |

If the `CorrelationId` header must be signed via WS-Security, include it in signature references per the real policy. **Never assume an XML Signature in the SOAP Header automatically signs all sibling headers.** Receivers must verify exactly which XML parts were verified and which data is trusted.

### 12.2. TLS, Client Certificates, and WS-Security Have Separate Roles

- **TLS** protects the link between client and the adjacent endpoint/proxy.
- **mTLS/client certificates** authenticate the peer at the TLS layer when configured with proper trust checks.
- **WS-Security** authenticates/protects SOAP content per message policy, vital across multi-hop intermediaries.
- **Correlation ID** supports tracing; it is **not** a credential, bearer token, or digital signature.

A SOAP request with a valid correlation ID yet an invalid certificate/signature must still be rejected per security policy. A validly authenticated SOAP request lacking a correlation ID can have an ID supplied by the server if the contract permits.

### 12.3. Avoid Exposing SOAP Content in Logs

A useful troubleshooting log entry typically needs:

~~~text
timestamp=2026-11-27T02:00:00Z
service=orders-soap
operation=CreateOrder
correlationId=corr-27a
requestId=req-gw-1
traceId=4bf92f3577b34da6a3ce929d0e0e4736
outcome=SOAP_FAULT
faultCategory=VALIDATION
durationMs=42
~~~

Figures in this example are simulated, not measurements from a live system. When logging, favor **filtered metadata** over printing full SOAP Envelopes containing personal info, tokens, or private keys. If capturing raw SOAP is strictly necessary for debugging, enforce access controls, redaction, encryption, retention limits, and approvals.

### 12.4. XML Parsers Still Need Hardening

A correlation XML header can contain DTDs/entities or complex XML if the parser accepts untrusted input. Protect SOAP parsers/transformers against XXE, external entities, excessive XML depth, and oversized payloads. Running regex on `getText()` **after parsing** does not substitute for secure XML parser configuration and gateway/server size limits.

## 13. Correlation IDs in SOAP Responses, SOAP Faults, and Transport Errors

A resilient integration supports debugging failures, not just happy paths.

### 13.1. Echoing Correlation in Successful Responses

Example SOAP 1.1 response preserving `CorrelationId` from the request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1"
    xmlns:ord="urn:example:orders:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:CreateOrderResponse>
      <ord:orderId>ORD-000184</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:CreateOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

In this setup, the client reads the header to reconcile its logs with the server's. If the response also includes `RequestId`, the contract must clarify **which inbound request's ID** it represents (e.g., the gateway-issued request ID), rather than implying a new HTTP request.

### 13.2. SOAP Faults Can Also Carry CorrelationId

Example server returning a SOAP 1.1 Fault for invalid input:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="urn:example:context:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-27a</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid request</faultstring>
      <detail>
        <errorCode>INVALID_ORDER_REQUEST</errorCode>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
~~~

This is an **illustrative example**, not automatically emitted from an arbitrary exception. In Spring-WS, SOAP Faults are typically produced by exception resolvers/message processors such as `SoapFaultMappingExceptionResolver`. The interceptor must be registered and participate on the Fault path to attach headers as designed. SOAP 1.2 uses a different Fault structure than SOAP 1.1.

**Never cram correlation headers arbitrarily into Fault details** if the contract expects a dedicated header or defines an XSD for Fault details. You may include an agreed diagnostic code in `detail`, but never expose stack traces, tokens, server file paths, or secrets in Faults.

### 13.3. Not Every Error Produces a SOAP Fault

Failures can happen before Spring-WS processes the request:

- DNS/TLS handshake failure or untrusted certificates.
- Gateway rejections due to payload size, authentication, or rate limits.
- Proxy timeouts, open circuit breakers, or connection resets.
- Malformed HTTP data unable to construct a SOAP message.

In those cases, **neither a SOAP Envelope nor a correlation SOAP Header is guaranteed in the response**. The gateway may return its own HTTP request ID to aid log lookup. Operators must therefore be able to search by **gateway request ID, trace ID, and correlation ID** depending on which layer failed.

If a WS-Security interceptor detects an invalid signature, the request may be rejected before the endpoint. **Do not echo unverified headers unconditionally** when trust policy demands trusted metadata; emit a server-generated ID on the Fault and record internal linkage safely.

## 14. Designing Logging and Observability

A useful log record answers **what happened, in which service, during which request, and for which workflow/trace**.

| Field | Meaning | Notes |
| --- | --- | --- |
| `timestamp` | Event timestamp. | Use consistent time standard, e.g., UTC. |
| `service`, `environment` | Service and environment. | Standardized fields, not ambiguous free text. |
| `operation` | SOAP operation or payload QName. | Multiple operations often share `/ws`. |
| `correlationId` | Workflow ID. | Use only validated or server-minted IDs. |
| `requestId` | Single invocation at a service. | Usually unique to the inbound hop. |
| `messageId` | WS-Addressing/event message ID if present. | Distinct from request ID and correlation ID. |
| `traceId`, `spanId` | Distributed tracing context. | Do not invent span IDs when instrumentation exists. |
| `durationMs`, `outcome` | Elapsed time, outcome/error class. | Leak no secrets. |
| `faultCode` | SOAP Fault code if applicable. | Map to stable category/enum. |

Example log metadata:

~~~text
timestamp=2026-11-27T02:00:00Z
service=orders-soap
operation=CreateOrder
correlationId=corr-27a
requestId=req-gw-1
traceId=4bf92f3577b34da6a3ce929d0e0e4736
outcome=SOAP_FAULT
faultCategory=VALIDATION
durationMs=42
~~~

Values in this example are simulated. When storing logs, prefer **filtered metadata** rather than entire SOAP Envelopes holding PII, tokens, passwords, or private keys. If raw SOAP is genuinely needed for investigation, enforce authorization, redaction, encryption, and retention limits.

### 14.1. Sampling Causes Missing Traces; Correlation Bridges the Gap

Distributed traces can be sampled or lose spans due to exporters/networks. Correlation IDs help locate complementary logs, though logs also have finite retention and filtering. Define retention, quotas, sampling, privacy controls, and access permissions.

Never turn correlation ID into a public lookup parameter allowing users to read another workflow's logs. The ID is **not a credential**; log access must be authorized independently.

### 14.2. MDC Does Not Follow `CompletableFuture` Automatically

~~~java
MDC.put("correlationId", correlationId);
try {
    CompletableFuture.runAsync(() -> {
        // Another thread does not inherit MDC by default.
        notificationService.send();
    }, executor);
} finally {
    MDC.remove("correlationId");
}
~~~

To propagate context into async tasks, use an explicit mechanism: capture validated metadata and set/restore MDC inside the task, use a `TaskDecorator`, or adopt a supported context-propagation library. For traces, never just copy `traceId` as a raw `String`; manage parent/span or span-link semantics via tracing APIs.

In thread pools, always clear logging context in `finally` and never store correlation in static/global mutable state: a single thread serves many different requests.

## 15. Testing Cross-Boundary Propagation

A unit test calling `OrdersEndpoint#createOrder(...)` directly does not prove SOAP Headers are parsed, interceptors store IDs, or clients send downstream headers properly. You must test **the boundaries**.

### 15.1. Test Matrix

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Valid Header QName | `ctx:CorrelationId=corr-27a` | Server handles/echoes ID per contract. |
| Prefix changed | `x:CorrelationId` with same namespace | Handled as the exact same QName. |
| Wrong namespace | `CorrelationId` in another namespace | Not trusted as contract metadata. |
| Missing header | SOAP request with Body only | Generates ID or emits Fault per policy. |
| Duplicate header | Two `ctx:CorrelationId` elements | Rejects or handles per explicit rule; never picks randomly. |
| Newlines / oversized | ID outside pattern | Safely rejected/replaced; no log forging. |
| Successful response | Valid input | Echoes ID; JAXB response matches XSD. |
| SOAP Fault | Validation/business failure | Fault matches SOAP version; echoes when pipeline allows. |
| TLS/proxy error | Request never reaches Spring-WS | Gateway ID available for tracing; do not expect SOAP Fault. |
| Orders → Inventory | Outbound SOAP | Same correlation, new request ID, WSDL-compliant SOAPAction. |
| Orders → Payment fan-out | Two outbound calls | Same correlation, distinct request IDs. |
| Retry | Two sends of same intent | Idempotency key preserved, attempt ID changed, no duplicate side effects. |
| Queue redelivery | Re-delivered event | Stable event ID, new worker attempt, idempotent processing. |
| Thread pool | Two requests on one thread | MDC does not leak data from previous request. |
| W3C traceparent | Valid and malformed headers | Safe propagation, no crash, proper spans. |
| WS-Security | Header required to be signed | Verified properly against signed references/policy. |

### 15.2. Sending HTTP Requests with Real SOAP Headers

Suppose the test application exposes SOAP endpoint `http://localhost:8080/ws`. Save the SOAP Envelope from section 3 into UTF-8 file `create-order.xml` and run:

~~~powershell
curl.exe --include --request POST --header 'Content-Type: text/xml; charset=utf-8' --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' --header 'X-Request-ID: req-01' --header 'traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01' --data-binary '@create-order.xml' 'http://localhost:8080/ws'
~~~

Both `SOAPAction` and URL are illustrative; substitute real values from WSDL `soap:operation`/`soap:address`. HTTP headers in the command **do not create SOAP Headers**: `<ctx:CorrelationId>` must reside inside the XML request file. Gateways/instrumentation read `traceparent`/`X-Request-ID` at the HTTP layer when configured.

After sending, inspect SOAP Header/Body, response QNames, any SOAP Faults, and logs across Orders and each downstream service, then reconcile correlation IDs and request/message IDs. HTTP 200 **does not by itself prove** SOAP Body or headers match the contract.

Use `MockWebServiceClient` to test Spring-WS server endpoints/interceptors inside `ApplicationContext`, and `MockWebServiceServer` or matching test transports to verify `WebServiceTemplate` outbound calls. Those tests do not replace real end-to-end HTTP/TLS/proxy verification.

### 15.3. Interoperability Testing with Other Client Stacks

If the WSDL declares custom SOAP Headers via `soap:header`, generate test clients in JAX-WS/.NET from the **published WSDL** to verify client tooling exposes expected APIs to send/receive headers. Depending on the generator/runtime, headers may map to method parameters, handlers, interceptors, or dedicated contexts.

If a header is **omitted from the WSDL**, client generators are not obligated to know about it. Additional SOAP handlers/callbacks may be required. Never add correlation fields to the Body XSD just to dodge missing WSDL headers, as that changes the contract at the wrong layer.

## 16. Common Issues and Isolation Techniques

| Symptom | Typical Cause | Where to Check |
| --- | --- | --- |
| Correlation ID vanishes after calling another service | `WebServiceTemplate`/callback omits injection; metadata lost across transport. | Capture outgoing SOAP Headers in test environment. |
| `@SoapHeader` fails to read `X-Request-ID` | Confusing SOAP Header with HTTP Header. | Read at transport/gateway or map explicitly to SOAP Header. |
| Header shares local name yet fails to match | Different namespace URI; code checks prefix or local name only. | Compare full QNames and inspect XML namespaces. |
| Client receives `MustUnderstand` Fault | Header has `mustUnderstand` yet recipient lacks matching processor. | Check contract, SOAP role/actor, and registered handlers. |
| Response does not echo correlation | Interceptor unregistered, skipped on Fault, or response absent. | Inspect interceptor chain and lifecycle. |
| Retries reuse the same request ID across attempts | Copied entire outbound metadata from first attempt. | Preserve correlation/idempotency; mint new request/attempt IDs per policy. |
| Same correlation yet two orders created | Confusing correlation with idempotency. | Implement idempotency store and atomic checks. |
| Request A's log shows Request B's ID | MDC or ThreadLocal not cleaned up in thread pool. | `finally`, `afterCompletion`, context propagation, and concurrency tests. |
| Trace ID changes at an unintended hop | Uninstrumented propagator or HTTP sender. | Compare inbound/outbound `traceparent`, tracing SDK, and exports. |
| WS-Security fails after adding header | Altered signed data or mismatched signed references/policy. | Inject before signing; verify policy and references. |
| Customer-supplied ID contains tokens/PII | Building IDs from sensitive data, unredacted header logs. | Random opaque IDs, validation, redaction, access controls. |
| Client gets 502/504 instead of SOAP Fault | Proxy/transport error before or outside SOAP processing. | Check gateway request ID and transport logs. |
| Event broker loses correlation | Kept only in request-scoped `MessageContext`/MDC. | Put metadata into event headers/envelopes. |
| Client guesses IDs to view others' logs | Failing to separate correlation from authorization. | Never use IDs as credentials; enforce query permissions. |
| Two CorrelationId headers have different values | Parser arbitrarily picks first/last header. | Check duplicates by QName; reject when contract mandates one. |

**Recommended debugging sequence:** start from raw HTTP/SOAP request and gateway ID → check SOAP Header QName → verify ID validation/generation → inspect `MessageContext`/MDC → capture outgoing SOAP/HTTP → check downstream logs/traces → check queue event metadata → compare response or Fault. Pinpoint the last layer holding the right value rather than changing multiple interceptors at once.

## 17. Practice Scenarios and Case Questions

### Scenario A — One Correlation ID, Three Distinct Requests

Orders calls Inventory and Payment after receiving an initial SOAP request:

~~~text
Inbound Orders:   correlation=corr-27a, request=req-order-1
Outbound Stock:   correlation=?,       request=?
Outbound Payment: correlation=?,       request=?
~~~

**Answer:** keep `corr-27a` for both downstream calls, and generate two separate new request IDs, e.g., `req-stock-1` and `req-payment-1`. With tracing, create distinct client spans with proper parent/span links.

### Scenario B — SOAP Response Contains RelatesTo

Request carries `wsa:MessageID=urn:uuid:A`; response carries `wsa:MessageID=urn:uuid:B` and `wsa:RelatesTo=urn:uuid:A`.

**Answer:** `B` identifies the response message, while `RelatesTo=A` links it to the request message. This pair does not replace a workflow-wide correlation ID across multiple sequential SOAP messages.

### Scenario C — Legacy Client Has Not Implemented Correlation Headers

A partner does not yet send `ctx:CorrelationId`, while the current contract keeps the header optional.

**Answer:** the gateway or server can generate a new ID and include it in logs/responses per policy. If a future contract makes it mandatory, plan backward-compatible rollout with legacy clients; never turn on `mustUnderstand` assuming all partners already support it.

### Scenario D — Timeout Causes Duplicate Payment

A client invokes `ReservePayment` twice after a timeout. Both requests share a correlation ID but lack an idempotency key.

**Answer:** correlation only assists tracing; **it does not prevent duplicate side effects**. Introduce a properly scoped idempotency key, persist outcomes/transactions atomically, and return consistent results for retries of the same intent. Attempt/request IDs still change on each retry.

### Scenario E — Logs Mix Data Between Customers

An endpoint stores the correlation ID in a mutable field on a singleton interceptor and reads it when writing response headers.

**Answer:** concurrent requests can overwrite that field. Move it to a `MessageContext` property or request-scoped metadata, clean up MDC after every request, and run concurrency tests.

### Scenario F — Unsigned Tenant Header

WS-Security verifies a valid signature on the SOAP Body, yet SOAP Header `<ctx:Tenant>other-company</ctx:Tenant>` is not covered by signed references. The endpoint immediately trusts it to query the database.

**Answer:** **trust boundary / authorization** flaw. A partially signed SOAP message does not prove sibling headers are verified. Verify trusted identity, adequate signature coverage, and tenant authorization before accessing data.

### Self-Check Questions

1. When should correlation ID stay unchanged across multiple calls? When must request ID change?
2. How do `wsa:MessageID` and `wsa:RelatesTo` differ from a custom `CorrelationId`?
3. Why can `@SoapHeader` not read HTTP `traceparent`?
4. Do `MessageContext` and MDC propagate automatically across HTTP or message brokers?
5. How does a retry sharing an idempotency key differ from replaying the same WS-Security nonce/timestamp?
6. When `mustUnderstand="1"` triggers a SOAP Fault, what must be checked at the recipient?
7. Why does an echoed correlation ID not prove the server authenticated the client?
8. What must be tracked so metadata survives fan-out, queue redelivery, and thread handoffs?

## 18. Implementation Checklist and Takeaways

| Item | Acceptance Criteria |
| --- | --- |
| ID definitions | Correlation, request, message, trace/span, idempotency, and business IDs have clear scopes. |
| ID generation rules | Ownership, preserve-vs-rotate semantics, collision/format/length policies are agreed. |
| XSD/WSDL headers | QNames, types, `soap:header`, and WS-Addressing policies are published as needed. |
| Inbound SOAP Headers | Matched by QName; checked for missing/duplicate/length/charset and trust boundaries. |
| Internal context | `MessageContext`/MDC used per request; zero shared mutable state. |
| Client outbound | `WebServiceTemplate` or JAX-WS client injects metadata at the proper layer. |
| HTTP tracing | Instrumentation propagates `traceparent`/`tracestate` when required. |
| Async propagation | Event envelopes/headers carry correlation/event IDs; workers initialize clean contexts. |
| Retries/idempotency | IDs preserved/rotated per semantics; side effects deduplicated. |
| SOAP response/Fault | IDs echoed per policy without leaking sensitive content. |
| Trust/security | TLS, WS-Security, and authorization; signed references cover trusted fields. |
| Observability | Logs/traces capture service, operation, correlation/request/message/trace IDs, and outcome. |
| Boundary limits | Limits on header/message size, XML parsers, timeouts, and concurrency. |
| Interoperability | Multi-language clients send/read headers per WSDL and SOAP binding. |
| Tests | Missing/duplicate/spoofed headers, fan-out, retries, queues, Faults, TLS/proxy. |

### Key Takeaways

- **Correlation ID links steps across a workflow**; **request ID** identifies one invocation; **MessageID** identifies one SOAP message; **trace ID/span ID** serve distributed tracing; **idempotency keys** prevent duplicate side effects.
- **SOAP Headers, HTTP Headers, and WS-Addressing are distinct channels.** Propagating across systems requires extracting, validating, storing in local context, and injecting into outgoing messages/transports with matching semantics.
- In Spring-WS, `@SoapHeader` reads SOAP Headers, `MessageContext` holds per-request metadata, `EndpointInterceptor` applies cross-cutting rules, `WebServiceMessageCallback` or `ClientInterceptor` adds outbound headers, and MDC supports logging within an execution context.
- **WS-Security, TLS, and authorization** determine trustworthiness; correlation IDs are never certificates or authorization proof.
- **A retry is not a new business action**: keep the idempotency key for the same intent while distinguishing individual attempts with request/attempt IDs.
- A resilient contract-first integration traces the full path **SOAP client → gateway → endpoint → downstream SOAP → queue/worker → response/Fault**, while protecting sensitive data and verifying client/server interoperability.
