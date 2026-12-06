# EndpointInterceptor and Its Position Before and After Endpoint Invocation

## Learning Objectives

In the **Interceptors** chapter of the **SPRING_WEB_SERVICES** module, this lesson examines `EndpointInterceptor` — the mechanism for inserting shared processing into the path of a SOAP request in Spring Web Services (Spring-WS).

The scope of study is tied to **contract-first SOAP**: XSD defines the payload, WSDL describes operations/bindings, JAXB maps XML to Java, `@Endpoint` executes business logic, and interceptors support schema validation, message security, tracing, and pre/post-endpoint policies.

After completing this lesson, you will be able to:

1. Explain the position of `EndpointInterceptor` relative to `MessageDispatcher`, `EndpointMapping`, `EndpointInvocationChain`, `EndpointAdapter`, and `EndpointExceptionResolver`.
2. Correctly implement the four callbacks `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`, and know the conditions under which each callback is executed.
3. Predict the execution order with multiple interceptors: **forward for requests**, **reverse for responses/faults and completion** within eligible chains.
4. Distinguish between the `true`/`false` return values of callbacks; understand why returning `false` does not automatically create a SOAP Fault.
5. Assign responsibilities properly: schema validation, WS-Security, and correlation/tracing in interceptors; business logic in services; Fault mapping in exception resolvers.
6. Register interceptors via `@EnableWs` and `WsConfigurer.addInterceptors`, and recognize selective interceptors by QName/SOAPAction.
7. Build a timing interceptor without holding mutable request state in a singleton and without logging sensitive data.
8. Write unit tests for interceptors and test through `MockWebServiceClient`; understand the limitations of tests without real HTTP/TLS.
9. Analyze early termination, exceptions, SOAP Faults, unmapped endpoints, malformed XML requests, and missing security policies.
10. Design maintainable interceptor chains with safe error handling that comply with SOAP/WSDL contracts for enterprise partners.

## 1. What Problem Does EndpointInterceptor Solve?

Suppose an order lookup service has multiple operations: `GetOrder`, `SubmitOrder`, and `CancelOrder`. Every call needs several common steps:

- Validating whether the payload matches the XSD.
- Verifying `wsse:Security`, signatures, timestamps, or certificates when required by the contract.
- Generating a correlation ID to link logs across components.
- Measuring processing time and counting SOAP Faults.
- Applying agreed-upon header/protocol checks.
- Recording an audit trail at a permitted level without exposing business data.

If you copy those steps into every `@Endpoint` method, code becomes duplicated, new operations are easily missed, and consistent testing becomes difficult.

**`EndpointInterceptor` allows you to separate cross-cutting concerns from endpoints**. It is invoked by the Spring-WS infrastructure as part of the `EndpointInvocationChain` after the mapping has selected an endpoint. This is a **server-side** concept, distinct from `ClientInterceptor`, which is used when a `WebServiceTemplate` calls another SOAP service.

### 1.1. Key Distinctions

| Component | Responsible Question | Example |
| --- | --- | --- |
| `EndpointMapping` | "Which endpoint does the request belong to?" | QName `{urn:example:orders:v1}GetOrderRequest` → method `getOrder`. |
| `EndpointInvocationChain` | "Which interceptors accompany which endpoint?" | Endpoint together with registered [tracing, schema validation, security]. |
| **`EndpointInterceptor`** | "What needs to be done before/after the endpoint?" | XSD validation, WS-Security, metrics, request ID. |
| `EndpointAdapter` | "How to invoke the selected endpoint?" | Read JAXB request, invoke method, write response. |
| `@Endpoint` / application service | "What does the use case do?" | Look up order, check permissions on the resource. |
| `EndpointExceptionResolver` | "Which exception maps to which SOAP Fault?" | `OrderNotFoundException` → Fault detail conforming to WSDL. |
| HTTP filter/gateway | "What needs to be handled before the SOAP dispatcher runs?" | TLS, body size, request path, rate limit/transport policy. |

**An endpoint interceptor is not responsible for routing in place of `EndpointMapping` and does not completely replace authentication/authorization.** It is a useful control point, but it must be attached to the right chain, executed in the right order, and backed by a clear security policy.

## 2. Position of Interceptors in the SOAP Flow

In a Spring-WS application using SOAP/HTTP, a request typically passes through:

```mermaid
flowchart TD
    C["SOAP client"] --> T["HTTP/TLS, proxy, Servlet"]
    T --> S["MessageDispatcherServlet"]
    S --> D["MessageDispatcher / MessageContext"]
    D --> M["EndpointMapping finds endpoint"]
    M -->|Yes| CH["EndpointInvocationChain"]
    M -->|No| U["No endpoint / corresponding error handling"]
    CH --> I1["Interceptor 1: handleRequest"]
    I1 --> I2["Interceptor 2: handleRequest"]
    I2 --> I3["Interceptor 3: handleRequest"]
    I3 --> A["EndpointAdapter.invoke"]
    A --> E["@Endpoint / application service"]
    E -->|Normal response| R["handleResponse 3 → 2 → 1"]
    E -->|SOAP Fault already created| F["handleFault 3 → 2 → 1"]
    E -->|Exception| X["EndpointExceptionResolver or unhandled error"]
    X -->|Creates SOAP Fault| F
    R --> Z["afterCompletion in reverse order"]
    F --> Z
    Z --> O["Transport sends response if eligible"]
```

This diagram illustrates the **conceptual order when an endpoint is mapped and all callbacks continue processing**. The `false` branch, exceptions inside interceptors, empty responses, and errors occurring before `MessageContext` creation follow distinct paths analyzed in subsequent sections.

### 2.1. Mapping Occurs Before Endpoint Interceptors

An `EndpointInterceptor` is only attached to the chain after `EndpointMapping` finds an endpoint. Therefore:

- Endpoint-based interceptors are **not guaranteed** to run on malformed XML that fails to construct a SOAP message.
- Requests with a QName that does not match any mapping may **not pass through** interceptors belonging to an endpoint chain.
- Mandatory authentication on **every** call may require additional enforcement at the TLS/gateway/Servlet filter layer beyond a WS-Security interceptor in Spring-WS.
- If a custom mapping uses `tenantId` or an action header **before** a security interceptor verifies it, that data is still unauthenticated.

An interceptor that verifies signatures **does not prove** all endpoints are protected if it is only registered on one group of routes.

### 2.2. Adapter Only Invokes the Endpoint After Request Interceptors Permit It

For a valid request:

```text
SOAP Body QName → EndpointMapping
                 → handleRequest(...)
                 → handleRequest(...)
                 → ...
                 → EndpointAdapter
                 → @Endpoint
                 → response/fault callbacks
```

If a `handleRequest` returns `false`, the remainder of the request chain and the endpoint **will not continue to be called**. Do not rely on the endpoint to reject data that an interceptor was supposed to handle or block.

## 3. Four Callbacks of EndpointInterceptor

The Spring-WS interface in package `org.springframework.ws.server`:

```java
package org.springframework.ws.server;

import org.springframework.ws.context.MessageContext;

public interface EndpointInterceptor {

    boolean handleRequest(
            MessageContext messageContext,
            Object endpoint) throws Exception;

    boolean handleResponse(
            MessageContext messageContext,
            Object endpoint) throws Exception;

    boolean handleFault(
            MessageContext messageContext,
            Object endpoint) throws Exception;

    void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception ex) throws Exception;
}
```

