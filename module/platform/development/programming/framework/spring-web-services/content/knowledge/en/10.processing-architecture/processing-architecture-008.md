# MessageContext, Request Messages, Responses, and Processing Properties

In Spring Web Services (**Spring-WS**), a SOAP request passes through multiple layers: transport, message parsing, endpoint mapping, interceptors, XML-to-Java conversion, business processing, and response creation. These components need a place to access the **message being processed** and share **temporary data within the same exchange**. The `org.springframework.ws.context.MessageContext` interface serves that role.

`MessageContext` is not the SOAP Envelope itself, not an `HttpServletRequest`, and not a global application state store. It is the **context of a single message-processing exchange** on the Spring-WS side. The context holds references to the request, response, and properties placed there by processing components to coordinate with one another.

In the **SPRING_WEB_SERVICES** module, we build **contract-first** SOAP services with XSD/WSDL, JAXB, endpoints, and SOAP clients, while also learning SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing. Understanding `MessageContext` places every responsibility accurately in the pipeline: **XSD/WSDL defines the contract**, **JAXB maps the payload**, **endpoints perform business logic**, and **`MessageContext` connects processing steps within a single exchange**, especially for logging, correlation, validation, or error handling.

## 1. Distinguishing Message, Context, and Transport

Consider the `GetOrder` operation. The client sends a SOAP Envelope whose Body contains `GetOrderRequest`; the server returns `GetOrderResponse` or a SOAP Fault.

| Component | What Does It Hold or Represent? | Usage Example |
| --- | --- | --- |
| **`WebServiceMessage`** | A Spring-WS message providing access to the payload | Read XML request or write XML response |
| **`SoapMessage`** | A SOAP-specific `WebServiceMessage` with Envelope, Header, Body, SOAP Action | Read SOAP Headers and check for SOAP Faults |
| **`MessageContext`** | Context of **a single exchange**: request, response, properties | Pass an internal correlation ID from an interceptor to an endpoint |
| **HTTP request/response** | Transport details when SOAP runs over HTTP: URL, method, status, headers | TLS, reverse proxy, `Content-Type`, HTTP status |
| **JAXB object** | Java representation of a payload per XSD | `GetOrderRequest.getOrderId()` |
| **Application service** | SOAP-independent business rules | Check order viewing permissions, look up status |

SOAP message on the wire:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-1024</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
~~~

`MessageContext` is the **Spring-WS runtime object** wrapping the processing of that request. Properties in the context **do not automatically become elements inside the SOAP Body**, do not automatically add SOAP Headers, and are not sent to the client merely because `setProperty` was called.

### Similar Names, Different Roles

In Spring MVC, developers often interact directly with `HttpServletRequest` and `HttpServletResponse`. In Spring-WS, `MessageContext` lets SOAP components work with **web service messages** without forcing all processing to depend on HTTP.

SOAP can bind to multiple transports/bindings; business-handling code should therefore avoid assuming every needed piece of information comes from a servlet request. When HTTP headers, connection addresses, or transport attributes are genuinely needed, use the appropriate transport mechanism at the infrastructure boundary.

## 2. Which Operations Does the `MessageContext` Interface Provide?

Common methods on `org.springframework.ws.context.MessageContext`:

| Method | Purpose | Notes |
| --- | --- | --- |
| `getRequest()` | Retrieves the request `WebServiceMessage` | Request was created for the current processing exchange |
| `hasResponse()` | Checks whether the context currently has a response | Use before **merely checking** whether a response exists |
| `getResponse()` | Retrieves the response `WebServiceMessage` | Some implementations, including Spring-WS's default, may **lazily create the response on first call** |
| `setResponse(WebServiceMessage)` | Sets the response message on the context | Replace only when processing genuinely requires it and you understand response lifecycle |
| `getProperty(String)` | Reads an exchange-scoped property | May return `null` if unset |
| `setProperty(String, Object)` | Stores temporary data in the context | Property names should be consistent and avoid collisions |
| `containsProperty(String)` | Checks whether a property key exists | Distinguishes "missing key" from "null value" when needed |
| `removeProperty(String)` | Removes a property | Useful for releasing references or clearing sensitive data |

