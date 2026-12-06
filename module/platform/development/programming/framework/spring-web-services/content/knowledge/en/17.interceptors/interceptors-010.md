# Resource Cleanup, Error Handling, and Per-Request Data in Interceptors

When a SOAP service handles hundreds of concurrent requests, interceptor operations such as generating correlation IDs, timing, validating metadata, opening temporary streams, or enriching logs must be managed strictly within the **per-request lifecycle**. Keeping request data in a singleton interceptor field can leak data between customers. Cleaning up resources only on normal responses can leak file descriptors, leak `ThreadLocal`s, or retain sensitive data too long when SOAP Faults, exceptions, or early rejections occur.

This lesson belongs to the **Interceptors** chapter of the **SPRING_WEB_SERVICES** module. In **contract-first** SOAP development with Spring Web Services (Spring-WS), we honor XSD/WSDL, JAXB, and endpoints while organizing SOAP Faults, XML security, WS-Security, certificates, and interoperability testing. This topic focuses on three tightly coupled concerns:

1. **Resource cleanup:** who creates, who owns, who closes, and what happens when a request terminates abnormally?
2. **Error handling:** distinguishing normal responses, SOAP Faults, exceptions, and interceptor-initiated stops.
3. **Per-request data:** sharing data between interceptors and endpoints without race conditions or cross-request leaks.

Examples use Java 17+, Jakarta-based Spring-WS, and SOAP 1.1 for XML illustrations. Classes like `EndpointInterceptor`, `MessageContext`, and `@Endpoint` belong to Spring-WS; `javax.xml.transform.*` remains a standard Java SE API in Jakarta applications.

## 1. Why Are Interceptors Prone to Lifecycle Bugs?

A SOAP request traverses multiple components:

```mermaid
flowchart TD
    C["SOAP client"] --> T["HTTP/JMS transport"]
    T --> M["Message factory: create/read SOAP"]
    M --> D["MessageDispatcher"]
    D --> I1["Interceptor: verify security"]
    I1 --> I2["Interceptor: correlation ID / audit"]
    I2 --> I3["Interceptor: XSD validation"]
    I3 --> E["@Endpoint / JAXB / business service"]
    E --> R["SOAP response or SOAP Fault"]
    R --> O["Response/fault interceptors + completion"]
    O --> T
```

This diagram shows **logical responsibilities**; actual ordering depends on configuration, and SOAP parse errors, TLS failures, or transport errors can happen **before the request enters the endpoint interceptor chain**.

An interceptor may face several termination paths:

| Outcome | Example | Risk If Only Happy Path Exists |
|---|---|---|
| Normal response | `GetOrderResponse` marshalled and sent | Forgetting to clear MDC or close streams |
| SOAP Fault | XSD-invalid request or business error | Cleanup skipped if placed only in `handleResponse` |
| Endpoint exception | Database timeout, JAXB marshal error | No normal response to rely on |
| Interceptor blocks request | `handleRequest` returns `false` | Downstream interceptors/endpoints skip; verify cleanup obligations |
| Request creation failure | Parser fails to read Envelope | Interceptors may never run; guard at resource-creation layer |
| Connection drops mid-flight | Client aborts HTTP, proxy timeout | Cannot rely solely on endpoint callbacks to free transport resources |

**Principle:** keep per-request resources alive only when genuinely necessary. If a resource can be opened and consumed within one method, prefer `try-with-resources` or `try/finally` right where it is created rather than extending its lifetime to the end of the pipeline.

## 2. Spring-WS's `EndpointInterceptor` Contract

Spring-WS provides `org.springframework.ws.server.EndpointInterceptor` to participate in the endpoint lifecycle. Main signatures (presented per the Java API):

```java
public interface EndpointInterceptor {
    boolean handleRequest(
            MessageContext messageContext, Object endpoint)
            throws Exception;

    boolean handleResponse(
            MessageContext messageContext, Object endpoint)
            throws Exception;

    boolean handleFault(
            MessageContext messageContext, Object endpoint)
            throws Exception;

    void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception ex) throws Exception;
}
```

This is a summary for learning the lifecycle, not an instruction to redeclare Spring-WS's interface. The `endpoint` parameter represents the resolved endpoint; do not assume it always has the same runtime class as your `@Endpoint` bean because adapters/mappings can wrap handlers.

| Callback | Used For | What **Not** to Assume |
|---|---|---|
| `handleRequest` | Checking request, initializing state, deciding whether to continue | Not the sole safe place to open resources and leave closing for later |
| `handleResponse` | Observing/modifying normal responses via proper APIs | Does not run in place of `handleFault` in all cases |
| `handleFault` | Observing/handling the **SOAP Fault response** branch | Not guaranteed for every Java exception or pre-dispatch failure |
| `afterCompletion` | Releasing state/resources and logging outcomes when chain completes | Not an absolute `finally` for the JVM, HTTP filters, or entire transport |

### 2.1. `handleRequest` Returning `true` or `false`

- Returning `true`: permits the request to continue through interceptors/endpoint along the pipeline.
- Returning `false`: requests **halting further processing** on the corresponding chain. This **does not automatically generate a contract-compliant SOAP Fault**; the interceptor must ensure an appropriate response is prepared or error handling is wired.
- Throwing an exception: identify which layer catches it and turns it into a SOAP Fault/HTTP error. Never assume exceptions at every phase are handled identically by application resolvers.

