# ClientInterceptor and the Client-Side Processing Chain

## 1. What Problem Does ClientInterceptor Solve?

In Spring Web Services (Spring-WS), a SOAP client typically uses `WebServiceTemplate` to send messages to external services. `WebServiceTemplate` can use JAXB/OXM to convert Java objects ↔ XML, a SOAP message factory to build Envelopes, and a message sender for HTTP transport.

When an application integrates with multiple SOAP operations or partners, every outbound call often requires shared cross-cutting behavior:

- Attaching correlation IDs or contract-defined SOAP headers.
- Applying WS-Security, digital signatures, timestamps, or encryption where needed.
- Collecting metrics on requests, responses, SOAP Faults, and latency.
- Checking data, logging safely, and enriching error diagnostics.
- Classifying SOAP Fault errors without duplicating boilerplate across every client method.

Spring-WS provides the **`ClientInterceptor`** interface to hook into the message processing lifecycle **on the client side**. Each interceptor gets a chance to inspect or manipulate the outbound request before sending, the inbound response when received, SOAP Faults on errors, and perform cleanup afterward.

This lesson belongs to the **Interceptors** chapter of the **SPRING_WEB_SERVICES** module. We focus specifically on **`ClientInterceptor` and the client-side processing chain**, framed within **contract-first** SOAP development using XSD/WSDL, JAXB, `WebServiceTemplate`, WS-Security, XML security, and interoperability testing for enterprise integrations.

After this lesson, you will be able to:

1. Distinguish `ClientInterceptor` from server-side `EndpointInterceptor`.
2. Explain the lifecycle of `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`.
3. Register multiple interceptors on `WebServiceTemplate` in an intentional order.
4. Implement an interceptor adding SOAP Headers with exact QNames and storing per-call correlation IDs.
5. Collect metrics/logs without leaking sensitive data.
6. Distinguish SOAP Faults from HTTP/transport errors and understand the relationship with `FaultMessageResolver`.
7. Design ordering for WS-Security, logging, and tracing consistent with signature/encryption requirements.
8. Write unit/integration tests using `MockWebServiceServer` verifying callback ordering and Faults.
9. Avoid shared mutable state, duplicate processing, mis-scoped validation, and WSDL/XSD compatibility bugs.

## 2. Distinguishing Client and Server Interceptors

Two similarly named interfaces sit on opposite sides of the boundary:

| Component | Runs At | Responsibility |
|---|---|---|
| `ClientInterceptor` | Application **calling** a SOAP service | Observes/modifies outbound requests and inbound responses/Faults |
| `EndpointInterceptor` | Application **exposing** a SOAP service | Processes requests/responses/Faults around server endpoints |
| `WebServiceMessageCallback` | Client side, for **a single call** | Customizes a request, e.g., SOAPAction/headers |
| `FaultMessageResolver` | Client side, when handling SOAP Faults | Converts Faults to exceptions or handles errors per policy |
| `WebServiceMessageSender` | Client side, transport layer | HTTP connections, transport auth, TLS, timeouts, etc. |
| `Jaxb2Marshaller` | Client or server | Marshals/unmarshals Java ↔ XML |
| `PayloadValidatingInterceptor` | Primarily server-side endpoint chain | XSD validation of XML payloads |

**`ClientInterceptor` does not replace server endpoints.** It executes inside the client application coordinated by `WebServiceTemplate`; it does not attach to the provider's `MessageDispatcherServlet`.

Nor should `ClientInterceptor` implement general HTTP networking policies. Connection pooling, proxies, TLS handshakes, and connect/read timeouts belong to the message sender or underlying HTTP client.

## 3. Overall Flow When Calling SOAP via WebServiceTemplate

A sample invocation:

~~~java
GetOrderResponse response =
    (GetOrderResponse) template.marshalSendAndReceive(
        "https://partner.example.test/ws",
        request
    );
~~~

Under the hood, the high-level flow includes:

~~~mermaid
flowchart TD
    A["Client business code"] --> B["WebServiceTemplate"]
    B --> C["Marshal request via JAXB/OXM"]
    C --> D["WebServiceMessageCallback if provided"]
    D --> E["ClientInterceptor: handleRequest"]
    E --> F{"Continue sending?"}
    F -->|"Yes"| G["SOAP message sender / HTTP"]
    F -->|"No"| H["Short-circuit / stop processing"]
    G --> I{"Received result"}
    I -->|"Normal SOAP response"| J["ClientInterceptor: handleResponse"]
    I -->|"SOAP Fault"| K["ClientInterceptor: handleFault"]
    I -->|"Transport error"| L["Exception handling"]
    J --> M["Unmarshaller / response extractor"]
    K --> N["FaultMessageResolver / Fault handling"]
    H --> O["afterCompletion if eligible per lifecycle"]
    L --> O
    M --> O
    N --> O
~~~

This diagram illustrates **interception points**, not an absolute guarantee of exact ordering across all adapters, SOAP fault classifiers, callbacks, and cleanup in every Spring-WS version. Actual execution takes special branches when an interceptor returns `false`, throws an exception, or receives no SOAP response.

Key principles to distinguish:

- `handleRequest` operates on the **outbound request** inside `MessageContext`.
- `handleResponse` handles **normal inbound responses**.
- `handleFault` handles **SOAP Fault responses recognized by the runtime**.
- `afterCompletion` supports cleanup/finalization for exchanges that traversed the interceptor per framework semantics.
- TCP/TLS errors, timeouts, or HTTP transport failures can occur **without a valid SOAP Fault**; never assume `handleFault` runs then.

## 4. Sample XSD/WSDL Contract for Testing Client Interceptors

To see why a SOAP interceptor must never break contracts, consider a `GetOrder` service in namespace:

~~~text
urn:example:orders:v1
~~~

Request/response XSD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

SOAP 1.1 request:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-2048</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
~~~

SOAP 1.1 response:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-2048</ord:orderId>
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
~~~

Payload root QNames must match:

~~~text
{urn:example:orders:v1}GetOrderRequest
{urn:example:orders:v1}GetOrderResponse
~~~

An interceptor may add SOAP Headers, but **must never arbitrarily alter payload namespaces/root elements** or request/response structures just to add tracing. Any XSD/WSDL or SOAP binding change must be governed contract-first.

### 4.1. Correlation Header Using Its Own Namespace

Suppose operational contracts permit the SOAP Header:

~~~xml
<com:CorrelationId
    xmlns:com="urn:example:common:v1">
    8f4a2e31-5c3d-4e9b-a833-6dc0a7e22320
</com:CorrelationId>
~~~

Header QName:

~~~text
{urn:example:common:v1}CorrelationId
~~~

This header is separate from the `GetOrderRequest` payload. Never insert an `ord:CorrelationId` element inside the SOAP Body and expect the client to remain XSD-valid—the server may reject unexpected sequence elements.