This is the **API signature reference for learning**, not an instruction to copy this interface into your application code. In a real project, simply import the interface from the Spring-WS library.

| Callback | Timing | Return | Common Tasks |
| --- | --- | --- | --- |
| `handleRequest` | After mapping, **before** `EndpointAdapter.invoke`. | `true` continues; `false` stops the request chain. | Validation, security checks, metadata normalization, starting timing. |
| `handleResponse` | After the endpoint is invoked and a **normal response** exists to process. | `true` continues the response chain; `false` blocks the corresponding response flow. | Metrics, adding permitted SOAP Headers, recording outcome. |
| `handleFault` | When a **SOAP Fault response** is processed in the chain. | `true` continues the fault chain; `false` blocks the corresponding fault flow. | Fault metrics, correlation, safe error observation. |
| `afterCompletion` | End of processing lifecycle after request/response/fault per chain conditions. | `void`. | Resource cleanup/metric finalization, though not a replacement for `finally` for all prior errors. |

### 3.1. The `MessageContext` Parameter

`MessageContext` represents the SOAP exchange within Spring-WS. You can read and store properties:

```java
messageContext.getRequest();
messageContext.hasResponse();
messageContext.getResponse();
messageContext.getProperty("some.request.scoped.key");
messageContext.setProperty("some.request.scoped.key", value);
```

A response does not exist at every point. Therefore, check `hasResponse()` when logic needs to read the response; `handleRequest` usually only has a request.

Do not confuse `MessageContext` with `TransportContext`. If HTTP Servlet details are needed, Spring-WS provides `TransportContextHolder` and the corresponding connection type; however, those are **transport details**, not the XML payload or security principal.

### 3.2. The `endpoint` Parameter

`endpoint` is the object selected by `EndpointMapping`. With annotation-driven mapping, it may be an object representing the endpoint method, not necessarily an instance of the `@Endpoint` class itself. Avoid unconditionally casting it to `OrderEndpoint`.

You can use `endpoint` for operation name metrics or scoping policies, but clearly define how it is identified and avoid logging the entire `toString()` if it contains inappropriate details.

### 3.3. The `ex` Parameter in `afterCompletion`

`afterCompletion(messageContext, endpoint, ex)` may receive an exception when an error occurred during processing. `ex == null` **does not necessarily** mean business success: the application may have produced a SOAP Fault handled by an exception resolver or another callback, leaving no unresolved exception.

To classify outcomes, combine actual Fault/response state with your metrics policy; do not rely solely on `ex != null` as a "SOAP Fault" counter.

## 4. `handleRequest`: Before Endpoint Invocation

This is the most commonly used extension point.

### 4.1. An Example Request

The client sends:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header/>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000042</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

After `PayloadRootAnnotationMethodEndpointMapping` selects the method for QName `{urn:example:orders:v1}GetOrderRequest`, request interceptors can:

- Validate the request XML against the XSD.
- Verify the required WS-Security Header and signature/timestamp.
- Generate a request ID or attach tracing metadata.
- Reject the call according to a shared policy applied to the selected chain.

### 4.2. What Does `true` Mean?

`true` means the interceptor has completed its request processing and **allows the request chain to continue**. It does not prove that:

- The XML was validated, if this interceptor does not perform validation.
- The WS-Security signature is valid, if a security interceptor has not run yet.
- The caller is authorized to access the order or tenant.
- The endpoint will definitely be invoked (a **subsequent** interceptor may stop the chain).

Therefore, do not write tests that only assert `handleRequest() == true` and conclude the request is secure.

### 4.3. What Does `false` Mean?

`false` tells the dispatcher **not to invoke subsequent interceptors and not to invoke the endpoint**. It is a pipeline control signal.

For example, an interceptor designed to reject schema-invalid requests may prepare a SOAP Fault and then return `false`. However:

**Returning `false` alone does not automatically generate a SOAP Fault.** If an interceptor intends for the client to receive a specific response, it must ensure the SOAP response/Fault is created appropriately according to Spring-WS and the contract. Otherwise, the expected response may not be produced.

### 4.4. Should You Write Custom Code to Intercept Everything?

No, if standard interceptors already exist:

- XSD payload validation → `PayloadValidatingInterceptor`.
- WS-Security token/signature → `Wss4jSecurityInterceptor` when matching your stack/version.
- XML logging → `PayloadLoggingInterceptor` or `SoapEnvelopeLoggingInterceptor` with data-leak prevention policies.
- Transforming XML payloads across schema versions → `PayloadTransformingInterceptor` in suitable scenarios.

Custom interceptors should focus on requirements **not already addressed by standard interceptors**, such as internal correlation IDs, contract-level metrics, or checking an agreed custom protocol header.

## 5. `handleResponse`: After the Endpoint When a Normal Response Exists

When the endpoint completes and produces a non-Fault SOAP response, `handleResponse` is called in **reverse order** of the interceptors that successfully passed through `handleRequest`.

### 5.1. Example

```text
Registered: I1 = tracing, I2 = schema validation, I3 = audit

Request:
  I1.handleRequest
  I2.handleRequest
  I3.handleRequest
  EndpointAdapter → OrderEndpoint

Normal response:
  I3.handleResponse
  I2.handleResponse
  I1.handleResponse

Completion:
  I3.afterCompletion
  I2.afterCompletion
  I1.afterCompletion
```

This is the ideal order when **all three interceptors continue** and the dispatcher processes the response normally along the chain.

### 5.2. Appropriate Tasks in the Response Callback

- Counting successful responses once the status is known.
- Inspecting or enriching response metadata permitted by the contract.
- Validating the response against the schema with a standard interceptor when needed.
- Finishing a trace/span started in `handleRequest`.
- Normalizing certain SOAP Headers such as contract-allowed correlation headers.

Do not arbitrarily modify JAXB-generated business XML payloads defined by the XSD, especially after the message has been signed or before response security signing. The ordering among **mapper → schema validation → WS-Security signing** is an architectural decision that directly affects correctness and security.

### 5.3. Returning `false` from the Response Callback

Unlike `handleRequest`, `handleResponse` operates on the **response path**. According to Spring-WS documentation, returning `false` in `handleResponse` blocks continuation of the response chain; the reference documentation also notes that this can prevent the response from **being sent back to the client**.

Do not use `return false` to mean "the response is invalid, yet still send a normal response." When validation fails, understand the error/transport policy; some standard interceptors block the response rather than automatically turning it into a SOAP Fault.

### 5.4. Do Not Use It for Arbitrary Post-Commit Database Updates

`handleResponse` is not a transaction callback guaranteeing that the client received the message. The HTTP layer can drop the connection **after** the response is created; the interceptor may run before network transmission finishes.

Data writes, idempotency, outbox patterns, and transactions belong in the application service/infrastructure. Never treat `handleResponse` execution as proof that "the partner confirmed receipt."

## 6. `handleFault`: After a SOAP Fault Is Produced

When the pipeline creates a SOAP Fault, participating interceptors can receive `handleFault` in reverse order. A Fault may arise from:

- An invalid request schema where a standard interceptor produces a Fault.
- A business exception mapped by `EndpointExceptionResolver`.
- A SOAP Header/`mustUnderstand` error or protocol processing error at the corresponding layer.
- A WS-Security failure converted into a SOAP Fault by the security stack according to the profile.

### 6.1. SOAP 1.1 Fault

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
    <soapenv:Body>
        <soapenv:Fault>
            <faultcode>soapenv:Client</faultcode>
            <faultstring>Invalid order request</faultstring>
        </soapenv:Fault>
    </soapenv:Body>
</soapenv:Envelope>
```

SOAP 1.2 uses `Code`/`Reason` instead of `faultcode`/`faultstring`. An interceptor recording metrics should verify the **SOAP version** and actual Fault structure when classifying errors.

### 6.2. Faults Do Not Always Pass Through the Callback

If the TLS handshake fails, XML cannot be parsed before the dispatcher creates a `MessageContext`, a gateway rejects with HTTP 413, or a request has no endpoint mapping, endpoint interceptors may **not execute**. Therefore, do not use `handleFault` as the sole metrics source for all system errors.

### 6.3. `handleFault` vs. `EndpointExceptionResolver`

| Requirement | Appropriate Component |
| --- | --- |
| Choosing which business exception maps to which SOAP Fault | `EndpointExceptionResolver` or a dedicated Fault handling mechanism. |
| Generating typed Fault detail per XSD/WSDL | Resolver/Fault mapper with contract tests. |
| Recording a "SOAP Fault generated" metric | `handleFault` of an appropriate interceptor. |
| Attaching a safe correlation header to a Fault | Interceptor while the SOAP message can still be appropriately manipulated. |
| Ensuring Fault responses are signed per the security profile | Configured and tested security interceptor/stack. |
| HTTP errors prior to SOAP message creation | Gateway/Servlet/transport error handling, do not wait for `handleFault`. |

**Do not** place all exception-to-fault mapping inside a tracing interceptor simply because it has a `handleFault` callback.

## 7. `afterCompletion`: Cleanup and End of Processing Lifecycle

`afterCompletion` is called at the end of the processing lifecycle for interceptors **eligible to participate in the chain** under the Spring-WS contract, usually in reverse order of the request. It is suitable for:

- Recording total duration metrics stored in `MessageContext`.
- Closing/finalizing interceptor-owned resources if any exist.
- Completing the tracing context and cleaning up processing-scoped state.
- Safely logging exception conditions without leaking stack traces to the client.

### 7.1. Do Not Treat It as an Absolute `finally`

The API documentation notes that this callback only applies once the interceptor's `handleRequest` has completed under the chain conditions. If an exception occurs **during the initialization part of `handleRequest`** or the request is blocked at an earlier layer, that interceptor may not receive `afterCompletion`.

Therefore:

- If you open resources in `handleRequest` and subsequent steps can throw an exception, clean them up with `try/finally` right inside that logic.
- Do not attach request resources to a singleton field and rely solely on `afterCompletion` to clean them up.
- Do not expect `afterCompletion` for requests failing TLS, XML parsing, or endpoint mapping.
- If using a custom `ThreadLocal`, handle all code paths thoroughly so state does not leak to subsequent requests; prefer **`MessageContext` request-scoped properties**.

### 7.2. Completion Order

With I1, I2, and I3 processing a request together:

```text
I1.handleRequest → I2.handleRequest → I3.handleRequest
→ endpoint / response or fault
→ I3.afterCompletion → I2.afterCompletion → I1.afterCompletion
```

If `I2.handleRequest` returns `false`, the endpoint and I3 do not run. The scope of completion callbacks is bounded by the interceptors that participated; **do not assume** I3 will be invoked or that it can clean up resources it never created.

### 7.3. The Callback Does Not Guarantee the Client Received the Bytes

`afterCompletion` is a server-side processing lifecycle callback, **not a client ACK**, and does not mean the transport finished/succeeded in delivering every SOAP byte. Do not use it to confirm financial transactions, guarantee delivery, or close a business workflow requiring partner acknowledgment.

## 8. Multi-Interceptor Flow and Special Branches

To avoid confusion during code reviews, map out the exact order for each scenario.

### 8.1. Scenario A — Successful Response

```text
Client → MessageDispatcher
   → EndpointMapping
   → I1.handleRequest() = true
   → I2.handleRequest() = true
   → I3.handleRequest() = true
   → EndpointAdapter.invoke(endpoint)
   → normal SOAP response
   → I3.handleResponse() = true
   → I2.handleResponse() = true
   → I1.handleResponse() = true
   → afterCompletion for eligible chain (usually 3 → 2 → 1)
```

### 8.2. Scenario B — Early Termination by an Interceptor

```text
EndpointMapping → I1.handleRequest() = true
                → I2.handleRequest() = false
                X I3.handleRequest() does not run
                X EndpointAdapter/endpoint does not run
```

What happens next depends on how I2 handles the response and the dispatcher contract. If I2 intends to reject the request, it must properly create the response/Fault or trigger the configured error mechanism, **not merely return false and assume the client will see a SOAP Fault**.

### 8.3. Scenario C — Endpoint Throws a Business Exception

```text
Mapping → interceptors.handleRequest(true)
        → Adapter invokes endpoint
        → OrderNotFoundException
        → EndpointExceptionResolver
        → SOAP Fault created (if a matching mapping exists)
        → handleFault along eligible chain
        → appropriate afterCompletion
```

If no resolver handles the exception, the error may propagate to another layer; `handleFault` is not guaranteed to run.

### 8.4. Scenario D — Invalid Response XML

```text
Endpoint creates response
→ response validation interceptor detects XSD violation
→ blocks response per configuration
→ may not send normal SOAP response
```

Distinguish this from a **request validation failure**: a server-side `PayloadValidatingInterceptor` can generate a SOAP Fault for a schema-invalid request, whereas a schema-invalid response is often blocked/logged differently. Test both cases instead of assuming every case produces the same Fault.

### 8.5. Scenario E — No Endpoint Mapped

```text
Valid SOAP request → EndpointMapping finds no endpoint
                   → no eligible EndpointInvocationChain
                   → cannot assume chain interceptors I1/I2/I3 ran
```

If security must apply to **every HTTP request**, including unmapped ones, add a transport/gateway layer or security filter independent of endpoint mapping.

### 8.6. Scenario F — `handleResponse` or `handleFault` Returns False

Response/fault callbacks can halt the response path. Never use `false` as a "warning flag," because it alters pipeline control. For a requirement like "response does not match schema," design explicit error handling/tests rather than silently blocking it and causing client timeouts.

## 9. Practice: A SOAP Endpoint Following XSD/WSDL

Let us use a simple `GetOrder` contract to observe actual callbacks.

### 9.1. Data XSD

**`src/main/resources/xsd/orders-v1.xsd`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="OrderIdType">
        <xs:restriction base="xs:string">
            <xs:pattern value="ORD-[0-9]{6}"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="tns:OrderIdType"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

`GetOrderRequest` and `GetOrderResponse` are **global elements** in the `urn:example:orders:v1` namespace. The XSD is the contract source for JAXB/XJC and schema validation.

### 9.2. SOAP Body Request

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
</ord:GetOrderRequest>
```