Some API versions also provide ways to iterate property names. When writing code using auxiliary APIs, check the Javadoc of the **specific Spring-WS version** used by your project.

**Important boundary:** context properties are data **for server-side processing**. They differ from XSD elements in the SOAP Body, from SOAP Headers, and from HTTP headers. To expose a value to the client, the service must place it into the **message or transport** per the published contract.

## 3. Lifecycle of `MessageContext` in the Spring-WS Pipeline

When a request arrives over HTTP, the high-level flow is:

~~~mermaid
flowchart TD
    T["HTTP transport / MessageDispatcherServlet"] --> F["WebServiceMessageFactory<br/>creates request message"]
    F --> M["MessageContext<br/>request + properties<br/>response when needed"]
    M --> D["MessageDispatcher<br/>endpoint mapping"]
    D --> I["EndpointInterceptor<br/>handleRequest"]
    I --> A["EndpointAdapter<br/>JAXB / payload resolver"]
    A --> E["@Endpoint<br/>business service"]
    E --> R["Create response<br/>or Fault"]
    R --> O["EndpointInterceptor<br/>handleResponse / handleFault"]
    O --> C["afterCompletion<br/>finish / cleanup"]
    C --> H["Transport sends SOAP response"]
~~~

The diagram depicts **typical responsibilities**, without claiming every failure passes through all steps: XML parse errors, transport auth, SOAP security, or endpoint mapping failures can arise **before the endpoint is invoked**. Exact interceptor order and error branches depend on framework configuration/version.

In this pipeline:

1. **Transport/message factory** creates the request `WebServiceMessage` from received data.
2. **`MessageContext`** holds the request and short-lived processing state.
3. **Endpoint mapping** finds the method accepting the matching payload QName, such as `{urn:example:orders:v1}GetOrderRequest`.
4. **Interceptors** can inspect messages, set correlation IDs, record start timestamps, and run validation or security per configured responsibility.
5. **Endpoint adapter** converts XML payloads into JAXB objects if supported by the method and marshaller; the endpoint calls business services.
6. **Response** is created/written into the message context; if a handled error occurs, an exception resolver or SOAP stack can create a SOAP Fault.
7. **Post-processing interceptors** observe the response/fault, clean up, and transport sends the message per binding.

### A `MessageContext` Is Not an HTTP Session

Two consecutive SOAP requests from the same client **must never be assumed to share a context**. Properties represent state for the current exchange only; they do not act as a database, distributed cache, session store, or per-user memory.

If business logic needs durable state such as processed idempotency keys, transaction status, or correlation history, store it in **state infrastructure with an appropriate lifecycle**. `MessageContext` can only hold temporary data so steps within **the same exchange** coordinate with one another.

## 4. Request and Response: Reading Properly Without Creating Unintended Responses

### 4.1. `getRequest()` Returns the Inbound Message

Inside an interceptor:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public void inspectRequest(MessageContext context) {
    if (context.getRequest() instanceof SoapMessage soapRequest) {
        String soapAction = soapRequest.getSoapAction();
        // Use action only for diagnostics/routing per contract
        // and avoid logging sensitive information.
    }
}
~~~

`SoapMessage` lets you read SOAP-specific parts such as Header, Body, and SOAP Action. Not every `WebServiceMessage` should be cast blindly to `SoapMessage`; cast only when you know your system's transport/message factory produces SOAP messages.

**Never parse a SOAP Envelope using string replacements** or consume a payload stream multiple times without understanding the implementation. With streaming-backed messages, carelessly reading a `Source`/stream can leave subsequent JAXB or validation steps with nothing to read. Prefer SOAP APIs and framework-provided interceptors.

### 4.2. `hasResponse()` and `getResponse()` Solve Two Different Needs

A subtle bug is writing:

~~~java
// Do not do this merely to check if a response already exists:
boolean present = context.getResponse() != null;
~~~

In Spring-WS's common default context implementation, **`getResponse()` can lazily initialize a response** if none existed yet. That call can **mutate context state** and cause downstream branches checking "has response" to behave unexpectedly.

If you only need to know whether a response already exists:

~~~java
if (context.hasResponse()) {
    // Response already exists; safe to read now.
    var response = context.getResponse();
    // Inspect response per processing policy.
}
~~~

When **intentionally creating or writing a response**, call `getResponse()` according to the active implementation/adapter mechanics. However, calling `getResponse()` **does not guarantee the response already contains valid XML content**; the response still must be marshalled, SOAP-wrapped, and sent over transport.

### 4.3. Do Not Equate "No Response Yet" with "This Is SOAP One-Way"

Before the endpoint finishes executing, `hasResponse()` can return `false` during an ordinary request–response exchange. That does not mean the operation is modeled as one-way in WSDL.

Conversely, an implementation may create an empty response due to an API call. That **does not dictate** what transport sends for a one-way operation, or how a particular SOAP/HTTP mechanism behaves. Rely on the **WSDL message exchange pattern, endpoint contract, and binding/transport**.

## 5. Practical Pattern: Sharing an Internal Correlation ID via Properties

Suppose you need to log processing stages for `GetOrder` without adding infrastructure observability fields into JAXB DTOs. An interceptor can generate a correlation ID and start time and store them temporarily in `MessageContext`.

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class SoapTraceInterceptor implements EndpointInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SoapTraceInterceptor.class);

    public static final String REQUEST_ID =
            SoapTraceInterceptor.class.getName() + ".requestId";
    private static final String START_NANOS =
            SoapTraceInterceptor.class.getName() + ".startNanos";

    @Override
    public boolean handleRequest(MessageContext context, Object endpoint) {
        context.setProperty(REQUEST_ID, UUID.randomUUID().toString());
        context.setProperty(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context, Object endpoint) {
        // Can mark internal outcome if needed; do not alter Fault here.
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        Object started = context.getProperty(START_NANOS);
        Object requestId = context.getProperty(REQUEST_ID);

        if (started instanceof Long startedAt) {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);
            log.info("SOAP requestId={} durationMs={} hadException={}",
                    requestId, elapsedMs, ex != null);
        }

        context.removeProperty(START_NANOS);
        context.removeProperty(REQUEST_ID);
    }
}
~~~

This example uses Java supporting `instanceof` pattern matching (Java 16+). If your project uses older Java, use a traditional cast. `SoapTraceInterceptor` only illustrates setting and reading properties; **you must still register the interceptor** in Spring-WS configuration for it to join the pipeline.

Benefits of this approach:

- Endpoint and interceptor share the same correlation ID **within the current request exchange**.
- Avoids adding a `requestId` field into the `GetOrderRequest` XSD just for logging.
- Start timestamp data is short-lived and cleaned up in `afterCompletion`.
- Keys are prefixed with the class name to reduce collision risks with other properties.

**Important limitation:** `ex != null` only tells you the callback received an exception, which is **not enough to conclude whether the response carries a SOAP Fault**. A Fault may have been created from a handled exception or another branch without passing an exception to the callback. To record outcomes accurately, inspect the message/fault using actual APIs and pipeline rules; never rely on `hadException` as the sole indicator.

### Reading the Correlation ID Inside an Endpoint

With an endpoint adapter configuration that supports injecting `MessageContext` into methods, the endpoint can read the property:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrderEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse find(
            @RequestPayload GetOrderRequest request,
            MessageContext context) {
        String requestId =
                (String) context.getProperty(SoapTraceInterceptor.REQUEST_ID);
        // Can place requestId into logging context if needed.
        // Never use it as a substitute for user identity/authorization.
        return service.findOrder(request.getOrderId());
    }
}
~~~

This example assumes `GetOrderRequest`/`GetOrderResponse` are generated JAXB classes, `OrderService` exists, and method argument resolvers support `MessageContext` parameters in the active Spring-WS version. The property may be `null` if the interceptor is unregistered or skipped; endpoints must never assume every property is always present.

If clients need to see the correlation ID, **specify it explicitly in the contract**: place it in a permitted SOAP Header/Body or transport header. Calling `context.setProperty(REQUEST_ID, ...)` only helps server-side coordination; it never automatically pushes the value to the SOAP client.

