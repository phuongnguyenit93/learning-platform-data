# Interceptor Chain Ordering and Stop Behavior

## 1. Practical Problem: Why Can the Same Request Stop at Different Places?

In a **contract-first** **Spring Web Services (Spring-WS)** service, a client sends a SOAP `GetOrderRequest` to look up an order. Before the endpoint executes, an organization may want to apply several checks:

1. Record a correlation ID for tracing.
2. Verify WS-Security tokens/signatures if required by the contract.
3. Validate the payload against the XSD.
4. Record execution time and response status.

These steps are typically placed in the **server-side `EndpointInterceptor` chain**, alongside HTTP/TLS filtering and business security logic. What matters critically is **callback ordering**, and especially what happens when an interceptor decides **not to continue**.

For example, when a request lacks authentication credentials, a security interceptor can reject it right before `@Endpoint` runs. However, that **does not mean** Spring-WS automatically emits HTTP 401, automatically returns a SOAP Fault, or automatically tries another endpoint. Actual behavior depends on the interceptor, message context, exception resolver, and how the response is constructed.

This lesson belongs to the **Interceptors** chapter of the `SPRING_WEB_SERVICES` module and connects with XSD/WSDL design, JAXB, endpoints/clients, SOAP Faults, XML security, WS-Security, certificates, and enterprise compatibility testing. The focus is on **processing flow and stopping the interceptor chain**, rather than building an entire WS-Security stack from scratch.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish Spring-WS `EndpointInterceptor` from Spring MVC `HandlerInterceptor`, HTTP `Filter`, and Spring-WS `ClientInterceptor`.
- Explain the order of `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`.
- Understand the meaning of `true`, `false`, and exceptions; avoid confusing "stopping the chain" with "returning a Fault."
- Configure interceptor order via `WsConfigurer.addInterceptors`.
- Analyze how interceptors interact with endpoint mapping, JAXB, and SOAP Faults.
- Design a validation/security/tracing chain ensuring the endpoint does not run on invalid requests.
- Write tests proving which callbacks run, which do not, and whether the request causes side effects.

## 2. Position of Interceptors in SOAP Processing Architecture

Typical HTTP SOAP flow:

```mermaid
flowchart TD
    C["SOAP client"] --> T["HTTP(S) transport / Servlet filters"]
    T --> S["MessageDispatcherServlet"]
    S --> M["Message factory creates WebServiceMessage"]
    M --> D["MessageDispatcher"]
    D --> EM["EndpointMapping finds endpoint"]
    EM --> IC["EndpointInvocationChain: endpoint + interceptors"]
    IC --> I1["Interceptor 1: handleRequest"]
    I1 --> I2["Interceptor 2: handleRequest"]
    I2 --> I3["Interceptor 3: handleRequest"]
    I3 --> A["EndpointAdapter / JAXB"]
    A --> EP["@Endpoint + business logic"]
    EP --> R["SOAP response or SOAP Fault"]
    R --> RI["Response/Fault interceptor callbacks"]
    RI --> S
    S --> C
```

This is a **simplified happy path**. If an interceptor returns `false` or throws an exception, downstream steps may not occur. If a request fails prior to endpoint lookup (TLS, HTTP routing, XML parsing, etc.), server-side endpoint interceptors may **never be called at all**.

### 2.1. Distinguishing Extension Points

| Component | Where It Runs | Scope |
| --- | --- | --- |
| Servlet `Filter` / Spring Security filter chain | Before the servlet / at the HTTP layer | URLs, HTTP headers, authentication, CSRF, CORS, TLS metadata |
| `EndpointMapping` | Inside `MessageDispatcher` | Selects an endpoint from the SOAP request, e.g., Body QName |
| **`EndpointInterceptor`** | Around invocation of a mapped endpoint | SOAP request/response/fault, validation, cross-cutting logic |
| `EndpointAdapter` | After the request interceptor phase | Resolves `@RequestPayload` arguments, invokes endpoint method, marshals response |
| `EndpointExceptionResolver` | In the eligible exception branch | Converts errors into SOAP Faults/responses per policy |
| `ClientInterceptor` | On the `WebServiceTemplate` side | Intercepts outbound requests and inbound responses/faults on the **client** |
| Spring MVC `HandlerInterceptor` | On the MVC servlet side | Does not automatically apply to Spring-WS `@Endpoint` |

Sharing the word "interceptor" does not mean server and client interceptors share a lifecycle. For instance, `ClientInterceptor.handleRequest` runs when the application **sends a SOAP request**, whereas `EndpointInterceptor.handleRequest` runs on the server **after an endpoint has been found**.

### 2.2. Interceptor Chains Bound to Mapped Endpoints

`EndpointMapping` can supply an `EndpointInvocationChain` containing the endpoint and its applicable interceptors. This is especially important when an application has multiple mappings such as `PayloadRootAnnotationMethodEndpointMapping` or `SoapActionAnnotationMethodEndpointMapping`:

```text
MessageDispatcher
    |
    +-- EndpointMapping #1
    |       -> endpoint + interceptors A, B
    |
    +-- EndpointMapping #2 (tried only if #1 does not match)
            -> endpoint + interceptors C, D
```

If mapping #1 selects an endpoint, mapping #2 **does not become a fallback** just because interceptor A rejected the request or the endpoint adapter later failed. When multiple routing mechanisms exist, verify that every possible path into business logic enforces mandatory security/validation.

## 3. Four Important Callbacks in `EndpointInterceptor`

The interface commonly used is `org.springframework.ws.server.EndpointInterceptor`. The main callbacks:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public interface ExampleOfEndpointInterceptor
        extends EndpointInterceptor {

    @Override
    boolean handleRequest(
        MessageContext messageContext, Object endpoint)
        throws Exception;

    @Override
    boolean handleResponse(
        MessageContext messageContext, Object endpoint)
        throws Exception;

    @Override
    boolean handleFault(
        MessageContext messageContext, Object endpoint)
        throws Exception;

    @Override
    void afterCompletion(
        MessageContext messageContext, Object endpoint, Exception ex)
        throws Exception;
}
```

The interface snippet above illustrates the **callback signatures**, not a Java interface meant to replace Spring-WS's own interface directly in a project: in real code, create a **class implementing EndpointInterceptor** as in section 7.

| Callback | When Used | Return | Meaning |
| --- | --- | --- | --- |
| `handleRequest` | Before adapter/endpoint is invoked, while traversing the chain | `boolean` | `true` lets the chain proceed; `false` halts further steps per dispatcher rules |
| `handleResponse` | When a normal response exists and the response interceptor branch is active | `boolean` | `true` continues remaining callbacks; `false` can stop continuation of the response callback chain |
| `handleFault` | When a SOAP Fault exists and the fault interceptor branch is active | `boolean` | `true` continues; `false` can stop continuation of fault callbacks |
| `afterCompletion` | Finalization phase for interceptors within the scope handled by the dispatcher | `void` | Cleanup/tracing, receiving `Exception` if propagated by the framework |

**Accuracy note:** The exact order and scope when a callback throws an exception or returns `false` must be verified with tests/Javadoc for **your Spring-WS version**. In particular, never assume every interceptor is guaranteed to receive `afterCompletion` on pre-mapping errors or when its own `handleRequest` rejects.

### 3.1. `handleRequest` Returns `true`

Example:

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) {
    return true;
}
```

