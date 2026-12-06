# handleRequest, handleResponse, handleFault, and afterCompletion

When building **contract-first** SOAP services with Spring Web Services (Spring-WS), endpoints focus on business processing from XML conforming to XSD/WSDL. However, tasks such as authentication, schema validation, timing, tracing, and observing SOAP Faults must be applied consistently across many operations. **`EndpointInterceptor`** provides an extension point to participate in the processing lifecycle of a SOAP message already routed to an endpoint.

This lesson belongs to the **Interceptors** chapter of the `SPRING_WEB_SERVICES` module and explains the four callbacks **`handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`** in detail: when they are called, their return values, ordering across multiple interceptors, cases where they are not called as expected, and how to use them with JAXB, SOAP clients, SOAP Faults, XSD validation, WS-Security, certificates, and enterprise integration testing.

> **Core Principle:** An interceptor is neither an endpoint nor a substitute for XSD, exception resolvers, or authentication policies. It participates in the **SOAP pipeline** at well-defined moments, with permissions to read/inspect or affect the message depending on the API and configuration. A callback returning `true` does not mean the request is valid, and a callback returning `false` does not automatically produce a SOAP Fault.

## 1. Where Does an Interceptor Sit in a SOAP Service?

A Spring-WS server receives HTTP requests via `MessageDispatcherServlet`, builds a SOAP message through a message factory, selects an endpoint from an `EndpointMapping`, and invokes an endpoint adapter. Interceptors are attached to the endpoint's execution chain to perform cross-cutting processing.

```mermaid
flowchart TD
    A["Client sends SOAP Envelope over HTTP(S)"] --> B["Servlet / SOAP MessageFactory"]
    B --> C["EndpointMapping resolves endpoint"]
    C --> D["EndpointInterceptor chain: handleRequest"]
    D --> E{"Allow continuation?"}
    E -->|"true"| F["@Endpoint + JAXB/Source adapter"]
    E -->|"false"| X["Stop current request path"]
    F --> G{"Outcome"}
    G -->|"Normal response"| H["handleResponse"]
    G -->|"SOAP Fault"| I["handleFault"]
    H --> J["afterCompletion / finish dispatch"]
    I --> J
    X --> K["Terminate per configured flow"]
    J --> L["HTTP SOAP response if present"]
    K --> L
```

This diagram shows only **typical cases**. Exceptions thrown before endpoint mapping, while parsing the SOAP Envelope, or at the transport layer can prevent interceptors from ever running. An exception inside the adapter/endpoint can also be converted into a SOAP Fault by an exception resolver; in that case, the actual callback sequence depends on the error resolution outcome and how the dispatcher handles the response.

### Distinguishing Similar-Sounding Mechanisms

| Mechanism | Primary Responsibility | Do Not Confuse With |
| --- | --- | --- |
| `Servlet Filter` | Processes HTTP requests/responses before or outside the SOAP dispatcher | Interceptor bound to a SOAP endpoint |
| `MessageDispatcherServlet` | Receives HTTP requests and dispatches Spring-WS processing | Business callbacks of an interceptor |
| `EndpointMapping` | Locates endpoints by QName, SOAPAction, or other mechanisms | XSD validator and SOAP security |
| **`EndpointInterceptor`** | Participates in the request/response/fault lifecycle of a resolved endpoint | Spring MVC REST `HandlerInterceptor` |
| `EndpointExceptionResolver` | Converts certain exceptions into SOAP Faults | `handleFault` used to observe/process an existing fault |
| `ClientInterceptor` | Processes messages on the **SOAP client side** in `WebServiceTemplate` | `EndpointInterceptor` running on the **server** |
| `Wss4jSecurityInterceptor` / schema validator | Specialized interceptors for WS-Security and XSD checking | Custom-written audit interceptor |

**Key point:** A bean with `@Endpoint` and `@PayloadRoot` alone does not automatically enable interceptors. Interceptors must be **registered into the endpoint chain** via appropriate Spring-WS configuration.

## 2. API and Contract of the Four Callbacks