Example:

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) throws Exception {
    if (isRejected(context)) {
        // This example does not yet create a SOAP Fault: do not
        // use in production with only return false.
        return false;
    }
    return true;
}
```

`isRejected` is an undefined illustrative helper; the point is seeing that the **boolean controls execution flow** rather than describing an error. For external requests, classify failures and apply explicit Fault/exception handling aligned with the SOAP version and failure point.

### 2.2. `handleResponse`, `handleFault`, and `afterCompletion`

Conceptual sequence:

```mermaid
flowchart TD
    A["Interceptor processes request"] --> B{"Did endpoint/processing produce a result?"}
    B -->|Normal response| C["handleResponse"]
    B -->|SOAP Fault response| D["handleFault"]
    B -->|Exception/abort| E["Handled per exception/dispatcher"]
    C --> F["afterCompletion when lifecycle permits"]
    D --> F
    E --> F
    F --> G["Release resources and restore per-thread state"]
```

**Special note:** exactly which callbacks run when `handleRequest` returns `false`, when an interceptor throws an exception, or when an error occurs prior to endpoint mapping **depends on the dispatcher lifecycle and interceptor position in the chain**. Test these branches on your application's Spring-WS version; never rely on `afterCompletion` as the sole protection for resources opened **before** the interceptor joined the completion lifecycle.

If a request is rejected early at a gateway or TLS, endpoint interceptors do not even exist on that execution path. Resources created by transport/filters must be managed within transport/filters.

## 3. Distinguishing `MessageContext` from Singleton State

`MessageContext` is the processing context for a single web-service message, offering operations such as:

```java
WebServiceMessage request = messageContext.getRequest();
boolean responseExists = messageContext.hasResponse();
Object value = messageContext.getProperty("orders.trace.id");
messageContext.setProperty("orders.trace.id", "req-1001");
```

This snippet uses the `messageContext` passed to callbacks. When inspecting SOAP Headers/Body/Faults, access request/response as `SoapMessage` if supported by the message implementation.

### 3.1. Which Data Belongs in the Context?

| Data | Store in `MessageContext`? | Notes |
|---|---|---|
| Sanitized correlation ID | Yes | Aids request tracing; bound its length |
| Start time via `System.nanoTime()` | Yes | Measures elapsed duration, not calendar timestamps |
| SOAP Fault observed flag | Yes | Supports metrics/logging within the same request |
| Verified metadata from security interceptor | Yes, by design | Never treat raw headers as trusted identity |
| Application-owned temporary resource | Yes, with explicit cleanup | Keep only when immediate closing is impossible |
| Framework `InputStream`/StAX reader | Usually **do not own/close** | Do not take ownership away from the message factory |
| Shared `Jaxb2Marshaller`/`DataSource` | No need to put per-request | Container-managed shared beans |
| User session / cross-request state | No | `MessageContext` is not persistent storage |

**Never store per-request state in singleton interceptor fields:**

```java
// WRONG: singleton interceptor can serve many concurrent requests.
public final class UnsafeInterceptor implements EndpointInterceptor {
    private String lastCorrelationId;

    @Override
    public boolean handleRequest(
            MessageContext ctx, Object endpoint) {
        lastCorrelationId = "req-from-current-request";
        return true;
    }

    // Remaining interface methods omitted: illustrates anti-pattern.
}
```

When Requests A and B execute concurrently, B can overwrite `lastCorrelationId` before A reads it; A's logs/Faults get tagged with B's ID. The risk is far worse if that field holds a user ID, token, or tenant.

### 3.2. Use Logically Namespaced Property Keys

Instead of `"id"` or `"user"`, use a stable component-owned key:

```java
public static final String STATE_KEY =
        "example.orders.interceptor.requestLifecycleState";