If the WSDL/policy requires `mustUnderstand`, WS-Addressing, or WS-Security signatures on the header, ensure the interceptor creates and protects the header accordingly.

## 5. The `ClientInterceptor` API Has Four Lifecycle Points

The interface resides in package:

~~~java
org.springframework.ws.client.support.interceptor.ClientInterceptor
~~~

Core methods:

~~~java
public interface ClientInterceptor {

    boolean handleRequest(MessageContext messageContext)
        throws WebServiceClientException;

    boolean handleResponse(MessageContext messageContext)
        throws WebServiceClientException;

    boolean handleFault(MessageContext messageContext)
        throws WebServiceClientException;

    void afterCompletion(
        MessageContext messageContext,
        Exception ex
    ) throws WebServiceClientException;
}
~~~

This is the illustrative Spring-WS API signature. In projects, import `MessageContext` from `org.springframework.ws.context` and `WebServiceClientException` from `org.springframework.ws.client`.

### 5.1. handleRequest

Runs once the client-side request has been built and before transport sends it along the normal path.

Used for:

- Adding SOAP Headers, correlation IDs, or contract-required headers.
- Storing per-call metadata inside `MessageContext`.
- Executing request security steps via a dedicated interceptor.
- Recording metric/tracing start timestamps.
- Checking outbound client requests if a policy applies.

Returning `true` lets the chain proceed. `false` signals not to continue along the framework chain; **never misuse it assuming it "automatically returns a server error."** Test short-circuit behavior and how `WebServiceTemplate` completes calls in your Spring-WS version.

### 5.2. handleResponse

Runs when the template receives a normal response (not classified as a SOAP Fault in that pipeline).

Used for:

- Reading correlation IDs, metadata, or response SOAP Headers.
- Recording protocol-level success status.
- Observing responses prior to unmarshalling/extraction.
- Performing adjustments genuinely permitted by the contract.

`handleResponse` must not be treated as an absolute "business success" signal. A non-Fault SOAP response can still contain an XSD-valid business rejection status. The domain client must inspect status/response data per contract.

### 5.3. handleFault

Runs when the response is identified as a **SOAP Fault**. A SOAP 1.1 Fault has the structure:

~~~xml
<soap:Fault
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <faultcode>soap:Client</faultcode>
    <faultstring>Invalid orderId</faultstring>
</soap:Fault>
~~~

SOAP 1.2 Faults use a different structure including `Code` and `Reason`. Never hard-code SOAP 1.1 Fault parsing if the client supports SOAP 1.2.

`handleFault` can record metrics, map correlation data, alert, or enrich diagnostics. **It does not automatically replace `FaultMessageResolver`.** When the template uses a default resolver, a Fault typically still produces an exception such as `SoapFaultClientException` after interceptors finish.

### 5.4. afterCompletion

This callback handles cleanup/aggregation for an exchange that traversed the chain per framework semantics.

Examples:

- Computing duration from `System.nanoTime()` stored in request context.
- Closing a tracing span.
- Releasing per-call resources.
- Recording an exception if one occurred.

**Never assume `afterCompletion` always runs when any call fails.** Exceptions occurring before interceptors enter the chain, or early chain termination, can change which callbacks fire. Verify with tests on your application's Spring-WS version.

Never let cleanup throw a new exception that masks the original SOAP/transport error.

### 5.5. ClientInterceptorAdapter

Spring-WS provides `ClientInterceptorAdapter` with convenient defaults (all `handle...` methods continue and `afterCompletion` is a no-op). When overriding only one or two hooks, extend the adapter:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;
import org.springframework.ws.context.MessageContext;

public final class SimpleTelemetryInterceptor
        extends ClientInterceptorAdapter {

    @Override
    public boolean handleRequest(MessageContext context) {
        // Observation logic.
        return true;
    }
}
~~~

If your project uses a different API version, check actual classes/methods. Whether implementing the interface or extending the adapter, never store per-request state in singleton fields.

## 6. Registering `ClientInterceptor` in `WebServiceTemplate`

A Spring Boot / Spring Java Config setup:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

@Configuration
public class PartnerOrderClientConfiguration {

    @Bean
    public Jaxb2Marshaller partnerOrdersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath(
            "com.example.partner.orders.v1"
        );
        return marshaller;
    }

    @Bean
    public WebServiceTemplate partnerOrdersTemplate(
            Jaxb2Marshaller partnerOrdersMarshaller,
            ClientCorrelationInterceptor correlation,
            ClientObservationInterceptor observation) {

        WebServiceTemplate template = new WebServiceTemplate();

        template.setMarshaller(partnerOrdersMarshaller);
        template.setUnmarshaller(partnerOrdersMarshaller);

        template.setDefaultUri(
            "https://partner.example.test/ws"
        );

        template.setInterceptors(new ClientInterceptor[] {
            correlation,
            observation
        });

        return template;
    }
}
~~~

This assumes `ClientCorrelationInterceptor` and `ClientObservationInterceptor` are defined/registered as Spring beans and the JAXB binding package was generated by XJC from the partner's XSD/WSDL.

Key points to remember:

- `setInterceptors(...)` assigns an **interceptor array** to the template. Calling it again replaces the interceptor set rather than appending to the previous one.
- Order inside the array matters.
- If the app has multiple `WebServiceTemplate`s, assign interceptors to the **right client/partner**; never assume every partner shares the same security, signatures, and namespaces.
- A configured template can be used concurrently across threads once stabilized. Interceptors are shared objects, so design them to be thread-safe.
- Never repeatedly call `setInterceptors(...)` while request threads are actively using the template.

### 6.1. Client Beans Differ from Server Beans

`WebServiceTemplate#setInterceptors` configuration is unrelated to the SOAP server's `WsConfigurer.addInterceptors`. When one app both exposes and calls SOAP services:

~~~text
Inbound:
  MessageDispatcherServlet
    -> EndpointInterceptor chain
    -> @Endpoint

Outbound:
  WebServiceTemplate
    -> ClientInterceptor chain
    -> Remote SOAP service
~~~

For two-way validation, the client needs its own outbound/inbound validation policy (such as `Jaxb2Marshaller#setSchema` or a suitable custom `ClientInterceptor`); having `PayloadValidatingInterceptor` on your server does not automatically validate responses returned by external partners.

## 7. Example `ClientInterceptor` Adding a SOAP `CorrelationId`

An interceptor adding a header with an agreed QName:

~~~java
import java.util.UUID;

import javax.xml.namespace.QName;