The server-side interface is declared in Spring-WS:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public class ExampleInterceptor implements EndpointInterceptor {
    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) throws Exception {
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext messageContext, Object endpoint) throws Exception {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext messageContext, Object endpoint) throws Exception {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception ex) throws Exception {
        // No boolean return.
    }
}
```

Quick reference table:

| Callback | Phase | Return | Practical Meaning |
| --- | --- | --- | --- |
| `handleRequest` | Before the endpoint adapter invokes the request-handling method | `boolean` | `true` lets the pipeline continue; `false` halts normal continuation |
| `handleResponse` | When the pipeline has an eligible normal SOAP response | `boolean` | `true` continues response processing steps; `false` can stop subsequent response callbacks |
| `handleFault` | When the pipeline is processing a SOAP Fault response | `boolean` | `true` continues fault callbacks; `false` can stop subsequent fault callbacks |
| `afterCompletion` | After the relevant dispatch finishes, for interceptors eligible to be called | `void` | Used for metrics, cleanup, and error observation; not a place to return a new response |

All three callbacks returning `boolean` can throw `Exception`. However, **exceptions should not be used as normal control-flow routing**, and you should not assume every exception thrown by an interceptor will be converted into the same style of SOAP Fault across all configurations.

The `endpoint` parameter is the endpoint object resolved by the dispatcher. For annotation-based endpoints, it may be an object representing the endpoint method; **do not blindly cast it to your application's `@Endpoint` class**.

## 3. Understanding the Lifecycle Through Concrete Scenarios

### 3.1. Valid Request and Endpoint Returns a Response

Suppose three interceptors are applied in order `A`, `B`, and `C`. A typical execution path:

```text
Client -> SOAP Message -> EndpointMapping
A.handleRequest()   -> true
B.handleRequest()   -> true
C.handleRequest()   -> true
Endpoint is invoked, creates response
C.handleResponse()  -> true
B.handleResponse()  -> true
A.handleResponse()  -> true
... eligible afterCompletion callbacks ...
Client receives SOAP response
```

Normally, request callbacks are traversed in **registration order**, while response/fault callbacks run in **reverse order** for interceptors that validly participated. `afterCompletion` behavior should also be verified against your specific version and callback stage. Do not rely on callback order to pass a one-shot XML source across multiple interceptors without a replay policy.

### 3.2. Endpoint Returns a SOAP Fault

```text
A.handleRequest -> B.handleRequest -> C.handleRequest
Endpoint or error-handling mechanism creates SOAP Fault response
C.handleFault -> B.handleFault -> A.handleFault
... complete eligible callbacks ...
```

In this case, **`handleFault`** is the right branch to detect/observe the SOAP Fault. The endpoint does not have to throw an exception outward: it may return a fault via framework mechanisms. Conversely, not **every exception** leads to `handleFault`, because errors can happen before the dispatcher or before a SOAP Fault response is created.

### 3.3. `handleRequest` Returns `false`

```text
A.handleRequest -> true
B.handleRequest -> false
Stop continuation through downstream interceptors / normal endpoint
Terminate per dispatcher and existing response (if any)
```

`false` is merely a pipeline **short-circuit** signal. It **does not automatically generate error XML**, set an HTTP status, or guarantee which response/fault/afterCompletion callbacks will run. If the goal is to reject a request with a SOAP Fault, create the fault via framework APIs or use a dedicated interceptor/exception resolver and **test the exact short-circuit path**.

### 3.4. Endpoint Throws an Exception

If an endpoint throws a business error, an adapter or exception resolver can turn it into a SOAP Fault. Once a Fault exists, the pipeline can execute `handleFault`. If the error happens before an endpoint chain exists or is not resolved into a SOAP response, some callbacks may be skipped.

`afterCompletion(..., Exception ex)` is helpful for observing errors, but `ex == null` **is not sufficient to conclude the request succeeded in business terms**. A SOAP Fault may have been created and handled normally, or the rejection may no longer be represented as an exception at that stage.

## 4. End-to-End SOAP Contract Example

An order service publishes a document/literal WSDL 1.1 with an XSD defining `GetOrderRequest` and `GetOrderResponse`. To focus on interceptors, we use a condensed XSD:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="https://example.com/orders/v1"
           targetNamespace="https://example.com/orders/v1"
           elementFormDefault="qualified">

    <xs:element name="GetOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:positiveInteger"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

A matching SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.com/orders/v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

The payload root element is QName `{https://example.com/orders/v1}GetOrderRequest`, distinct from the HTTP URL `/ws` or the Java method name `getOrder`. `@PayloadRoot` maps that request to the endpoint; interceptors handle common concerns around the call.

**XSD-valid does not mean the request is authorized to query order 42.** The service must still authenticate, enforce tenant/resource authorization, apply WS-Security where required, and return business SOAP Faults when needed.

## 5. Complete Implementation of a Timing and Outcome Interceptor

An audit interceptor should record the start time in `handleRequest`, classify the outcome in `handleResponse` or `handleFault`, and finalize timing in `afterCompletion`. Avoid per-request mutable instance fields: an interceptor bean is usually a **singleton** shared concurrently across multiple threads.

Java example (using SLF4J; assuming appropriate Spring-WS dependencies):

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class SoapAuditInterceptor implements EndpointInterceptor {
    private static final Logger log =
            LoggerFactory.getLogger(SoapAuditInterceptor.class);

    private static final String START =
            SoapAuditInterceptor.class.getName() + ".startNanos";
    private static final String OUTCOME =
            SoapAuditInterceptor.class.getName() + ".outcome";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        context.setProperty(START, System.nanoTime());
        context.setProperty(OUTCOME, "request-started");
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME, "soap-response");
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        context.setProperty(OUTCOME, "soap-fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        Object start = context.getProperty(START);
        long elapsedMs = start instanceof Long
                ? (System.nanoTime() - (Long) start) / 1_000_000L
                : -1L;

        Object result = context.getProperty(OUTCOME);
        String outcome = ex != null
                ? "dispatch-exception"
                : String.valueOf(result);

        // Do not log Body contents, tokens, or raw SOAP Header strings.
        log.info("soap.outcome={} durationMs={} endpointType={}",
                outcome,
                elapsedMs,
                endpoint == null
                        ? "unresolved"
                        : endpoint.getClass().getSimpleName());
    }
}
```

Why use `MessageContext#setProperty`?

