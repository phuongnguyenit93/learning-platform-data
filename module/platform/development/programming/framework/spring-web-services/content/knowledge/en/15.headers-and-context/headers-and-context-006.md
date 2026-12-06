# MessageContext and Per-Invocation Shared Data

In **Spring Web Services (Spring-WS)**, a SOAP request typically passes through multiple layers: transport, `MessageDispatcher`, `EndpointMapping`, interceptors, adapters, `@Endpoint`, and business services. Some data is meaningful **only during a single invocation** yet needs to be read by multiple components, such as a correlation ID, processing start timestamp, identified operation name, logging flags, or validated metadata. Spring-WS provides `org.springframework.ws.context.MessageContext` for this purpose.

This lesson belongs to the **Headers and Context** chapter of the `SPRING_WEB_SERVICES` module. On a **contract-first** foundation, XSD/WSDL defines the payload and contract SOAP Headers; JAXB maps XML content; and `MessageContext` holds the request/response and internal properties for one dispatch cycle. The two types of data — **SOAP Headers sent over the network** and **properties residing in server memory** — serve very different roles. Understanding that boundary prevents confusion among correlation IDs, authenticated principals, WS-Security headers, transactions, log tracing, and business data.

Examples illustrate Spring-WS 4.x, Java 17+, and Jakarta JAXB. Some snippets focus on architecture or use hypothetical application types; in real projects, wire them with your actual XSD/WSDL, JAXB classes, interceptors, and security configuration.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the lifecycle of `MessageContext` and the role of `WebServiceMessage` for requests and responses.
2. Use `getProperty`, `setProperty`, `containsProperty`, and `removeProperty` to share **per-invocation** scoped data.
3. Distinguish internal properties, SOAP Headers, SOAP Bodies, HTTP Headers, MDC, and application DTOs.
4. Access `MessageContext` properly from `EndpointInterceptor` and `@Endpoint` method parameters.
5. Attach correlation IDs to **SOAP response Headers** explicitly, including when an endpoint emits a SOAP Fault.
6. Avoid accidentally creating a response via `getResponse()`; understand `hasResponse()`, interceptor lifecycles, and cleanup.
7. Design safe boundaries for client-supplied headers, WS-Security, TLS/certificates, transactions, and asynchronous processing.
8. Test context data, XML headers, fault paths, isolation between two requests, and client interoperability.

## 1. Why Does a SOAP Request Need a Context?

Suppose a client sends a `GetOrder` operation. A single processing cycle may need:

- **Correlation ID** to link logs across gateway, server, database, and downstream systems.
- **Start timestamp** to measure latency.
- **Operation name/QName** to label metrics.
- **Verified authentication details** or a trusted identity reference so the application layer can check permissions.
- **Internal processing flags** such as "audit record emitted" to avoid repeating it within the same invocation.
- **Metadata for the SOAP response** such as a correlation ID returned to the client.

Not all of this data belongs in the XML Body. For example, `GetOrderRequest` only contains `orderId`; tracing is technical metadata, not a business attribute of an order. Furthermore, when multiple requests execute concurrently on the same singleton bean, such data **must never be stored in shared bean fields**.

### 1.1. Four Types of Data to Distinguish Immediately

| Data Type | Example | Who Can See It | Scope |
| --- | --- | --- | --- |
| **SOAP Body** | `GetOrderRequest/orderId` | Client and server | Defined by XML contract in each message |
| **SOAP Header** | `CorrelationId`, `wsse:Security`, `wsa:Action` | SOAP sender/receiver and authorized intermediaries | Transmitted within a single SOAP message |
| **`MessageContext` property** | `orders.traceId`, `orders.startedAtNanos` | Server components holding a reference to the context | **A single message-processing cycle** |
| **Application/domain context** | Authenticated principal, trusted tenant ID, transaction status | Authorized use cases and policies | Follows application architecture; not identical to SOAP context |

**Key takeaway:** calling `context.setProperty("traceId", id)` does not create `<TraceId>` in the SOAP Header, add an HTTP header, or write to a database. For the client to see the trace ID, you must **explicitly add a SOAP Header or contract-defined response field**.

## 2. What Does `MessageContext` Contain?

`MessageContext` is Spring-WS's interface holding the **request message**, **response message** (often lazily created as needed), and **properties**. The common implementation is `DefaultMessageContext`; endpoint and interceptor code should depend on the interface rather than implementation details.

Key APIs:

| API | Purpose | Important Notes |
| --- | --- | --- |
| `getRequest()` | Retrieves the request `WebServiceMessage` | Never assume the request is a JAXB class |
| `hasResponse()` | Checks whether a response message already exists | Does not create a response just to check |
| `getResponse()` | Retrieves the response, **creating one if absent** | Has a lazy-initialization side effect |
| `setResponse(message)` | Sets the response message | Normally should not overwrite an existing response |
| `clearResponse()` | Removes the current response from context | Use only in intentional orchestration logic |
| `getProperty(name)` | Reads a property by key | Returns `Object` or `null` |
| `setProperty(name, value)` | Stores/overwrites a property | Not serialized to SOAP/XML |
| `containsProperty(name)` | Checks whether a key exists | Distinct from guessing from its value |
| `removeProperty(name)` | Removes a property | Useful during cleanup |
| `getPropertyNames()` | Lists existing keys | Do not use to dump all sensitive data |
| `readResponse(stream)` | Reads a response from a stream per API | Not an API ordinary endpoints need to invoke manually |