import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class ClientCorrelationInterceptor
        extends ClientInterceptorAdapter {

    public static final String CONTEXT_CORRELATION_ID =
        ClientCorrelationInterceptor.class.getName() + ".id";

    private static final QName CORRELATION_QNAME =
        new QName(
            "urn:example:common:v1",
            "CorrelationId",
            "com"
        );

    @Override
    public boolean handleRequest(MessageContext context) {

        String id = UUID.randomUUID().toString();

        // Property lives on this call's MessageContext.
        context.setProperty(CONTEXT_CORRELATION_ID, id);

        if (!(context.getRequest() instanceof SoapMessage soap)) {
            throw new IllegalStateException(
                "SOAP client requires SoapMessage"
            );
        }

        SoapHeader header = soap.getSoapHeader();

        SoapHeaderElement element =
            header.addHeaderElement(CORRELATION_QNAME);

        element.setText(id);

        return true;
    }
}
~~~

This example uses Java pattern matching for `instanceof`. On older Java versions, use a standard check and cast.

**Never inject `CorrelationId` into a contract that forbids or does not understand that header.** If a partner expects a different namespace, local name, or value format, verify from the WSDL/policy/integration spec.

### 7.1. Why Use `QName` Instead of Raw XML Strings?

`SoapHeader.addHeaderElement(QName)` lets Spring-WS emit an element with the exact **namespace URI and local name**. Prefix `com` is just serialization syntax; client and server match by QName.

Wrong approach:

~~~java
// Never build headers by concatenating raw user XML input:
String xml =
    "<com:CorrelationId>" + userInput + "</com:CorrelationId>";
~~~

Characters like `&` or `<` break XML, and user-controlled values risk injecting unintended markup. Always use SOAP header APIs or namespace-aware XML writers instead of string concatenation.

### 7.2. Never Store `correlationId` in a Mutable Interceptor Field

**Concurrency bug** when an interceptor is shared:

~~~java
public class UnsafeCorrelationInterceptor
        extends ClientInterceptorAdapter {

    private String lastCorrelationId;

    @Override
    public boolean handleRequest(MessageContext context) {
        lastCorrelationId = UUID.randomUUID().toString();
        return true;
    }
}
~~~

Two concurrent SOAP calls overwrite `lastCorrelationId`, attaching Request B's ID to Request A's response.

**Better:** store metadata on the exchange's `MessageContext`, or in a tracing context with a managed lifecycle. Never use singleton fields for per-request mutable state.

### 7.3. Extending to Read `correlationId` on Responses

If the partner echoes the header, a response-side interceptor can inspect headers by QName. However, `SoapHeader` may hold multiple elements across multiple namespaces. When reading:

- Verify the message is a `SoapMessage`.
- Iterate headers using your Spring-WS version's API.
- Match **namespace URI + local name**, never raw prefixes.
- Never treat an echoed header as caller authentication; if integrity is required, protect it with signatures/WS-Security.
- Never expose sensitive correlation IDs in public logs.

If a partner does not echo the header, do not fail requests unless the contract mandates echoing.

## 8. Observing Timing and Status of a SOAP Call

An interceptor recording start timestamps and classifying outcomes:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;
import org.springframework.ws.context.MessageContext;