Meaning: the interceptor has completed its request step and agrees to let the dispatcher proceed to the next interceptor, or to the endpoint adapter if the end of the chain has been reached. It **does not mean the request is definitely valid** if critical checks have not yet been performed.

### 3.2. `handleRequest` Returns `false`

Example:

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) {
    if (isRejected(context)) {
        return false;
    }
    return true;
}
```

This illustrates conditional logic; `isRejected` is undefined here. When returning `false`:

- The chain does not proceed to call downstream request interceptors along the normal path.
- The endpoint adapter and business method **do not execute along that path**.
- No other endpoint or REST controller is automatically tried.
- **`return false` alone does not guarantee generating a SOAP Fault or a specific HTTP status.** If a rejection reply is required, design response/fault creation or exception mapping per policy.

Which completion/response callbacks fire upon early termination depends on the dispatcher/interceptor lifecycle; test rather than guess.

### 3.3. `handleRequest` Throws an Exception

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) {
    throw new IllegalArgumentException(
        "Request metadata is invalid"
    );
}
```

This is an **error branch**, not equivalent to returning `false`. Depending on location and Spring-WS version, the exception may be handled by endpoint exception resolution/transport policies or bubble up as a server error. **Do not** assume every exception inside an interceptor automatically becomes a contract-compliant SOAP Fault. Configure resolvers or build controlled SOAP Faults and verify actual responses.

### 3.4. `handleResponse` and `handleFault` Are Not the Same Callback

Normal SOAP response:

```xml
<soap:Body xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
        <ord:status>CREATED</ord:status>
    </ord:GetOrderResponse>
</soap:Body>
```

SOAP 1.1 Fault:

```xml
<soap:Body xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Fault>
        <faultcode>soap:Client</faultcode>
        <faultstring>Invalid request</faultstring>
    </soap:Fault>
</soap:Body>
```

For normal responses, execution typically flows through `handleResponse`; for SOAP Faults, through `handleFault`. Therefore, an interceptor that logs only in `handleResponse` may **miss SOAP Faults**, even after the request entered the endpoint. To record outcomes for both branches, implement both callbacks along with completion cleanup.

### 3.5. Meaning of `afterCompletion`

`afterCompletion` is suitable for closing tracing spans, calculating elapsed time, clearing request-scoped context, or cleaning up interceptor-created resources. It is **not** the main place to write SOAP response payloads, because serialization or response/fault processing may already have moved to finalization.

Avoid writing:

```java
// Do not assume afterCompletion always receives an exception
// or always runs across every path from TLS -> SOAP.
if (ex == null) {
    metrics.markBusinessSuccess();
}
```

`ex == null` does not prove business success: the request may have been rejected with `false` or ended with a SOAP Fault handled by a resolver. To classify outcomes, combine response/fault/endpoint execution signals and correlated logs.

## 4. Request Order and Response/Fault Order: Reading a Two-Way Chain

Suppose an endpoint has three interceptors:

```text
I1 = CorrelationInterceptor
I2 = SecurityInterceptor
I3 = SchemaValidationInterceptor
```

Normal request path:

```text
REQUEST:
  I1.handleRequest
  I2.handleRequest
  I3.handleRequest
  EndpointAdapter -> @Endpoint
```

Normal response path typically **unwinds in reverse through interceptors that successfully processed the request**:

```text
RESPONSE:
  I3.handleResponse
  I2.handleResponse
  I1.handleResponse
  I3 / I2 / I1: afterCompletion per implementation lifecycle
```

For SOAP Faults, `handleFault` is typically invoked in the same reverse order:

```text
FAULT:
  I3.handleFault
  I2.handleFault
  I1.handleFault
  afterCompletion per dispatcher scope/lifecycle
```

**Do not confuse interceptor order with bean initialization order or servlet mapping.** The sequence above represents the standard lifecycle model; to confirm exact ordering and completion callbacks in a specific library version, use a recording interceptor/test as shown in section 13.

### 4.1. Why Do Responses Travel in Reverse?

The concept resembles *nested scopes*:

```text
I1 (tracing starts)
    I2 (security/identity)
        I3 (validation)
            @Endpoint
        I3 (response/fault inspection)
    I2 (response security)
I1 (tracing ends)
```

This allows the outermost interceptor, such as tracing, to observe the entire execution of inner steps. However, this mechanism only applies once the request enters the chain—it does not cover HTTP/TLS or parser failures occurring prior to mapping.

### 4.2. Distinguishing Configuration Order from Endpoint Mapping Order

| Order | Controlled Where? | What Does It Decide? |
| --- | --- | --- |
| Servlet mapping | Servlet container | Whether request goes to MVC or Spring-WS |
| `EndpointMapping` order | Spring-WS dispatcher / mappings | Which `EndpointInvocationChain` is selected |
| **Interceptor chain order** | List of interceptors registered on the mapping | Order in which request/response/fault callbacks execute |
| Security filter chain order | Spring Security/Servlet filters | Blocks HTTP requests before the servlet |
| `ClientInterceptor` order | `WebServiceTemplate` client configuration | Client-side interception, not server-side |

`@Order` on a Spring interceptor bean **should not be relied on as proof** that every `WsConfigurer.addInterceptors` list will sort itself automatically. To be safe, add interceptors to the list in explicit order and verify at runtime.

## 5. When the Second Request Interceptor Stops the Chain

Suppose:

```text
I1 = CorrelationInterceptor
I2 = SecurityInterceptor
I3 = PayloadValidatingInterceptor

I1.handleRequest -> true
I2.handleRequest -> false
```

Logical result:

```mermaid
flowchart TD
    A["I1.handleRequest"] -->|"true"| B["I2.handleRequest"]
    B -->|"true"| C["I3.handleRequest"]
    C -->|"true"| E["@Endpoint"]
    B -->|"false"| D["Stop request chain continuation"]
    D --> F["Response / cleanup per policy & lifecycle"]
    B -->|"throws"| G["Exception path / Fault resolver if applicable"]
    E --> H["Response or Fault"]
```

Conclusions grounded in the callback contract:

- `I3.handleRequest` does not run after `I2.handleRequest` returns `false` in normal execution flow.
- `@Endpoint` is not invoked along that path.
- If the interceptor rejects for security reasons, you must **proactively ensure the proper error is returned to the client** and no business side effects occur.
- Never assume the request was automatically rolled back or that the client received HTTP 403 merely because `false` was returned.

### 5.1. Why Can an Empty `return false` Cause Confusing Errors?

Example:

```java
@Override
public boolean handleRequest(
        MessageContext context, Object endpoint) {
    if (!isAuthenticated(context)) {
        return false; // Creates no Fault/response.
    }
    return true;
}
```

This is an **anti-pattern** if the contract requires the client to receive a structured SOAP error. It halts processing without generating a contract-compliant explanation; actual response state can be confusing or environment-dependent.