## 6. Managing Processing Properties with the Right Lifecycle

`MessageContext` can be viewed as a per-exchange property map. Convenient as it is, it must be used intentionally.

| Put in Context | Do Not Put in Context as Primary Storage |
| --- | --- |
| Correlation ID of current request | Long-lived customer profiles |
| Start timestamp for latency tracking | Application-wide shared configuration |
| Lightweight classification flag for another interceptor | Large XML/image sets without memory bounds |
| Internal flag indicating completion of controlled validation | Passwords, private keys, or tokens stored unnecessarily |
| Sanitized error metadata for logging | Idempotency state needed across multiple requests |

### Practical Rules

1. **Namespace your keys**, e.g., `com.example.soap.trace.requestId`, rather than `id`, `user`, `data`.
2. **Keep value types consistent.** Setting a `Long` and casting to `String` in a later interceptor causes `ClassCastException`. Consider a helper class sharing constant keys across collaborating components.
3. **Handle missing properties**, especially when interceptors are toggled by environment, endpoints are unit-tested standalone, or error chains short-circuit early.
4. **Never treat context as thread-safe/global.** Keep data scoped to the exchange; never store context references in singleton fields or hand them off to background threads.
5. **Keep objects small and short-lived.** The context lives long enough to retain memory if you attach huge payloads or heavy query results.
6. **Clean up temporary data appropriately** in completion callbacks, including when Faults or exceptions occur.
7. **Never treat a property as security proof** unless set by a trusted verification step.

### `getProperty` and `containsProperty` Are Not Always the Same Question

If you just need a value, `getProperty(key)` is usually enough. Yet two cases should be distinguished:

- **No property with that name exists.**
- **The property was set with a `null` value** (if the implementation permits storing nulls).

`containsProperty(key)` indicates whether the key is present per the API. Avoid designing critical business logic assuming every implementation retains null-valued entries; prefer **explicitly typed values** or dedicated status values. For boolean flags, use `Boolean.TRUE`/`Boolean.FALSE` and check for missing properties.

## 7. Interceptors and Response-Related Callbacks

A typical `EndpointInterceptor` has four callbacks:

| Callback | Typical Timing | Appropriate Role |
| --- | --- | --- |
| `handleRequest` | Before endpoint invocation | Create trace, inspect request, prepare processing data |
| `handleResponse` | When processing produces a normal response | Observe/validate response per policy |
| `handleFault` | When response is a SOAP Fault | Observe Fault, standardize contract-compliant logging |
| `afterCompletion` | After interceptor processing finishes | Release references, clean state, record metrics |

`handleRequest`, `handleResponse`, and `handleFault` return `boolean`. Returning `true` normally lets the pipeline proceed, while `false` can block subsequent steps per the interceptor contract. **Returning `false` does not automatically build a meaningful SOAP Fault**: to reject a request, ensure an error message is generated at the right layer or trigger the error-handling mechanism.

Never assume post-processing callbacks run for **every** possible error. A TLS handshake or proxy failure can happen before a request becomes a `MessageContext`; an XML parse error can prevent endpoint mapping. System-wide logging, metrics, and audits should also observe **transport/gateway** layers to cover those branches.

### Should You Modify the Response Inside an Interceptor?

Some interceptors have legitimate reasons such as schema validation, adding contracted SOAP Headers, or security. However, **never arbitrarily edit a signed or encrypted SOAP Body**. When transforming business payloads, prefer doing so in the adapter/service before marshalling and signing.

For SOAP Headers, use dedicated SOAP APIs and respect namespaces, `mustUnderstand`, role/actor, and WS-Security policies. For HTTP metadata, handle it at the appropriate transport layer instead of stuffing it into JAXB request DTOs.

## 8. SOAP Faults Live in the Response Message, Not in Properties

In SOAP, applicable protocol/business errors are typically represented as a **SOAP Fault** inside the Body, e.g., SOAP 1.1:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid order ID</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
~~~

SOAP 1.2 uses a different Fault structure (`Code`, `Reason`, and `Detail`). Detailed typed fault definitions can be published in XSD/WSDL per contract. Spring-WS provides exception resolver mechanisms, such as `SoapFaultMappingExceptionResolver`, to map matching exceptions into Faults.