```

Storing one state object under **one key** cleanly carries related values—start time, correlation ID, fault status, and resources to close. When exposing metadata to endpoints, avoid exposing mutable resource lists to business code unnecessarily.

### 3.3. Do Not Mistake the Context for a Client-Facing Channel

`messageContext.setProperty("orders.trace.id", id)` changes only internal processing state. It **does not emit a SOAP Header**, modify HTTP response headers, or add `traceId` to JAXB responses. If the contract requires returning an ID, write it into the SOAP Header/Body or transport metadata via a dedicated component.

## 4. Establishing Resource Ownership and Lifetimes

A resource should only be closed by the component **that owns it**, right when its work finishes.

| Resource | Typical Owner | When to Close / Release |
|---|---|---|
| File/stream opened by interceptor | Interceptor or service that opened it | `try-with-resources` immediately at use site, or end-of-request cleanup if extended |
| Temp file created by interceptor | Component that created it | Delete on both success **and** failure paths; enforce quotas and permissions |
| Pooled connection | Component that checked out lease | Return to pool per transaction/scope; never close the shared pool |
| Business transaction | Transaction manager/service | Follows transaction boundaries; never replace with an interceptor |
| SOAP message, transport input stream | Spring-WS/message factory/transport | Let framework manage unless API explicitly transfers ownership |
| Shared `Jaxb2Marshaller` or `Schema` | Spring IoC container | Managed for application lifetime |
| MDC/`ThreadLocal` set by interceptor | Component that set the value | Restore/clear on the right thread, including error paths |
| Metrics/tracing span | Tracing system or span creator | Close within scope and record errors per API |

### 4.1. Prefer `try-with-resources` for Short-Lived Resources

If an interceptor only reads metadata from a private resource inside `handleRequest`, close it immediately:

```java
Path trustedFile = Path.of("/opt/app/config/allowed-client-ids.txt");
try (InputStream input = Files.newInputStream(trustedFile)) {
    // Read config data from an application-managed path.
    // Never accept arbitrary paths from SOAP Headers/Body.
}
```

`Path`, `Files`, and `InputStream` are imported from `java.nio.file` and `java.io`. This snippet illustrates ownership only; real production code should cache/load config cleanly instead of opening files on **every** request.

`try-with-resources` guarantees closing the stream even if logic inside the block throws an exception. Do not push a stream into `MessageContext` if no downstream step needs it.

### 4.2. When a Resource Truly Must Live Until Request End

For example, middleware spools a large attachment into a temp file for the endpoint to read later: the interceptor can register a per-request **cleanup task**.

```java
Path temporary = Files.createTempFile("ws-orders-", ".bin");
requestState.register(() -> {
    Files.deleteIfExists(temporary);
});
// Subsequent steps in the request may use temporary
// under verified policies and size limits.
```

This snippet assumes `requestState` is a per-request object exposing `register(AutoCloseable)` as shown next. In practice, handle cases where **the file was created yet cleanup registration failed**, use a private temp directory, and enforce quotas. Never build filenames from untrusted user data, and never assume sensitive temp files disappear if the JVM is killed before cleanup callbacks run.

**`afterCompletion` cannot handle process kills, power loss, or OS crashes.** If an app creates sensitive temp files, enforce age-based/startup sweepers and independent retention policies.

## 5. Building a Per-Request State Object

A `RequestLifecycleState` class bundles start time, correlation ID, and request-owned resources. It serves **a single request**; never share an instance as a singleton.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.UUID;

public final class RequestLifecycleState implements AutoCloseable {
    private final String correlationId = UUID.randomUUID().toString();
    private final long startedNanos = System.nanoTime();
    private final Deque<AutoCloseable> resources = new ArrayDeque<>();
    private boolean faultSeen;
    private boolean closed;

    public String correlationId() {
        return correlationId;
    }

    public long elapsedMillis() {
        return (System.nanoTime() - startedNanos) / 1_000_000L;
    }

    public boolean faultSeen() {
        return faultSeen;
    }

    public void markFaultSeen() {
        faultSeen = true;
    }

    public void register(AutoCloseable resource) {
        if (closed) {
            throw new IllegalStateException("Request already closed");
        }
        resources.push(Objects.requireNonNull(resource));
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return; // Supports repeated cleanup without double-closing.
        }
        closed = true;

        Exception first = null;
        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception closeError) {
                if (first == null) {
                    first = closeError;
                } else {
                    first.addSuppressed(closeError);
                }
            }
        }
        if (first != null) {
            throw first;
        }
    }
}
```

`close()` closes in **LIFO order** so resources acquired later (often depending on earlier ones) close first. If closing one resource fails, it continues closing the rest, collecting the first exception and suppressed errors. `close()` is idempotent in sequential usage, **not thread-safe**: the entire object is designed for one synchronous request chain.

In practice, never register connections or streams **owned by Spring-WS** in this list. Register only resources explicitly created/owned by your code. If processing moves onto another thread, use a different synchronization/lifecycle strategy rather than handing this object to a background worker and expecting `afterCompletion` to wait.

### 5.1. Why Use a Server-Generated Correlation ID?

The example generates a UUID to avoid blindly trusting client-supplied values. If an integration requires reading an ID from a SOAP Header or HTTP Header:

1. Read from the exact source and QName/header defined by the contract.
2. Bound length, format, and characters logged.
3. Clarify precedence when multiple sources provide an ID.
4. Use solely for tracing, **never for authentication**.
5. When metadata relates to tenant, user, or signature, verify security claims before authorizing.

## 6. Example `RequestTracingInterceptor` with Cleanup

The interceptor below creates per-request state, stores it in `MessageContext`, and sets MDC within the **synchronous request scope**. It demonstrates all four `EndpointInterceptor` callbacks.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

@Component
public final class RequestTracingInterceptor
        implements EndpointInterceptor {

    private static final Logger log =
            LoggerFactory.getLogger(RequestTracingInterceptor.class);

    public static final String STATE_KEY =
            "example.orders.interceptor.requestLifecycleState";

    private static final String MDC_KEY = "soapCorrelationId";

    private static RequestLifecycleState state(MessageContext context) {
        Object raw = context.getProperty(STATE_KEY);
        return raw instanceof RequestLifecycleState state ? state : null;
    }

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        RequestLifecycleState current = new RequestLifecycleState();
        try {
            context.setProperty(STATE_KEY, current);
            MDC.put(MDC_KEY, current.correlationId());
            log.debug("SOAP request accepted, id={}",
                    current.correlationId());
            return true;
        } catch (RuntimeException failure) {
            // If an error occurs INSIDE handleRequest before the chain
            // manages completion, clean up what was created immediately.
            MDC.remove(MDC_KEY);
            try {
                current.close();
            } catch (Exception cleanupError) {
                failure.addSuppressed(cleanupError);
            }
            throw failure;
        }
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        RequestLifecycleState current = state(context);
        if (current != null) {
            log.debug("SOAP normal response, id={}",
                    current.correlationId());
        }
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        RequestLifecycleState current = state(context);
        if (current != null) {
            current.markFaultSeen();
            log.warn("SOAP Fault response, id={}",
                    current.correlationId());
        }
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {
        RequestLifecycleState current = state(context);
        try {
            if (current != null) {
                log.info("SOAP completed id={} elapsedMs={} fault={} error={}",
                        current.correlationId(),
                        current.elapsedMillis(),
                        current.faultSeen(),
                        ex == null ? "none" :
                                ex.getClass().getSimpleName());
            }
        } finally {
            try {
                if (current != null) {
                    current.close();
                }
            } catch (Exception cleanupError) {
                // Never let cleanup errors mask the original SOAP Fault/exception.
                log.warn("Request cleanup failed", cleanupError);
            } finally {
                MDC.remove(MDC_KEY);
            }
        }
    }
}
```

Key takeaways:

- `RequestTracingInterceptor` is a singleton Spring bean (`@Component`), yet **`RequestLifecycleState` is instantiated per request**.
- `MessageContext#setProperty` keeps state isolated per request. Other interceptors or endpoints can read from this key when needed.
- `handleResponse` handles normal responses; `handleFault` flags SOAP Fault responses. **`ex` in `afterCompletion` may be `null` even when a Fault occurred**, so never use `ex == null` as an absolute success indicator.
- `afterCompletion` attempts to close all resources and clear MDC even if logging or closing throws.
- If an exception happens **inside `handleRequest` before the callback enters the completion lifecycle**, the catch block proactively cleans up initialized state.
- This code **does not create SOAP Faults** or decide caller permissions; it solely demonstrates state and resource lifecycle management.