### 2.1. Request, Response, and Properties Have Different Natures

~~~text
MessageContext (single dispatch)
│
├── request: WebServiceMessage
│   ├── SOAP Envelope / Body / Header, if SoapMessage
│   └── Request XML payload
│
├── response: WebServiceMessage (may not exist yet)
│   ├── SOAP Envelope / Body / Header, if SoapMessage
│   └── Response XML payload or SOAP Fault
│
└── properties: name → Object
    ├── orders.traceId → String
    ├── orders.startedAtNanos → Long
    └── orders.auditDecision → Boolean
~~~

`WebServiceMessage` is a message abstraction, not an arbitrary container for Java objects. When the message is SOAP, check `instanceof SoapMessage` to access `SoapHeader`, `SoapBody`, `SOAPAction`, and SOAP metadata. By contrast, properties can be plain Java objects independent of XML namespaces.

### 2.2. `getResponse()` Requires Caution

Per the Spring-WS API contract, `MessageContext.getResponse()` may **create a new response** if the context does not yet have one. Therefore, the following is not a harmless read-only check:

~~~java
// Do not use as a harmless existence check:
WebServiceMessage response = messageContext.getResponse();
~~~

If you are in `handleRequest` and only want to check whether a response already exists:

~~~java
if (messageContext.hasResponse()) {
    WebServiceMessage existing = messageContext.getResponse();
    // An existing response is present to handle per policy.
}
~~~

A normal request-response endpoint lets the adapter construct the response; an interceptor **should not create an empty response before the endpoint runs** just to attach a trace ID. For one-way operations or error paths, creating a response prematurely can alter expected behavior. Only call `getResponse()` when you genuinely need to obtain/create the response and understand the dispatch branch.

`setResponse(...)` / `clearResponse()` are for specialized orchestration scenarios; avoid replacing an endpoint's response without a clear architectural reason.

## 3. Lifecycle of `MessageContext` in Spring-WS

A typical invocation:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as SOAP Client
    participant T as Transport/Servlet
    participant D as MessageDispatcher
    participant M as EndpointMapping
    participant I as EndpointInterceptor
    participant E as @Endpoint
    participant S as Application Service

    C->>T: HTTP POST + SOAP Envelope
    T->>D: Create/pass MessageContext(request)
    D->>M: Resolve endpoint
    M-->>D: EndpointInvocationChain
    D->>I: handleRequest(context, endpoint)
    I->>I: setProperty(traceId, startedAt)
    I-->>D: true
    D->>E: @RequestPayload + MessageContext
    E->>E: getProperty(traceId)
    E->>S: Call use case with application DTO
    S-->>E: Business result
    E-->>D: @ResponsePayload
    D->>I: handleResponse(context, endpoint)
    I->>I: Add response SOAP Header if response exists
    D->>I: afterCompletion(context,...)
    D-->>T: Response message
    T-->>C: HTTP SOAP response
~~~

This illustrates a conceptual success flow. A SOAP Fault, interceptor rejection, mapping failure, or transport error can result in different callbacks and response states.

**A `MessageContext` is not a user session.** It is not designed to persist long-lived state across multiple SOAP calls. When a client retries with the same `requestId`, that is a **new processing cycle** with a new context; durable cross-call state belongs in a repository/idempotency store or explicit state system.

### 3.1. In Which Phases Do Interceptors Run?

`EndpointInterceptor` exposes these callbacks:

| Phase | Callback | Recommended Work |
| --- | --- | --- |
| Before endpoint | `handleRequest(context, endpoint)` | Generate/read metadata, validate inputs, set properties |
| Normal response | `handleResponse(context, endpoint)` | Read properties, add response Headers, record metrics |
| SOAP Fault | `handleFault(context, endpoint)` | Attach correlation ID, record fault metadata, log no secrets |
| Completion | `afterCompletion(context, endpoint, ex)` | Clean up MDC/short-lived resources, finalize metrics |

Interceptors process requests in chain order, while response/fault and completion callbacks execute in **reverse order** for interceptors that participated successfully. Returning `false` from `handleRequest` stops forwarding to remaining interceptors/endpoints per the processing model. Never assume the endpoint still runs after an interceptor rejects.

**Important limitation:** endpoint interceptors attach to the chain **after mapping resolves an endpoint**. If a request cannot be mapped or fails early in transport/parsing, endpoint interceptors may never run. Therefore, protecting **all** SOAP/WSDL/XSD URLs requires policies at the gateway, servlet filter, or transport layer as well.

### 3.2. Properties Persist Across Callbacks Within the Cycle

When an interceptor calls `context.setProperty(...)` in `handleRequest`, downstream components receiving the same `MessageContext` can read that property during processing. The value lives in the context, not in `@PayloadRoot` annotations or JAXB objects.

This is particularly helpful when data does not or should not appear in the XML Body: trace IDs, start timestamps, and audit classifications. Still, retain only what downstream components genuinely need; do not turn the context into a "dumping ground for everything".

## 4. Case Study: Correlation ID from Request to Response

A `GetOrder` service receives:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:meta="urn:example:orders:meta:v1">
  <soap:Header>
    <meta:CorrelationId>corr-2026-00042</meta:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-42</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

The service has two contract options:

- **Client-provided correlation ID:** accept an optional SOAP Header from the client, **validate format, length, namespace, and cardinality**, then use it as the correlation ID if policy permits.
- **Server-generated correlation ID:** always generate a server-side UUID, optionally storing the client-supplied ID as a separate observability attribute after validation.

The second option is especially suitable when the system needs server-controlled trace IDs. The code below demonstrates a **server-generated ID** to focus on context lifecycle; section 7 shows how to read client Headers.

### 4.1. Exchange Goal

~~~mermaid
flowchart LR
    A["SOAP request<br/>GetOrderRequest"] --> B["CorrelationInterceptor<br/>setProperty(traceId)"]
    B --> C["@Endpoint<br/>getProperty(traceId)"]
    C --> D["OrderQueryService"]
    D --> E["JAXB response"]
    E --> F["CorrelationInterceptor<br/>add SOAP Header"]
    F --> G["SOAP response<br/>Header CorrelationId + Body GetOrderResponse"]
~~~

No step requires the order domain model to hold the correlation ID as a business field.

## 5. Sample Code: An Interceptor Storing and Using Properties

Suppose we define a text-valued SOAP response header `{urn:example:orders:meta:v1}CorrelationId`. The example below uses real Spring-WS APIs.

~~~java
import java.util.UUID;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationInterceptor
        extends EndpointInterceptorAdapter {

    public static final String TRACE_ID_PROPERTY =
        CorrelationInterceptor.class.getName() + ".traceId";

    private static final QName CORRELATION_HEADER =
        new QName("urn:example:orders:meta:v1", "CorrelationId");

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        String traceId = UUID.randomUUID().toString();
        context.setProperty(TRACE_ID_PROPERTY, traceId);

        // Do not call context.getResponse() just to inspect.
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {

        addCorrelationHeaderIfPossible(context);
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {

        addCorrelationHeaderIfPossible(context);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {

        // Property is meaningful only during the current invocation.
        context.removeProperty(TRACE_ID_PROPERTY);
    }

    private void addCorrelationHeaderIfPossible(MessageContext context) {
        if (!context.hasResponse()) {
            return; // Do not fabricate a response for one-way requests.
        }

        Object value = context.getProperty(TRACE_ID_PROPERTY);
        if (!(value instanceof String traceId)) {
            return;
        }

        if (context.getResponse() instanceof SoapMessage soapResponse) {
            SoapHeader header = soapResponse.getSoapHeader();
            header.addHeaderElement(CORRELATION_HEADER).setText(traceId);
        }
    }
}
~~~

This snippet illustrates sharing and response-header mechanics, not complete production middleware:

- `TRACE_ID_PROPERTY` is an **internal Java key**; prefix with package/class names to avoid collisions.
- `context.setProperty(...)` does not modify SOAP requests or responses.
- `header.addHeaderElement(QName).setText(...)` **actually creates a SOAP Header element** on the response.
- `hasResponse()` prevents accidentally creating a response when none exists yet on that branch.
- `handleFault` attaches the same ID on the SOAP Fault branch **when a fault response already exists and the callback runs**.
- `afterCompletion` removes the property, though the context itself is scoped to the request and garbage-collected afterward; cleanup matters much more for MDC, connections/resources, and sensitive data.
- This example does not yet prevent **duplicate response headers** if another component also adds `CorrelationId`. In real applications, designate a single owner or check existing headers by QName.
- An error occurring before mapping/interceptors run will **not necessarily** carry a correlation header. To trace early HTTP/parsing errors, instrument the transport/gateway layer.

### 5.1. Registering the Interceptor with `WsConfigurer`

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(new CorrelationInterceptor());
    }
}
~~~

In real applications, you can declare the interceptor as a Spring bean to inject a clock, metrics, or tracer. With Spring Boot auto-configuration, verify how `@EnableWs`/servlets are configured and avoid duplicate dispatch chains.

With multiple interceptors, **ordering is an architectural decision**. If interceptor A generates a trace ID and interceptor B needs to read it in `handleRequest`, register A before B in the chain.

### 5.2. What Does the SOAP Response with Header Look Like?

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:meta="urn:example:orders:meta:v1">
  <soap:Header>
    <meta:CorrelationId>fc5e8d4f-42b7-4810-ae32-f01d5f521afd</meta:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-42</ord:orderId>
      <ord:state>CREATED</ord:state>
    </ord:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
~~~

Here, the **response Body** still conforms to the business XSD for `GetOrderResponse`. The Header uses a separate metadata namespace and should be specified in the integration contract if partners depend on it. The `meta` prefix is just an alias; clients should match QNames by URI + local name.

## 6. Endpoints Can Receive `MessageContext` Directly

Spring-WS provides `MessageContextMethodArgumentResolver`, which injects the context into endpoint methods when a compatible adapter/resolver is registered. You can declare `MessageContext` as a **parameter without `@RequestPayload`**, alongside the `@RequestPayload` JAXB parameter.

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {

    private static final String NS = "urn:example:orders:v1";
    private final OrderQueryService orderQueryService;

    public OrdersEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext context) {

        String traceId = (String) context.getProperty(
            CorrelationInterceptor.TRACE_ID_PROPERTY);

        // Pass needed metadata into the application as simple values.
        OrderView order = orderQueryService.getVisibleOrder(
            request.getOrderId(), traceId);

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(order.id());
        response.setState(order.state());
        return response;
    }
}
~~~