A better approach is choosing one of two tested policies:

1. **Deliberately write a SOAP Fault** into the response message, then stop the request chain.
2. **Throw a well-defined business/protocol exception** and ensure an appropriate exception resolver converts it into a contract-compliant Fault (verified on your current Spring-WS version).

If the error is HTTP authentication/TLS detected at the filter/transport layer, return the proper HTTP status at **that layer** instead of trying to craft a SOAP Fault inside an interceptor that will never execute.

### 5.2. Which Interceptors Receive Cleanup on Early Stop?

This requires extra caution. Across different versions/frameworks, `afterCompletion` may run for interceptors whose `handleRequest` completed successfully, or behave differently when an interceptor returns `false`/throws an exception.

Good design:

- Each interceptor only holds resources that it initialized itself.
- If opening a resource before an operation that may fail, provide explicit cleanup within framework-supported bounds.
- For tracing/MDC, use `try/finally` at the appropriate boundary or combine completion callbacks with tested fallback cleanup.
- Record which callbacks actually execute via tests on **your active Spring-WS version** instead of relying purely on mental diagrams.

In this lesson, test examples observe the entire sequence; if code depends on exact completion callback behavior during early termination, verify behavior experimentally rather than assuming generally.

## 6. When a Response Interceptor Returns `false`

Besides `handleRequest`, both `handleResponse` and `handleFault` return booleans. A response interceptor can decide not to continue the response callback chain according to Spring-WS semantics.

Example after a chain already processed the request successfully:

```text
I1, I2, I3 -> @Endpoint -> response
I3.handleResponse -> true
I2.handleResponse -> false
I1.handleResponse -> may not be called per stop semantics
```

**Crucial distinction:** when `handleResponse` returns `false`, the endpoint **has already executed**. You cannot use that return value to "prevent the endpoint from running" or roll back committed business work. To reject requests based on security/XSD, check inside `handleRequest` or earlier.

Similarly, `handleFault` returning `false` pertains to processing **a Fault that already occurred**; it is not equivalent to "request accepted." Controlling Fault emission/modification must respect dispatcher/response-path behavior and the specific contract.

### 6.1. When a Response Has Already Been Partially Written

Do not arbitrarily modify a response after serialization/transport commit has begun. In Spring-WS, response interceptors normally work on `WebServiceMessage` prior to transport transmission, yet XML signature/security and message state require strict ordering. If one interceptor signs a SOAP response and another subsequently edits the signed payload or header, the signature can become invalid.

Therefore, when designing a response chain, enforce a rule such as **validation/transform → security signing → metadata logging**, with the actual reverse callback order verified.

## 7. Writing an Observable `EndpointInterceptor`

The following example uses a `TimelineInterceptor` to record callbacks. In real projects, use a logger/tracing with a correlation ID rather than printing to the console; this code is primarily for learning and testing ordering.

```java
import java.util.List;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class TimelineInterceptor implements EndpointInterceptor {

    private final String name;
    private final List<String> events;
    private final boolean continueRequest;

    public TimelineInterceptor(
            String name,
            List<String> events,
            boolean continueRequest) {
        this.name = name;
        this.events = events;
        this.continueRequest = continueRequest;
    }

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        events.add(name + ".handleRequest");
        return continueRequest;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        events.add(name + ".handleResponse");
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        events.add(name + ".handleFault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        events.add(
            name + ".afterCompletion:" +
            (ex == null ? "none" : ex.getClass().getSimpleName())
        );
    }
}
```

**Limitation:** `List<String>` in this example is suitable only for single-threaded tests or with proper synchronization. If a singleton interceptor in a real server shares a mutable `ArrayList`, concurrent requests will interleave timelines. Use per-request context, a tracer, or a thread-safe recorder keyed by correlation ID for concurrent tests.

### 7.1. Expected Output When All Interceptors Allow Continuation

For three interceptors `A`, `B`, `C` in registration order and an endpoint returning a normal SOAP response:

```text
A.handleRequest
B.handleRequest
C.handleRequest
[endpoint invocation]
C.handleResponse
B.handleResponse
A.handleResponse
[completion callbacks per lifecycle]
```

If the endpoint produces a SOAP Fault:

```text
A.handleRequest
B.handleRequest
C.handleRequest
[endpoint invocation / exception resolver]
C.handleFault
B.handleFault
A.handleFault
[completion callbacks per lifecycle]
```

These timelines illustrate typical request and response/fault ordering. The tests written in section 13 will verify the exact `afterCompletion` order in your specific environment/version.

### 7.2. Result When B Returns `false`

```text
A.handleRequest
B.handleRequest
[stop request chain]

C.handleRequest: does not run
@Endpoint: does not run
```

What cannot be concluded from these two lines alone: whether a SOAP response/Fault was created, which completion callbacks ran, and what final HTTP status was sent. To establish those facts, configure a response policy and run a test.

## 8. Deliberately Stopping a Request with a SOAP Fault

Do not add a mandatory contract check and silently `return false`. For deliberate business/protocol conditions, create an appropriate Fault or use configured and verified exception resolution.

### 8.1. Simple CorrelationId Check Example

The following code demonstrates rejection logic if a correlation value written into `MessageContext` by a **trusted earlier step** is absent. It does not parse XML headers itself, authenticate identity, or replace WS-Security.

```java
import java.util.Locale;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationRequiredInterceptor
        implements EndpointInterceptor {

    public static final String PROPERTY = "orders.correlationId";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {

        Object id = context.getProperty(PROPERTY);
        if (id instanceof String text && !text.isBlank()) {
            return true;
        }

        WebServiceMessage output = context.getResponse();
        if (!(output instanceof SoapMessage soap)) {
            throw new IllegalStateException(
                "Expected SOAP response message"
            );
        }

        SoapFault fault = soap.getSoapBody()
            .addClientOrSenderFault(
                "Missing required correlation ID",
                Locale.forLanguageTag("en-US")
            );

        // Fault detail can be added per published XSD/WSDL.
        // Never return tokens or sensitive data inside faultstring.
        return false;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        // Cleanup if the interceptor genuinely owns resources.
    }
}
```

This demonstrates Spring-WS `SoapBody.addClientOrSenderFault(...)` via Spring-WS's abstract SOAP API. Several characteristics to verify:

- `MessageContext.getResponse()` must create/return a suitable response message in your configuration; your method and message factory determine the actual representation.
- If a SOAP Fault or another response already exists, do not blindly add a second Fault.
- Returning `false` after creating a Fault halts the request chain, yet **does not guarantee Fault callbacks on other interceptors will execute as expected** during early termination. Test the actual outcome.
- `PROPERTY` must be populated by a preceding interceptor with explicit registration order; otherwise this interceptor will reject every request.
- SOAP 1.1 `Client` and SOAP 1.2 `Sender` fault codes carry corresponding semantics in the appropriate API; HTTP status depends on binding and stack.

### 8.2. Why This Differs from Throwing an Exception

```text
Check header
  |
  +-- Valid -> return true -> continue chain
  |
  +-- Invalid
         -> create SOAP Fault in response
         -> return false
         -> stop before endpoint
```