### 6.1. Limitations of MDC/`ThreadLocal`

SLF4J `MDC` relies on thread-local storage. In synchronous servlet applications, the same thread immediately serves subsequent requests; forgetting `MDC.remove(...)` causes later logs to carry stale IDs.

However, this example uses a **dedicated MDC key** and assumes synchronous interceptor execution with callbacks on the same thread. If execution hops threads (async, executors, queues, reactive pipelines), propagate tracing context via official mechanisms and clean up on **the thread where the value was set**. `afterCompletion` running on another thread cannot reliably clear MDC set on the original thread.

If an outer filter/interceptor also uses **the same MDC key**, save and restore the prior value in a scoped pattern rather than unconditionally removing it so you do not wipe another component's tracing context. With OpenTelemetry/Micrometer tracing, prefer their scope/tracer APIs over ad-hoc `ThreadLocal` code.

### 6.2. Never Open Resources in `handleRequest` Without a Fallback

A leak-prone pattern:

```java
// Anti-pattern: open stream, then another validation throws
// before the stream is registered or closed.
InputStream stream = Files.newInputStream(trustedPath);
validateRequest(messageContext); // May throw an exception.
state.register(stream);
```

Register ownership **immediately upon creation**, or wrap creation/registration in `try/finally`:

```java
InputStream stream = Files.newInputStream(trustedPath);
boolean registered = false;
try {
    state.register(stream);
    registered = true;
} finally {
    if (!registered) {
        stream.close();
    }
}
validateRequest(messageContext);
```

This snippet assumes `trustedPath` belongs to the app, `state` was already created, `validateRequest` is a business helper, and callers handle checked exceptions. Holding a resource until request end is worthwhile only when downstream steps truly need it. For streams consumed inside the interceptor itself, `try-with-resources` is far simpler.

## 7. Registering the Interceptor in Spring-WS

A `@Component` does not automatically join every dispatcher chain. In Spring-WS configuration, register via `WsConfigurer`:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorsConfiguration implements WsConfigurer {

    private final RequestTracingInterceptor tracing;

    public SoapInterceptorsConfiguration(
            RequestTracingInterceptor tracing) {
        this.tracing = tracing;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(tracing);
    }
}
```

In real apps, configure `MessageDispatcherServlet`/Spring Boot web-services appropriately; avoid registering the same interceptor twice across unintended configurations.

### 7.1. Interceptor Order Affects Cleanup

Suppose the chain has:

```text
1. WsSecurityInterceptor
2. RequestTracingInterceptor
3. PayloadValidatingInterceptor
4. OrdersEndpoint
```

If the security interceptor rejects a request **before step 2**, the tracing interceptor never creates `RequestLifecycleState`. That is not a tracing leak, though you may need transport/filter-level tracing to observe requests rejected before endpoints.

If the tracing interceptor opens a resource in step 2 and step 3's validator triggers a Fault, test tracing cleanup on the Fault branch. Conversely, an interceptor at step 3 must never assume it always runs if an earlier interceptor returned `false`.

In some interceptor chains, response/fault callbacks execute in reverse request order; **never rely on unverified ordering**. Test exact behavior on your Spring-WS version, especially with mid-chain exceptions and completion callbacks.

### 7.2. Scoping by Operation

Not every endpoint needs an attachment temp file, extra metric tag, or additional schema. If an interceptor serves only `CreateOrder`, scope it via mapping/config mechanisms or consistent payload QName/endpoint checks. **Never** open resources for every operation when only one uses them—that wastes overhead and increases risk.

Especially avoid building interceptors around raw XML string matching when QName mapping already exists, and never consume a `StreamSource`/StAX cursor to "peek" and leave the endpoint unable to read it.

## 8. Endpoints Reading Per-Request Data

An endpoint can receive `MessageContext` alongside the payload:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "https://example.org/orders/v1";
    private final OrderService orders;

    public OrdersEndpoint(OrderService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext context) {

        Object raw = context.getProperty(
                RequestTracingInterceptor.STATE_KEY);
        if (!(raw instanceof RequestLifecycleState state)) {
            throw new IllegalStateException(
                    "Request trace interceptor is not configured");
        }

        return orders.getOrder(
                request.getOrderId(),
                state.correlationId());
    }
}
```