`OrderQueryService` and `OrderView` are application abstractions; the snippet assumes JAXB root classes and setters were generated from XSD. If the XSD uses named complex types, JAXB may require `JAXBElement<T>` and `ObjectFactory` for the response.

Important architectural points:

1. `@RequestPayload` applies to XML Body data, whereas `MessageContext` parameters are resolved separately.
2. The method reads the trace ID using the key **agreed upon** with the interceptor.
3. The service receives a string/immutable metadata DTO, **not the entire `MessageContext`**, unless there is a special reason.
4. If the interceptor is unregistered or skipped on a different path, `getProperty(...)` may return `null`; establish clear fallback/error rules.
5. Never use this trace ID to determine identity or order access rights. Authorization requires **authenticated** information.

### 6.1. When Should You Avoid Accepting the Full Context in an Endpoint?

If an endpoint only needs the business request, keep the method taking only the JAXB request and invoking the use case. Avoid adding `MessageContext` to every signature "just in case", as that increases coupling to Spring-WS.

When correlation, auditing, or interceptor metadata is needed, you can:

- Accept the context directly and build an immutable `RequestMetadata` DTO.
- Use an infrastructure-managed request-scoped abstraction if the project already provides one.
- Use a properly scoped tracer/MDC for logging, without abusing it as a business source of truth.

Never pass `MessageContext` into repositories or store it inside domain entities; it is bound to request/response objects and valid only for a single message cycle.

## 7. Reading a SOAP Header from the Client: Untrusted Data

If the client sends:

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:orders:meta:v1">
  <meta:CorrelationId>partner-a-00042</meta:CorrelationId>
</soap:Header>
~~~

the server can read it via `SoapMessage` and `SoapHeader`:

~~~java
import java.util.Iterator;
import javax.xml.namespace.QName;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class IncomingCorrelationHeaders {

    private static final QName CORRELATION_QNAME =
        new QName("urn:example:orders:meta:v1", "CorrelationId");

    public static String readOptionalCorrelationId(MessageContext context) {
        if (!(context.getRequest() instanceof SoapMessage request)) {
            return null;
        }

        SoapHeader header = request.getSoapHeader();
        Iterator<SoapHeaderElement> matches =
            header.examineHeaderElements(CORRELATION_QNAME);

        if (!matches.hasNext()) {
            return null;
        }

        String candidate = matches.next().getText();

        // Duplicate headers are a contract violation in this example policy.
        if (matches.hasNext()) {
            throw new IllegalArgumentException(
                "Duplicate CorrelationId header");
        }

        if (candidate == null ||
                !candidate.matches("[A-Za-z0-9._:-]{1,64}")) {
            throw new IllegalArgumentException(
                "Invalid CorrelationId header");
        }

        return candidate;
    }
}
~~~

Here the method **only illustrates validating a simple-data header**; a production system needs standard fault mapping, XML size limits, hardened parsers, duplicate-header enforcement, contract charsets/formats, and tests across SOAP versions. `getText()` fits headers holding **simple text**, not general decoding of complex XML headers.

After validation, you can store normalized metadata in `MessageContext`:

~~~java
String supplied = IncomingCorrelationHeaders
    .readOptionalCorrelationId(context);

String internalTraceId = UUID.randomUUID().toString();
context.setProperty("orders.internalTraceId", internalTraceId);
context.setProperty("orders.partnerCorrelationId", supplied);
~~~

If you wish to return the partner-supplied ID in the response, document it explicitly in the contract and security policy. A conservative approach **separates partner IDs from internal IDs**, preventing callers from controlling observability trace/span names.

### 7.1. SOAP Headers and HTTP Headers Are Not the Same

| Attribute | SOAP Header | HTTP Header |
| --- | --- | --- |
| Location | Inside `soap:Envelope/soap:Header` | Header section of HTTP request/response |
| Examples | `meta:CorrelationId`, `wsse:Security`, `wsa:Action` | `Content-Type`, `SOAPAction`, gateway tracing headers |
| Primary identifier | XML QName and SOAP semantics | HTTP header name/value |
| Read by JAXB like Body? | Not automatically; needs matching binding/handler | Not part of JAXB payload |
| Who can inspect/modify? | SOAP intermediaries/endpoints per role | HTTP proxies/gateways |
| Access path | `SoapMessage.getSoapHeader()` | Transport/servlet API at HTTP layer |

`MessageContext` does not expose a standard HTTP request object across every transport. If you need HTTP headers, use your configured environment's transport/request abstraction; avoid hardcoding servlet APIs when the app also supports JMS or another transport.

### 7.2. `@SoapHeader` Annotation Is Another Mechanism, Not a Property

Spring-WS provides `org.springframework.ws.soap.server.endpoint.annotation.SoapHeader` to bind a SOAP Header element to an endpoint parameter by **QName**:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(
        @RequestPayload GetOrderRequest request,
        @org.springframework.ws.soap.server.endpoint.annotation.SoapHeader(
            "{urn:example:orders:meta:v1}CorrelationId")
        SoapHeaderElement correlationHeader) {

    // correlationHeader.getText(): external data, must validate.
    // ...
}
~~~

This illustrates the signature, omitting the implementation. With optional headers, missing or multiple occurrences may follow resolver/configuration-specific semantics; reading via `MessageContext` as above expresses optional/duplicate rules more explicitly. **Never assume binding a header means it is authenticated or inside a transaction.**