This example shows the **payload**, not the full SOAP Envelope. In actual SOAP 1.1, the payload is placed inside `soap:Body` using the Envelope namespace `http://schemas.xmlsoap.org/soap/envelope/`.

### 9.3. Concise Endpoint

Assuming JAXB/XJC generates `GetOrderRequest`, `GetOrderResponse`, and their accessors:

```java
package com.example.orders.soap.endpoint;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import com.example.orders.contract.GetOrderRequest;
import com.example.orders.contract.GetOrderResponse;
import com.example.orders.application.OrderLookupService;

@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderLookupService service;

    public OrderEndpoint(OrderLookupService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        String status =
                service.getStatus(request.getOrderId());

        GetOrderResponse response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(status);
        return response;
    }
}
```

The example assumes an application interface:

```java
package com.example.orders.application;

public interface OrderLookupService {
    String getStatus(String orderId);
}
```

The endpoint class **does not** call interceptors directly. Spring-WS automatically invokes registered interceptors around `EndpointAdapter`. The service focuses on business logic; interceptors focus on shared policies.

**Note:** These are illustrative structural snippets; in a real project you need XJC output/JAXB runtime, Spring context, WSDL exposure, and Servlet mapping. With XSD global elements using anonymous complex types as shown, XJC typically generates corresponding root classes; always check `@XmlRootElement`/`ObjectFactory` in your actual generated code.

## 10. Writing a Timing Interceptor Using MessageContext

Example goal: measure processing time **only for requests passing through the chain**, distinguish response vs. fault, and avoid storing request state in a singleton field.

### 10.1. Why Use `MessageContext` Properties?

`@Endpoint` and `EndpointInterceptor` are typically Spring singletons handling many concurrent requests. If you write:

```java
// Unsafe: a single mutable field shared across concurrent requests.
private long startedAt;

@Override
public boolean handleRequest(MessageContext ctx, Object endpoint) {
    startedAt = System.nanoTime();
    return true;
}
```

two threads can overwrite `startedAt`, causing inaccurate timing and risking cross-request data mix-ups.

Instead, store the timestamp in the **per-exchange `MessageContext`**.

### 10.2. Full Implementation

**`SoapTimingInterceptor.java`**

```java
package com.example.orders.soap.interceptor;

import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Component;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;

@Component
public final class SoapTimingInterceptor
        extends EndpointInterceptorAdapter {

    private static final String START_KEY =
            SoapTimingInterceptor.class.getName() + ".startNanos";

    private static final String OUTCOME_KEY =
            SoapTimingInterceptor.class.getName() + ".outcome";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        context.setProperty(START_KEY, System.nanoTime());
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME_KEY, "RESPONSE");
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME_KEY, "FAULT");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Object endpoint,
            Exception ex) {

        Object started = context.getProperty(START_KEY);
        if (!(started instanceof Long startNanos)) {
            return;
        }

        long elapsedNanos = System.nanoTime() - startNanos;
        long elapsedMillis =
                TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

        Object outcome = context.getProperty(OUTCOME_KEY);
        String result = ex != null
                ? "EXCEPTION"
                : outcome == null ? "NO_RESPONSE_CLASSIFIED"
                : outcome.toString();

        if (logger.isInfoEnabled()) {
            logger.info("SOAP dispatch result=" + result
                    + " durationMs=" + elapsedMillis);
        }
    }
}
```

### 10.3. Why Is This Example Relatively Safe?

- `START_KEY` and `OUTCOME_KEY` are **request-scoped** keys, not mutable instance fields.
- `System.nanoTime()` is suitable for measuring elapsed durations, not as a wall-clock timestamp for synchronization across systems.
- Does not log SOAP Body, UsernameToken, passwords, private keys, or signatures.
- `handleResponse`/`handleFault` only mark the outcome type without modifying the XML contract.
- `afterCompletion` computes duration from an existing timestamp; if the timestamp is absent, unsafe casts or NPEs are avoided.
- If an exception occurs before `handleRequest` finishes, there may be no timing record. Therefore, overall monitoring should add **metrics at the Servlet/gateway/transport layer** to observe all requests.

### 10.4. What Else Is Needed for Production?

The example uses `logger.info` for learning clarity. Production may require:

- Platform-managed metrics/tracing libraries instead of logging every request.
- Adding a **normalized** operation name by QName without storing sensitive payloads.
- A server-generated correlation ID and sanitization of client-supplied headers.
- Sampling, log levels, retention, SOAP Fault classification, and bounding metric label cardinality.
- Never putting `orderId`, raw SOAPAction, or self-declared `tenantId` into metric labels with unbounded cardinality.
- Distinguishing unhandled exceptions, resolver-handled Faults, normal responses, and no-response cases.

**Do not treat the metric "afterCompletion executed" as proof that the HTTP response reached the client.**

## 11. Registering Interceptors with `WsConfigurer`

Spring-WS annotation-driven configuration supports `@EnableWs` and `WsConfigurer.addInterceptors(...)`. Standard registration:

```java
package com.example.orders.soap.config;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

import com.example.orders.soap.interceptor.SoapTimingInterceptor;

@Configuration
@EnableWs
public class WebServiceConfiguration implements WsConfigurer {

    private final SoapTimingInterceptor timing;

    public WebServiceConfiguration(SoapTimingInterceptor timing) {
        this.timing = timing;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(timing);
    }
}
```

Since `SoapTimingInterceptor` has `@Component`, it is injected into the config when within component-scanning scope; `@Bean` can be used instead if you want explicit lifecycle management.

### 11.1. When Multiple Interceptors Are Needed

Suppose you want the order:

```text
1. Timing/tracing
2. WS-Security validation
3. XSD request validation
4. Endpoint
```

Register them deliberately in that order and verify in a real environment. When callbacks return normally, the response flows in reverse: validation → security → tracing.

**There is no single optimal order for every application.** Certain XML-reading steps should happen after size checks/safe parsing; WS-Security requires verifying signatures/encryption according to the security profile; XSD response validation and response signing must be coordinated carefully to avoid altering signed content after signing.

### 11.2. Schema Validator Bean with Full Lifecycle

`PayloadValidatingInterceptor` is a standard Spring-WS interceptor configurable with an XSD. To ensure the framework manages initialization/`afterPropertiesSet` for the interceptor, declare it as a **Spring bean** rather than arbitrarily calling `new` anywhere.

**`SchemaInterceptorBeans.java`**

```java
package com.example.orders.soap.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class SchemaInterceptorBeans {

    @Bean
    public PayloadValidatingInterceptor payloadValidator() {
        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        return validator;
    }
}
```

To add the validator to the chain, update the `WebServiceConfiguration` constructor to accept `PayloadValidatingInterceptor`:

```java
private final SoapTimingInterceptor timing;
private final PayloadValidatingInterceptor validator;

public WebServiceConfiguration(
        SoapTimingInterceptor timing,
        PayloadValidatingInterceptor validator) {
    this.timing = timing;
    this.validator = validator;
}

@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(timing);
    interceptors.add(validator);
}
```

This is a **replacement** for the fields/constructor/`addInterceptors` of the earlier class—do not copy both versions into the same class. Make sure `PayloadValidatingInterceptor` is imported from the right package and `xsd/orders-v1.xsd` is on the classpath.