In an alternative design, the interceptor can throw `MissingCorrelationIdException` and configure `SoapFaultMappingExceptionResolver` or a custom resolver to create the Fault. If choosing that approach, test that exceptions thrown at the interceptor stage are actually caught by the resolver; never assume without running tests.

### 8.3. Stopping at an Interceptor After a Response Already Exists

If an interceptor plans to create a SOAP Fault:

1. Check whether a response already exists and what it contains.
2. Never mix a successful response payload with `soap:Fault` in the same Body against SOAP rules.
3. Ensure consistent SOAP version and media type.
4. Verify the response serializes properly over the transport.
5. Avoid creating two Faults for the same request when multiple layers detect the same error.

Do not arbitrarily turn an application validation error into HTTP 401 when the SOAP contract prescribes a `Sender`/`Client` Fault with error details, nor bypass HTTP/TLS security gates.

## 9. Configuring the Interceptor Chain in Spring-WS

In Spring-WS applications using annotation-driven setup, add interceptors via `WsConfigurer.addInterceptors(...)`. Register interceptors as Spring beans in the appropriate place, then **add them to the list in the desired order**. Having a `PayloadValidatingInterceptor` bean does not automatically attach it to every endpoint mapping: configure the corresponding chain.

### 9.1. Proper Configuration Example with Constructor Injection

Given three interceptor beans **already registered** by the application, pure ordering configuration can be written as:

```java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class OrderedSoapInterceptors implements WsConfigurer {

    private final CorrelationHeaderInterceptor correlation;
    private final OrderSecurityInterceptor security;
    private final PayloadValidatingInterceptor validation;

    public OrderedSoapInterceptors(
            CorrelationHeaderInterceptor correlation,
            OrderSecurityInterceptor security,
            PayloadValidatingInterceptor validation) {
        this.correlation = correlation;
        this.security = security;
        this.validation = validation;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> chain) {
        chain.add(correlation);
        chain.add(security);
        chain.add(validation);
    }
}
```

This snippet illustrates registration; `CorrelationHeaderInterceptor` and `OrderSecurityInterceptor` are application classes that must be defined. `PayloadValidatingInterceptor` requires a bean properly configured with an XSD, e.g., `setXsdSchema` and `setValidateRequest`/`setValidateResponse` options.

On Spring-WS versions providing `WsConfigurerAdapter`, you may see code overriding `addInterceptors` in the adapter. For new setups, prefer the current API of your stack. Check the Javadoc of your active version, as packages/classes and bean configuration can change.

### 9.2. Purpose of This Ordering

```text
request:
  Correlation -> Security -> XSD validation -> Endpoint

response/fault:
  XSD validation -> Security -> Correlation
```

Depending on policy, you may want security before expensive schema parsing/validation; or decryption of the SOAP payload before validation; or response signing applied after all transformations. **The "right" order depends on the semantics of each interceptor and what it needs to operate.**

For example, if a security interceptor decrypts payloads, validation may need to run **after decryption on the request side**, whereas on the response side ordering must ensure validation runs before encryption/signing alters the XML. There is no universal interceptor list for every SOAP policy.

### 9.3. Distinguishing Global Registration from Per-Mapping Registration

`WsConfigurer.addInterceptors` is the standard configuration mechanism for Spring-WS annotation-based endpoints. However, when an application creates a **custom EndpointMapping** or splits multiple servlets/application contexts, verify whether the interceptor chain actually applies to all of those mappings.

Never look only at the list in one `@Configuration` class and conclude all SOAP operations are protected. A legacy mapping might follow a separate chain. Inspect runtime `EndpointMapping` beans and write tests covering every path into business logic.

### 9.4. Interceptor Order Affects the Outbound Direction Too

If the request chain is:

```text
Tracing -> WS-Security -> XSD validation -> Endpoint
```

then the response/fault path typically runs in reverse:

```text
Endpoint -> XSD validation -> WS-Security -> Tracing
```

This is useful for:

- Validating the response **before** signing or encrypting it.
- Signing/encrypting the final content the server will actually transmit.
- Recording tracing metadata last after processing in other layers.

However, if a logging interceptor prints the entire SOAP response **after security processing**, it could log tokens/signatures. Safe logging must avoid printing raw XML containing sensitive data regardless of callback order.

## 10. Illustration on the `GetOrder` SOAP Contract

A concrete example helps distinguish validation interceptors from JAXB errors and business errors. Suppose the contract has an XSD for the `GetOrder` operation:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{3,10}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="GetOrderRequestType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="GetOrderResponseType">
        <xs:sequence>
            <xs:element name="orderId" type="tns:OrderIdType"/>
            <xs:element name="status" type="xs:string"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="GetOrderRequest"
                type="tns:GetOrderRequestType"/>
    <xs:element name="GetOrderResponse"
                type="tns:GetOrderResponseType"/>
</xs:schema>
```

The payload root element must match:

```text
{urn:example:orders:v1}GetOrderRequest
```

Valid SOAP 1.1 request:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

If the client sends `<ord:orderId>abc</ord:orderId>`, `orderId` **does not match** the pattern `ORD-[0-9]{3,10}`. A `PayloadValidatingInterceptor` configured with the schema on the request phase can reject it **before `@Endpoint` is invoked**.

### 10.1. XSD Validation and JAXB Unmarshalling Are Two Separate Steps

| Step | Question | Example Failure |
| --- | --- | --- |
| Endpoint mapping | Does payload QName select a method? | Root namespace v2 when only v1 is registered |
| Request interceptor validation | Is XML content valid per XSD? | `orderId=abc` violates pattern |
| Endpoint adapter/JAXB | Can XML bind to Java parameter types? | Root lacks binding, unparseable data type |
| Business validation | Does order exist and is caller authorized? | `ORD-100` is XSD-valid but belongs to another tenant |
| Response interceptor validation | Is response valid per XSD? | Server returns `status` before `orderId` when XSD requires the opposite sequence |

**There is no rule that JAXB automatically replaces full XSD validation.** When enforcing `minOccurs`, `xs:sequence`, restrictions/patterns, or enumerations, configure appropriate schema validation.

### 10.2. `PayloadValidatingInterceptor` Can Validate Requests and Responses

XML schema and interceptor bean configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class OrdersValidationConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
            new ClassPathResource("xsd/orders.xsd")
        );
    }

    @Bean
    public PayloadValidatingInterceptor validation(
            XsdSchema ordersSchema) {

        PayloadValidatingInterceptor interceptor =
            new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
```

This snippet creates the beans; **it does not by itself prove the interceptor was placed into the right chain**. Combine it with `WsConfigurer` or mapping configuration and test as in section 9.

When response validation is enabled, a response error happens **after the business method has already run**. Do not confuse this with input validation: response validation helps detect server contract violations, but it **cannot automatically reverse** committed side effects.

### 10.3. Normal SOAP Response

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-100</ord:orderId>
            <ord:status>CREATED</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

`handleResponse` executes in the normal-response branch when the dispatcher invokes response callbacks. With this example schema, if the response puts `status` before `orderId`, an `xs:sequence` error can be caught by validation.