### 7.3. `mustUnderstand`, role/actor, and Interoperability

SOAP Headers also carry protocol metadata:

- `mustUnderstand` indicates the receiver in the matching role must understand/process the header or emit a fault per SOAP rules.
- SOAP 1.1 uses `actor`; SOAP 1.2 uses `role`.
- Application-defined headers should not enable `mustUnderstand` by default unless partners commit to handling them.
- Headers with business or security effects must have clear schemas, namespaces/versions, and semantics.

An `@Endpoint` successfully reading a Header does not prove all `mustUnderstand` and WS-Security rules were enforced. Use proper infrastructure and test against each target SOAP version.

## 8. Context Is Not a Security Mechanism

### 8.1. Properties Do Not Automatically Become Trusted Principals

Suppose an interceptor reads a SOAP Header:

~~~xml
<meta:UserRole xmlns:meta="urn:example:orders:meta:v1">ADMIN</meta:UserRole>
~~~

and sets:

~~~java
context.setProperty("userRole", "ADMIN");
~~~

This **does not make the caller an admin**. Client-sent data is untrusted until authenticated and authorized per policy.

For WS-Security, use dedicated components such as `Wss4jSecurityInterceptor` to verify signatures, timestamps, and tokens/encryption per config. For HTTPS/mTLS, verify certificate chains, hostnames, and client identities at the transport layer. Afterward, the application service must check permissions for the specific order.

If placing an authenticated identity inside a request metadata DTO, make explicit **which component verified it**, where the value originated, and which boundaries it crossed. A property has no anti-spoofing guarantees merely by residing in `MessageContext`.

### 8.2. Interceptor Order Affects Trustworthiness

If interceptor A reads a Header and sets `orders.userId` while interceptor B verifies signatures at a later step, the endpoint must not assume every property set by A is trustworthy. A safe design ensures authentication completes before producing/consuming **trusted identity metadata**, and any rejection halts endpoint invocation.

Because interceptor ordering and transport boundaries can be subtle, rely on a **tested security context/identity adapter** rather than inventing ad-hoc property chains for authorization.

### 8.3. XML Signature Wrapping and QNames

SOAP XML can contain multiple Headers, Bodies, namespaces, and elements sharing local names. If a security component verifies one XML node while a mapper/endpoint reads another node, the system can be tricked. Avoid overly broad XPaths like `//*[local-name()='GetOrderRequest']` and never declare a signature valid merely because `<Signature>` exists.

`@PayloadRoot` routes by the Body root element's QName; WS-Security must ensure the element **actually processed** is the one verified per policy.

### 8.4. What Not to Store in Properties

- Passwords, private keys, raw tokens, or sensitive SOAP XML when unnecessary.
- JPA entities or persistence contexts outliving a single invocation.
- Consumed input streams or XML parser cursors that downstream components expect to re-read.
- Mutable collections shared with worker threads without synchronization.
- Unbounded data extracted from unvalidated Headers.

Follow **minimize retention**: store small, normalized metadata for its exact purpose and clean it up upon completion.

## 9. `MessageContext`, MDC, and Threading Are Three Distinct Concepts

### 9.1. Singleton Beans Serving Concurrent SOAP Requests

A Spring `@Endpoint` or interceptor is normally instantiated once and serves many concurrent requests. Never store per-request data in instance fields:

~~~java
// WRONG: easily overwritten by other concurrent requests.
@Component
public class BrokenTraceInterceptor extends EndpointInterceptorAdapter {
    private String currentTraceId;

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        currentTraceId = UUID.randomUUID().toString();
        return true;
    }
}
~~~

If requests A and B interleave, `currentTraceId` may hold B's ID when A generates its response. Using `MessageContext.setProperty(...)` isolates the ID to each invocation.

### 9.2. Mapped Diagnostic Context (MDC) Has Thread Scope

If the system uses SLF4J MDC:

~~~java
@Override
public boolean handleRequest(MessageContext context, Object endpoint) {
    String traceId = UUID.randomUUID().toString();
    context.setProperty(TRACE_ID_PROPERTY, traceId);
    MDC.put("traceId", traceId);
    return true;
}

@Override
public void afterCompletion(
        MessageContext context, Object endpoint, Exception ex) {
    MDC.remove("traceId");
    context.removeProperty(TRACE_ID_PROPERTY);
}
~~~

This is a **conceptual pattern**; these methods live in an interceptor importing `org.slf4j.MDC`. During a normal synchronous request, MDC attaches the trace ID to logs on that thread.

However:

- MDC typically uses `ThreadLocal`; it **does not automatically propagate** to worker threads or async callbacks.
- Servlet container threads are **reused**, so MDC must be cleaned up reliably.
- `afterCompletion` only runs for interceptors whose `handleRequest` completed per lifecycle; if you set MDC and throw an exception before returning `true`, that interceptor must clean up in the error path itself.
- If the application switches threads before callbacks finish, propagate and clean up using an official async/tracing mechanism; do not assume same-thread execution.
- A client-supplied SOAP Header must never be placed directly into MDC without validation/normalization, preventing log injection or cardinality explosions.

### 9.3. Never Retain `MessageContext` After the Request Ends

If an endpoint spawns an asynchronous job:

~~~java
// AVOID:
executor.submit(() -> processLater(messageContext));
~~~

Another thread may observe a mutated request/response, closed resources, or an invalidated context. Instead, pass a minimal **immutable snapshot**:

~~~java
record ProcessingMetadata(String traceId, String orderId) {}

ProcessingMetadata metadata = new ProcessingMetadata(
    (String) context.getProperty(TRACE_ID_PROPERTY),
    request.getOrderId());

jobService.enqueueDurably(metadata);
~~~

This snippet illustrates the model; `enqueueDurably` must genuinely persist durably if the SOAP response promises the job was accepted. For business events that must survive crashes, consider a transactional outbox. **`MessageContext` properties are not a state mechanism across SOAP retries.**

## 10. Fault Path: What Context Helps With and What It Doesn't

Failures can happen at different points:

| Failure Point | Endpoint Ran? | May `MessageContext` Properties Still Exist? | What to Check |
| --- | --- | --- | --- |
| Wrong HTTP route / TLS failure | No | No endpoint context | Gateway/transport logs |
| SOAP XML parse error before mapping | No | Interceptors not guaranteed to have run | Parser/message factory |
| No matching endpoint mapping | No | Endpoint interceptors not guaranteed to run | Dispatcher/mapping |
| XSD validation rejects in interceptor | No | Depends on interceptor order already executed | Validation + fault |
| WS-Security verification fails | Business logic skipped | Depends on security interceptor order | Signature/token/timestamp |
| Business service throws exception | Possibly entered | Typically present for the same invocation | Resolver/fault detail |
| Response serialization error | Endpoint or service completed | Context may exist, yet complete fault not guaranteed | Marshaling/transport |
| Client disconnects | Possibly completed | Does not prove client received response | Retry/idempotency |

For instance, when the application service throws `OrderNotFoundException`, `EndpointExceptionResolver` may build a SOAP Fault. If the correlation interceptor ran successfully and a fault response exists in context, `handleFault` can attach the correlation ID so the client can cross-reference logs.

However, **a SOAP Fault with a trace ID does not prove a transaction rolled back**. If an error happens after a DB commit, the client may still need safe retry/status-query semantics; that is a business contract concern, not solved by `MessageContext` alone.

### 10.1. Headers on a SOAP Fault

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:meta="urn:example:orders:meta:v1">
  <soapenv:Header>
    <meta:CorrelationId>fc5e8d4f-42b7-4810-ae32-f01d5f521afd</meta:CorrelationId>
  </soapenv:Header>
  <soapenv:Body>
    <soapenv:Fault>
      <faultcode>soapenv:Client</faultcode>
      <faultstring>Order not found</faultstring>
    </soapenv:Fault>
  </soapenv:Body>
</soapenv:Envelope>
~~~

This SOAP 1.1 example only shows that a Header can accompany a Fault. SOAP 1.2 uses a different Fault structure. For very early failures, or when a response has already been partially flushed, emitting a complete Header/Fault cannot be guaranteed.

## 11. SOAP Headers Belong to the Contract; Internal Properties Do Not

If partners require `CorrelationId` on responses, define the policy:

| Question | What to Agree Upon |
| --- | --- |
| What is the Header QName? | `{urn:example:orders:meta:v1}CorrelationId` |
| Is it mandatory? | Present on endpoint-emitted successes/faults, or best-effort? |
| Format? | Server-issued UUID or partner ID, explicit max length |
| Echo client ID verbatim? | Only after validation and security policy checks |
| Include `mustUnderstand`? | Enable only when both sides understand and handle per SOAP semantics |
| Signed by WS-Security? | Depends on threat model and WSDL/policy |
| How are absent/duplicate Headers handled? | Define explicit fault/fallback behavior |
| Do multiple operations share the same header? | Version and test compatibility |

If client generators need to know about the Header as part of the interface, declare it in the WSDL 1.1 binding using `soap:header` referencing `wsdl:message/part` and the corresponding global schema element. For a purely optional technical Header, document it in companion specs while evaluating partner interoperability needs.

**Do not confuse:** calling `header.addHeaderElement(...)` on the response **does not automatically add the Header definition to the WSDL**; similarly, defining `wsdl:part` **does not make an interceptor transmit data automatically**. Contract and implementation must be wired and tested separately.

### 11.1. Example XSD for a Text Header

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:meta:v1"
    xmlns:meta="urn:example:orders:meta:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="CorrelationIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="64"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="CorrelationId"
              type="meta:CorrelationIdType"/>
</xs:schema>
~~~

This is a **separate** XSD for metadata headers, not an element inside `GetOrderRequest`. When using a static WSDL, import/include the schema under its exact namespace and reference the QName in the binding per contract.

## 12. Which Information Should Be Shared Per Invocation?

### 12.1. Categorizing by Necessity

| Information | Suitable as a Property? | Explanation |
| --- | --- | --- |
| Internal correlation ID | Yes | Small, immutable, shared between interceptor and endpoint |
| Start timestamp for latency | Yes | A `long`/`Instant` used for metrics |
| Audit-recorded flag | Yes, if short-lived | Avoids duplicates within one request; does not replace persistence |
| Normalized operation QName | Yes, when genuinely needed | For logging/metrics |
| Validated header check result | Yes, with clear trust boundary | Never substitute for authorization |
| Authenticated principal/account | Only when policy permits and source is trusted | Prefer a dedicated security context adapter |
| Business `requestId` | Usually in JAXB request/application command | If accessed cross-cuttingly, avoid two sources of truth |
| Large/lazy JPA objects | No | Easily crosses transaction boundaries |
| Raw full SOAP Envelope | No | Heavy and may contain sensitive data |
| Passwords, tokens, private keys | No | Secrets should not be duplicated into properties |
| Job state outliving response | No | Requires database/queue/outbox |
| Multi-call session data | No | `MessageContext` is not a session store |