**Distinguish two states:**

- `context.setProperty("error", ... )` only sets **internal** data; it **sends no error to the SOAP client**.
- A response `SoapMessage` whose SOAP Body contains a Fault is the protocol error message delivered per SOAP binding once runtime/transport finishes sending it.

To inspect for a Fault inside an interceptor after a response exists:

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public boolean hasSoapFault(MessageContext context) {
    if (!context.hasResponse()) {
        return false;
    }
    if (context.getResponse() instanceof SoapMessage soapResponse) {
        return soapResponse.getSoapBody().hasFault();
    }
    return false;
}
~~~

This example checks `hasResponse()` first to avoid accidentally initializing a response just to inspect state. `hasFault()` indicates the SOAP Body currently contains a Fault; it does not cover HTTP proxy, TLS, timeout, or connection failures that never reached Spring-WS.

### When Should an Error Marker Be Placed in Context?

An interceptor can put an error-classification property, processing duration, or internal observability code into context for a later callback to read. Yet that is **supporting metadata**. Never treat such a marker as the sole source of truth in place of `SOAP Fault`, exception resolver outcomes, and HTTP transport status.

## 9. Combining `MessageContext` with XSD/WSDL and JAXB

A contract-first SOAP service needs clear separation of responsibilities:

~~~mermaid
flowchart TB
    X["XSD / WSDL<br/>data & service contract"] --> M["SOAP request<br/>per contract"]
    M --> C["MessageContext<br/>request + properties"]
    C --> V["Validation/security interceptor"]
    V --> J["JAXB unmarshal"]
    J --> E["Endpoint + Domain service"]
    E --> R["JAXB marshal"]
    R --> F["SOAP response / Fault"]
    F --> W["Transport to client"]
~~~

Each layer answers its own question:

| What Needs Control | Responsible Layer |
| --- | --- |
| Must `orderId` appear and in which namespace? | XSD |
| Which messages does `GetOrder` exchange, and over which SOAP version/binding? | WSDL |
| Which Java class does JAXB unmarshal the request into? | JAXB binding, endpoint adapter |
| Did an interceptor mark the processing start time? | `MessageContext` property |
| Must a SOAP Header understood by the client be added? | SOAP message/Header + contract |
| Is the caller authorized to access this order? | Security and business service |
| Does the returned error match the SOAP Fault structure? | SOAP runtime/exception resolver + contract |

Do not stuff internal `requestId` properties into generated JAXB classes by carelessly modifying XSDs. Conversely, **never place business data meant for the client solely inside `MessageContext`**; the client cannot see it.

### An Endpoint May Not Need `MessageContext` Directly

For simple operations, a method like:

~~~java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse find(@RequestPayload GetOrderRequest request) {
    return service.findOrder(request.getOrderId());
}
~~~

is sufficient when the framework handles message context and JAXB binding. **Not every endpoint should inject `MessageContext`**; add it only when the method genuinely needs SOAP metadata or processing context. That keeps business logic less coupled to the framework and easier to test.

## 10. `MessageContext` and SOAP Security: Trust Boundaries

Enterprise systems commonly require verifying XML signatures, UsernameTokens, timestamps, X.509 certificates, and potentially message encryption under **WS-Security**. Spring-WS supports integrating these mechanisms through interceptors and the SOAP stack, such as WSS4J-based solutions when appropriate.

### Inferences You Must Never Make

1. **Having a SOAP Header containing a username does not prove the username is authenticated.** A header is merely untrusted input until verified by an appropriate mechanism.
2. **Having `authenticated=true` in context properties does not automatically prove the caller is valid.** That flag is trustworthy only if set by a security pipeline that verified signatures/tokens/certificates per policy and cannot be overwritten by untrusted branches.
3. **TLS/mTLS and WS-Security protect different scopes.** TLS protects the transport link; SOAP signatures/encryption can protect message parts across intermediaries per policy.
4. **Never mutate signed sections arbitrarily after verification/signing.** JAXB or interceptors overwriting SOAP Body/Headers can invalidate signatures.
5. **Never store secrets in properties just for debugging convenience.** Private keys, passwords, raw tokens, and sensitive data need proper secrets handling and should not linger unnecessarily in logs or contexts.