**API Note:** `setSchema(Resource)` accepts `ClassPathResource`; `setXsdSchema(XsdSchema)` is a different configuration method taking a different parameter type. When using a different Spring-WS branch, check the documentation for your exact version.

### 11.3. When the Application Uses WS-Security

An interceptor such as `Wss4jSecurityInterceptor` must be configured as a bean with appropriate **validation actions**, crypto/truststore, callback handlers, and policies. Simply adding a bean to the list without configuring verification actions **does not enforce authentication**.

Verify that the security interceptor is present in **every mandatory chain** and is not bypassed by custom mappings or selective interceptors for newly added operations. XSD validation does not replace signatures, timestamps, mTLS, or authorization.

## 12. Global Interceptors vs. Endpoint-Group Interceptors

Depending on configuration, an interceptor can apply to all endpoints managed by a context/mapping or **selectively** by QName/SOAPAction.

### 12.1. Broad Scope

When added via `WsConfigurer.addInterceptors` with standard annotation-driven mapping, the interceptor is applied to the corresponding endpoint mappings configuration. This is a straightforward approach for general tracing and baseline policies.

However, never assume it automatically protects:

- Requests failing **before an EndpointInvocationChain exists**.
- Endpoints registered on a different `MessageDispatcher`.
- A custom `EndpointMapping` managing its own interceptors outside the shared configuration.
- HTTP URLs not routed through Spring-WS.
- Outbound client-side `WebServiceTemplate` calls.

### 12.2. Selective Interception by Payload Root or SOAPAction

Spring-WS provides a mechanism to select interceptors per request message, where `SmartEndpointInterceptor` exposes:

```java
boolean shouldIntercept(
        MessageContext messageContext,
        Object endpoint);
```

Helper classes such as `PayloadRootSmartSoapEndpointInterceptor` or `SoapActionSmartEndpointInterceptor` scope execution by message type; XML namespace/QName or SOAPAction must match the specific configuration.

An XML configuration form previously used in Spring-WS:

```xml
<sws:interceptors>
    <bean class="com.example.orders.soap.interceptor.SoapTimingInterceptor"/>

    <sws:payloadRoot namespaceUri="urn:example:orders:v1">
        <bean class="com.example.orders.soap.interceptor.OrdersOnlyInterceptor"/>
    </sws:payloadRoot>
</sws:interceptors>
```

This XML snippet **illustrates scope configuration** and requires `xmlns:sws`, `schemaLocation`, and actual bean definitions; it is not a standalone ApplicationContext XML. When using `@EnableWs`/Java configuration, use the APIs/configuration supported by your chosen Spring-WS version rather than mixing configuration styles unintentionally.

### 12.3. Risk with Selective Security Interceptors

If a new operation `ExportOrdersRequest` does not match the security interceptor's condition, it could **bypass signature verification**, even though `GetOrderRequest` is protected.

For mandatory service-wide requirements:

1. Enforce fail-closed policies at the transport/security boundary.
2. Configure security interceptors to cover **all operations requiring protection**.
3. Test each QName/SOAPAction independently as well as malformed/unmapped requests.
4. For custom mappings, verify that the actual `EndpointInvocationChain` includes the required interceptors.
5. Never use an HTTP Header or self-declared `tenantId` to choose a "lower security level."

## 13. Interceptors, SOAP Headers, and `mustUnderstand`

SOAP Headers carry blocks such as WS-Security, WS-Addressing, correlation IDs, or custom protocol metadata. In SOAP 1.1, the `actor` attribute specifies the target SOAP actor; in SOAP 1.2, `role` specifies the target node role. `mustUnderstand` requires the targeted node to understand/process the mandatory block.

SOAP 1.1 example:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:auth="urn:example:auth:v1"
    xmlns:ord="urn:example:orders:v1">
    <soapenv:Header>
        <auth:RequestPolicy soapenv:mustUnderstand="1">
            strict
        </auth:RequestPolicy>
    </soapenv:Header>
    <soapenv:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000042</ord:orderId>
        </ord:GetOrderRequest>
    </soapenv:Body>
</soapenv:Envelope>
```

A SOAP-aware interceptor can inspect/declare headers it understands through relevant APIs (for instance, `SoapEndpointInterceptor` adds an `understands(...)` mechanism). However:

- `mustUnderstand="1"` **does not prove** the header is authentic.
- A header named `AdminRole` **does not grant permissions** if sent by the caller.
- WS-Security signatures only protect parts that are **actually signed** per the profile; verify signed parts properly and prevent XML Signature Wrapping.
- If a header is marked mandatory and the node does not understand/handle it, the protocol may require a SOAP `MustUnderstand` Fault.
- Do not write an interceptor that merely "returns true" and assume it satisfies the header's security requirements.

For security requiring WS-Security, use a maintained stack configured with trust/crypto/timestamps rather than writing a custom XML parser to decide if a signature is valid.

## 14. Logging and Sensitive Data in Interceptors

`PayloadLoggingInterceptor` logs the payload; `SoapEnvelopeLoggingInterceptor` can log the entire SOAP Envelope/Header. They are useful during development, but carry significant risks in enterprise services.

### 14.1. What Can Be Exposed

- UsernameToken, password digest, and nonce.
- Certificate details, security tokens, or XML signatures.
- Account details, invoices, and customer data in the SOAP Body.
- Headers containing tenant IDs, user IDs, spoofed correlation IDs, or sensitive routing info.
- Errors containing stack traces, SQL queries, or internal paths.
- MTOM attachments/binary data if logging tools handle them carelessly.

### 14.2. Safe Logging Policy

- By default, log the **normalized operation/QName**, duration, success/Fault outcome, and server-generated correlation ID.
- Only log usable payload portions after approved **masking/redaction**.
- Never log full `wsse:Security` blocks, private keys, or keystore passwords.
- Restrict log verbosity by environment and enforce retention/access controls.
- Do not use client-supplied values as unbounded-cardinality metric labels.
- Understand XML canonicity: two XML documents with different prefixes but identical QNames/semantics should not be treated as contract changes merely because the logged strings differ.

### 14.3. Can an Interceptor Invalidate a Signature?

Yes. If an interceptor modifies a SOAP Body/Header **after** the message was signed and the checksum/signature covers that part, the signature may become invalid. When response signing is needed, design the operation order so data is finalized/validated **before** the final signing step; test this with an independent client.

For inbound messages, do not modify signed XML sections prior to signature verification in ways that alter semantics and open the door to parser differentials or signature wrapping.

## 15. Testing Interceptors with Unit Tests

Before testing the full SOAP dispatcher, test the interceptor's own logic in isolation.

### 15.1. Testing `handleRequest` and Response Markers

Because `SoapTimingInterceptor` uses `MessageContext` to store properties, you can create a mock context with Mockito:

```java
package com.example.orders.soap.interceptor;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ws.context.MessageContext;

class SoapTimingInterceptorTest {

    @Test
    void handleRequestStoresStartTime() throws Exception {
        SoapTimingInterceptor interceptor =
                new SoapTimingInterceptor();

        MessageContext context = mock(MessageContext.class);
        Object endpoint = new Object();

        boolean accepted =
                interceptor.handleRequest(context, endpoint);

        assertTrue(accepted);
        verify(context).setProperty(
                eq(SoapTimingInterceptor.class.getName()
                        + ".startNanos"),
                any(Long.class));
    }