### 10.4. SOAP Fault Is a Separate Branch

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid order ID</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

Faults follow SOAP rules and the `handleFault` callback when that branch executes. **Do not apply the `GetOrderResponse` XSD directly to `soap:Fault`**: the Fault element belongs to the SOAP namespace and has its own structure; to validate fault details, define an appropriate schema/policy.

## 11. Placing Tracing, Security, and Validation at the Right Boundaries

### 11.1. No Single Order Fits Every System

For a standard SOAP request:

```text
HTTP/TLS auth (filter/proxy)
    |
    v
SOAP parsing
    |
    v
EndpointMapping
    |
    v
Tracing -> Security -> SchemaValidation -> Endpoint
```

This is only **one reference strategy**. Cases requiring adjustments:

- If the SOAP Body is encrypted with WS-Security, the server may need to decrypt before the XSD validator inspects business XML.
- If security policy mandates validating headers before any expensive operation, security should run early.
- If a signature protects part of the Body, signature verification must evaluate the signed structure; modifying XML before verification can cause security errors.
- If responses must be signed, all payload transformations must finish before signing.
- If a response interceptor logs metadata, it must avoid leaking security headers or sensitive data.

Setting explicit callback order and testing request/response/fault paths gives an evidence-backed ordering decision.

### 11.2. WS-Security Interceptor Is Not an HTTP Filter

`Wss4jSecurityInterceptor` (in supporting Spring-WS versions/stacks) processes SOAP message security rules such as signatures, tokens, timestamps, and encryption using WSS4J configuration.

HTTP authentication/TLS can reject requests **before the servlet**; `EndpointInterceptor` only gets a chance to run if the request passes that layer and is mapped by the dispatcher. Therefore:

- Do not use a SOAP interceptor to fix TLS handshake errors.
- Do not treat the mere presence of `wsse:Security` as proof that tokens were authenticated.
- Do not hand-roll signature verification by looking up `Signature` by local name.
- Verify that the security interceptor is registered **on every EndpointMapping path leading to business operations**.

### 11.3. Interceptor Rejection Does Not Automatically Produce 403

An HTTP `403` may come from a Spring Security filter/CSRF at the HTTP layer, occurring before Spring-WS. Conversely, a SOAP validation error may become a `soap:Fault` with Fault code `Client` (SOAP 1.1) or `Sender` (SOAP 1.2) depending on policy.

Each error type has a distinct origin and response format. When diagnosing, check **HTTP status, Content-Type, SOAP Envelope/Fault, and the first log layer reporting an error** rather than lumping every 403/500 into an "interceptor exception."

### 11.4. Interceptors and Business Authorization

An interceptor can verify that a token is valid, yet that is not enough to decide whether the caller is allowed to modify order `ORD-100`. Authorization should bind to **identity, action, and specific resource**; it can live in the business service or a separate post-authentication policy layer.

If an endpoint supports side-effecting operations such as `CancelOrder` or `PayOrder`, ensure validation/security rejects invalid requests **before writing data**. A response interceptor detecting a problem afterward cannot undo a committed transaction.

## 12. Callback Order and Business Logic with Side Effects

Suppose `CancelOrder` updates order state:

```mermaid
flowchart TD
    A["SOAP CancelOrderRequest"] --> V["Interceptor: validation/security"]
    V -->|"reject"| F["Fault; endpoint DOES NOT run"]
    V -->|"accept"| E["Endpoint"]
    E --> TX["OrderService.cancelOrder: transaction"]
    TX --> R["Response or exception"]
    R --> RI["Response/Fault interceptors"]
```

There are at least three questions to examine:

1. **Request stopped before business logic?** No side effects; this is the proper point to reject invalid payloads or unauthorized callers.
2. **Business method throws an exception?** Whether the transaction rolls back depends on transaction boundaries and the transaction manager, not automatically on an interceptor.
3. **Response fails after transaction commit?** The client may receive a Fault/timeout even though the transaction occurred; unconditional retries risk duplicating actions.

Therefore, for side-effecting operations, design idempotency keys, transaction IDs, and status lookup capabilities. **Never** treat `return false` in a response interceptor as a rollback mechanism.

### 12.1. Stopping Processing Does Not Cancel Message Delivery

Spring-WS can run over HTTP/HTTPS or other supported transports. Stopping the interceptor chain is a **message dispatch/invocation** decision, not a universal control over retries, redelivery, acknowledgments, or transactions across all transports.

With JMS/brokers if integrated, ack/redelivery belongs to separate transport and transaction configurations. With HTTP, socket drops can prevent the client from receiving a response even though the server already executed business logic.

### 12.2. Interceptors Are Not a "Global Catch-All"

The following failures can happen **before EndpointInterceptor**:

| Layer | Example Failure | Is EndpointInterceptor Guaranteed to Run? |
| --- | --- | --- |
| TLS/HTTPS | Untrusted certificate chain, mTLS failure | No |
| Proxy/gateway | Wrong route, HTTP 413, rate limit | No |
| Servlet filter | HTTP authentication/CSRF rejection | Usually no |
| SOAP message factory | Non-well-formed XML, wrong Envelope version | Not guaranteed |
| Endpoint mapping | `@PayloadRoot` QName not found | Not guaranteed |
| Endpoint interceptor | Payload/WS-Security rejected | Yes if request entered this chain |
| Endpoint adapter | JAXB unmarshalling error | Request interceptors may have run |
| Business method | Order not found, exception | Interceptors passed request phase |

For end-to-end observability, tracing/logging is needed across **transport/filter, SOAP dispatcher, and business layers**; logging solely inside an `EndpointInterceptor` is insufficient.

## 13. Building Tests to Measure Order Instead of Guessing

### 13.1. Why Ordering Tests Must Separate Scenarios

A happy-path test only proves all `handleRequest` methods allowed continuation and the endpoint returned a response; it does not verify:

- When the second interceptor returns `false`, do the third interceptor and endpoint genuinely skip execution?
- When an interceptor throws an exception, does the response contain a SOAP Fault with the right code?
- When the endpoint returns a Fault, is `handleFault` called instead of `handleResponse`?
- When a response callback returns `false`, are earlier callbacks skipped?
- Under which cases is `afterCompletion` invoked on your active version?

The test suite should cover **at least** these branches, especially if interceptors enforce security logic.

### 13.2. Using a Per-Request Recording Interceptor

A test can use `TimelineInterceptor` from section 7, with a test-scoped `List<String> events` and three registered interceptors:

```java
List<String> events = new ArrayList<>();

EndpointInterceptor first =
    new TimelineInterceptor("A", events, true);
EndpointInterceptor second =
    new TimelineInterceptor("B", events, false);
EndpointInterceptor third =
    new TimelineInterceptor("C", events, true);

// Register first, second, third in exact order on the
// EndpointMapping used by MockWebServiceClient.
```

This is a **test setup snippet**, not a standalone runnable Java class. Combine it with `MockWebServiceClient` or an HTTP integration test to route requests through the real dispatcher.