- It holds **state for a single message exchange**, avoiding race conditions between concurrent requests on the same singleton bean.
- Callbacks applied to the same message can read back the start time and outcome.
- Eliminates the need for a global `HashMap` keyed by thread or request ID; prevents leaks if a global map is not cleaned up.
- `System.nanoTime()` is better suited for measuring elapsed duration than `currentTimeMillis()`, which can jump with system clock adjustments.

### Limitations of This Audit Example

1. `afterCompletion` only applies to interceptors **that were applied and eligible to receive callbacks**. SOAP/HTTP parsing errors before endpoint mapping may fall outside this scope; comprehensive observability requires transport or filter logging/metrics as well.
2. `OUTCOME` may still be `request-started` if the request short-circuits or has no response. Accurate classification requires also checking `messageContext.hasResponse()` and Fault state rather than inferring from `ex == null`.
3. Do not use `System.nanoTime()` to generate timestamps for business logs; use wall-clock time provided by your observability system.
4. The example logs minimal metadata. With personal data, even method names, tenant IDs, or correlation IDs may require masking/retention policies.
5. For distributed tracing correlation, integrate with standard observability APIs rather than building a custom trace system solely from logs.

## 6. Registering Interceptors in Spring-WS

In Spring-WS, interceptors can be registered in endpoint configuration using `WsConfigurer#addInterceptors` together with `@EnableWs`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapInterceptorConfiguration implements WsConfigurer {

    @Bean
    public SoapAuditInterceptor soapAuditInterceptor() {
        return new SoapAuditInterceptor();
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(soapAuditInterceptor());
    }
}
```

This example assumes the application already registers `MessageDispatcherServlet`, annotated endpoints, and the components needed to process SOAP. Registering here does not automatically create the `/ws` URL or publish a WSDL. If a Spring Boot starter already configures the servlet, avoid registering a duplicate servlet.

**Note:** In applications using different versions of Spring Boot/Spring-WS, annotation-based configuration and auto-configured beans may differ. After deployment, verify that the interceptor list is **actually attached to the endpoint chain**, not just present as beans in the application context.

### Applying Only to a Subset of Endpoints

Not every interceptor needs to run for every operation. For instance, general auditing can apply broadly while a specialized policy applies only to one business group. Spring-WS offers conditional interceptors or endpoint-mapping interceptors depending on version/configuration; choose mechanisms based on QName, annotations, or endpoints supported by the framework.

Avoid writing conditions by parsing the **entire SOAP Body** inside `handleRequest` just to identify the operation: doing so can consume a one-shot XML stream and prevent the endpoint from reading the payload afterward.

## 7. `handleRequest`: Checks Before Invoking the Endpoint

`handleRequest` is the right place for tasks that must occur **before business processing**, such as:

- Recording the start time and normalized correlation metadata.
- Checking a contract-context policy independent of service logic.
- Rejecting a request when a verified constraint is violated.
- Triggering built-in steps like XSD validation or WS-Security validation through dedicated interceptors.

It is **not** the place to blindly trust SOAP Headers like `Role=ADMIN` or `TenantId=tenant-b` to grant permissions. A header value may be XSD-valid while still being false with respect to identity/authorization.

### What Does `true` Mean?

`return true` means this interceptor lets the pipeline continue. It does **not** mean:

- The message has passed all subsequent interceptors.
- The endpoint will definitely be invoked.
- The XSD is valid if no validator has run yet.
- The sender has been authenticated.
- The final response will succeed.

### What Does `false` Mean?

`return false` means declining to continue the normal processing chain at that point. By itself, it does not create a Fault or set a specific response. An interceptor wishing to reject with a SOAP Fault must prepare the response using framework-supported APIs.

Illustrative example creating a Fault when a checked condition is invalid:

```java
import java.util.Locale;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