### 12.2. Key Naming and Internal Contracts

Avoid collision-prone keys like `"user"`, `"id"`, `"status"`. Define constants such as:

~~~java
public final class SoapContextKeys {
    private SoapContextKeys() {}

    public static final String TRACE_ID =
        "com.example.orders.soap.traceId";

    public static final String STARTED_AT_NANOS =
        "com.example.orders.soap.startedAtNanos";
}
~~~

Although the API accepts `String` and `Object`, establish the **value type** for every key; for example, `TRACE_ID` is always `String` and `STARTED_AT_NANOS` is always `Long`. Prefixed names are not XML namespaces and confer no security; they are purely a collision-avoidance convention.

In complex applications, an immutable DTO such as `RequestMetadata(traceId, receivedAt, authenticatedTenant)` can be cleaner than scattered properties, provided authenticated data comes from a trusted component and leaks no secrets.

## 13. Testing Context, Headers, and Interoperability

### 13.1. Test Matrix

| Test Case | Expectation | Layer to Verify |
| --- | --- | --- |
| Two distinct SOAP requests | Two independent `traceId` values | No singleton fields |
| Interceptor `setProperty` then endpoint reads | Same ID within one dispatch | `MessageContextMethodArgumentResolver` |
| Checking `hasResponse()` alone | No empty response created | Lazy response semantics |
| Successful response | Has `meta:CorrelationId` when policy requires | `handleResponse` + SOAP Header |
| SOAP Fault after interceptor runs | Carries same correlation ID if fault response created | `handleFault` |
| Fault before mapping/parsing | Do not assume interceptor ran | Transport/dispatcher instrumentation |
| Request missing optional correlation Header | Server ID generated or handled per policy | Header parser/fallback |
| Duplicate correlation headers sharing QName | Rejected or handled per published policy | Header validation |
| Header with CR/LF/control chars or oversized | Not logged verbatim | Input validation |
| Client changes prefix, keeps namespace URI | Header still recognized | QName semantics |
| Client changes header namespace | Not treated as the same v1 header | Contract versioning |
| Unsigned `buyerId` in Header | Does not become trusted identity | WS-Security/authorization |
| Response has only Body when contract demands Header | Test fails | WSDL + wire assertions |
| SOAP 1.2 client with `mustUnderstand` header | Handled per SOAP 1.2 role/semantics | SOAP version interoperability |
| Async task retaining `MessageContext` | Avoided; metadata passed via immutable snapshot | Thread/lifecycle |
| Interceptor cleans MDC after request | No trace leak to next request on reused thread | MDC lifecycle |
| Client retries after timeout | New context; idempotency state lives in durable store | Domain retry contract |

### 13.2. Minimal Unit Test for an Interceptor

With Mockito, you can prove an interceptor **sets the property without creating a response in `handleRequest`**:

~~~java
@Test
void requestInterceptorStoresTraceWithoutCreatingResponse() {
    MessageContext context = mock(MessageContext.class);
    Object endpoint = new Object();
    CorrelationInterceptor interceptor = new CorrelationInterceptor();

    assertTrue(interceptor.handleRequest(context, endpoint));

    verify(context).setProperty(
        eq(CorrelationInterceptor.TRACE_ID_PROPERTY),
        any(String.class));

    verify(context, never()).getResponse();
}
~~~

This test assumes JUnit/Mockito are available; `MessageContext` is a mock so it does not retain properties itself. Other tests should use a real context implementation or stateful mock to verify round-trip behavior.

### 13.3. Spring-WS XML-Level Testing

`MockWebServiceClient` sends payloads through the dispatcher/test context and verifies responses. To test SOAP Headers beyond the Body:

1. Build a SOAP request containing the `meta:CorrelationId` Header via a `RequestCreator` callback or appropriate Spring-WS Test SOAP message helper.
2. Register the interceptor and endpoint in the test context.
3. Send a request with the valid `{urn:example:orders:v1}GetOrderRequest` payload.
4. Assert the SOAP response Header by QName `{urn:example:orders:meta:v1}CorrelationId` and text value; do not require a hardcoded prefix.
5. Send a second request, verifying the ID does not leak from the first request.
6. Trigger a business exception → SOAP Fault, verifying header/tracing per policy scope.
7. Run with both SOAP 1.1 and SOAP 1.2 configurations when interoperability is required.

`MockWebServiceServer` on the `WebServiceTemplate` side verifies that the client emits contract-compliant Headers and handles responses/faults. With real Java/.NET clients, load the WSDL/XSD and test wire-level communication rather than checking Java objects alone.

### 13.4. Testing Interceptor Order

A helpful ordering test:

~~~text
Request phase:
  A.handleRequest: generate traceId
  B.handleRequest: read traceId, log
  Endpoint: read traceId and invoke service

Response phase:
  B.handleResponse
  A.handleResponse: add CorrelationId Header