### Example of a Sound Responsibility-Level Security Chain

~~~text
Receive SOAP message
    ↓
Verify transport / TLS / mTLS (at connection layer)
    ↓
Inspect SOAP Header / WS-Security
    ↓
Verify token, signature, timestamp, authorization
    ↓
Schema validation / JAXB binding per designed pipeline
    ↓
Endpoint executes business logic
    ↓
Create response payload then sign/encrypt if policy requires
    ↓
Send SOAP response / Fault
~~~

Exact sequencing can vary because decryption, signature verification, and validation interact. The diagram emphasizes that **`MessageContext` carries processing state; it does not replace a WS-Security engine or authentication policy**.

## 11. Context Properties vs. SOAP/HTTP Headers: Choose the Right Channel

Suppose you have a correlation identifier `traceId`. It could live in three places:

| Storage Location | Scope | Visible to Client? | Appropriate Use Case |
| --- | --- | --- | --- |
| `MessageContext` property | Internal to one Spring-WS exchange | Not automatically | Correlation between interceptor and endpoint |
| **SOAP Header** | On the SOAP message, with namespace/role | Yes, if sent and client reads it | Correlation ID per SOAP integration agreement |
| **HTTP header** | On HTTP transport | Yes, if proxies and client allow it | Gateway tracing, transport coordination |

Design guidance:

- If you only need to correlate server logs, a **context property** may suffice.
- If the partner must receive the correlation ID over SOAP, a **contracted SOAP Header or response field** is the right option.
- If the platform runs tracing at an HTTP gateway, an independent **HTTP correlation header** may exist; it does not automatically become a SOAP Header.

Never casually copy a header name into a context property expecting two-way framework synchronization. Use an **explicit adapter** and trustworthiness checks, since values in inbound client headers can be forged.

## 12. Lifecycle, Threads, and Asynchronous Processing

Spring-WS typically processes a request on the transport's dispatch thread until the response is returned. `MessageContext` belongs to **the exchange**; it is neither thread-safe nor longer-lived than the request.

### Never Retain `MessageContext` in a Singleton

~~~java
// Lifecycle-unsafe example:
@Component
public class IncorrectContextHolder {
    private MessageContext lastContext; // Never retain shared request context.

    public void remember(MessageContext context) {
        this.lastContext = context;
    }
}
~~~

Under concurrent requests, `lastContext` gets overwritten, mixing data across users and pinning SOAP message references too long. If correlation data is needed for asynchronous work, extract **only the immutable values needed** and pass them via an appropriate DTO/job metadata object instead of queuing the `MessageContext`.

### Where Should Shared Data Live?

| Need | Better Solution |
| --- | --- |
| Trace ID across interceptor and endpoint within one request | `MessageContext` property |
| Async job needing trace ID after SOAP request completes | Copy trace ID into job metadata |
| Idempotency handling across client retries | Transactional database/cache or controlled idempotency mechanism |
| Schema and SOAP endpoint URL config | Spring configuration beans/properties |
| Login sessions across requests | Proper session/security mechanism, never `MessageContext` |
| System-wide metrics | Metrics registry/tracing platform; context holds only transient data |

### Cleanup and Mid-Flight Failures

`afterCompletion` helps clean up when the framework invokes the callback for exchanges reaching that interceptor's scope. However, never place **your only** critical resource cleanup there if errors can happen **before the interceptor runs**. For streams, transactions, or temp files, always use lifecycle APIs and `try/finally` at the layer owning the resource.

## 13. Testing `MessageContext` and the Processing Pipeline

Testing `OrderService.findOrder` alone does not prove an interceptor set a property, an endpoint matched the right QName, or the response followed the SOAP contract.

### A Practical Test Matrix