`GetOrderRequest`/`GetOrderResponse` are illustrative JAXB classes generated from XSD. `OrderService` is the business service to implement. `@PayloadRoot` routes by SOAP Body QName; setting a context property never changes endpoint mapping.

In larger architectures, **you do not need to pass the entire `RequestLifecycleState` into business services**. Pass only `correlationId` or an immutable `RequestMetadata` object holding verified details. Resource lists and cleanup callbacks belong to infrastructure, not business models.

### 8.1. Metadata from SOAP Headers or HTTP Headers

If a partner sends `correlationId` via a SOAP Header, an interceptor can read `SoapHeaderElement` by QName and sanitize it. If the system uses HTTP header `X-Correlation-ID` through a gateway, use HTTP transport APIs (not `@SoapHeader`), and verify whether the header came from a trusted proxy or an untrusted client.

SOAP Header example:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:o="https://example.org/orders/v1"
            xmlns:m="https://example.org/orders/meta/v1">
    <s:Header>
        <m:RequestContext>
            <m:correlationId>req-2026-501</m:correlationId>
        </m:RequestContext>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

XSD/WSDL and `soap:header` (if declared in the contract) govern metadata structure; `mustUnderstand`/`actor`/`role` carry SOAP-specific semantics. **Never trust client-supplied `tenantId`, `sourceSystem`, or `userId`** for authorization until the security layer verifies identity and appropriate signatures/tokens.

## 9. How `handleFault` Differs from Exception Handling

A **SOAP Fault** is a SOAP message returned to the client. A **Java exception** is an error signal in server code; not every exception becomes a SOAP Fault, especially errors in transport, Envelope parsing, or outside the dispatcher.

### 9.1. Classifying Scenarios

| Error Source | Typical Detector | Possible Outcome |
|---|---|---|
| SOAP 1.2 sent to SOAP 1.1-only endpoint | Message factory/transport | `VersionMismatch` Fault or protocol error |
| Payload violates XSD | `PayloadValidatingInterceptor` | Client-error SOAP Fault |
| Mandatory header not understood | SOAP processor | `MustUnderstand` Fault |
| JAXB fails to unmarshal | Endpoint adapter/OXM | XML mapping failure; may become Fault |
| Order not found in business logic | Business service | Business Fault if defined by contract |
| Invalid WS-Security signature | Security interceptor/WSS4J | Security Fault or policy rejection |
| TLS certificate error | TLS/HTTP transport | Connection failure before dispatcher |
| Database timeout | Service/infrastructure | Server-side exception; may become SOAP Fault |

**`handleFault` processes the response branch that is already a Fault**, not a catch-all for all exceptions. Rely on `afterCompletion`, exception mapping, and transport error handling to observe and clean up across other exit paths.

### 9.2. Writing Exception Resolvers to Map Business Errors

In Spring-WS, mechanisms like `SoapFaultMappingExceptionResolver` map selected application exceptions into Faults. Illustrative example:

```java
// Illustrative business exception; Fault mapping is configured
// separately via an exception resolver aligned with the contract:
public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found");
    }
}
```

With a resolver, map `OrderNotFoundException` to an appropriate Fault code, such as SOAP 1.1 `Client` or SOAP 1.2 `Sender` for contract-invalid requests; if missing resources are a specified business case, use a WSDL-published business fault/message. **There is no rigid rule that every `OrderNotFoundException` must be a Client Fault**: it depends on your service contract and error taxonomy.

WSDL/SOAP Fault example:

```xml
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
    <s:Body>
        <s:Fault>
            <faultcode>s:Client</faultcode>
            <faultstring>Order request is invalid</faultstring>
        </s:Fault>
    </s:Body>
</s:Envelope>
```

This fragment only illustrates the **SOAP 1.1 Fault shape**—it is not guaranteed to be generated automatically when throwing the exception above. Configure your exception resolver and test wire responses/Fault details against your WSDL/binding. SOAP 1.2 uses a different Fault structure.

### 9.3. Never Mask the Original Cause with Cleanup Errors

Suppose an endpoint throws exception `E1`. If `afterCompletion` closes a file and throws `E2`, the system may:

- Log `E2` as the final failure, obscuring `E1`.
- Fail to complete the SOAP Fault response path as expected.
- Skip closing remaining resources if sequential closing aborts immediately.

Therefore, cleanup should **attempt to close every resource**, log cleanup failures separately, preserve the root cause, and keep sensitive details out of Faults. In `RequestLifecycleState`, close errors are collected/suppressed; in `afterCompletion`, close errors are logged rather than replacing the original processing exception.

## 10. When an Interceptor Must Stop a Request

An interceptor may reject a request due to malformed headers, missing permissions, or policy-violating payloads. Distinguish two behaviors:

### 10.1. Returning `false`

`handleRequest(...)` returning `false` signals not to continue. **Never assume Spring-WS automatically builds a `SoapFault` with the right fault code.** To return a response, explicitly construct a valid SOAP response per API and contract, and test both endpoint-skipping and cleanup callbacks.

### 10.2. Throwing an Exception

If using exceptions to signal errors:

1. Choose meaningful exceptions distinguishing client, server, security, or policy errors.
2. Ensure exceptions have a matching mapping at the **originating stage**; pre-dispatch interceptor exceptions may behave differently from endpoint exceptions.
3. Clean up created resources before throwing unless completion callbacks definitely manage them.
4. Never embed tokens, certificates, or raw XML in logged exception messages or public Faults.
5. Test what the client actually sees (SOAP Fault/HTTP error) rather than asserting only an internal Java exception.