public boolean handleRequest(
        MessageContext context, Object endpoint) throws Exception {

    if (requestIsAcceptedByVerifiedPolicy(context)) {
        return true;
    }

    SoapMessage response = (SoapMessage) (
            context.hasResponse()
                    ? context.getResponse()
                    : context.createResponse());

    response.getSoapBody().addClientOrSenderFault(
            "Request does not satisfy the published policy",
            Locale.forLanguageTag("en"));

    return false;
}
```

This is a **fragment**, not a complete class: `requestIsAcceptedByVerifiedPolicy` is an application-designed method and must rely on **verified data**, not raw headers. The fragment assumes the response message factory supports SOAP, no Fault exists yet, and creating a response at this stage is supported; real code should check the message type, whether a response already exists, and security policies. Do not return a fault for the wrong SOAP version or overwrite an existing Fault.

**Important:** Creating a Fault and returning `false` can affect which subsequent callbacks execute. Never assume `handleFault` on the interceptor itself is always called the same way as for endpoint-generated Faults. Test short-circuiting with your **actual message factory and Spring-WS version**.

## 8. `handleResponse`: Observing and Checking the Outbound Path

When the endpoint produces a **normal SOAP response**, `handleResponse` can participate in outbound processing. Example:

```java
@Override
public boolean handleResponse(
        MessageContext context, Object endpoint) {
    context.setProperty("business.responseKind", "normal");
    // Can record metrics, inspect metadata, or let validators process it.
    return true;
}
```

Sensible tasks here:

1. Recording that a response was generated and measuring duration before completion.
2. Checking the response contract against XSD via a dedicated interceptor.
3. Adding or handling contract-allowed SOAP Headers using Spring-WS APIs.
4. Observing non-sensitive attributes such as QName, size, or security status if the implementation allows safe access.

Do not turn `handleResponse` into a place to "patch XML so it passes the validator." If a JAXB object lacks a required field or the response has the wrong namespace, fix the **response model/marshalling** and contract at the source. Automatically injecting ungrounded values can corrupt business data.

### `handleResponse` Does Not Necessarily Run for Every Request

Cases to watch out for:

- The request was blocked in `handleRequest`.
- The endpoint generated a SOAP Fault.
- The operation is one-way or has no response per contract.
- An error occurred before an endpoint was selected.
- An earlier interceptor halted response callbacks.

Therefore, do not rely solely on `handleResponse` to "ensure resources are released"; cleanup belongs in an appropriate final stage such as `afterCompletion`, combined with resource ownership where streams are opened.

## 9. `handleFault`: Handling When a SOAP Fault Exists

`handleFault` is typically used to observe a **SOAP Fault response** and handle cross-cutting concerns related to Faults. Example classifying Fault codes without logging sensitive Fault details:

```java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapMessage;

@Override
public boolean handleFault(
        MessageContext context, Object endpoint) {
    if (context.hasResponse()
            && context.getResponse() instanceof SoapMessage) {
        SoapMessage soap = (SoapMessage) context.getResponse();
        if (soap.getSoapBody().hasFault()) {
            context.setProperty("business.outcome", "soap-fault");
            // Can record metrics based on fault code after filtering data.
        }
    }
    return true;
}
```

This example assumes the code lives inside a class implementing `EndpointInterceptor`; `getResponse()` is not guaranteed to be SOAP in every context, so check its type first. Do not log full `faultstring` and `detail` values by default, as they may contain business or identifying data.

### SOAP Faults vs. Java Exceptions

| Scenario | SOAP Fault Present? | Can `handleFault` Participate? |
| --- | --- | --- |
| Endpoint returns normal XML response | No | Normal branch is `handleResponse` |
| Endpoint/exception resolver creates SOAP Fault | Yes | Usually yes if the fault belongs to a pipeline with an endpoint chain |
| XML parser fails before endpoint mapping | Not guaranteed | Not guaranteed |
| TLS error or network drop before SOAP is read | No SOAP Fault from server | No |
| `handleRequest` creates a Fault and returns `false` | Possibly yes | Depends on how the dispatcher handles short-circuiting; must be tested |
| Business exception converted to Fault by resolver | Yes | Possibly, depending on version's response/exception handling |

**Do not use `handleFault` as a catch-all `catch` block for every exception**. It is a callback for processing Fault messages; to convert exceptions into Faults with a stable contract, use `EndpointExceptionResolver` or appropriate fault-specific framework APIs.

### Do Not Overwrite Fault Codes Carelessly

SOAP 1.1 typically distinguishes `Client` and `Server`; SOAP 1.2 uses `Sender` and `Receiver`, and has its own `Code`, `Reason`, and `Detail` structure. `MustUnderstand` is a protocol error with a dedicated fault code.

An observing interceptor should not "change everything to Server" just for easier reporting: otherwise, the client can no longer distinguish errors in its own request from service-side errors. Especially with WS-Security, fault details must follow the profile and must not leak certificate/token details.

## 10. `afterCompletion`: Final Tasks and Limitations to Remember

On supported execution paths, `afterCompletion` is suited for:

- Recording duration metrics and final outcomes.
- Clearing diagnostic state added to the context by the interceptor.
- Properly closing a tracing span that was opened.
- Releasing resources **actually owned by the interceptor**, if ownership was not handed over to the framework.

Example:

```java
@Override
public void afterCompletion(
        MessageContext context, Object endpoint, Exception ex) {
    Object start = context.getProperty("request.startNanos");
    if (start instanceof Long) {
        long elapsed = System.nanoTime() - (Long) start;
        // Record metric in one place to avoid double counting.
        recordLatencyNanos(elapsed);
    }
    if (ex != null) {
        recordDispatchFailure(ex.getClass().getSimpleName());
    }
    context.removeProperty("request.startNanos");
}
```

`recordLatencyNanos` and `recordDispatchFailure` are illustrative methods provided by the application. Use the same property key in `handleRequest` if placing this fragment in a real class.

**Avoid four misconceptions:**

1. `afterCompletion` is not guaranteed to run for errors at **every layer**: TLS, filters, XML parsing before endpoint mapping, or interceptors never applied fall outside its reach.
2. `ex == null` does not prove the SOAP response had no Fault; the Fault may have already been resolved into a response.
3. Never close an `InputStream` or `Source` handed to a marshaller/serializer if the framework **has not finished using it**; clarify resource ownership and serialization timing.
4. Do not attempt to rewrite a successful SOAP Body from `afterCompletion`: it is a finalization phase, not a business response-creation method.

For audit requirements that must cover **every** HTTP request, including requests blocked prior to SOAP mapping, combine Servlet Filters/transport telemetry alongside endpoint interceptors.

## 11. Ordering with Multiple Interceptors

Suppose an application registers:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(traceInterceptor);
    interceptors.add(schemaValidator);
    interceptors.add(securityInterceptor);
}
```