public final class ClientObservationInterceptor
        extends ClientInterceptorAdapter {

    private static final String START_KEY =
        ClientObservationInterceptor.class.getName() + ".start";

    private static final String OUTCOME_KEY =
        ClientObservationInterceptor.class.getName() + ".outcome";

    @Override
    public boolean handleRequest(MessageContext context) {
        context.setProperty(START_KEY, System.nanoTime());
        context.setProperty(OUTCOME_KEY, "unknown");
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        context.setProperty(OUTCOME_KEY, "soap_response");
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        context.setProperty(OUTCOME_KEY, "soap_fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Exception exception) {

        Object started = context.getProperty(START_KEY);

        if (!(started instanceof Long startNanos)) {
            return;
        }

        long elapsedNanos = System.nanoTime() - startNanos;
        String outcome = (String) context.getProperty(OUTCOME_KEY);

        if (exception != null) {
            outcome = "client_exception";
        }

        // Production: emit metrics via MeterRegistry/tracer,
        // never print raw request/response bodies.
        recordMetric(outcome, elapsedNanos);
    }

    private void recordMetric(String outcome, long elapsedNanos) {
        // Adapter to application telemetry library.
    }
}
~~~

Here `System.nanoTime()` measures elapsed duration rather than wall-clock timestamps shown to partners. `MessageContext` stores per-call metadata, avoiding shared fields inside the interceptor.

Avoid double-counting success and Fault metrics: the example classifies in `handleResponse`/`handleFault` and emits once in `afterCompletion`. If the framework skips `afterCompletion` in a special branch, add observability at the caller/transport wrapper so failures are never dropped.

### 8.1. Distinguishing Technical Outcomes from Business Outcomes

Absence of a SOAP Fault does not guarantee business success. A response might be:

~~~xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-2048</ord:orderId>
    <ord:status>CANCELLED</ord:status>
</ord:GetOrderResponse>
~~~

This is a protocol-valid response and may represent a policy-level business status. Client code must inspect `status`/response payloads rather than relying solely on `handleResponse` to conclude `success=true`.

### 8.2. Choosing Metric Labels with Bounded Cardinality

Use bounded labels such as:

~~~text
client=partner-order
operation=GetOrder
soap_version=1.1
outcome=soap_fault
~~~

Never use `orderId`, dynamic requestIds, or raw SOAP bodies as metric labels: unbounded cardinality overwhelms monitoring backends and leaks sensitive data.

## 9. Interceptor Chain: Call Order and Stop Conditions

A `WebServiceTemplate` can accept multiple interceptors:

~~~java
template.setInterceptors(new ClientInterceptor[] {
    correlationInterceptor,
    securityInterceptor,
    observationInterceptor
});
~~~

In Spring-WS's standard chain model, request callbacks execute in **registration order**. When handling responses or Faults, the chain typically unwinds in **reverse order**; cleanup follows corresponding lifecycle semantics.

~~~text
Outbound request:
  Correlation -> Security -> Observation -> HTTP send

Inbound response/Fault:
  Observation -> Security -> Correlation -> caller

Completion:
  Runs completion callbacks for interceptors that actually participated.
~~~

**Do not memorize diagrams and skip tests.** When an interceptor returns `false` or throws an exception, downstream interceptors may not run. Specific lifecycle branches vary across Spring-WS versions and how `WebServiceTemplate` short-circuits. Write tests recording callback order on your actual stack.

### 9.1. What Does `handleRequest` Returning `false` Mean?

`false` instructs the framework to **halt further request processing along the chain**. Some client interceptors use it for framework-supported short-circuiting or caching. However, without creating a response or understanding template semantics, callers may get unexpected outcomes instead of a SOAP Fault.

Do not write:

~~~java
@Override
public boolean handleRequest(MessageContext context) {
    return false; // "To return a SOAP Fault" -- this assumption is wrong.
}
~~~

expecting the framework to auto-generate a contract SOAP Fault. To reject a call before sending, raise an explicit client exception or enforce a precondition in the application layer and test actual behavior.

### 9.2. `handleResponse`/`handleFault` Returning `false`

Returning `false` halts further processing along the corresponding interceptor chain. It **does not automatically convert a SOAP Fault into success** or cancel the default Fault resolver.

If an interceptor reads a Fault and returns `false`, verify how it affects downstream callbacks, response decoding, and resolvers. Never use `false` to "swallow errors" without thorough tests.

### 9.3. `afterCompletion` Only Cleans Up Within Its Invocation Scope

If a resource must be closed in **every** scenario, never rely solely on `afterCompletion` assuming it always runs regardless of where errors happen. Failures before the chain starts or incomplete callbacks may skip cleanup.

Manage resources with `try/finally` where opened when APIs require it, or bind them to clear transport lifecycles. Interceptors should avoid holding raw socket/file handles manually.

## 10. SOAP Faults Differ from HTTP and Transport Errors

A SOAP client can fail in many ways:

| Scenario | Symptom | Typically Involved Callback |
|---|---|---|
| Normal SOAP response | SOAP Body holds operation response | `handleResponse` |
| Valid SOAP Fault | SOAP Body contains Fault | `handleFault`, then fault resolution |
| HTTP 404/403 without SOAP Fault | Endpoint/auth/proxy failure | Transport/template exception; `handleFault` not guaranteed |
| Connection timeout | No SOAP response received | Transport exception |
| TLS handshake error | Secure connection failed | Transport exception |
| HTTP 500 containing SOAP Fault | May conform to service's SOAP binding | `handleFault` if recognized |
| Response XML has wrong SOAP version | Envelope cannot be parsed/recognized | Message factory/transport exception |
| JAXB unmarshal error | XML received yet cannot bind to Java type | Mapping-layer exception, possibly after response interceptors |
| Business error inside success payload | Non-Fault response carrying business rejection status | `handleResponse` and application logic |

In SOAP 1.1, HTTP 500 may carry a SOAP Fault; that does not make every HTTP 500 a SOAP Fault. Inspect `Content-Type`, the Envelope, and the template's fault classifier.

### 10.1. Where Does `FaultMessageResolver` Fit?

`WebServiceTemplate` uses a `FaultMessageResolver` to handle SOAP Faults, typically converting Faults into exceptions. For example, Spring-WS provides `SoapFaultMessageResolver` and `SoapFaultClientException`.

General sequence:

~~~text
Remote SOAP Fault
   -> WebServiceTemplate classifies Fault
   -> ClientInterceptor.handleFault(...)
   -> FaultMessageResolver processes (if applied)
   -> Caller receives exception/outcome per policy
~~~

Never document that `handleFault` "fully resolves errors" if the template still runs another resolver. A consistent design uses interceptors for shared telemetry/enrichment while the client adapter handles business exceptions and retry decisions.

### 10.2. SOAP Faults Do Not Automatically Mean Retryable

SOAP 1.1 `Client` and SOAP 1.2 `Sender` fault codes usually indicate caller-side request issues; retrying the exact message is futile. `Server`/`Receiver` may or may not be transient depending on fault details and partner policies.

Never recursively retry inside `handleFault` by calling the template again: that risks infinite loops, duplicate side effects, and broken call counts. Place retries at a layer owning **idempotency keys**, timeout budgets, and clear error classification.

## 11. `WebServiceMessageCallback` vs. `ClientInterceptor`

`WebServiceMessageCallback` serves a single outbound call or request step, whereas `ClientInterceptor` is registered on the template and applies across calls.

`SoapActionCallback` example:

~~~java
import org.springframework.ws.soap.client.core.SoapActionCallback;

Object response = template.marshalSendAndReceive(
    "https://partner.example.test/ws",
    request,
    new SoapActionCallback(
        "urn:example:orders:actions:GetOrder"
    )
);
~~~

`SoapActionCallback` sets the binding's SOAPAction/action; it provides no response/Fault hooks. In SOAP 1.1, SOAPAction is an HTTP header; SOAP 1.2 represents action differently. Always verify against the real WSDL binding.

| Need | Choose |
|---|---|
| Set per-operation SOAPAction | `SoapActionCallback` or equivalent callback |
| Add correlation header to every call on one client | `ClientInterceptor` |
| Generate XML request from Java objects | JAXB/OXM via `WebServiceTemplate` |
| Inspect inbound SOAP Faults on every call | `ClientInterceptor.handleFault` + `FaultMessageResolver` |
| Change HTTP connection timeout | Message sender / HTTP client |
| Configure retry policies | Client adapter/application layer with idempotency |
| Verify WS-Security signatures | Dedicated security interceptor |
| Validate client request/response XSDs | Marshaller/validator at appropriate boundary |

If both a callback and an interceptor **modify the same SOAP Header**, establish processing order and a single source of truth. Never generate `CorrelationId` in two places or silently overwrite SOAPAction.

## 12. Interceptor Ordering When Using WS-Security

Enterprise systems typically coordinate three groups of behaviors:

1. **Observation/telemetry:** measuring duration, classifying outcomes, and managing tracing spans.
2. **Correlation headers:** building partner-permitted SOAP headers for correlation.
3. **WS-Security:** signing/encrypting outbound requests and verifying/decrypting inbound responses per policy.

An ordering to consider:

~~~text
Request:
    Observation -> Correlation -> WS-Security -> Remote server

Response/Fault:
    Remote server -> WS-Security -> Correlation -> Observation
~~~

Rationale:

- Telemetry wraps the full request/response lifecycle rather than only an inner step.
- Correlation headers are created **before signing**.
- Inbound responses are verified by the security interceptor before outer interceptors trust content and record metadata.

Treat this as a **design pattern to verify** on your Spring-WS version and WS-Security library. Callback execution when security validation throws an exception can differ from normal SOAP responses.

### 12.1. A Header Added Before Signing Is Not Automatically Signed

Signers protect only the SOAP parts specified in configuration/policy. Adding `CorrelationId` to the SOAP Header before signing when signature config covers only the Body leaves that header **without integrity protection**.

To meet security requirements properly:

- Specify the exact QName of any SOAP Header requiring protection.
- Configure signature parts and algorithms per partner policy.
- Verify signatures at the receiver with trusted certificates/truststores.
- Test tampering with the Header after signing to prove tampering is caught.
- Enforce replay, timestamp, and key rotation controls as required.

Even when signed, a correlation ID is not authentication; authentication and authorization require separate mechanisms.

### 12.2. Using WSS4J/Spring-WS Security Interceptors

Spring-WS integrates Apache WSS4J via security interceptors in supported modules/versions. Exact packages and settings depend on your Spring-WS/WSS4J release:

~~~java
// Conceptual illustration -- NOT a complete WS-Security setup:
//
// Wss4jSecurityInterceptor security = new Wss4jSecurityInterceptor();
//
// security.setSecurementActions("Timestamp Signature");
// security.setValidationActions("Timestamp Signature");
//
// Production requires crypto properties,
// keystores/truststores, password callbacks,
// signature parts, algorithm policies,
// validity windows, certificate trust,
// replay protection, and error handling.
~~~

Never hard-code private keys, passwords, or tokens in source code or logs. Use enterprise secret management and security policies. TLS protects the HTTP channel while WS-Security protects signed/encrypted SOAP contents; both may be needed.

### 12.3. Logging Before or After Security?

Logging a request after serialization yet before signing can expose business plaintext. Logging after signing captures signatures, tokens, or binary security metadata. On responses, logging before verification risks recording untrusted data; logging after decryption can expose sensitive plaintext.

In production, log **minimal metadata**: client alias, operation, duration, outcome, normalized SOAP fault code, permitted correlation ID, and rounded payload size if helpful. Never log raw requests/responses, secrets, private keys, certificate material, or customer data unless under a tightly controlled diagnostic process.

## 13. `ClientInterceptor` Does Not Automatically Validate XSD

A SOAP client may need to validate:

- **Outbound XML requests** against XSD before sending to a partner.
- **Inbound XML responses** against XSD upon receipt, before mapping to domain objects.

With JAXB/OXM, configuring `Jaxb2Marshaller` with a schema is one option:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class PartnerOrderBindingConfiguration {

    @Bean
    public Jaxb2Marshaller partnerMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.partner.orders.v1"
        );

        marshaller.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );

        return marshaller;
    }
}
~~~