Short-lived handling example:

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) throws Exception {
    try (InputStream input = openTrustedSource()) {
        if (!policyAllows(input)) {
            throw new RequestPolicyException("Request policy failed");
        }
        return true;
    } // Stream closes even when policyAllows throws.
}
```

`openTrustedSource()`, `policyAllows(...)`, and `RequestPolicyException` are illustrative helpers to define per application. This snippet shows **keeping ownership within a tight scope** without relying on `afterCompletion` to close the stream.

## 11. Logging, Tracing Data, and Security in Interceptors

Interceptors are convenient places to attach correlation IDs and metrics. Yet because they sit close to SOAP messages, they can access sensitive data:

- SOAP Body containing customer, transaction, or identifying records.
- SOAP Header potentially holding `wsse:Security`, tokens, timestamps, or signatures.
- HTTP headers carrying credentials or gateway-injected metadata.
- Attachments containing personal documents or large files.

**Never log the entire Envelope by default.** Prefer minimal metadata: sanitized correlation ID, operation QName, duration, success/fault outcome, and non-sensitive error codes.

### 11.1. WS-Security and Processing Order

A `sourceSystem` inside a SOAP Header may be an unverified client claim. If an interceptor uses it to scope tenants or authorize access, base decisions on verified identity/signature checks and signed-part policies from the security stack.

```text
SOAP message
  → Verify WS-Security token/signature/timestamp
  → Verify schema/header contract as needed
  → Extract verified metadata
  → Authorize principal/tenant
  → Business endpoint
```

This order is a **responsibility model when metadata affects authorization**, not a claim that Spring-WS enforces it automatically. Configure and test interceptors against your exact SOAP version and message factory. A header with `mustUnderstand=true` does not prove its value was authenticated.

### 11.2. Untrusted XML and Resource Limits

If an interceptor reads `Source`, `DOMSource`, or `StAXSource` directly:

- Disable DTDs/external entities when unneeded; harden parsers/JAXB/transformers against XXE.
- Bound message size, XML depth, time, and memory.
- Never consume a `StreamSource` or StAX cursor needed by downstream endpoints/JAXB without valid buffering/replay.
- Never retain `Source`, `MessageContext`, or mutable DOMs in singleton collections across requests.
- Never modify signed SOAP content in ways that invalidate elements verified by the security stack.

**Avoid placing heavy business work inside interceptors** (long DB queries, document translation, multi-step network calls) without strong justification. They increase timeout/partial-failure risk and complicate cleanup.

## 12. Differences Between Server and Client Interceptors

Spring-WS defines **two distinct interfaces**:

| Server | Client |
|---|---|
| `org.springframework.ws.server.EndpointInterceptor` | `org.springframework.ws.client.support.interceptor.ClientInterceptor` |
| `handleRequest(MessageContext, Object endpoint)` | `handleRequest(MessageContext)` |
| `handleResponse(MessageContext, Object endpoint)` | `handleResponse(MessageContext)` |
| `handleFault(MessageContext, Object endpoint)` | `handleFault(MessageContext)` |
| `afterCompletion(MessageContext, Object endpoint, Exception)` | `afterCompletion(MessageContext, Exception)` |

**Cleanup and per-request state ideas are similar**, while registration and failure branches differ:

- Server: `WsConfigurer#addInterceptors` or equivalent dispatcher config.
- Client: `WebServiceTemplate#setInterceptors(ClientInterceptor[])`.
- Clients also face partner connection failures, DNS, TLS, proxies, timeouts, and remote SOAP Faults.
- Never assume `ClientInterceptor#afterCompletion` runs when an HTTP connection never opened or failed before the interceptor pipeline started.

Client registration example:

```java
WebServiceTemplate template = new WebServiceTemplate(messageFactory);
template.setInterceptors(new ClientInterceptor[] {
        outboundTracingInterceptor
});
```

`messageFactory` and `outboundTracingInterceptor` are preconfigured dependencies; client interceptors must implement `ClientInterceptor`, **not `EndpointInterceptor`**. For SOAP clients, never close shared transport connection pools inside per-request callbacks.

## 13. Testing Lifecycle and Cleanup

A test that merely calls `handleRequest` and asserts `true` does not prove resources are closed—especially on Faults or exceptions. Test **message state**, **callback invocations**, and **resource ownership**.

### 13.1. Critical Test Matrix

| Test Case | Behavior to Verify |
|---|---|
| Valid request, normal response | Isolated state; `handleResponse` called; proper cleanup |
| Valid request, business Fault | `handleFault` and completion per pipeline; cleanup still runs |
| XSD-invalid payload | Validator blocks endpoint; tracing resources closed |
| Invalid WS-Security header | Security rejects; untrusted metadata ignored; no state leak |
| Earlier interceptor returns `false` | Later interceptor opens no resources; verified which callbacks run |
| Tracing interceptor itself returns `false` | No leaked resources and response obeys policy |
| `handleRequest` throws before returning | Opened resources cleaned up immediately in catch/finally |
| Endpoint throws exception | `afterCompletion` receives/omits exception as expected; zero leaks |
| `handleResponse` throws exception | Cleanup and error response tested |
| `handleFault` throws exception | Root cause preserved; zero leaked resources |
| First resource's `close()` fails | Remaining resources still close; close error recorded |
| SOAP Fault yet `ex == null` | Never treat `null` as unconditional success |
| HTTP disconnect/timeout | Transport and request-level cleanup handled by proper owners |
| Two concurrent requests | Correlation IDs, state, and resources never mix |
| Thread pool reuses worker | No stale MDC from previous request |
| Async or executor handoff | Metadata propagated cleanly; cleanup runs on owning thread |
| Large SOAP XML/attachments | No oversized or long-lived buffers/temp files |