    @Test
    void handleResponseMarksNormalResponse() throws Exception {
        SoapTimingInterceptor interceptor =
                new SoapTimingInterceptor();

        MessageContext context = mock(MessageContext.class);

        boolean accepted =
                interceptor.handleResponse(context, new Object());

        assertTrue(accepted);
        verify(context).setProperty(
                SoapTimingInterceptor.class.getName() + ".outcome",
                "RESPONSE");
    }

    @Test
    void handleFaultMarksFault() throws Exception {
        SoapTimingInterceptor interceptor =
                new SoapTimingInterceptor();

        MessageContext context = mock(MessageContext.class);

        boolean accepted =
                interceptor.handleFault(context, new Object());

        assertTrue(accepted);
        verify(context).setProperty(
                SoapTimingInterceptor.class.getName() + ".outcome",
                "FAULT");
    }
}
```

In Mockito, `any(Long.class)` matches the autoboxed `Long` timestamp value. If your project uses a different Mockito/JUnit version, verify the corresponding API.

**Limitation:** This test **does not verify the multi-interceptor ordering called by the dispatcher**, does not generate a SOAP response, and does not go through transport. It is purely a callback unit test.

### 15.2. Testing Early Termination Without Invoking the Endpoint

Create an intentionally stopping interceptor to study the mechanism:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;

final class StopInterceptor extends EndpointInterceptorAdapter {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        return false;
    }
}
```

When placed into a Spring-WS test context, assert that the service/endpoint is **not invoked**. Because this example **does not create a SOAP Fault**, do not expect the client to receive a nicely formatted Fault automatically or treat this as a production-ready security configuration.

Another useful test has the first interceptor set a marker and the next interceptor stop: verify that the downstream interceptor and endpoint do not run, and check completion callbacks according to the version/configuration in use.

## 16. Testing Interceptors in the Spring-WS Dispatcher

`MockWebServiceClient` feeds a SOAP payload into `MessageDispatcher` within a Spring ApplicationContext and inspects the response. This tests **registered** mappings, adapters, interceptors, JAXB, and resolvers without needing a real HTTP socket.

### 16.1. Successful Test with Endpoint and Interceptor

Assuming `OrderEndpoint`, `OrderLookupService`, `SoapTimingInterceptor`, and JAXB classes from earlier sections exist:

```java
package com.example.orders.soap;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import com.example.orders.application.OrderLookupService;
import com.example.orders.soap.endpoint.OrderEndpoint;
import com.example.orders.soap.interceptor.SoapTimingInterceptor;

@SpringJUnitConfig(classes = SoapDispatcherTest.Config.class)
class SoapDispatcherTest {

    @Autowired
    ApplicationContext context;

    @Configuration
    @EnableWs
    @Import(OrderEndpoint.class)
    static class Config implements WsConfigurer {

        @Bean
        OrderLookupService lookup() {
            return id -> "CONFIRMED";
        }

        @Bean
        SoapTimingInterceptor timing() {
            return new SoapTimingInterceptor();
        }

        @Override
        public void addInterceptors(
                List<EndpointInterceptor> interceptors) {
            interceptors.add(timing());
        }
    }

    @Test
    void invokesEndpointWithInterceptors() {
        String request = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000042</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String expected = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000042</ord:orderId>
                <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """;

        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        client.sendRequest(withPayload(new StringSource(request)))
              .andExpect(noFault())
              .andExpect(payload(new StringSource(expected)));
    }
}
```

In a standard `@Configuration` class, the `@Bean timing()` method is managed by Spring; calling it inside `addInterceptors` returns the same bean when proxy bean methods are enabled by default. If `proxyBeanMethods=false` or another mechanism is used, inject the bean directly to avoid creating an unmanaged instance.

**Example prerequisites:** the test class requires JUnit Jupiter, Spring Test, `spring-ws-test`, JAXB generated classes/runtime, and appropriate Spring-WS annotation-driven configuration. There is no database; the service is stubbed solely to test the dispatcher.

### 16.2. Testing I1/I2/I3 Ordering

To verify exact ordering, create interceptors sharing a test-scoped `List<String> events`, where each callback appends a string:

```text
I1:request
I2:request
I3:request
endpoint
I3:response
I2:response
I1:response
I3:completion
I2:completion
I1:completion
```

This is the **expected test assertion** when all callbacks continue and the response is normal. Use real Spring-WS configuration rather than manually calling interceptor methods, because manual calls do not prove the dispatcher behaves correctly.

### 16.3. Testing SOAP Faults and Validation Branches

If the service throws `OrderNotFoundException` and a resolver creates a SOAP Fault, the test must assert that:

- The endpoint was actually invoked with an **XSD-valid** request.
- The resolver mapped the error to the right Fault code/reason and detail if required by the contract.
- Eligible interceptors passed through `handleFault`, not `handleResponse`.
- The Fault does not leak stack traces or sensitive data.

Conversely, if the request sends `orderId=BAD` which violates the XSD pattern `ORD-[0-9]{6}`, the schema validator can block it **before the endpoint**. Testing that Fault belongs to the **validation** layer, not testing `OrderNotFoundException` in the domain.

### 16.4. `MockWebServiceClient` Does Not Test Real Transport

It does not prove:

- TLS/mTLS and certificate trust.
- HTTP Servlet mapping, `Content-Type`, actual wire SOAPAction, or reverse proxies.
- Gateway body limits, chunked transfer, or network timeouts.
- Partner SOAP clients correctly handling WSDL/XSD/WS-Security.
- That a WS-Security interceptor ran if the test context **did not register** it.

Real HTTP/TLS integration/conformance tests are needed alongside dispatcher tests.

## 17. Differences Between EndpointInterceptor and ClientInterceptor

A Spring-WS application can both expose SOAP endpoints and invoke downstream SOAP services as a client.

| Aspect | Server `EndpointInterceptor` | Client `ClientInterceptor` |
| --- | --- | --- |
| Position | `MessageDispatcher` around endpoint invocation. | `WebServiceTemplate` around outbound client request/response. |
| Request callback | `handleRequest(MessageContext, Object endpoint)`. | `handleRequest(MessageContext)`. |
| Response callback | `handleResponse(MessageContext, Object endpoint)`. | `handleResponse(MessageContext)`. |
| Fault callback | `handleFault(MessageContext, Object endpoint)`. | `handleFault(MessageContext)`. |
| Completion | `afterCompletion(MessageContext, Object, Exception)`. | `afterCompletion(MessageContext, Exception)`. |
| Purpose | Inbound validation, server security, endpoint tracing. | Setting SOAP Headers/action, outbound security, inspecting response, client tracing. |
| Configuration | `WsConfigurer` or endpoint mapping. | `WebServiceTemplate`/client interceptor list. |

**Do not implement `ClientInterceptor` in a class and expect `MessageDispatcher` to run it automatically.** The two interfaces have different signatures and sit on opposite sides of the communication.

When using outbound WS-Security, a client interceptor can generate signatures/tokens; the server interceptor verifies them. Both sides must agree on the security profile and test real messages, not just annotation names.

## 18. Secure Architecture with WS-Security and Authorization