This is a **configuration fragment**; the variables are injected beans and the code is not meant to prescribe one fixed security/validation order for all systems. Order in the list affects both the request chain and the response path.

A common model:

```text
Request:
    trace.handleRequest
      -> validator.handleRequest
        -> security.handleRequest
          -> endpoint

Normal response:
    security.handleResponse
      -> validator.handleResponse
        -> trace.handleResponse

Fault response:
    security.handleFault
      -> validator.handleFault
        -> trace.handleFault

Completion:
    cleanup / afterCompletion for eligible interceptors
```

When `validator.handleRequest` returns `false`, downstream interceptors may **not be applied**. When a response/fault callback returns `false`, subsequent callbacks on the reverse path may stop. Exception/short-circuit cases alter exact callback ordering compared to the happy path; that is why testing matters, not just drawing diagrams.

### Considering Validation and Security Order

Ordering must be designed around **your application's security policies and needs**:

- Size limits and dangerous-XML protections belong early at the transport/parser layer.
- WS-Security validation should occur before executing business logic based on identity/authorization.
- XSD validation and SOAP message parsing may need coordination with verifying/transforming signed or encrypted content.
- Audit/tracing should not read or modify XML nodes in ways that consume streams, break signatures, or write tokens to logs.
- If data must be decrypted before schema validation, design the order around the actual security flow rather than forcing a simplistic diagram order.

No single `trace → XSD → WS-Security` order fits every profile. Identify **post-decryption messages, signature-verified nodes, signed data regions**, and parts allowed to change.

## 12. Integrating `PayloadValidatingInterceptor`