### 13.2. Unit Test for State Closing All Resources Even When One Close Fails

```java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RequestLifecycleStateTest {

    @Test
    void closesAllResourcesEvenWhenOneCloseFails() {
        RequestLifecycleState state = new RequestLifecycleState();
        AtomicInteger closed = new AtomicInteger();

        state.register(() -> closed.incrementAndGet());
        state.register(() -> {
            closed.incrementAndGet();
            throw new IOException("close failed");
        });
        state.register(() -> closed.incrementAndGet());

        assertThrows(IOException.class, state::close);
        assertEquals(3, closed.get());

        // Closing again does not execute cleanup a second time.
        assertDoesNotThrow(state::close);
        assertEquals(3, closed.get());
    }
}
```

This test proves the **state class** closes in LIFO order and continues cleaning up after an error. It **does not prove** Spring-WS invokes `afterCompletion` in every scenario; integration tests verify that.

### 13.3. Unit Test for Interceptor Storing Per-Request State

Using mock `MessageContext` or Spring-WS-compatible message context fixtures:

```java
// Assertion sketch, not a standalone runnable test class:
interceptor.handleRequest(contextA, endpoint);
interceptor.handleRequest(contextB, endpoint);

RequestLifecycleState a = (RequestLifecycleState)
        contextA.getProperty(RequestTracingInterceptor.STATE_KEY);
RequestLifecycleState b = (RequestLifecycleState)
        contextB.getProperty(RequestTracingInterceptor.STATE_KEY);

assertNotSame(a, b);
assertNotEquals(a.correlationId(), b.correlationId());

interceptor.afterCompletion(contextA, endpoint, null);
interceptor.afterCompletion(contextB, endpoint, null);
```

**Caution:** running sequentially on a single thread like this can cause A's completion to remove B's MDC because two "concurrent" requests overlap unnaturally on one thread. Test per-request state separately from MDC scoping, or run requests in proper scopes/separate MDC tests. For true concurrency tests, use an executor with synchronization to ensure two distinct requests genuinely overlap without colliding.

### 13.4. Integration Testing the SOAP Pipeline

With `MockWebServiceClient`, dispatch payloads into the Spring-WS context:

```java
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.server.RequestCreators.*;
import static org.springframework.ws.test.server.ResponseMatchers.*;

StringSource request = new StringSource(
    "<o:GetOrderRequest xmlns:o='https://example.org/orders/v1'>" +
    "<o:orderId>ORD-1001</o:orderId>" +
    "</o:GetOrderRequest>");

mockClient.sendRequest(withPayload(request))
          .andExpect(noFault());
```

This assumes `mockClient` was built from an `ApplicationContext` configured with endpoints and interceptors. If the contract mandates SOAP Headers/WS-Security, include them in the test; sending only a Body may be XML-valid yet rejected by security policy.

Add tests where endpoints return SOAP Faults and where requests fail schema validation; use spies/counters or `AutoCloseable` test resources to confirm cleanup rather than asserting HTTP responses or Faults alone. Mocks do not replace real HTTP/TLS, client disconnects, proxy timeouts, and runtime message factory tests.

## 14. Diagnosing Operational Failures

| Symptom | Possible Cause | Inspection Step |
|---|---|---|
| Request A's MDC appears in Request B's logs | MDC not cleared/restored; thread pool reuse | Check cleanup on same thread and tracing scope |
| Temp files remain after SOAP Fault | Closed only in `handleResponse` | Add end-of-lifecycle cleanup and short-circuit fallbacks |
| Closing a connection breaks other requests | Closed shared resource or pool instead of a lease | Identify true ownership of connection/resource |
| `afterCompletion` never runs | Blocked before chain, exception in another phase | Trace callbacks; never treat `afterCompletion` as absolute finally |
| `handleFault` never runs despite exceptions | No SOAP Fault response built, or transport failure | Distinguish Java exceptions, SOAP Faults, and HTTP errors |
| `ex == null` yet client got a Fault | SOAP Fault built/handled without passing Exception to completion | Record `handleFault` branch and response type |
| Stopped by `return false` without proper Fault | Boolean does not build Faults automatically | Build contract-compliant response/exception mapping and test |
| Resources leak despite `try-with-resources` | Buffers, threads, pooled leases, or temp files held elsewhere | Profile resource owners, heap, and file descriptors |
| Interceptors configured right yet endpoint skips | Wrong Body QName, SOAP version mismatch, or earlier block | Inspect dispatcher logs and interceptor ordering |
| Large XML spikes RAM | Unbounded buffers/DOM/attachment spooling | Enforce quotas, size/depth limits, test real streaming |
| Signature fails after interceptor edits SOAP XML | Signed content modified | Inspect security verification and signed-part policy |
| Holding `MessageContext` for async job fails on read | Message/stream closed or context invalidated | Copy immutable metadata and manage async resources separately |

When diagnosing, record **which interceptors the request entered, which callbacks ran, and who owns each resource**. You do not need to log entire SOAP Envelopes: correlation ID, operation QName, elapsed time, and exception class/code usually suffice for initial triage.

## 15. Design Rules to Prevent Resource Leaks

### 15.1. Pre-Deployment Checklist