In enterprise systems, interceptors can form part of the **authentication pipeline**, yet authorization still requires business context.

For example, a `GetOrderRequest` containing `tenantId` and `orderId`:

```text
1. HTTP/TLS/gateway checks channel and basic limits.
2. MessageDispatcher selects endpoint by QName/SOAPAction.
3. Security interceptor verifies WS-Security token,
   signature, timestamp, certificate, and signed parts.
4. Schema validator checks payload against XSD.
5. EndpointAdapter/JAXB converts XML to GetOrderRequest.
6. Endpoint requires an authenticated caller from a trusted provider.
7. Application service checks permission for the specific tenant/order.
8. Repository queries only data within the authorized scope.
9. SOAP response or Fault passes through interceptors per policy.
```

The exact ordering of security/validation in a concrete application must consider XML parsing risks, signed XML, encryption, performance, and partner policies; **do not** copy an illustrative sequence without evaluating it.

### 18.1. Authentication != Authorization

Even if a signature and mTLS prove the message came from `partner-a`, the request could still specify `tenant-b`, which the caller is not permitted to view. The authorization service must verify **authenticated principal + operation permission + tenant/resource**.

Do not trust:

- Self-declared `tenantId` or `role=admin` from the client inside the SOAP Body/Header.
- HTTP SOAPAction or WS-Addressing Action as proof of permission.
- `mustUnderstand` as proof that a signature was verified.
- `X-Forwarded-Client-Cert` if the gateway trust boundary is not secured.

### 18.2. Preventing XML Signature Wrapping

An XML signature might be valid for element A, while application code processes an unsigned element B if there is a mismatch in node selection. Ensure the **security processor verifies the exact payload/Header that JAXB/the endpoint actually consumes**, using maintained libraries/policies and blocking duplicate IDs and external entities.

### 18.3. Interceptors Do Not Replace External Protection Layers

An oversized XML request can exhaust resources **before** an interceptor gets a chance to run. You need:

- HTTP body size limits at the gateway/transport layer.
- XML parser configuration blocking DTD/XXE, entity expansion, and external resources.
- XML depth/structure limits and appropriate timeouts.
- Concurrency/rate limiting and retry/idempotency controls.
- TLS/mTLS, truststores, and certificate policies at the transport layer.
- WS-Security interceptors for end-to-end message protection when required by the contract.

## 19. Troubleshooting by Callback

| Symptom | Possible Cause | Inspection Point |
| --- | --- | --- |
| `handleRequest` does not run | No mapping/chain, unregistered bean, early request failure. | Endpoint QName, `@EnableWs`, `WsConfigurer`, interceptor beans, dispatcher logs. |
| Request runs but endpoint is not called | An interceptor returned `false` or threw an exception. | Interceptor order, validation/security conditions, and Fault/response handling. |
| `handleResponse` does not run | Endpoint returned a Fault, produced no response, threw an exception, or chain stopped. | `MessageContext.hasResponse()` and Fault handling. |
| `handleFault` does not run despite HTTP error | Failure at TLS/gateway/parser before SOAP; no Fault response created. | HTTP status/transport logs and parser. |
| `afterCompletion` does not run as expected | Interceptor was not invoked or request hook did not complete cleanly. | Chain scope, ordering, and short-circuit/exception branches. |
| Endpoint is called despite invalid signature | Security interceptor missing/not covering route or incomplete verification config. | Registered chain, WSS4J actions, certificate trust, and negative tests. |
| Response fails verification after signing | A later interceptor modified signed content. | Ordering of response callbacks and security signing. |
| Invalid per XSD yet JAXB still reads it | Schema validation disabled or model does not check all facets. | `PayloadValidatingInterceptor`, XSD path, `validateRequest`. |
| SOAP Fault lacks detail | Exception resolver only sets code/reason. | Fault mapping and XSD/WSDL typed detail. |
| Metrics missing/underreporting requests | Only measuring in `afterCompletion` of the endpoint chain. | Add HTTP/gateway metrics for pre-mapping errors. |
| Two requests share start time | Mutable singleton field inside interceptor. | Use `MessageContext` properties; never store per-request state in fields. |
| Logs expose tokens or customer data | Logging full Envelope/Body in production. | Masking, log levels, logging interceptor configuration. |
| Tests pass but production fails TLS | Tests use `MockWebServiceClient` without networking. | Integration tests over real HTTPS/mTLS. |

### 19.1. A Concrete Diagnostic Flow

```text
SOAP client
  ↓
TLS / HTTP / Servlet / parsing into SOAP message
  ↓
Did EndpointMapping find the right QName?
  ↓
Which interceptors are in EndpointInvocationChain?
  ↓
Did any interceptor return false or throw an exception?
  ↓
Does EndpointAdapter support the method/JAXB classes?
  ↓
Did the endpoint/application service execute?
  ↓
Was a normal response or a SOAP Fault created?
  ↓
In what order did response/fault callbacks execute?
  ↓
What did the real HTTP transport send back to the client?
```

Distinguish **pre-mapping** errors, **interceptor** errors, **adapter/JAXB** errors, **business** errors, and **response/transport** errors before modifying code.

## 20. Checklist When Designing Interceptors for SOAP Endpoints

- [ ] The interceptor has a clear responsibility: validation, security, tracing, logging, or a specific shared policy.
- [ ] Business logic and repository access are kept out of `EndpointInterceptor`.
- [ ] Request and response/fault callback ordering is documented and intentional, not left to chance.
- [ ] `handleRequest true/false` behavior is well understood and early-termination responses are handled properly.
- [ ] `handleResponse false`/`handleFault false` are not used as warning flags since they can block responses.
- [ ] `afterCompletion` is not treated as an absolute `finally` block or a client ACK.
- [ ] No request data is stored in singleton interceptor fields; context-scoped properties are used instead.
- [ ] `MessageContext.hasResponse()` is checked when reading responses along paths where a response is not guaranteed.
- [ ] XSD validation is registered with both request and response tests.
- [ ] WS-Security validation actively enables token/signature/timestamp/trust checks per policy, not merely registering a bean.
- [ ] Every route requiring protection is covered by the corresponding interceptors; new operations are tested too.
- [ ] Business exceptions map to Faults matching the SOAP version and WSDL detail.
- [ ] Tests cover `false`/exception/missing mapping/invalid payload/invalid signature and verify the endpoint is not called when blocked.
- [ ] Logging/metrics only record permitted details and never log secrets.
- [ ] Ordering among schema validation, SOAP response signing, and message transformation is tested with a real SOAP client.
- [ ] Unit tests cover callbacks and dispatcher tests run via `MockWebServiceClient`.
- [ ] HTTP/TLS/mTLS, reverse proxy, body size, and interoperability are tested outside Spring-WS mock dispatchers.
- [ ] When upgrading Spring-WS or changing WSDL/XSD, interfaces/APIs and all callback behaviors are re-verified.

## 21. Practice Exercises and Answers

### Exercise 1 — Identifying Position

A SOAP request arrives at Spring-WS. `EndpointMapping` selects method `getOrder`, and the interceptor chain has two elements I1 and I2. Where is the endpoint invoked?