This validates marshal/unmarshal calls **going through this bean**. With multiple client templates, attach the right marshaller and XSD to each client. For `xs:import`/`xs:include`, configure resolvers to load schema dependencies from trusted sources.

**Do not place server-side `PayloadValidatingInterceptor` into `WebServiceTemplate.setInterceptors(...)`.** That class belongs to server endpoint interceptor chains, not client chains. If writing a custom client-side validation interceptor, implement `ClientInterceptor` properly and ensure reading XML does not break single-use streaming sources.

### 13.1. Successful JAXB Marshalling Does Not Prove XSD Compliance

Generated JAXB types can allow Java code to leave required fields null or assign invalid values under custom bindings. Without schema validation, code can marshal contract-violating XML.

Conversely, unmarshalling XML with the right root QName does not prove all facets, cardinalities, or business rules were checked. Prove contract compliance with schema validators and negative XML fixtures derived independently from WSDL/XSD.

### 13.2. Never Transform Business Data Inside Telemetry Interceptors

If a logging interceptor unmarshals and re-marshals requests, it can alter namespace declarations, nil/empty semantics, XML Signatures, or performance while adding zero value to logging.

Keep business payload transformations inside dedicated adapters with compatibility tests. `ClientInterceptor` should focus on **cross-cutting** tasks such as security, headers, tracing, and error observation.

## 14. Designing an Error Policy for SOAP Clients

A client adapter must classify errors so the application layer knows whether to notify users, retry, or raise technical alerts:

~~~text
PartnerOrderClient.getOrder(...)
   |
   +-- SOAP success response
   |      -> JAXB unmarshal
   |      -> check business result
   |
   +-- SOAP Fault
   |      -> handleFault
   |      -> FaultMessageResolver
   |      -> SOAP Fault exception / map app exception
   |
   +-- HTTP / TCP / TLS / timeout
   |      -> transport exception
   |      -> retry if justified and idempotent
   |
   +-- JAXB / schema exception
          -> sign of contract/integration drift
          -> handle as integration incident
~~~

Example adapter calling `WebServiceTemplate`:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.soap.client.core.SoapActionCallback;

public final class PartnerOrderClient {

    private final WebServiceTemplate template;

    public PartnerOrderClient(WebServiceTemplate template) {
        this.template = template;
    }

    public Object getOrder(Object request) {
        try {
            return template.marshalSendAndReceive(
                request,
                new SoapActionCallback(
                    "urn:example:orders:actions:GetOrder"
                )
            );
        } catch (SoapFaultClientException fault) {
            throw new PartnerSoapFaultException(
                "Partner returned SOAP Fault",
                fault
            );
        }
    }
}
~~~

`PartnerSoapFaultException` is an illustrative application-level exception, not a built-in Spring-WS class. This code covers only the SOAP Fault branch; transport and JAXB exceptions require separate production policies.

**Never collapse all exceptions into `null` or fake OK responses.** Callers must distinguish missing responses, Faults, contract mismatches, and business success.

### 14.1. Never Retry Recursively Inside `handleFault`

A `Client`/`Sender` SOAP Fault (bad request) usually cannot be fixed by resending the identical message. A `Server`/`Receiver` Fault may be transient, yet still requires inspecting fault details and partner policies.

Never call `WebServiceTemplate` again from `handleFault` in an uncontrolled retry loop. That can:

- Create nested recursive calls.
- Trigger duplicate transactions for side-effecting operations.
- Corrupt tracing and timeout budgets.
- Obscure which attempt produced the final result.

Retries, circuit breakers, rate limits, and timeout budgets belong in the **client adapter/application layer** that knows whether an operation is idempotent. A `SubmitPayment` timeout may already have executed on the server; retrying without an idempotency key risks double payment.

### 14.2. Transport Timeouts Differ from SOAP Faults

If an HTTPS connection fails during the TLS handshake, the client receives no SOAP Envelope. In that case `handleFault` is not guaranteed to run. Client operation wrappers or transport telemetry must record those exceptions directly.

Do not blame XSD validation when the actual failure was HTTP 404/503, TLS trust, or a SOAP version mismatch.

## 15. Observing SOAP Faults Without Swallowing Errors

Example interceptor recording fault codes/reasons safely:

~~~java
import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapFault;
import org.springframework.ws.soap.SoapMessage;

public final class FaultObservationInterceptor
        extends ClientInterceptorAdapter {

    @Override
    public boolean handleFault(MessageContext context) {

        if (context.getResponse() instanceof SoapMessage soap) {
            SoapBody body = soap.getSoapBody();
            SoapFault fault = body.getFault();

            if (fault != null) {
                // Never log unmasked Fault Detail.
                String reason = fault.getFaultStringOrReason();
                recordFaultClass(reason);
            }
        }

        // Continue chain/fault processing per configuration.
        return true;
    }

    private void recordFaultClass(String reason) {
        // Classify reason only; never use raw text as metric label.
    }
}
~~~

`getFaultStringOrReason()` retrieves descriptive text; because it comes from the partner, never use raw text as a metric label or print it if potentially sensitive. Prefer stable fault codes/QNames from the contract for classification.

Never assume `handleFault` "resolved" the Fault: `FaultMessageResolver` may still throw an exception that the caller must handle.

### 15.1. XML Errors That Are Not SOAP Faults