1. **Keep per-request state strictly in `MessageContext`/proper scope**; never use mutable singleton fields.
2. **Prefer immediate cleanup** with `try-with-resources` when resources do not need to span callbacks.
3. **Register explicit ownership** if a resource must live to request end; close LIFO and idempotently where sensible.
4. **Clean up immediately on initialization failures**, because `afterCompletion` does not cover errors before the interceptor is managed.
5. **Never clean up only in `handleResponse`**; cover SOAP Faults, exceptions, and early aborts.
6. **Keep cleanup errors isolated** and keep closing remaining resources; never mask root business/security errors.
7. **Never close framework- or pool-owned resources**, such as SOAP request streams, shared marshallers, or connection pools.
8. **Scope and clean MDC/`ThreadLocal` on the owning thread**; async flows require deliberate context propagation.
9. **Never use raw header metadata for authorization** before WS-Security/TLS/identity checks complete.
10. **Measure and test every exit path** on your actual Spring-WS and message factory; guessing callback behavior from method names is never enough.

### 15.2. Responsibility Boundaries

```text
Interceptor
  - observe / sanitize metadata
  - measure timing / metrics
  - extract request-scoped state
  - enforce cross-cutting concerns when configured
  - clean up resources owned by the interceptor itself

Business service
  - business rules and transactions
  - access databases/remote systems at service boundaries

Security component
  - verify tokens/signatures/timestamps/certificates
  - authenticate principals and enforce authorization

Framework/transport
  - SOAP parse/serialize, HTTP/JMS, connection lifecycles
  - Fault mapping via dispatcher/exception resolvers
```

Respecting these boundaries keeps interceptors lean and testable instead of turning them into a "second service" full of unmanaged state.

## 16. Self-Check Exercises

**Q1.** An interceptor stores `currentCustomerId` in an instance field and reads it in `handleResponse`. Why is this a bug?

**Answer:** Interceptors are usually singleton beans serving concurrent requests; the field gets overwritten and leaks data across requests. Use `MessageContext` or a per-request metadata object.

**Q2.** Is closing a stream in `handleResponse` sufficient when an endpoint can return a SOAP Fault?

**Answer:** No. Faults take a different path; use end-of-lifecycle cleanup plus fallbacks for earlier blocks/errors. If the stream is used within a single method, closing immediately with `try-with-resources` is far better.

**Q3.** Is `handleFault` always called whenever Java code throws an exception?

**Answer:** No. It handles the SOAP Fault response branch; pre-parse/pre-dispatch exceptions, transport failures, or exceptions not mapped to a Fault may never reach that callback.

**Q4.** Why is `afterCompletion` not an absolute `finally` for the entire request?

**Answer:** Paths exist that never enter the interceptor chain, short-circuit, or fail before callback registration/dispatch—as well as process crashes. Clean up at resource creation sites and test failure phases.

**Q5.** Should you close the entire HTTP connection pool inside `afterCompletion` of a SOAP request?

**Answer:** No. Pools are shared application-lifetime resources; release or close only per-request resources permitted by ownership contracts.

**Q6.** If `afterCompletion` receives `ex == null`, is the client guaranteed to have received a successful response?

**Answer:** No. The server may have produced a valid SOAP Fault without passing an exception into that parameter. Observe `handleFault` and response types, and remember transport send failures can occur after the endpoint lifecycle ends.

**Q7.** An `InputStream` is opened, then a validator throws an exception before the stream is registered for cleanup. How do you fix it?

**Answer:** Use `try-with-resources` if possible; if the stream must live longer, register ownership immediately and ensure a fallback closes it if registration fails or initialization aborts.

**Q8.** Why is a server-generated UUID correlation ID good for tracing yet invalid as a credential?

**Answer:** It only links logs/requests; it does not prove identity, permissions, or signatures. Authorization must rely on verified principals/claims.

**Q9.** Which interceptor interface does a Spring-WS SOAP client use?

**Answer:** `ClientInterceptor` from `org.springframework.ws.client.support.interceptor`, not server-side `EndpointInterceptor`. Cleanup concepts are similar, though method signatures and transport errors must be tested separately.

**Q10.** Why should you never pass an entire `MessageContext` to a background executor for later processing?

**Answer:** Contexts, SOAP messages, and streams have request-bound lifetimes and may already be closed or consumed. Copy needed metadata as immutable values and assign explicit resource ownership/lifetimes to async tasks.

## Key Takeaways

- **`handleRequest` runs before the endpoint; `handleResponse` handles normal responses; `handleFault` handles SOAP Faults; `afterCompletion` performs end-of-lifecycle cleanup/logging when invoked.** Never treat them as a `try/finally` covering all transport errors.
- **`MessageContext` stores per-request data**, unlike mutable singleton interceptor fields. Never use it for session state or automatic client-facing metadata delivery.
- **Ownership is the key to cleanup:** short-lived resources use `try-with-resources`; long-lived resources use idempotent cleanup/fallbacks; never close framework- or pool-owned resources.
- **Never mask root causes with cleanup exceptions.** Try closing every resource, log close failures separately, and never leak tokens, certificates, or sensitive XML in SOAP Faults/logs.
- **SOAP Faults are not synonymous with Java exceptions.** `handleFault` is not a catch-all; `ex == null` at completion does not guarantee client success.
- **Header metadata must be sanitized and verified for trust.** WS-Security, XSD, JAXB, authentication, and authorization are distinct concerns from tracing/cleanup.
- **Test happy paths, Faults, short-circuits, exceptions, thread reuse, and transport failures** before considering an interceptor's lifecycle management safe.