**Answer:** Only after both `I1.handleRequest` and `I2.handleRequest` allow continuation by returning `true` does `EndpointAdapter` invoke `getOrder`. Mapping runs before interceptors; adapter/endpoint runs after request callbacks.

### Exercise 2 — Request and Response Order

Interceptors are registered as I1, I2, I3. All three return `true`; the endpoint returns a successful response. Write the execution order.

**Answer:**

```text
I1.handleRequest
I2.handleRequest
I3.handleRequest
Endpoint
I3.handleResponse
I2.handleResponse
I1.handleResponse
I3.afterCompletion
I2.afterCompletion
I1.afterCompletion
```

The completion callback order applies within an eligible chain, not as a guarantee that every failure branch invokes all of them.

### Exercise 3 — Early Termination

I1 returns `true`, I2 returns `false`. Does I3 run? Is the endpoint invoked? Is the client guaranteed to receive a SOAP Fault?

**Answer:** I3 and the endpoint **do not continue to run**. The client is **not guaranteed** to receive a SOAP Fault just because I2 returned `false`; the interceptor must actively create a contract-compliant response/Fault or rely on a configured error mechanism.

### Exercise 4 — Faults and Exception Resolvers

`OrderNotFoundException` is converted by `SoapFaultMappingExceptionResolver` into a SOAP 1.1 Fault. Should `handleResponse` or `handleFault` be used to count that response type?

**Answer:** `handleFault` matches SOAP Fault responses in an eligible chain. Generating typed fault details belongs to the Fault mapper/resolver and contract tests, not a metrics interceptor constructing XML details.

### Exercise 5 — XSD-Invalid Request

The XSD requires `ORD-[0-9]{6}`, yet the request sends `ORD-42`. If `PayloadValidatingInterceptor` has request validation enabled, should you expect the endpoint to run and throw `OrderNotFoundException`?

**Answer:** No. The request can be blocked by the validation interceptor **before reaching the endpoint**. Test the scenario where data is **XSD-valid yet absent in business records** separately.

### Exercise 6 — Mutable Singleton

An interceptor has `private long startTime;` and each request writes `System.nanoTime()` into the field. What is wrong?

**Answer:** Interceptors are usually singletons shared concurrently across many requests. A mutable field can be overwritten by another thread, causing a race condition. Use `MessageContext.setProperty/getProperty` or an appropriate scope instead of storing per-request state in instance fields.

### Exercise 7 — Is `afterCompletion` an ACK?

A developer writes "client received invoice" to the DB inside `afterCompletion`. Is that valid?

**Answer:** No. The callback only indicates server-side processing reached that stage; the network can still fail afterward. Use explicit business transactions or protocol ACKs if proof of recipient processing is required.

### Exercise 8 — Protecting All Routes

`GetOrderRequest` goes through `Wss4jSecurityInterceptor`, but `ExportOrdersRequest` has a custom mapping without the security interceptor attached. Can the service be considered fully protected?

**Answer:** No. The export operation can be a bypass vulnerability. Apply consistent policies across every chain, audit custom mappings, and add negative tests for every operation.

### Exercise 9 — SOAP Header `mustUnderstand`

A client sends `<x:AdminRole soap:mustUnderstand="1">true</x:AdminRole>`. An interceptor reads the header. Should admin privileges be granted?

**Answer:** No. `mustUnderstand` only specifies SOAP Header processing obligations, not claim verification. Require an authenticated principal and enforce authorization per policy.

### Exercise 10 — `ClientInterceptor` vs. `EndpointInterceptor`

A `WebServiceTemplate` sends outbound SOAP requests. Should an `EndpointInterceptor` be configured to add SOAPAction for the outbound client?

**Answer:** No. The client uses `WebServiceMessageCallback`/`SoapMessage.setSoapAction(...)` or the corresponding `ClientInterceptor`; `EndpointInterceptor` runs server-side around endpoint invocations.

### Exercise 11 — Classifying Pre-Mapping Errors

A gateway blocks an oversized request with HTTP 413. Why does `handleFault` not record a metric?

**Answer:** The request was rejected **before Spring-WS `MessageDispatcher`/`EndpointInvocationChain`**, so endpoint interceptors do not run. Add gateway/transport metrics to observe these errors.

### Exercise 12 — Interceptor Modifying a Signed Response

A response is signed with WS-Security and another interceptor then modifies the signed SOAP Body. What error does the client see and how should it be fixed?

**Answer:** The signature may no longer be valid. Design the ordering so XML creation/validation happens first and signing runs last, ensuring nothing alters signed parts afterward; test using an independent client that verifies signatures.

## 22. Official References

APIs in this lesson were verified against **Spring Web Services 4.1.4**. For Spring-WS 5.x or other versions, re-read the API docs and release notes before applying unchanged.

1. [Spring-WS 4.1.4 — Reference Documentation](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — *Endpoint mappings* and *Intercepting Requests — EndpointInterceptor*, plus logging/validation/security/testing.
2. [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html) — signature and contract of the four callbacks and invocation conditions.
3. [EndpointInterceptorAdapter API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/interceptor/EndpointInterceptorAdapter.html) — default implementation for pre/post hooks.
4. [EndpointInvocationChain API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInvocationChain.html) — endpoint and interceptors selected by mapping.
5. [WsConfigurer API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/config/annotation/WsConfigurer.html) — `addInterceptors` and annotation-driven configuration.
6. [SmartEndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/SmartEndpointInterceptor.html) — `shouldIntercept` for scoping.
7. [PayloadValidatingInterceptor API (server)](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/interceptor/PayloadValidatingInterceptor.html) — XSD checking and SOAP Faults on invalid requests.
8. [EndpointExceptionResolver API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointExceptionResolver.html) — resolving exceptions into responses/Faults.
9. [MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing the SOAP dispatcher.
10. [ClientInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/support/interceptor/ClientInterceptor.html) — SOAP client-side interception.
11. [W3C SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/) — SOAP Envelope/Header, mustUnderstand, roles, and Fault processing.
12. [Spring-WS — Securing Your Web Services](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#security) — WSS4J, signatures, certificates, timestamps, and security error handling.

**Verification Scope:** Code examples use Java 17+, Spring-WS 4.1.x, appropriate JAXB/Jakarta libraries, and illustrative application classes. This lesson presents architecture and sample code rather than a standalone Spring Boot project; before running, provide dependencies, WSDL/XSD, code generators, servlet mappings, and security configuration tailored to your real project.

## Summary

**`EndpointInterceptor` is the extension point around endpoint invocation in Spring-WS.** Once an `EndpointInvocationChain` exists, `handleRequest` runs **before** `EndpointAdapter`, while `handleResponse` and `handleFault` process the corresponding replies **after** endpoint/exception handling creates a message; `afterCompletion` helps finalize the processing lifecycle under appropriate chain conditions. With multiple interceptors, requests typically proceed **forward** along the list, while responses/faults/completion proceed **in reverse**.

The most important practical takeaway: **`true`/`false` controls the pipeline; it does not prove security or create a SOAP Fault on its own**. Use standard interceptors for schema validation and WS-Security, keep business logic in application services, map exceptions to WSDL-compliant Faults, restrict sensitive data logging, and test success, fault, early-termination, security-failure, and transport-failure paths. That foundation keeps contract-first SOAP services secure, observable, and interoperable with enterprise partners.