| Group | Scenario | What to Verify |
| --- | --- | --- |
| **Request creation** | Send SOAP Body `GetOrderRequest` | Endpoint mapping matches exact QName |
| **Property propagation** | Interceptor sets `requestId` in `handleRequest` | Endpoint reads it within the same exchange |
| **Property isolation** | Two sequential/concurrent SOAP requests | Never share `requestId` or `startNanos` |
| **Response presence** | Inspect context before endpoint creates response | `hasResponse()` reflects state; never call `getResponse()` just to check |
| **Response content** | Endpoint returns `GetOrderResponse` | XML namespace, element order, and data match XSD |
| **Fault** | Invalid `orderId` | SOAP Fault matches version/contract; interceptor runs fault branch per config |
| **Exception** | Service throws unexpected error | Fault mapping/logging never leaks stack trace |
| **Security** | Invalid token/signature/timestamp | Rejected per policy; auth property cannot be spoofed |
| **Pre-dispatch error** | Unparseable SOAP XML, TLS/proxy error | Observed at corresponding layer; do not expect endpoint callbacks to run |
| **Interop** | External client generated from WSDL | Request/response/Fault handled independently of internal Java models |

### Testing Endpoints with Spring-WS

`MockWebServiceClient` lets tests send SOAP requests to endpoints and assert response payloads/Faults. It is well suited for testing interceptors working alongside endpoints when the test context registers those interceptors.

Fixed XML request example:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-1024</ord:orderId>
</ord:GetOrderRequest>
~~~

At the integration test level, verify:

1. Send the request above via `MockWebServiceClient` into a Spring-WS test application context.
2. Verify the endpoint or service is invoked once with `ORD-1024`.
3. Verify the interceptor sets a correlation ID and the endpoint reads that property in the same exchange.
4. Verify the response XML has root `GetOrderResponse` in the right namespace and conforms to XSD when schema validation is enabled.
5. Repeat the request and confirm correlation IDs are independent; no request state leaked into singletons.
6. Trigger a SOAP Fault, then verify `handleFault`/`afterCompletion` and actual response payload per configuration.

On the **SOAP client** side, `MockWebServiceServer` verifies `WebServiceTemplate` sends properly marshalled requests and handles responses/Faults. Both mock tools have bounded scope; they do not replace testing TLS, proxies, certificates, or live partner interoperability.

### Unit Testing Interceptors When Needed

You can construct a `MessageContext` using an appropriate implementation such as `DefaultMessageContext` with a `WebServiceMessageFactory` in tests, then invoke interceptor callbacks and assert properties. This tests internal logic quickly, yet keep in mind:

- Unit tests do not prove the interceptor is registered on `MessageDispatcher`.
- Unit tests do not prove the SOAP response writes cleanly to an HTTP client.
- Calling `getResponse()` can mutate context state, so tests must separate state before vs. after response creation.

Write tests that catch real bugs rather than merely exercising framework getters/setters.

## 14. Common Mistakes and How to Find Root Causes

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Endpoint reads `null` for `requestId` | Interceptor unregistered, key mismatch, or skipped | Check `EndpointInterceptor` registration, `handleRequest` logs, key constants |
| `hasResponse()` is `true` earlier than expected | Something called `getResponse()` and lazily created a response | Search for "checks" written as `getResponse() != null` |
| Log shows `hadException=false` yet client gets Fault | Fault created/handled without passing an exception to the callback | Inspect `SoapBody.hasFault()` and resolvers |
| Correlation IDs mix across two requests | Context/property stored in singleton or static mutable field | Audit object lifecycles and concurrency |
| Client misses header despite setting property | Confused `MessageContext` property with SOAP/HTTP header | Inspect actual XML/HTTP response on the wire |
| Right JAXB class yet endpoint never selected | SOAP Body root QName mismatches `@PayloadRoot` | Compare payload namespace URI/local name against mapping |
| Response XML violates schema | Validation disabled or Java omitted required fields | Enable inbound/outbound XSD validation and check JAXB models |
| Interceptor skipped on broken XML errors | Error happened before endpoint mapping/interceptor stage | Inspect parsing/transport layer |
| SOAP Fault turned into HTML 502 | Proxy/gateway error outside application | Distinguish backend SOAP errors from HTTP gateway errors |
| SOAP signature fails after interceptor edits Body | Payload altered after signing or before verification | Check WS-Security step order and canonicalization |
| Memory grows across requests | Context/large messages held too long | Heap profiling, singleton/static references, cleanup |