After sending the request, a core assertion:

```java
assertEquals(
    List.of("A.handleRequest", "B.handleRequest"),
    events.stream()
        .filter(e -> e.endsWith(".handleRequest"))
        .toList()
);

assertFalse(events.contains("C.handleRequest"));
```

This test intentionally compares only request callbacks. Completion/response/fault events should also be recorded, asserting actual framework behavior rather than an unverified expected sequence. If interceptor B is meant to create a SOAP Fault, add that behavior to the test fixture and assert the concrete SOAP response/Fault.

### 13.3. Testing That the Endpoint Does Not Execute When Stopped

For `CancelOrder`, a more critical requirement than timeline order:

```text
Given:
  Correlation interceptor returns true
  Security interceptor rejects

When:
  Client sends CancelOrderRequest

Then:
  Security check is invoked once
  Validation interceptor after security is not invoked
  OrderService.cancelOrder(...) is invoked 0 times
  Response/Fault conforms to service contract
```

In a test using Mockito or a fake service, verify "not invoked" with an appropriate spy/mock:

```java
verify(orderService, never()).cancelOrder(anyString());
```

This code is an illustrative assertion snippet; how mock beans are registered depends on your Spring Boot/test version. Verifying **zero side effects** is essential when interceptors enforce authorization.

### 13.4. SOAP Message-Level Tests