If a partner returns an HTML error page, a non-SOAP Envelope response, or malformed XML, the message factory may throw an exception before any `SoapFault` object exists. Handle exceptions in wrappers/transport rather than merely counting `handleFault` calls.

With SOAP 1.2, Faults use `Code`/`Reason`; never hard-code SOAP 1.1 `faultcode`/`faultstring` parsing when clients support both versions.

## 16. Should You Modify Responses Inside `ClientInterceptor`?

Minimize editing business payloads here. Before altering XML, ask:

1. Does the XSD/WSDL permit that element/attribute?
2. Is the response signed or encrypted, and does security validation run before/after?
3. Does editing alter QNames, types, `nil`, absent/empty semantics, or element order?
4. Can the JAXB unmarshaller still read the XML afterward?
5. Would that transformation live cleaner and be easier to test in a dedicated mapper/domain adapter?

Keep `ClientInterceptor` for cross-cutting concerns and place business response adaptation in dedicated adapters with XSD validation and regression fixtures.

### 16.1. Reading `Source` Can Consume Streams

Some `WebServiceMessage#getPayloadSource()` implementations return stream-backed sources. Never assume every `Source` can be read multiple times or cast to `DOMSource`. If an interceptor serializes the entire `Source` for logging, subsequent unmarshalling may fail depending on the message factory.

For payload logging, use framework-provided tracing or bounded buffering tested against your actual Spring-WS/XML provider. With sensitive data, metadata-only logging is far safer.

### 16.2. Never Arbitrarily Edit a Signed DOM

Altering namespace declarations, prefixes, element structure, or values can invalidate XML Signatures depending on canonicalization and signed references. Identical business meaning does not guarantee the original signature validates over a rewritten representation.

## 17. Multiple `WebServiceTemplate`s for Multiple Partners

Suppose the application calls:

~~~text
Partner A:
  orders-v1.wsdl
  SOAP 1.1
  Header CorrelationId
  UsernameToken + Timestamp

Partner B:
  billing-v2.wsdl
  SOAP 1.2
  XML Signature + Encryption
  Different namespaces and certificates
~~~

Never share one template and one interceptor set across partners that differ in SOAP version, binding, namespaces, JAXB types, and security policies.

Separated configuration example:

~~~java
@Configuration
public class PartnerSoapClientsConfiguration {

    @Bean(name = "partnerATemplate")
    public WebServiceTemplate partnerA(
            Jaxb2Marshaller partnerAMarshaller,
            ClientInterceptor partnerAObservation,
            ClientInterceptor partnerACorrelation,
            ClientInterceptor partnerASecurity) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(partnerAMarshaller);
        template.setUnmarshaller(partnerAMarshaller);

        template.setInterceptors(new ClientInterceptor[] {
            partnerAObservation,
            partnerACorrelation,
            partnerASecurity
        });

        return template;
    }

    @Bean(name = "partnerBTemplate")
    public WebServiceTemplate partnerB(
            Jaxb2Marshaller partnerBMarshaller,
            ClientInterceptor partnerBObservation,
            ClientInterceptor partnerBSecurity) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(partnerBMarshaller);
        template.setUnmarshaller(partnerBMarshaller);

        template.setInterceptors(new ClientInterceptor[] {
            partnerBObservation,
            partnerBSecurity
        });

        return template;
    }
}
~~~

This skeleton omits URIs, SOAP factories, message senders, and concrete security crypto configuration. When a Spring context contains multiple `ClientInterceptor` or `Jaxb2Marshaller` beans of the same type, use `@Qualifier` and clear bean names so partner configs never get mixed up.

### 17.1. Separate Binding Contexts per Contract

Orders v1 uses QName `{urn:example:orders:v1}GetOrderRequest`. Billing v2 uses a different namespace and potentially SOAP 1.2. Changing the endpoint URI alone cannot capture all differences—select matching bindings, SOAP message factories, actions, and security setups.

### 17.2. Shared Templates with Isolated Per-Call State

A `WebServiceTemplate` can be shared safely across threads once fully configured and immutable at runtime. Interceptor beans can also be shared; keep requestId, start timestamps, and tracing spans on `MessageContext` or a reliable request-scoped carrier.

Never call `template.setInterceptors(...)` inside per-request methods while other threads share the template—that mutates global config and causes race conditions.

## 18. Wiring `ClientInterceptor` with Spring XML

In existing Spring XML projects:

~~~xml
<bean id="orderClientTemplate"
      class="org.springframework.ws.client.core.WebServiceTemplate">

    <property name="defaultUri"
              value="https://partner.example.test/ws"/>

    <property name="marshaller" ref="ordersMarshaller"/>
    <property name="unmarshaller" ref="ordersMarshaller"/>

    <property name="interceptors">
        <list>
            <ref bean="observationInterceptor"/>
            <ref bean="correlationInterceptor"/>
            <ref bean="securityInterceptor"/>
        </list>
    </property>
</bean>
~~~

This is a configuration fragment; referenced beans must be defined and implement `ClientInterceptor`. Ensure your framework version supports these constructors/properties.

The `<ref>` order in the list sets the client chain order. When migrating to Java Config, preserve deliberate ordering, especially for security and correlation.

**Do not confuse** server-side `<sws:interceptors>` with the client's `WebServiceTemplate.interceptors` property. They are separate mechanisms even when one application both provides and consumes SOAP services.

## 19. Testing `ClientInterceptor` with `MockWebServiceServer`

Spring-WS provides `MockWebServiceServer` in `spring-ws-test`. It mocks the **SOAP server** to test a **SOAP client** using `WebServiceTemplate` without connecting to a real partner.

Distinguish clearly:

| Tool | What It Tests |
|---|---|
| `MockWebServiceServer` | `WebServiceTemplate`, client interceptors, outbound requests, inbound responses/Faults |
| `MockWebServiceClient` | Server endpoints, endpoint interceptors, provider-side SOAP handlers |

Using `MockWebServiceClient` to test `ClientInterceptor` callbacks tests the wrong side of the integration boundary.

### 19.1. Testing SOAP Request/Response Without JAXB Objects

Example focusing on client interceptors using XML `Source`:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import java.io.StringWriter;

import javax.xml.transform.stream.StreamResult;