### Effective Diagnostic Workflow

~~~mermaid
flowchart TD
    A["SOAP request reaches gateway"] --> B{"Reached Spring-WS?"}
    B -->|No| C["Check transport / proxy / TLS"]
    B -->|Yes| D{"XML parse & endpoint mapping right?"}
    D -->|No| E["Check SOAP namespace / payload QName / parser"]
    D -->|Yes| F{"Interceptor ran?"}
    F -->|No| G["Check registration / mapping / short-circuit"]
    F -->|Yes| H{"Property present with right key/type?"}
    H -->|No| I["Check setProperty, lifecycle, cleanup"]
    H -->|Yes| J{"Response or SOAP Fault right?"}
    J -->|No| K["Check JAXB, resolver, validation, security"]
    J -->|Yes| L["Test client and published contract"]
~~~

If the client receives wrong data, do not rush to alter the XSD/WSDL before pinpointing whether the bug lives in internal properties, JAXB mapping, the SOAP response, or a proxy. Each layer owns distinct state and messages.

## 15. Design Principles to Remember

1. **`MessageContext` represents one exchange**, holding request, response, and temporary properties; it is neither a SOAP Envelope nor an HTTP session.
2. **`getRequest()` accesses the inbound message**; when reading SOAP-specific headers/body, verify it is a `SoapMessage`.
3. **`hasResponse()` checks whether a response exists**; `getResponse()` can lazily create one in some implementations, so never call it casually just to test existence.
4. **`setProperty(...)` neither alters XML nor sends data to the client.** To transmit data to clients, place it in the SOAP payload/header or transport per contract.
5. **Interceptors share short-lived state via properties**; endpoints need not depend on `MessageContext` if they only process business logic via JAXB objects.
6. **A SOAP Fault is a structured error message**, not an `error` property inside the context.
7. **WS-Security is not proven by a self-assigned property flag**; verify signatures/tokens/certificates according to policy.
8. **Never store `MessageContext` in singletons, static fields, or async queues.** Copy only needed immutable values into appropriately scoped storage.
9. **Test with realistic SOAP messages**: QNames, JAXB mappings, responses/Faults, interceptors, per-request isolation, and client interoperability.

## 16. Self-Assessment Exercises

**Scenario:** A partner sends `GetOrderRequest`. The system must record a correlation ID per request, return `GetOrderResponse` on success, and return a SOAP Fault when the order ID is invalid.

1. Identify three places where a correlation ID could live: `MessageContext` property, SOAP Header, HTTP Header. When can the client see each value?
2. Explain why `context.getResponse() != null` is unsafe for checking whether a response has already been created.
3. Design `SoapTraceInterceptor` storing `startNanos` and `requestId`, then cleaning up in `afterCompletion`. If the endpoint fails to read the key, what causes should you investigate?
4. Using `MockWebServiceClient`, send two consecutive SOAP requests. Explain how to verify they receive two distinct correlation IDs.
5. Trigger a business error to produce a SOAP Fault. Why is `ex == null` in a callback insufficient to conclude the request succeeded?
6. A developer sets `context.setProperty("error", "ORDER_NOT_FOUND")` and finishes processing. Will the SOAP client automatically receive that error code? Which component is missing?
7. A partner requires digital signature verification on the SOAP Body. Is an interceptor setting `authenticated=true` upon seeing a UsernameToken sufficient? Why?
8. A background worker needs the correlation ID after the SOAP response has been returned. Should you put the whole `MessageContext` into the queue? Propose a lifecycle-safe solution.

**Conclusion:** `MessageContext` is the coordinating link holding **request, response, and temporary metadata across a single Spring-WS exchange**. Using `getRequest()`, `hasResponse()`, `getResponse()`, and properties properly enables clean coordination among interceptors, endpoints, and error handling. Keeping clear boundaries among **internal `MessageContext`**, **XSD/WSDL SOAP Envelopes**, **JAXB objects**, **transport**, and **WS-Security** makes contract-first SOAP applications easier to observe, test, and integrate across enterprise systems.