Spring-WS provides `MockWebServiceClient` to dispatch requests through the endpoint dispatch infrastructure without necessarily opening a real HTTP socket.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class GetOrderInterceptorTest {

    @Autowired
    ApplicationContext context;

    @Test
    void validRequestProducesExpectedPayload() {
        MockWebServiceClient client =
            MockWebServiceClient.createClient(context);

        StringSource request = new StringSource("""
            <GetOrderRequest xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
            </GetOrderRequest>
            """);

        StringSource expected = new StringSource("""
            <GetOrderResponse xmlns="urn:example:orders:v1">
                <orderId>ORD-100</orderId>
                <status>CREATED</status>
            </GetOrderResponse>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(payload(expected));
    }
}
```

This example is only a **test skeleton**: it requires a Spring test context, `spring-ws-test`, endpoint mapping, JAXB/endpoint adapter, a business bean returning deterministic data, and the appropriate interceptor chain. Java text blocks require a supporting Java version.

If the actual chain requires a `CorrelationId` SOAP Header or WS-Security, sending only `withPayload` will **not suffice** and may be rejected. In that case, send a full SOAP Envelope using your Spring-WS version's supported request creator or build a `SoapMessage` with contract-compliant headers.

### 13.5. Testing Faults Differently from Normal Responses

Do not just change `orderId` to an invalid format and expect a fixed HTTP status. Verify:

1. Does the request have the right root QName and SOAP version before validation?
2. Does the validation interceptor run and reject the request?
3. Is the endpoint/service **not** invoked?
4. Does the response contain a SOAP Fault matching the policy's version, code/reason/detail?
5. How are `handleFault`/`handleResponse` invoked along that branch?
6. Are exception details or sensitive data leaked in the Fault?

For instance, if an interceptor adds a Fault itself and returns `false`, the callback branch may differ from when an endpoint throws an exception and a resolver creates the Fault. Test those two scenarios **separately**.

## 14. Callback Matrix and Expected Behavior

The table below helps design per-branch tests. "May" means the callback depends on implementation/lifecycle; **it does not substitute for running tests on your actual Spring-WS version**.

| Scenario | Request Callbacks | Does Endpoint Run? | Response/Fault Path | Completion |
| --- | --- | --- | --- | --- |
| All return `true`, endpoint returns response | In registration order | Yes | `handleResponse` typically in reverse | Eligible interceptors per lifecycle |
| All return `true`, endpoint creates Fault | In registration order | Yes | `handleFault` typically in reverse | Eligible interceptors |
| Middle interceptor returns `false` | Stops at that interceptor | **No** | Depends on how Fault/response was created and dispatcher | Verify per version/branch |
| Middle interceptor throws exception | Stops due to exception | **No**, if exception occurs before adapter | Resolver/Fault or transport error, per config | Verify per branch |
| Endpoint adapter/JAXB throws exception | Request interceptors may have run | Method usually not entered | Exception/Fault if handled by resolver | Verify per branch |
| Business method throws exception | Request interceptors passed | Yes | SOAP Fault if matching resolver exists | Eligible callbacks |
| `handleResponse` returns `false` | Request/endpoint already ran | **Already ran** | Remaining response callbacks may be stopped | Per lifecycle |
| `handleFault` returns `false` | Depends on Fault source | May or may not have | Remaining fault callbacks may be stopped | Per lifecycle |
| No endpoint mapping found | Never enters endpoint chain | No | Not guaranteed to have SOAP Fault | Endpoint interceptors not guaranteed |
| HTTP/TLS/Filter rejects | Never enters Spring-WS chain | No | HTTP/transport error | Endpoint interceptors do not run |

Specifically:

**Returning `false` from `handleRequest` does not roll back an earlier business operation**, since this callback sits prior to invocation. If a business operation already ran, errors belong to the response/fault phase, or a prior interceptor caused an unwanted side effect. Interceptors should therefore avoid unnecessary business side effects and keep logic retry/cleanup friendly.

### 14.1. Mandatory Test Suite for Stop Semantics

Create a test fixture with three interceptors `A`, `B`, `C` and an event-recording endpoint. Run at minimum:

```text
Test T1:
  A.request=true
  B.request=true
  C.request=true
  Endpoint returns response
  -> assert request order A, B, C
  -> assert response order per framework

Test T2:
  A.request=true
  B.request=false
  C.request not called
  Endpoint not called
  -> assert Fault/response policy
  -> log full afterCompletion to verify

Test T3:
  A.request=true
  B.request throws exception
  C.request not called
  Endpoint not called
  -> assert exception resolver/Fault or error policy

Test T4:
  All request callbacks true
  Endpoint throws exception converted to Fault by resolver
  -> assert Fault code/detail
  -> verify handleFault/handleResponse

Test T5:
  All request callbacks true
  Endpoint returns normal response
  B.handleResponse=false
  -> assert response callback order and output
```

Such a test suite is far more valuable than merely confirming "Spring-WS runs interceptors."

## 15. Sending Real SOAP Requests to Observe the Chain

Suppose the server runs at `http://localhost:8080/ws` and the WSDL publishes `GetOrder`. Save as `get-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send SOAP 1.1:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @get-order.xml
```

The command uses Bash syntax and illustrative endpoint/action values; real clients must take SOAPAction, URL, and SOAP version from the **published WSDL**. On Windows PowerShell, use `curl.exe` with appropriate quoting and line continuation.

Expected flow when valid:

```text
HTTP request
  -> SOAP message factory
  -> EndpointMapping
  -> Correlation.handleRequest
  -> Security.handleRequest
  -> Validation.handleRequest
  -> OrdersEndpoint
  -> Validation.handleResponse
  -> Security.handleResponse
  -> Correlation.handleResponse
  -> transport writes SOAP response
```

If security/correlation interceptors are not registered as in the example, their callbacks naturally will not appear. The goal of testing is to measure the **chain actually configured**.

### 15.1. Sending an XSD Pattern-Invalid Request

Save `invalid-order.xml`:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>INVALID</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Send:

```bash
curl -i -X POST "http://localhost:8080/ws" \
  -H "Content-Type: text/xml; charset=utf-8" \
  -H 'SOAPAction: "urn:example:orders:v1:GetOrder"' \
  --data-binary @invalid-order.xml
```

If `PayloadValidatingInterceptor` is configured with the XSD and `setValidateRequest(true)`, this request must be rejected per validation behavior/policy before entering the business method. Verify **`OrdersEndpoint` is not invoked** and the response contains an appropriate error. Do not assume every version/configuration returns the exact same HTTP status or Fault string.

### 15.2. Sending a Request with the Wrong Namespace

If the root element is:

```xml
<GetOrderRequest>
    <orderId>ORD-100</orderId>
</GetOrderRequest>
```

its root namespace is empty and does not match `{urn:example:orders:v1}GetOrderRequest`. With `@PayloadRoot` mapping, the request may **fail to locate an endpoint**, meaning the interceptor chain bound to that endpoint is **never established**.

Do not conclude "the validation interceptor failed to block the XML" if the request never reached the endpoint mapping.

### 15.3. Security Rejecting Before Validation

When `Security` is configured before `PayloadValidation`:

```text
Correlation.handleRequest -> true
Security.handleRequest    -> reject
PayloadValidation.handleRequest -> does not run
OrdersEndpoint -> does not run
```

This is intentional when security must reject early. However, the client response must follow policy: a guarded SOAP Fault or an HTTP authentication error depending on where the failure was detected.

If you check only XSD validation logs and find nothing, you cannot assume the request vanished; an earlier layer may have rejected it.

## 16. Critical Misconceptions

| Misconception | Why It Is Wrong | Correct Mindset |
| --- | --- | --- |
| `return false` automatically returns HTTP 403 | The boolean controls chain continuation, not HTTP response codes | Explicitly create response/Fault or use clear HTTP/security policies |
| Every interceptor always receives `afterCompletion` | Requests may miss the chain or stop/fail early | Test exact version lifecycle and manage resources tightly |
| `handleResponse` always runs even on SOAP Faults | Normal responses and Faults use separate callbacks | Implement/test both `handleResponse` and `handleFault` |
| `handleFault` only runs when endpoints throw exceptions | Faults can also arise from validation/security/other logic | Observe the actual Fault branch and creation point |
| `handleResponse(false)` prevents business execution | It executes after invocation | Validate requests before the endpoint to reject |
| `EndpointInterceptor` runs before HTTP auth/TLS | HTTP filters/proxies and TLS sit ahead of servlet/message dispatch | Distinguish transport security from SOAP message security |
| Attaching an interceptor to one mapping protects everything | Other mappings may use separate chains | Verify coverage across all routing paths |
| Having an XSD automatically validates requests | Validation must be explicitly configured | Use `PayloadValidatingInterceptor` and test it |
| JAXB always enforces full schema rules | JAXB binding does not enforce every XSD constraint | Enable schema validation explicitly when needed |
| Placing `@Order` on a bean is enough | List order may be determined by configuration | Configure explicitly and test callback order |
| A response validation error rolls back the transaction | Business logic may have committed prior to response phase | Design transactions/idempotency independently |
| Every HTTP 500 is a SOAP Fault | Proxies/servlets may return HTML/JSON error pages | Inspect Content-Type and SOAP Body |
| `ClientInterceptor` and `EndpointInterceptor` sit in the same place | One is client-side, the other server-side | Debug from caller and receiver sides separately |
| Fault resolvers handle every XML parse error | Parse errors can occur before endpoint mapping/resolvers | Handle errors per transport/parser/dispatcher layer |
| SOAP signatures stay valid after any response edit | Altering signed regions invalidates signatures | Finish transformations before signing; run interoperability tests |

### 16.1. Diagnosing by the First Missing Event

Example log:

```text
requestId=req-42 I1.handleRequest
requestId=req-42 I2.handleRequest
requestId=req-42 SOAP_FAULT=SECURITY_REJECTED
```

`I3.handleRequest` and endpoint logs are missing. If security rejected at `I2`, this may be completely expected. To distinguish `false` stops from exceptions, also log outcome/exception type and Fault response.

If even `I1.handleRequest` is missing, inspect transport/servlet/message factory/endpoint mapping first. Reordering interceptors will not help a request that already failed with HTTP 404 or a TLS handshake error.

### 16.2. Logging Must Be Request-Scoped and Avoid Data Leakage

An interceptor chain concurrently processes many requests. Best practices:

- Generate valid correlation IDs bounded in length/characters to prevent log injection.
- Propagate IDs across servlet/WS/domain logs and clear MDC when the request finishes.
- Log metadata such as request QName, endpoint mapping, status, and elapsed time.
- Never log raw SOAP Envelopes containing tokens, `wsse:Security`, signatures, sensitive payloads, or private keys.
- Never use a shared static mutable list to evaluate concurrent request ordering without distinguishing correlation IDs.

## 17. Practice Exercises with Answers

### Exercise 1. Find the Request Callback Order

Registered chain:

```text
Tracing -> Security -> Validation
```

All three `handleRequest` methods return `true`. The endpoint is invoked.

**Answer:** The request callback order is `Tracing.handleRequest`, `Security.handleRequest`, `Validation.handleRequest`, followed by the endpoint adapter and `@Endpoint`.

### Exercise 2. Which Direction Does the Response Travel?

With the chain above and the endpoint returning a valid SOAP response, determine the typical response callback order.

**Answer:** `Validation.handleResponse` → `Security.handleResponse` → `Tracing.handleResponse`. Completion callbacks follow their own lifecycle rules, so test them when designing cleanup.

### Exercise 3. Second Interceptor Returns `false`

`Tracing.handleRequest` returns `true`, `Security.handleRequest` returns `false`.

**Answer:** The downstream Validation interceptor and `@Endpoint` do not execute along the normal path. `return false` does not determine the SOAP Fault/HTTP status on its own; apply an explicit response policy and test it.

### Exercise 4. Is Rejecting with an Exception the Same as `return false`?

`Security.handleRequest` throws `InvalidSignatureException`.

**Answer:** That follows the exception branch. The dispatcher/exception resolver/transport handles it per configuration, which is not identical to an interceptor creating a Fault and returning `false`. Test concrete SOAP Fault and cleanup behavior.

### Exercise 5. A SOAP Fault Instead of a Response

The endpoint throws `OrderNotFoundException` and a resolver creates a SOAP Fault.

**Answer:** The eligible Fault branch invokes `handleFault` in reverse order; do not assume `handleResponse` is the only outbound path. For logging/tracing, handle/count both normal responses and Faults.

### Exercise 6. Can `handleResponse(false)` Prevent Payment?

`PayOrder` committed to the database, and afterward a response interceptor returns `false` upon detecting a bad header.

**Answer:** No. The callback ran after business execution; returning `false` does not roll back a committed transaction. Validate requests/security prior to side effects and design appropriate idempotency and transaction policies.

### Exercise 7. Why Did the Interceptor Miss a Request with the Wrong QName?

`@PayloadRoot` expects `{urn:example:orders:v1}GetOrderRequest`, but the Body root is `{}GetOrderRequest`.

**Answer:** Endpoint mapping could not match a method, so the endpoint's interceptor chain was never selected. Check payload QName, namespace, mapping, and message factory before modifying interceptors.

### Exercise 8. Does a Validator Run Automatically When an XSD Exists?

An application publishes `orders.xsd` without registering a validation interceptor.

**Answer:** No. Publishing XSD/WSDL does not automatically enable full validation. Configure `PayloadValidatingInterceptor`/schema validation properly and write tests.

### Exercise 9. Why Must Security Cover Every EndpointMapping?

An application has a `PayloadRootMapping` with a security interceptor and a legacy `SoapActionMapping` without security.

**Answer:** Requests can reach the legacy endpoint via the second mapping and bypass security. Control mapping order and enforce mandatory security/validation on **every routing path into business logic**, or remove insecure routes.

### Exercise 10. Does `afterCompletion` Always Report Success When `ex == null`?

**Answer:** No. A handled SOAP Fault or an early-stopped request may complete without populating the exception parameter as expected. Never use `ex == null` alone to compute business success rates.

### Exercise 11. Is `@Order(0)` on an Interceptor Bean Enough?

**Answer:** You cannot assume that. With `WsConfigurer.addInterceptors`, check the actual list of added interceptors, their order, and the mappings they apply to. Configure explicitly and test callback order.

### Exercise 12. Only the First Layer Shows Logs

A client gets HTTP 403 with only an access log entry and zero `EndpointInterceptor` logs.

**Answer:** The request may have been rejected by Spring Security/CSRF or a proxy before reaching `MessageDispatcherServlet`. Inspect filters/transport first rather than blaming `handleRequest(false)` when interceptors never ran.

### Exercise 13. XSD Error on Response

The endpoint returns `GetOrderResponse` missing `orderId` while validation is enabled for both requests and responses.

**Answer:** The error is caught by the response validator **after** the endpoint has already run. If the business method had side effects, the response error does not automatically roll them back. Fix the schema/response marshalling and place transactions at the right boundary.

### Exercise 14. Signing SOAP Then Modifying the Body

Interceptor A signs the response; interceptor B subsequently modifies the signed payload.

**Answer:** The signature becomes invalid because the signed data changed. Order response processing so all payload updates finish before signing, and run WS-Security interoperability tests. Because request and response order reverse, design for both directions.

### Exercise 15. Ensuring Zero Side Effects

A security interceptor rejects `CancelOrderRequest`.

**Answer:** The test must verify that `OrderService.cancelOrder(...)` was **not invoked**, rather than only asserting HTTP status or Fault text. This check is vital for state-changing operations.

### Exercise 16. Distinguishing Client and Server Interceptors

An application uses `WebServiceTemplate` to call a partner and `ClientInterceptor.handleRequest` logs appear, yet the partner reports never receiving the SOAP request.

**Answer:** Client interceptors run **before or during outbound transmission** on the client side; they do not prove the server received the message. Inspect the HTTP message sender, network/TLS, proxies, and server-side logs.

## 18. Implementation and Verification Checklist

| Item | Verification Question |
| --- | --- |
| Ownership | Is the interceptor Spring-WS server-side or client-side? Was it confused with an MVC filter/interceptor? |
| Mapping | Did `EndpointMapping` resolve an endpoint? Does the chain include the right interceptors? |
| Order | Is `addInterceptors` order explicit and verified at runtime? |
| Request stop | Does `handleRequest(false)` actually block the endpoint? Is a contract-compliant response/Fault produced? |
| Exceptions | Do interceptor exceptions have proper resolvers/policies? |
| Response | Does `handleResponse` observe/modify normal responses properly? |
| Fault | Is `handleFault` handled and tested on Faults? |
| Completion | Does `afterCompletion` cleanly finalize requests within its callback scope? |
| XSD | Are request/response schemas validated in the right order? |
| WS-Security | Are tokens/signatures/trust/replay checked before business logic on all mapping paths? |
| XML security | Does the parser block external entities and bound resource usage? |
| TLS/HTTP | Are filter/transport errors distinguished from Spring-WS interceptor errors? |
| Transactions | Are rejected requests guaranteed to leave no side effects? Are retries/idempotency clear? |
| Observability | Are correlation ID, duration, and result/Fault logged safely, with MDC properly cleared? |
| Concurrency | Are singleton interceptors free of mutable per-request state that could leak across threads? |
| Regression | Are callback order, `false`, exceptions, Faults, missing mappings, and HTTP integration tested? |

## 19. Summary

Remember **ordering and stop points** in Spring-WS:

- `EndpointInterceptor` runs **after endpoint mapping**, before the adapter invokes the endpoint in the normal flow.
- `handleRequest` generally executes in **registration order**; `return true` permits continuation.
- `handleRequest(false)` **halts downstream processing**, preventing the endpoint from executing on that path, yet **does not automatically produce a SOAP Fault or specific HTTP status**.
- Throwing an exception takes a different branch from returning `false`; Faults must be handled by configured and verified policies/resolvers/responses.
- For responses or SOAP Faults, callbacks usually run in **reverse order** relative to requests; test concrete branches and do not assume every completion callback always runs.
- `handleResponse(false)` **cannot** undo already-executed business work; data/authentication rejection must occur prior to side effects.
- XSD validation, WS-Security, and observability must be registered **in the proper order across every EndpointMapping**, not merely declared as Spring beans.
- HTTP/TLS/filter errors can happen prior to Spring-WS; a single interceptor cannot replace end-to-end tracing/error handling.

A concise mental model:

```text
Transport -> MessageDispatcher -> EndpointMapping
    -> I1.handleRequest
    -> I2.handleRequest
         true  -> I3.handleRequest -> EndpointAdapter -> @Endpoint
         false -> STOP (response/fault determined by policy)
         throws -> exception handling
    -> response/fault callbacks on eligible interceptors
    -> completion/cleanup
    -> transport writes SOAP response
```

In enterprise integrations, the question is never just "did the interceptor run?"—it is: **where did it run, did it block business logic when required, what error did the client receive, and are all routing paths covered?**

### References

- [Spring Web Services — Reference Documentation](https://docs.spring.io/spring-ws/docs/current/reference/html/).
- [Spring Web Services — API Documentation](https://docs.spring.io/spring-ws/docs/current/api/).
- [Spring Framework — Ordering](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html).
- [W3C — Web Services Description Language (WSDL) 1.1](https://www.w3.org/TR/2001/NOTE-wsdl-20010315).
- [W3C — XML Schema Part 1: Structures](https://www.w3.org/TR/xmlschema-1/).
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/).
- [W3C — SOAP 1.2 Part 1: Messaging Framework](https://www.w3.org/TR/soap12-part1/).
- [OASIS — Web Services Security](https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=wss).