Completion:
  B.afterCompletion
  A.afterCompletion: cleanup
~~~

This is the typical sequence when A and B both return `handleRequest=true` without short-circuiting. If B returns `false` or throws an exception, callbacks change. Test every branch possible in your application instead of assuming all callbacks always execute.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing trace ID in singleton interceptor field | Concurrent requests overwrite each other | `MessageContext` property |
| Calling `getResponse()` in `handleRequest` just to check existence | Prematurely creates empty response | Use `hasResponse()` |
| Assuming `setProperty` automatically writes a SOAP Header | Client never sees metadata | Explicitly add Header on response |
| Assuming a SOAP Header implies authentication | Spoofed data may be trusted | WS-Security/TLS + authorization |
| Using `UserRole` from Header for permissions | Privilege escalation | Trusted principal/policy |
| Matching local name while ignoring namespace | Confuses headers across versions | Full QName |
| Logging full SOAP Envelope / WSSE tokens | Sensitive data leak | Log masked/bounded metadata |
| Not cleaning MDC on reused threads | Trace ID leaks to subsequent requests | Lifecycle-bound cleanup |
| Holding context in `@Async` job past response | Closed resources, race conditions | Immutable snapshot + durable store |
| Placing lazy JPA objects in context | Transaction leaks / serialization failures | Small immutable DTOs |
| Omitting Header from WSDL when partners need it | Generated clients miss header | WSDL binding/schema + tests |
| Testing Body only, skipping Header/Fault | Misses broken metadata contract | SOAP-aware integration tests |
| Using context as a session store | State lost on next request | DB/cache/queue with clear policy |
| Assuming endpoint interceptor protects all URLs | Unmapped requests bypass interceptor | Gateway/filter/transport policies |
| Enabling `mustUnderstand` arbitrarily | Partners unfamiliar with header Fault | Design per SOAP semantics |

## 15. Workflow for Implementing a Request Context Policy

~~~mermaid
flowchart TD
    A["Identify metadata to share"] --> B{"Must client see it?"}
    B -- "No" --> C["MessageContext property"]
    B -- "Yes" --> D["Design SOAP Header QName + contract"]
    C --> E["Define trust source and lifecycle"]
    D --> E
    E --> F["Interceptor: read/validate/create metadata"]
    F --> G["Endpoint: use property/metadata DTO"]
    G --> H["Application service: permissions and logic"]
    H --> I["Response/Fault: attach Header if applicable"]
    I --> J["Clean up MDC; test concurrency/faults"]
~~~

Before implementing, answer:

1. Is the data **technical metadata** or **business payload**?
2. Must it be visible to clients or strictly server-internal?
3. Does it come from a trusted source, client, gateway, or WS-Security?
4. Where are property keys, types, and ownership defined?
5. When is the value created, read, and cleaned up?
6. Might the response not exist yet when the interceptor runs?
7. Does the Fault path guarantee headers, and how are early failures observed?
8. Are there async flows/threads or retries requiring different metadata propagation?
9. Do WSDL/XSD/WS-Policy describe the header when partners depend on it?
10. Which tests prove zero state leakage across requests, no secret leaks, and no namespace confusion?

### Self-Check Questions

1. How does `MessageContext.setProperty(...)` differ from `SoapHeader.addHeaderElement(...)`?
2. Why should `getResponse()` not be used to "check if a response exists"?
3. How can `handleRequest` and `handleResponse` share a trace ID?
4. Is `MessageContext` automatically reused across two SOAP calls?
5. Why should `currentTraceId` never be a field on a singleton interceptor?
6. Can `MessageContext` be injected directly into an `@Endpoint` method? Does it need `@RequestPayload`?
7. Why is a client-sent `UserRole=ADMIN` Header insufficient to grant access?
8. When a client changes the XML prefix while keeping the namespace URI, does QName-based Header lookup change?
9. When a SOAP Fault occurs before endpoint mapping, can you expect an endpoint interceptor's `handleFault` to have run?
10. Does MDC via `ThreadLocal` appear automatically inside an `@Async` worker?
11. To return `CorrelationId` in responses to clients, which runtime step and contract-documentation step are needed?
12. When a downstream job needs a trace ID after the response returns, should you retain `MessageContext` or pass a small snapshot and persist the job durably?

## References

- [Spring-WS API — MessageContext](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/context/MessageContext.html): request/response, lazy `getResponse()`, and property APIs.
- [Spring-WS API — EndpointInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html): `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`.
- [Spring-WS API — MessageContextMethodArgumentResolver](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/adapter/method/MessageContextMethodArgumentResolver.html): passing context into endpoint methods.
- [Spring-WS API — SoapHeader and SoapHeaderElement](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapHeader.html): inspecting, adding SOAP Headers by QName, and setting text.
- [Spring Web Services Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): endpoints, interceptors, and SOAP exchange principles.

**Remember:** `MessageContext` is the **context of a single Spring-WS processing cycle**, holding the request, response, and internal properties. It lets interceptors and endpoints share metadata **without turning that metadata into XML or long-lived state**. To send information to partners, explicitly add a **SOAP Header** by QName and document the contract; to authenticate, enforce a **security policy**; to handle retries/async work, persist state outside the request. Above all, check for an existing response with `hasResponse()` to avoid accidentally creating an empty response with `getResponse()`.