Spring-WS provides a dedicated interceptor to validate payloads against an XSD. Configuration example (assuming a valid, loaded `XsdSchema` bean):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
public class OrderSchemaValidationConfiguration {

    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean
    public PayloadValidatingInterceptor payloadValidatingInterceptor(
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

This interceptor still has to be **registered into the endpoint chain**; merely creating the bean is not enough. `setValidateRequest(true)` checks request payloads against the schema, while `setValidateResponse(true)` catches server responses that violate the contract.

**Scope:** Payload validation generally focuses on the SOAP Body and does not prove that SOAP Headers were authenticated or signed. Schema-valid XML can still violate tenant permissions, WS-Security, or business state.

If the XSD imports/includes other files, ensure resolvers and resources load properly from the classpath/JAR/deployment. When a schema fails, disabling validation to let requests pass is not a safe fix.

## 13. WS-Security Interceptors and Trust Boundaries

A SOAP Header containing `wsse:Security` may carry certificates, tokens, signatures, timestamps, or encrypted data. Spring-WS provides WS-Security integration mechanisms (such as `Wss4jSecurityInterceptor` in compatible versions). Its job is to verify configured policies, **not merely check for the presence of an XML element**.

| Item | How It Should Be Handled |
| --- | --- |
| Username/token | Verify against a trusted source; check validity/audience/issuer as appropriate |
| XML signature | Verify algorithm, key/certificate, trust policy, and **which nodes were actually signed** |
| Timestamp | Check time bounds, clock skew, and replay policies |
| Client-declared tenant/role | Cross-check against verified principal and operation/resource permissions; never authorize from raw headers |
| SOAP Body after signing/decryption | Ensure the endpoint uses the exact verified content, preventing signature wrapping |
| Error detail | Never expose tokens, private keys, keystore paths, or stack traces in SOAP Faults |

A custom `handleRequest` reading `TenantId` should treat it only as an **untrusted hint** prior to authentication; afterward it must be checked against the verified principal. Never treat `@PayloadRoot` or HTTP `SOAPAction` as proof of permission to invoke an operation.

**Note on caching/streaming:** Reading the whole SOAP Body inside an audit interceptor can consume a single-use `StreamSource` or `StAXSource`, leaving security/validators/endpoints unable to read it again. Use message factory APIs with verified replay support or log only non-sensitive metadata.

## 14. Comparing `EndpointInterceptor` with `ClientInterceptor`

Same callback names, but executed on **opposite sides**:

| Aspect | Server `EndpointInterceptor` | Client `ClientInterceptor` |
| --- | --- | --- |
| Where registered | Endpoint chain / `WsConfigurer` | `WebServiceTemplate` |
| Purpose | Inspect inbound requests, observe server responses/faults | Manipulate/observe outbound requests and inbound responses/faults |
| Endpoint object | Has `Object endpoint` parameter in callbacks | Client API does not take the same endpoint parameter |
| Boundary | After message arrives at server and maps to an endpoint | Inside the client template's send/receive path |
| Examples | Server audit, payload validation, inbound WS-Security | SOAPAction callback, outbound security, safe client logging |

Do not take a class implementing `EndpointInterceptor` and plug it directly into `WebServiceTemplate#setInterceptors(...)`. Client and server use **two distinct interfaces** with separate signatures and lifecycles. Similarly, `RestTemplate`'s HTTP `ClientHttpRequestInterceptor` is not the standard interceptor for Spring-WS SOAP messages.

If a transaction fails because a client omitted `SOAPAction`, the bug may lie in the SOAP client callback or WSDL binding, **not** in `handleRequest` of an interceptor that was never invoked because the request was not routed.

## 15. Streaming XML Handling: Interceptor Consuming the Payload

Suppose a custom interceptor tries to log the full request XML:

```java
// Pseudocode: DO NOT copy as safe for one-shot Sources.
Source payload = messageContext.getRequest().getPayloadSource();
Transformer transformer = transformerFactory.newTransformer();
transformer.transform(payload, logOutput);
return true;
```

If `Source` wraps a forward-only stream/cursor, this transform can consume the payload. Downstream XSD interceptors or endpoints may hit EOF when reading again. Some message factories maintain a DOM/cache so the bug stays hidden in tests but surfaces when switching to a streaming-optimized backend.

**Better alternatives:**

1. Log correlation ID, request QName, operation, duration, and size/result type if safely obtainable.
2. If the body must be inspected at multiple stages, verify **payload caching/replay** support in your message factory, enforce memory limits, and test large requests.
3. Materialize into a DOM/byte snapshot only when genuinely required and within allowed size bounds.
4. Never log entire SOAP Headers containing WS-Security tokens, signatures, passwords, or personal data.
5. When handling signed payloads, do not rewrite/reformat XML such that verified nodes and endpoint-consumed nodes diverge.

A `DOMSource` is easier to re-read, yet a 5 MiB SOAP Body can consume far more than 5 MiB of memory when DOM trees are built and copied multiple times. Performance tests should measure real concurrency, heap/GC, and latency.

## 16. Never Store Per-Request State in Singleton Fields

**Incorrect** example:

```java
public final class UnsafeTimingInterceptor implements EndpointInterceptor {
    private long startNanos; // WRONG: shared across all requests!

    @Override
    public boolean handleRequest(MessageContext ctx, Object endpoint) {
        startNanos = System.nanoTime();
        return true;
    }

    // handleResponse, handleFault, afterCompletion omitted to illustrate the bug.
}
```

A singleton can process many SOAP messages concurrently. Request B overwrites `startNanos` while Request A is still running; A's metric becomes corrupted. `volatile` or `synchronized` is not a proper fix for per-request state, as a single field still cannot represent multiple concurrent executions.

Use instead:

- `MessageContext#setProperty` and `getProperty` with clearly namespaced keys.
- Infrastructure-managed observability context/spans where lifecycles align.
- Immutable data objects created per request, not held in singleton fields.
- Resource cleanup at the owning site or appropriate completion callback, tested under exceptions.

With MDC/`ThreadLocal`, exercise extreme care around thread reuse, async execution, or exceptions: set and clear them within explicit scopes. `afterCompletion` can help, but **must not be the sole safeguard** when requests are rejected before the endpoint chain.

## 17. Testing Callbacks with Controlled Test Doubles

When verifying callback order, a test interceptor can record events into a test-managed collection. Never use a global mutable collection in real applications; this example is strictly for sequential tests.

```java
import java.util.List;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class RecordingInterceptor implements EndpointInterceptor {
    private final String name;
    private final List<String> events;

    public RecordingInterceptor(String name, List<String> events) {
        this.name = name;
        this.events = events;
    }

    @Override
    public boolean handleRequest(MessageContext ctx, Object ep) {
        events.add(name + ".request");
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext ctx, Object ep) {
        events.add(name + ".response");
        return true;
    }

    @Override
    public boolean handleFault(MessageContext ctx, Object ep) {
        events.add(name + ".fault");
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext ctx, Object ep, Exception ex) {
        events.add(name + ".afterCompletion");
    }
}
```

To test **short-circuit** paths, create another test interceptor returning `false` in `handleRequest` or `handleResponse`. Then assert both the event list and whether the endpoint/business logic was invoked.

With Spring-WS Test, `MockWebServiceClient` invokes endpoints/interceptors through message dispatch without an HTTP server. However, to verify behavior across **Servlet Filters, TLS, reverse proxies, or streaming XML backends**, add integration tests with a real `MessageDispatcherServlet` and message factory.

### Example Test Idea for a SOAP Response

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.server.MockWebServiceClient;

// Inside a test whose applicationContext contains the endpoint and interceptors:
MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);

client.sendRequest(withPayload(new StringSource("""
    <ord:GetOrderRequest xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>42</ord:orderId>
    </ord:GetOrderRequest>
    """)))
    .andExpect(noFault())
    .andExpect(payload(new StringSource("""
        <ord:GetOrderResponse xmlns:ord="https://example.com/orders/v1">
            <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
        """)));
```

This snippet is a **test fragment** assuming an existing `applicationContext`, using Java text blocks. It only checks the normal response path; to test the lifecycle, combine it with `RecordingInterceptor` and assert events. When adding `PayloadValidatingInterceptor`, the test must load the XSD and send the matching QName.

## 18. Test Matrix for the Four Callbacks

A solid test suite should cover success, SOAP Faults, exceptions, short-circuiting, and security—not merely assert HTTP 200 from an endpoint.

| ID | Scenario | What to Assert |
| --- | --- | --- |
| I01 | Schema-valid request, endpoint returns response | `handleRequest`, `handleResponse`, eligible completion; business logic invoked |
| I02 | Endpoint produces business SOAP Fault | `handleFault` observed along the appropriate path |
| I03 | Exception converted to Fault by resolver | Fault code/detail and actual callbacks match policy |
| I04 | Exception unhandled by resolver | Exception recorded and scope of callbacks run/not run verified |
| I05 | Interceptor A returns `false` on request | Endpoint does not execute and downstream interceptors do not continue normally |
| I06 | Interceptor B returns `false` on response | Subsequent response callbacks stop per framework behavior |
| I07 | Interceptor B returns `false` on fault | Subsequent fault callbacks stop per framework behavior |
| I08 | Malformed SOAP Envelope before endpoint mapping | Do not expect server interceptors to run; check transport/protocol error |
| I09 | XSD request missing `orderId` | Validator rejects; business logic does not run |
| I10 | XSD-valid SOAP Body but user lacks tenant permission | Security/authorization rejects before business action |
| I11 | Invalid WS-Security token or signature | Security policy rejects; no data leakage |
| I12 | Response missing XSD-required field | Response validation detects server error |
| I13 | SOAP 1.1 `Client` vs. `Server` Fault | Audit interceptor does not rewrite into wrong code |
| I14 | SOAP 1.2 `Sender`/`Receiver` | Fault matches SOAP version and binding |
| I15 | Three interceptors A/B/C applied together | Verify exact request, response/fault, and completion order in your version |
| I16 | Duplicate interceptor bean or double registration | Metrics not double-counted; duplication detected |
| I17 | Two requests running concurrently | No shared mutable start time/correlation overwritten |
| I18 | One-way / no-response contract operation | Do not require `handleResponse` to always be invoked |
| I19 | Logging interceptor reads Body before JAXB | Replay verified, especially on streaming backends |
| I20 | Large payload with caching enabled | Heap/GC/latency within acceptable bounds |
| I21 | HTTPS/TLS error or disconnect before SOAP dispatch | Observed at transport layer without relying on `afterCompletion` |
| I22 | Audit interceptor skipped because endpoint mapping did not match | Not mistaken for a bug in the audit interceptor itself |
| I23 | Valid SOAPAction but wrong payload QName | No business execution bypasses contract checks |
| I24 | Per-request state cleared upon completion | No context/MDC leak or retained resources on subsequent requests |
| I25 | SOAP clients from .NET/Java calling published WSDL | Faults, XSD validation, and interceptors preserve compatibility |

Especially for I05–I07 and I15, **do not write tests based solely on diagrams in this lesson**. Run and verify the behavior of **your deployed Spring-WS version**, because early termination, exception handling, smart interceptors, and message creation all affect which callbacks run.

## 19. Troubleshooting When an "Interceptor Does Not Run"

| Symptom | First Hypothesis | How to Verify |
| --- | --- | --- |
| `handleRequest` not seen | Request did not reach `MessageDispatcherServlet` or no endpoint mapping matched | Check URL/context path/servlet/filters/QName |
| `handleResponse` not seen | SOAP Fault, one-way message, short-circuit, or pre-response error | Check `hasResponse`, Faults, callback order |
| `handleFault` not seen | No SOAP Fault in dispatcher path, or error occurred too early | Distinguish SOAP Faults from exceptions/HTTP errors |
| `afterCompletion` not seen | Interceptor ineligible or error before chain | Trace from entry, verify how interceptors are registered |
| Interceptor runs twice | Duplicate bean/registration or multiple special mappings | Inspect Spring-WS config and interceptor list |
| `getPayloadSource()` is empty | XML stream already consumed by an earlier interceptor | Check message factory, caching, and logging |
| Casting `endpoint` to handler class fails | Endpoint may be a method endpoint wrapper | Never cast arbitrarily; only use safe metadata |
| `setProperty` contains values from another request | Singleton field or unscoped state key | Use per-request `MessageContext`; avoid static mutable state |
| Both request and response produce different Faults | Multiple interceptors/exception resolvers acting together | Identify which component creates the response and sets fault codes |
| Request blocked even though audit `handleRequest` returned `true` | A downstream interceptor/security validator rejected it | Inspect the entire chain, not just one boolean |
| Mock tests pass but real HTTP fails | Servlet/proxy/TLS/streaming backend differs | Run integration tests with the real stack |

### Investigation Procedure

1. Confirm **whether the request reached HTTP/servlet**—do not treat every HTTP 404 as an interceptor bug.
2. Confirm **whether endpoint mapping found a handler**; if not, endpoint interceptors may not have been applied.
3. Inspect the registered beans, actual interceptor list, and application order.
4. Record minimal callback events using a test double or filtered metadata logs.
5. Separate normal response, SOAP Fault, exception, and short-circuit paths.
6. Verify that no interceptor consumed the XML Source or altered signed SOAP Headers.
7. Reproduce with the same WSDL/XSD, SOAP version, client, and message factory as production.

## 20. Exercise: Combining Audit, Validation, and Security

**Scenario:** An order system has three interceptors:

- `AuditInterceptor` records trace, timing, and outcome.
- `PayloadValidatingInterceptor` validates request/response XSDs.
- `Wss4jSecurityInterceptor` verifies certificates/signatures per policy.

The application currently has three issues: XSD-invalid requests still invoke the business service; some SOAP Faults are not recorded in audit logs; enabling XML body logging causes endpoint stream-reading errors.

**Task:** Propose a fix without weakening security or contract requirements.

**Solution Outline:**

1. Check `@EnableWs`, `WsConfigurer#addInterceptors`, and servlet/endpoint mapping configuration. A validator declared as a bean but never registered will not participate in dispatch at all.
2. Verify actual interceptor ordering and design security + schema validation per profile: post-decryption data, signed nodes, XML Source handling, and authorization timing. Do not impose a rigid order without checking WS-Security policy.
3. Separate audit completion from fault observation: `handleResponse` marks normal responses, `handleFault` marks Faults, and `afterCompletion` records metrics once when invoked. Combine transport/filter telemetry for errors outside the endpoint chain.
4. Do not call `transform(getPayloadSource())` inside a logging interceptor unless the backend guarantees replay. Replace with metadata tracing or enable supported caching with memory/GC bounds.
5. Write tests for valid requests, XSD-invalid requests, invalid signatures, business faults, unhandled exceptions, and pre-mapping parse failures.
6. Verify the endpoint only executes business logic after required authentication/validation passes; never return schema-invalid SOAP success messages or leak tokens in logs/Faults.
7. Run HTTP integration tests and invoke via SOAP clients generated from the published WSDL to catch discrepancies between mocks and real transport.

**Key Grading Point:** The right answer is not "add `return false` to every interceptor." You must distinguish the meaning of each callback, how valid SOAP Faults are produced, when XML is read, and full authentication/authorization coverage.

## 21. Pre-Deployment Checklist for Spring-WS Interceptors

1. **Understand the server-side `EndpointInterceptor` scope**, distinct from Servlet Filters, Spring MVC interceptors, and Spring-WS `ClientInterceptor`.
2. **Know the exact role of all four callbacks:** `handleRequest`, `handleResponse`, `handleFault`, `afterCompletion`.
3. **Use booleans intentionally:** `true` continues, `false` short-circuits; never assume `false` creates a SOAP Fault on its own.
4. **Do not assume `afterCompletion` runs on every error**, especially pre-mapping errors or unapplied callbacks.
5. **Do not treat `ex == null` as business success**; a SOAP Fault may already have been turned into a response.
6. **Register interceptors in the right place** via `@EnableWs`/`WsConfigurer` or project-compatible mechanisms; avoid duplicate beans.
7. **Verify ordering and applicability** with real tests when combining validation, WS-Security, and auditing.
8. **Separate XSD validation from authentication/authorization**; schema-valid XML can still be unauthorized.
9. **Do not re-read one-shot Sources arbitrarily**; control payload caching, resource lifetimes, and sensitive data logging.
10. **Never store per-request state in singleton fields**; use `MessageContext` or an appropriate observability scope.
11. **Set SOAP Faults per version/policy** without rewriting client/server fault codes merely for metrics.
12. **Test request, response, fault, exception, and short-circuit paths**, plus transport failures outside interceptors.
13. **Verify real SOAP client/WSDL behavior**: QName, SOAPAction, WS-Security headers, certificates, and XSD contract.
14. **Keep logs and Faults safe**: never leak tokens, signatures, private keys, stack traces, or personal data.
15. **Maintain regression tests when upgrading Spring-WS/message factories**, especially for callback order, XML caching, and exception mapping.

**Conclusion:** The four callbacks of `EndpointInterceptor` provide clean hooks in the Spring-WS server lifecycle: **`handleRequest`** before business logic, **`handleResponse`** on normal responses, **`handleFault`** when handling SOAP Faults, and **`afterCompletion`** for post-dispatch tasks within scope. Used properly, these callbacks decouple cross-cutting concerns from endpoints, but a contract-first SOAP system only remains reliable when interceptors are properly registered, do not accidentally consume XML streams, do not conflate routing with validation, and integrate cleanly with XSD/WSDL, JAXB, SOAP Faults, WS-Security, and interoperability testing.