import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class PartnerSoapClientTest {

    @Test
    void sendsExpectedPayloadAndReceivesResponse() {
        WebServiceTemplate template = new WebServiceTemplate();

        template.setInterceptors(new ClientInterceptor[] {
            new ClientCorrelationInterceptor()
        });

        MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

        String request = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String response = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-2048</ord:orderId>
                <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """;

        server.expect(payload(new StringSource(request)))
              .andRespond(withPayload(new StringSource(response)));

        StringWriter output = new StringWriter();

        template.sendSourceAndReceiveToResult(
            "https://partner.example.test/ws",
            new StringSource(request),
            new StreamResult(output)
        );

        server.verify();
    }
}
~~~

This example requires `spring-ws-test`, JUnit 5, and a compatible SOAP message factory. Because it uses payload `Source`s, it tests the template's send/receive chain rather than XJC/JAXB bindings; real suites should also test `marshalSendAndReceive` with generated classes.

`server.verify()` confirms expected requests occurred. This snippet alone does not assert the `CorrelationId` Header, SOAPAction, or Faults; the next sections add those.

### 19.2. Checking SOAP Headers by QName

A custom matcher can iterate over headers:

~~~java
import java.util.Iterator;

import javax.xml.namespace.QName;

import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

// Excerpt inside a custom RequestMatcher:
QName expected = new QName(
    "urn:example:common:v1",
    "CorrelationId"
);

if (!(requestMessage instanceof SoapMessage soap)) {
    throw new AssertionError("Request is not SOAP");
}

boolean found = false;

Iterator<SoapHeaderElement> iterator =
    soap.getSoapHeader().examineAllHeaderElements();

while (iterator.hasNext()) {
    SoapHeaderElement element = iterator.next();

    if (expected.equals(element.getName())) {
        found = true;
        break;
    }
}

if (!found) {
    throw new AssertionError(
        "Missing CorrelationId with expected QName"
    );
}
~~~

This is an **illustrative matcher body**, not a standalone Java test class: `requestMessage` comes from Spring-WS's `RequestMatcher`. It checks QName (namespace URI + local name) without forcing prefix `com`.

When testing signed headers, asserting header presence **is not enough**: verify WS-Security signature parts and validate the signature. An unprotected header can be tampered with in transit in environments lacking integrity protection.

### 19.3. Recording Callback Order

Create a test-only interceptor:

~~~java
import java.util.List;

import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;
import org.springframework.ws.context.MessageContext;

public final class RecordingInterceptor
        extends ClientInterceptorAdapter {

    private final String name;
    private final List<String> events;

    public RecordingInterceptor(
            String name,
            List<String> events) {
        this.name = name;
        this.events = events;
    }

    @Override
    public boolean handleRequest(MessageContext context) {
        events.add(name + ".request");
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        events.add(name + ".response");
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        events.add(name + ".fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context,
            Exception ex) {
        events.add(name + ".completion");
    }
}
~~~

In a sequential test:

~~~java
List<String> events = new java.util.ArrayList<>();

template.setInterceptors(new ClientInterceptor[] {
    new RecordingInterceptor("A", events),
    new RecordingInterceptor("B", events)
});
~~~

After a successful request, request callbacks typically record `A.request` then `B.request`, while responses unwind in reverse. Inspect completion callbacks empirically to verify behavior on your Spring-WS version.

Write separate tests for:

1. Both interceptors return `true`.
2. Interceptor A returns `false` on request.
3. Interceptor B throws an exception on request.
4. Normal SOAP response.
5. SOAP Fault.
6. Transport timeout or connection failure.
7. JAXB unmarshal error on response.

Never test only one happy path and assume every path calls `afterCompletion` or `handleFault`.

### 19.4. Testing SOAP Faults and `FaultMessageResolver`

`MockWebServiceServer` provides response creators for SOAP Faults. Comprehensive tests should:

- Simulate a Fault caused by a contract-invalid request.
- Ensure `handleFault` runs on relevant interceptors.
- Ensure `handleResponse` does not record it as a success.
- Verify default/custom `FaultMessageResolver` turns Faults into exceptions or outcomes per policy.
- Verify telemetry classifies Faults safely.
- Trigger a non-SOAP Fault (e.g., transport error) to confirm wrappers still record failures.

Never treat `handleFault` as a place to auto-retry or fabricate fake responses; partner SOAP Faults must map to clear business/technical exceptions in the client adapter.

### 19.5. Concurrency Tests to Catch Shared Mutable State

A multi-threaded test can dispatch concurrent requests, each with its own correlation ID. Assertions should verify:

- Every request carries exactly one `CorrelationId` header.
- One request's ID never leaks into another request's response or metrics.
- No interceptor mutable field stores `currentOrderId` or `currentCorrelationId`.
- `MessageContext` stays isolated per call.
- Metrics do not use orderIds or UUIDs as high-cardinality labels.

If `MockWebServiceServer` is inconvenient for concurrency, use a fake transport or isolated local integration environment; never load-test against a partner's production environment without prior agreement.

## 20. Contract-First and Cross-System Interoperability

Spring-WS often calls SOAP partners implemented in .NET, Java EE/Jakarta, or ESBs. When one side modifies interceptors, compatibility bugs commonly come from:

- Changed SOAP Header QNames.
- Modified payload namespaces or local names.
- SOAP 1.1/1.2 mismatches in `Content-Type`/Envelope.
- SOAPAction mismatching the WSDL binding.
- WS-Addressing Action differing from SOAPAction and left unhandled.
- `mustUnderstand` requiring a header processor the partner lacks.
- WS-Security using untrusted certificates or wrong signature parts.
- Client v1 JAXB bindings failing on responses with new v2 namespaces/enums.
- An interceptor reading and re-serializing XML altering `nil`/absent/empty semantics.

**Even adding a SOAP Header can be a breaking change** if the partner rejects undeclared headers, rejects `mustUnderstand`, or requires headers to be signed.

Therefore, after modifying chains, test not just payload XSDs but also **Envelopes, Headers, SOAPAction, WS-Security policies, and Faults**. Whenever possible, test with an independent client/tool rather than sharing the provider's generated classes, preventing both sides from masking the same drift.

### 20.1. WSDL/XSD Is the Contract; Interceptors Are Implementation

Changes to logging or metrics must never alter `targetNamespace` or WSDL operations. If the team must evolve XSD/WSDL to carry new business data, version the contract with compatibility tests instead of hiding contract changes inside `ClientInterceptor`.

For instance, renaming `GetOrderRequest` to `FindOrderRequest` changes the root QName; never "fix" it by intercepting legacy client XML and renaming elements in an uncontrolled interceptor.

## 21. Performance and Resource Bounds

Longer interceptor chains add overhead. Lightweight metadata operations are inexpensive, yet cost rises sharply when:

- Serializing entire requests/responses repeatedly for logging.
- Re-parsing XML inside every interceptor.
- Recompiling XSDs or reloading keystores on every request.
- Running heavy XPath expressions over large DOMs.
- Signing and encrypting large XML payloads.
- Shipping logs over the network synchronously on request threads.
- Issuing unbounded recursive retries.

Principles:

1. Initialize stable configuration resources at startup.
2. Never recompile XSDs per SOAP request when safe reuse is possible.
3. Use `MessageContext` for per-call metadata.
4. Enforce payload size limits, XML depth limits, and timeouts.
5. Record telemetry by outcome and operation, avoiding sensitive data.
6. Measure p50/p95/p99 latency, CPU, memory, Faults, and error rates.
7. Separate security overhead from business logic when benchmarking.
8. Never retain whole SOAP bodies in singleton fields or uncleaned `ThreadLocal`s.

### 21.1. XML Parser Security Also Matters on the Client

XML returned by partners is untrusted external input, even over TLS with certificates. Client SOAP message factories, JAXB, validators, and transformers must guard against XXE/external entities, untrusted schema fetches, and resource exhaustion. Never rely on an interceptor to protect every parser in the pipeline.

## 22. Common Errors and Troubleshooting

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Interceptor does not run | Attached to wrong template or overwritten by another `setInterceptors` | Bean wiring, interceptor array, tests |
| SOAP header missing | Wrong QName, factory, or overwritten by callback | `SoapMessage`, QName, mock matchers |
| Correlation IDs mixed up | Shared mutable field in singleton | Per-call `MessageContext` properties |
| SOAP Fault counted as success | Only implemented `handleResponse` | Add `handleFault` and fault tests |
| TLS timeout skips `handleFault` | No SOAP Fault response received | Wrapper/transport metrics |
| Adding WSS4J causes failures | Signed parts, trust/certs, or interceptor ordering | Policy, keystore, security tests |
| Server reports wrong SOAPAction | Action callback/binding mismatch | WSDL, SOAP version |
| Response triggers unexpected element error | Wrong QName/XSD/JAXB version | WSDL/XSD, `JAXBContext`, payload |
| Only Partner B fails | Reusing Partner A's template or interceptors | Per-partner configuration |
| Logging slows down the client | Repeated XML serialization | Sampling, metadata-only logging |
| `afterCompletion` misses some errors | Exception occurred before/outside chain | Adapter/transport observation |
| Server returns `MustUnderstand` Fault | New mandatory header not understood by partner | SOAP header policy/roles |
| Unit tests pass, partner still fails | Tested Body only, not Headers/Action/TLS | HTTP SOAP integration |

### 22.1. Procedure to Debug a Real Issue

Suppose `GetOrder` worked before adding a Correlation interceptor, after which the partner starts returning SOAP Faults:

1. Confirm interceptors are wired onto the right `WebServiceTemplate`.
2. Compare WSDL payload root QNames and SOAPAction before/after the change.
3. Check header QName by URI/local name, not prefix.
4. Confirm whether the partner accepts or requires that header.
5. With WS-Security, verify whether the header is signed per policy and certificates are trusted.
6. Inspect fault codes/details under policies prohibiting sensitive data exposure.
7. Use `MockWebServiceServer` to verify outbound Envelope, Body, and Headers.
8. Run integration tests against an approved partner test environment, never casually against production.
9. Never set `handleFault=false` or disable WS-Security just to suppress errors.

## 23. Practice Exercise: `GetOrderClient` with Telemetry and WS-Security

Design a client calling `GetOrder` with the contract in section 4:

1. Generate JAXB bindings from XSD/WSDL or use `Source` fixtures for initial tests.
2. Initialize `WebServiceTemplate` with matching JAXB marshaller/unmarshaller.
3. Write `ClientCorrelationInterceptor` adding `{urn:example:common:v1}CorrelationId`.
4. Write `ClientObservationInterceptor` storing start time and outcome per `MessageContext`.
5. Add a WS-Security interceptor per partner policy (never hard-code secrets).
6. Choose ordering so the header is added before signing and responses are verified before trusting content.
7. Add `SoapActionCallback` per WSDL binding when needed.
8. Test outbound Body and SOAP Headers with `MockWebServiceServer`.
9. Test normal responses, SOAP Faults, and transport exceptions separately.
10. Test callback ordering across request/response/Fault and `false` branches.
11. Test concurrency to verify correlation IDs never mix.
12. Test that v2 QName responses are rejected when the client binding supports only v1.
13. Measure telemetry/security overhead on representative payload sizes.
14. Test the client over HTTPS and certificate trust in a valid test environment.

**Completion criteria:** Client sends contract-valid XML, SOAP headers match QNames/policies, interceptor order is verified, errors are classified, zero shared mutable per-call state exists, and sensitive payloads are never leaked.

## 24. Checklist Before Deploying `ClientInterceptor`

- [ ] Distinguished client-side `ClientInterceptor` from server-side `EndpointInterceptor`.
- [ ] Each interceptor owns a clear cross-cutting responsibility.
- [ ] `WebServiceTemplate` has matching JAXB bindings, SOAP factory, sender, URL, and actions.
- [ ] Interceptor array is declared in deliberate order.
- [ ] `handleRequest` preserves QNames, XML Schemas, and SOAP headers.
- [ ] `handleResponse` does not blindly equate every SOAP response with business success.
- [ ] `handleFault` observes Faults without swallowing resolver exceptions.
- [ ] `afterCompletion` cleans up safely; errors outside the chain have wrapper/transport metrics.
- [ ] Never use `false` for short-circuiting without testing actual semantics.
- [ ] Per-call correlation/tracing avoids mutable singleton fields.
- [ ] SOAP Headers and `mustUnderstand`/signed parts match partner policies.
- [ ] WS-Security, certificate trust, key rotation, and TLS are configured properly.
- [ ] Never log raw SOAP Bodies, tokens, passwords, private keys, or sensitive Fault Details.
- [ ] Retries have timeout budgets and idempotency policies, never recursively inside `handleFault`.
- [ ] Outbound requests and inbound responses have XSD/WSDL validation tests.
- [ ] `MockWebServiceServer` tests cover payloads, headers, chain order, and Faults.
- [ ] HTTP/TLS transport tests and interoperability tests exist where needed.
- [ ] Metrics cardinality, latency, CPU, memory, and concurrency are measured.

## 25. Key Takeaways

- **`ClientInterceptor` is the client-side extension point of `WebServiceTemplate`** with four hooks: request, response, Fault, and completion.
- **Callback order affects security:** correlation headers must be added before signing, and inbound responses verified per policy.
- **`MessageContext` holds per-call state**, preventing cross-thread data contamination.
- **SOAP Faults differ from transport/JAXB/schema exceptions**; Fault-observing interceptors do not replace `FaultMessageResolver`.
- **JAXB/OXM, XSD validation, SOAPAction, TLS, and WS-Security are separate layers**; never cram everything into one interceptor.
- **Contract-first always sets the boundary:** any Header/Body/Action/security policy change must verify WSDL/XSD and partner compatibility.

**Self-check question:** You have three interceptors: `Observation`, `Correlation`, and `Security`. The partner requires the `CorrelationId` Header to be signed, and responses must pass signature verification before the application trusts the data. In what order will you register the three interceptors? When the partner returns a SOAP Fault due to an invalid signature, which callbacks may execute, and which may not run when an error happens during the TLS handshake? List at least three tests to verify behavior and avoid swallowing errors.
