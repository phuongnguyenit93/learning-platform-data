# Reusing `WebServiceTemplate` After Configuration and Thread-Safety Conditions

**`WebServiceTemplate`** is the centerpiece of SOAP clients in **Spring Web Services (Spring-WS)**. It orchestrates message creation, request marshalling, transport sending, client interceptors, response reading, SOAP Fault handling, and unmarshalling. A very practical implementation question is: *can you inject a single `WebServiceTemplate` singleton into multiple services and invoke it concurrently from many threads?*

**Yes, once fully configured and provided all shared dependencies are also thread-safe.** Spring-WS documentation explicitly states that `WebServiceTemplate` is *thread-safe once configured* provided its dependencies are thread-safe; standard Spring-WS components are designed for this model. However, that does **not** mean arbitrary JAXB objects, custom `ClientInterceptor`s, stateful callbacks, custom HTTP clients, or caller data attached to the template automatically become thread-safe.

This lesson belongs to the **Spring-WS Client** chapter of the `SPRING_WEB_SERVICES` module, within the context of **contract-first** SOAP development using XSD/WSDL, JAXB/OXM, endpoints, SOAP Faults, interceptors, XML security, WS-Security, and certificates. We design an order-lookup client sharing one `WebServiceTemplate` while keeping request/response data and metadata strictly per call, then extend to timeouts, TLS/mTLS, and concurrency testing in enterprise integration.

Examples target Spring-WS 4.x, Spring Framework 6+/Jakarta JAXB, and Java 17+. Illustrated APIs belong to Spring-WS; Spring Boot can auto-configure a `WebServiceTemplateBuilder` but does not auto-create **a single shared `WebServiceTemplate` bean** for every application. Examples using assumed types are annotated clearly.

## Learning objectives

After this lesson, you will be able to:

1. State the **exact conditions** for safely reusing one `WebServiceTemplate` across concurrent requests and threads.
2. Separate **shared configuration state** from **per-invocation state** (JAXB DTOs, SOAP Headers, callbacks, `MessageContext`, connections).
3. Declare a fully configured `WebServiceTemplate` bean with marshaller, default URI, interceptors, and message sender.
4. Call varying URIs and actions **via method arguments**, never mutating setters on a shared template.
5. Spot race conditions in custom interceptors, callbacks, JAXB objects, auxiliary marshallers, and TLS credentials.
6. Distinguish template thread-safety from throughput, connection pooling, timeouts, authentication, and idempotency guarantees.
7. Design stress/integration tests proving payloads, SOAPActions, correlation IDs, principals, and responses never mix across concurrent calls.
8. Decide when to separate distinct templates across partners, SOAP versions, or security profiles.

## 1. Problem: multiple threads calling `GetOrder` concurrently

An internal service sends SOAP calls to a partner to query `GetOrder`. Inside the application:

- Worker A calls `GetOrder(orderId="ORD-A")` for Partner X.
- Worker B calls `GetOrder(orderId="ORD-B")` also via Partner X.
- Worker C concurrently calls Partner X with a different correlation ID.
- Requests share the XSD/WSDL contract, endpoint URL, marshaller, and truststore, yet **must never mix per-caller data**.

Illustrative SOAP payload:

~~~xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <o:GetOrderRequest>
      <o:orderId>ORD-A</o:orderId>
    </o:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Minimal contract-first XSD:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:o="urn:example:orders:v1"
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
        <xs:element name="state" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Document/literal WSDL 1.1 defines the `GetOrder` operation using those global elements, optionally with `SOAPAction` `urn:example:orders:v1:GetOrder` in the binding. On the wire, A's and B's `orderId` values are **request data**—never shared `WebServiceTemplate` configuration.

A clean architecture:

~~~mermaid
flowchart TD
    A["Worker A<br/>GetOrder ORD-A"] --> C["OrdersSoapGateway singleton"]
    B["Worker B<br/>GetOrder ORD-B"] --> C
    D["Worker C<br/>GetOrder ORD-C"] --> C
    C --> T["WebServiceTemplate<br/>configured, shared"]
    T --> O["Marshaller / Unmarshaller<br/>immutable config"]
    T --> I["ClientInterceptors<br/>thread-safe"]
    T --> S["MessageSender / HTTP pool<br/>concurrency-managed"]
    T --> M["Per invocation:<br/>message, callback, connection, response"]
    M --> X["SOAP Partner Service"]
~~~

Each call gets its **own** request payload object, SOAP message, callback/metadata, and response; what is shared is the strategy/configuration prepared once.

## 2. What does “thread-safe once configured” mean?

### 2.1. The accurate answer has two conditions

Spring-WS documentation describes `WebServiceTemplate` as **thread-safe once configured**, provided **all dependencies are also thread-safe**. This is a *phase-based* guarantee:

1. **Configuration phase:** instantiate the template, set the message factory, marshaller/unmarshaller, URI, sender, interceptors, fault resolver, and related policies.
2. **Publication/use phase:** Spring has initialized and published the bean; threads only invoke request-execution methods and **never mutate shared configuration**.

Do not interpret it as "calling setters anytime concurrently is safe." `setDefaultUri(...)`, `setInterceptors(...)`, `setMarshaller(...)`, `setUnmarshaller(...)`, and `setMessageSender(...)` mutate shared configuration; the framework **does not guarantee** consistent behavior if called concurrently alongside `marshalSendAndReceive(...)`.

### 2.2. Thread-safe is not the same as immutable

A `WebServiceTemplate` instance exposes setters and replaceable collaborators. Thus it is **not an immutable object** like a Java `record`. Still, an application can enforce **effective immutability after initialization** by:

- Instantiating and configuring it strictly inside a Spring `@Bean` factory or startup builder.
- Constructor-injecting it into services/gateways without exposing setters in business APIs.
- Never holding a reference to "temporarily tweak the template" during request handling.
- Performing **controlled reconfiguration and publishing a new instance** when operational changes require new certificates, endpoints, or senders—never mutating in-flight calls.

### 2.3. Scope of the thread-safety guarantee

| Component | Safe to share? | Condition |
| --- | --- | --- |
| `WebServiceTemplate` | **Yes** | Once configured and with thread-safe dependencies |
| Spring `@Service`/gateway holding the template | **Yes** | Holds no per-call mutable fields |
| `Jaxb2Marshaller` bean | Usually yes | Once configured; audit custom adapters/listeners/handlers |
| Standard `WebServiceMessageFactory` | Yes per framework contract | Never share **message instances** |
| Standard `WebServiceMessageSender` | Yes per framework design | Connection pool, timeouts, and TLS configured properly |
| Custom `ClientInterceptor` | **Must audit** | No shared per-call mutable fields |
| Custom `WebServiceMessageSender` | **Must audit** | Meets concurrency and connection-lifecycle contracts |
| Raw JAXB `Marshaller` / `Unmarshaller` | **Not by default** | Jakarta JAXB runtime objects are typically not thread-safe |
| Mutable JAXB request/response DTOs | **Never share** | Build a fresh object graph per invocation |
| `SoapMessage` or `MessageContext` | **Never share across calls** | Scoped to a single exchange |
| Callback with mutable fields | Unsafe if shared | Instantiate per call or make immutable/stateless |
| `SoapFaultClientException` / response result | No need to share | Handled independently per call |

**Subtlety about JAXB:** `JAXBContext` is designed to be reused; `jakarta.xml.bind.Marshaller` and `Unmarshaller` **carry no equivalent thread-safety guarantee**. Spring's `Jaxb2Marshaller` manages bindings safely on standard paths by obtaining appropriate JAXB marshaller/unmarshaller instances per operation, yet a stateful `XmlAdapter`, `ValidationEventHandler`, or custom listener can still break thread safety. Never store a single raw JAXB `Marshaller` in a field and call `marshal` from concurrent threads.

## 3. What does `WebServiceTemplate` do on each invocation?

`WebServiceTemplate` does not reuse a single "global" SOAP Envelope and swap `orderId`. Typical per-call sequence:

1. Resolve the target URI from the method parameter or configured `defaultUri`/`DestinationProvider`.
2. Open a `WebServiceConnection` via the message sender.
3. Create a fresh request `WebServiceMessage` from the message factory.
4. Marshal the request payload to XML and run `WebServiceMessageCallback` if supplied.
5. Run `ClientInterceptor.handleRequest(...)`.
6. Send the request and receive the response over the connection.
7. Classify normal response, SOAP Fault, or transport error per configuration.
8. Run client interceptor response/fault hooks and fault resolver as appropriate.
9. Unmarshal the response into a result object or raise an error.
10. Clean up connection/interceptor resources per lifecycle without retaining messages or streams across calls.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Thread A
    participant B as Thread B
    participant T as Shared WebServiceTemplate
    participant F as MessageFactory
    participant S as MessageSender
    participant P as SOAP Partner

    A->>T: marshalSendAndReceive(reqA, callbackA)
    B->>T: marshalSendAndReceive(reqB, callbackB)
    T->>F: New message for A
    T->>F: New message for B
    T->>S: Connection for A
    T->>S: Connection for B
    T->>P: SOAP request A
    T->>P: SOAP request B
    P-->>T: SOAP response B
    P-->>T: SOAP response A
    T-->>B: resultB
    T-->>A: resultA
~~~

This diagram shows that calls can **finish out of start order** without ever mixing responses. Connection pooling reuses TCP sockets **sequentially inside the HTTP client**, never sharing one mutable `WebServiceConnection` between two concurrent calls.

### 3.1. What `WebServiceTemplate` does NOT handle

The template **never** automatically decides:

- Whether an authenticated caller is authorized to view `ORD-A`.
- Whether JAXB data obeys business rules.
- Whether a side-effecting operation may be retried after a network timeout.
- Whether a SOAP Fault implies rolling back a local DB transaction.
- Whether sender passwords/certificates can be shared across tenants.

Those decisions belong to WSDL/XSD contracts, use cases, security policies, sender/TLS config, and retry logic.

## 4. Configure once, then inject: Spring example

Typical Java/Spring configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;

@Configuration(proxyBeanMethods = false)
public class OrdersSoapClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract.v1");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller,
            ClientInterceptor ordersClientInterceptor) {

        WebServiceTemplate template =
            new WebServiceTemplate(ordersMarshaller);

        template.setDefaultUri(
            "https://partner.example.test/soap/orders");
        template.setInterceptors(
            new ClientInterceptor[] { ordersClientInterceptor });

        // For HTTPS/mTLS, pooling, and timeouts: configure a
        // dedicated message sender HERE, before publishing.
        // template.setMessageSender(configuredSender);

        return template;
    }
}
~~~

`ClientInterceptor ordersClientInterceptor` is an application-provided bean (section 8/7 shows examples). `WebServiceTemplate(Marshaller)` uses the same object as unmarshaller when it implements both interfaces, like `Jaxb2Marshaller`. `contextPath` must match the JAXB package generated by XJC from the XSD; if the JAXB root is a named type lacking `@XmlRootElement`, use `JAXBElement` and `ObjectFactory`.

**Key rule:** template configuration runs only when creating the bean, never per SOAP call. When integrating multiple partners, use bean names or `@Qualifier` to avoid injecting the wrong configuration.

### 4.1. Spring Boot and `WebServiceTemplateBuilder`

Spring Boot supports `spring-boot-starter-webservices`. Per Boot documentation, Boot can auto-configure a `WebServiceTemplateBuilder`, yet **does not auto-create a single shared `WebServiceTemplate` bean** because each application typically customizes senders, JAXB bindings, and endpoints.

You can build a template bean using the builder inside `@Configuration`. Current Boot versions expose builder methods such as `setMarshaller`, `setUnmarshaller`, `setDefaultUri`, or message sender configuration. **Check your exact Boot version's builder API**, as HTTP client configuration evolves across major versions.

Avoid calling `builder.build()` on **every business request** merely because the builder is available. For calls to the same partner with static settings, build once as a bean and reuse; this avoids redundant setup and simplifies managing connection pools and certificates.

### 4.2. The gateway holds dependencies, never request state

~~~java
import org.springframework.stereotype.Service;
import org.springframework.ws.client.core.WebServiceTemplate;

@Service
public final class OrdersSoapGateway {

    private final WebServiceTemplate template;

    public OrdersSoapGateway(WebServiceTemplate ordersWebServiceTemplate) {
        this.template = ordersWebServiceTemplate;
    }

    // Methods create per-call payloads and callbacks.
}
~~~

With multiple template beans, use `@Qualifier("ordersWebServiceTemplate")` or explicit wiring. Never declare fields like `private GetOrderRequest currentRequest;`, `private String currentTraceId;`, or `private String currentSoapAction;` on a singleton gateway.

## 5. Selecting URI, `SOAPAction`, and Headers per call

### 5.1. Single fixed URI: use `defaultUri`

When calling a single fixed endpoint:

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-A");

Object raw = template.marshalSendAndReceive(
    request,
    new SoapActionCallback("urn:example:orders:v1:GetOrder"));
~~~

`SoapActionCallback` is `org.springframework.ws.soap.client.core.SoapActionCallback`. `request` here assumes a JAXB root class generated from global element `GetOrderRequest`. Never share `request` across invocations. Check `raw`'s actual type against your generated response class or `JAXBElement`.

### 5.2. Multiple endpoints without mutating `defaultUri` mid-flight

**Anti-pattern with a race condition:**

~~~java
// WRONG when template is shared and requests run concurrently.
public Object send(String endpointUri, Object payload) {
    template.setDefaultUri(endpointUri); // Mutates shared configuration!
    return template.marshalSendAndReceive(payload);
}
~~~

Timeline:

~~~text
Thread A: setDefaultUri("https://partner-a.test/ws")
Thread B: setDefaultUri("https://partner-b.test/ws")
Thread A: marshalSendAndReceive(reqA)
          └── May hit partner-b instead of partner-a
~~~

**Right approach:** pass the URI to the method overload:

~~~java
public Object send(
        String endpointUri,
        Object payload,
        String soapAction) {

    return template.marshalSendAndReceive(
        endpointUri,
        payload,
        new SoapActionCallback(soapAction));
}
~~~

`marshalSendAndReceive(String uri, Object request, WebServiceMessageCallback callback)` is a `WebServiceTemplate` API that leaves `defaultUri` untouched. The URI must come from a **trusted configuration/allowlist**, never an arbitrary URL passed by a caller—otherwise the app risks SSRF or leaking credentials/certificates to the wrong partner.

### 5.3. Fresh callback per request

When sending both `SOAPAction` and a correlation ID in a **SOAP Header**, create a callback capturing only **validated, call-scoped immutable values**:

~~~java
import javax.xml.namespace.QName;

import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

private static final QName CORRELATION_QNAME =
    new QName("urn:example:orders:meta:v1", "CorrelationId");

public WebServiceMessageCallback callbackFor(
        String soapAction,
        String correlationId) {

    // Both captured variables are immutable Strings.
    return message -> {
        if (!(message instanceof SoapMessage soap)) {
            throw new IllegalStateException("SOAP message required");
        }

        soap.setSoapAction(soapAction);
        soap.getSoapHeader()
            .addHeaderElement(CORRELATION_QNAME)
            .setText(correlationId);
    };
}
~~~

This is an **illustrative method** inside a gateway/helper class; add real imports and configuration in production. `message` passed to the callback belongs **exclusively to the current invocation**. The lambda never mutates `template`, never stores `correlationId` in a mutable field, and never reuses a shared `SoapHeaderElement`.

For externally supplied header data, validate length/format and guard against log injection. When WSDL/policies require `mustUnderstand`, WS-Addressing, or WS-Security, use the proper APIs and policies rather than inventing ad-hoc headers.

### 5.4. Never mix `SOAPAction` across calls

Suppose two operations share one URI:

~~~java
template.marshalSendAndReceive(
    uri,
    getOrderRequest,
    callbackFor("urn:example:orders:v1:GetOrder", traceA));

template.marshalSendAndReceive(
    uri,
    cancelOrderRequest,
    callbackFor("urn:example:orders:v1:CancelOrder", traceB));
~~~

Two independent callbacks keep `SOAPAction` and correlation Headers immune to thread interleaving. Setting a valid `SOAPAction` **does not replace** payload QName or XSD validation; if the contract uses WS-Addressing `wsa:Action`, that lives in the SOAP Header and needs its own callback/policy.

## 6. JAXB and request/response data: per-call is the safe rule

### 6.1. XSD-generated JAXB DTOs are typically mutable

From `GetOrderRequest` in the XSD, XJC generates a JAXB class with setters:

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId(orderId);
~~~

Create **one instance per request**. Never keep:

~~~java
// WRONG: shared request DTO can be overwritten across threads.
private final GetOrderRequest reusedRequest =
    new GetOrderRequest();

public Object getOrder(String orderId) {
    reusedRequest.setOrderId(orderId);
    return template.marshalSendAndReceive(reusedRequest);
}
~~~

Thread A can set `ORD-A` and Thread B overwrite `ORD-B` before the marshaller reads A's object graph, sending duplicate or hybrid data. `WebServiceTemplate` thread-safety **does not protect mutable objects passed into it**.

### 6.2. JAXB live lists carry the same risk

JAXB-generated classes expose collection getters returning **live lists**:

~~~java
OrderItemsType items = new OrderItemsType();
items.getItem().add(lineA);
items.getItem().add(lineB);
~~~

Never share the same `items` instance across calls while marshalling or calling `add`/`remove`. Complete the object graph before sending and leave it untouched until marshalling completes. For multi-item requests, map immutable application DTOs into a **fresh JAXB object graph** at the client boundary.

### 6.3. `Jaxb2Marshaller` vs. JAXB `Marshaller`

| Component | Usage |
| --- | --- |
| `JAXBContext` | Expensive to initialize; normally reused |
| `jakarta.xml.bind.Marshaller` | Not thread-safe by default; never share one mutable instance across threads |
| `jakarta.xml.bind.Unmarshaller` | Same; never share directly without synchronization/isolation |
| Spring `Jaxb2Marshaller` | Configured bean providing marshalling/unmarshalling for the template |
| JAXB DTOs and `JAXBElement` | Fresh root/graph created per call |
| Custom `XmlAdapter`/listener | Audit separately if shared and stateful |

`Jaxb2Marshaller` uses `JAXBContext` to obtain JAXB instances as needed. If you configure stateful schema validators, event handlers, adapters, listeners, or callbacks, ensure they themselves are thread-safe. Never mutate `contextPath`, `classesToBeBound`, schemas, or adapters on the marshaller while calls are in flight.

### 6.4. The `JAXBElement` case

If the XSD declares a global element `GetOrderRequest` referencing named type `GetOrderRequestType`, the generated class may lack `@XmlRootElement`. In that case:

~~~java
ObjectFactory factory = new ObjectFactory();

GetOrderRequestType payloadValue = new GetOrderRequestType();
payloadValue.setOrderId("ORD-A");

JAXBElement<GetOrderRequestType> root =
    factory.createGetOrderRequest(payloadValue);

Object response = template.marshalSendAndReceive(
    root,
    new SoapActionCallback("urn:example:orders:v1:GetOrder"));
~~~

`ObjectFactory` and these types assume bindings generated from a **named-type XSD variant**; do not mix them with section 1's anonymous-type XSD without aligning the contract. `JAXBElement` attaches the root QName; it does not make the wrapped object graph immutable. Each invocation still constructs its own objects and wrapper.

## 7. `ClientInterceptor`: common concurrency pitfalls in custom middleware

`ClientInterceptor` runs inside `WebServiceTemplate` before and after SOAP exchanges. Teams use interceptors to add headers, apply WS-Security, measure latency, inspect errors, or log metadata. Because interceptors are **registered once** on a shared template, a custom interceptor holding per-request state is a classic source of race conditions.

### 7.1. Client interceptor lifecycle API

| Callback | When | Suggested responsibility |
| --- | --- | --- |
| `handleRequest(MessageContext)` | Before sending request | Prepare metadata, record start timestamp, check Headers |
| `handleResponse(MessageContext)` | After non-fault response, before payload extraction | Measure response, check policy, tracing |
| `handleFault(MessageContext)` | On SOAP Fault, before fault resolution | Metrics, fault code, correlation |
| `afterCompletion(MessageContext, Exception)` | End of invocation per lifecycle | Clean up interceptor-owned resources |

Per the `ClientInterceptor` API contract, completion/response callbacks run for interceptors whose `handleRequest` completed successfully. Returning `false` from `handleRequest` short-circuits the chain; do not assume the server still received the request. Early connection or message-factory exceptions can alter which callbacks run; test fault/transport paths on your version.

### 7.2. Anti-pattern: storing a request ID in an interceptor field

~~~java
// WRONG: interceptor is shared across concurrent threads.
public final class BrokenCorrelationInterceptor
        extends ClientInterceptorAdapter {

    private String currentRequestId;

    @Override
    public boolean handleRequest(MessageContext context) {
        currentRequestId = newId();
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        log.info("Finished {}", currentRequestId);
        return true;
    }
}
~~~

Thread A writes `ID-A`, Thread B overwrites `ID-B`, and A's `handleResponse` logs `ID-B`. Worse yet, if the field holds a token or tenant identity, it can leak onto another request's message.

### 7.3. Store per-invocation data on `MessageContext`

~~~java
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.client.support.interceptor.ClientInterceptorAdapter;

public final class DurationInterceptor
        extends ClientInterceptorAdapter {

    private static final String START_NANOS =
        DurationInterceptor.class.getName() + ".startNanos";

    @Override
    public boolean handleRequest(MessageContext context) {
        context.setProperty(START_NANOS, System.nanoTime());
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Exception ex) {
        Object value = context.getProperty(START_NANOS);
        if (value instanceof Long start) {
            long elapsedNanos = System.nanoTime() - start;
            // Record elapsedNanos in a thread-safe metrics registry.
            // Never write into a per-request mutable field.
        }
        context.removeProperty(START_NANOS);
    }
}
~~~

`MessageContext` is created **per message exchange**, so properties stored there never leak across concurrent invocations. The snippet illustrates timing; plug in a real metrics registry and account for very early exceptions.

If an interceptor puts values into thread-local MDC (SLF4J `MDC.put(...)`), clean them up across all exit paths (including when `handleRequest` throws **before returning `true`**); MDC does not automatically propagate to worker threads. **`MessageContext` properties do not automatically become HTTP/SOAP Headers**: to send metadata over the wire, explicitly write a Header onto that call's `SoapMessage`.

### 7.4. Interceptor dependencies must also be thread-safe

An interceptor may lack a `currentRequestId` field yet still break concurrency by holding:

- A static mutable `SimpleDateFormat` (not thread-safe) instead of `DateTimeFormatter`.
- A shared `StringBuilder` field used to build Headers.
- A custom `XmlAdapter` or security handler storing the current token/nonce in a field.
- An unsynchronized mutable `HashMap` used as a cache.
- A custom audit logger appending to an unguarded shared buffer.

Thread-safety is a **property of the entire dependency graph**, not just the annotated bean or template. Use thread-safe metrics/tracing libraries and omit sensitive data from raw SOAP logs.

## 8. Message senders, connection pools, and timeouts

`WebServiceTemplate` delegates transport to `WebServiceMessageSender`. Spring-WS ships standard senders; real systems use the default HTTP sender or an Apache HttpClient-backed sender matching their version, alongside HTTPS, proxies, and connection pools.

### 8.1. Three concepts to separate

| Concept | Usage | Do not confuse with |
| --- | --- | --- |
| **Template** | Reuses SOAP client configuration across calls | Does not mean only one request runs at a time |
| **Message sender / HTTP client** | Manages network connections, timeouts, TLS, pooling | Does not imply unlimited concurrency or retries |
| **Per-call connection** | Represents one live send/receive exchange | Never hold a mutable connection in a field across threads |

A thread-safe HTTP connection pool reuses sockets sequentially inside the HTTP client, while each request still binds to its own active connection and response. **Pool sharing** and **request sharing** are completely different things.

### 8.2. Settings to lock down before serving traffic

- Connect timeout, read/response timeout, and connection-pool acquisition timeout.
- Pool max-total and max-per-route limits, idle eviction, and connection TTL.
- TLS truststore/keystore, mTLS client certificate, and hostname verification.
- HTTP proxy, DNS, and redirect policy if applicable.
- Large payload / MTOM attachment limits and buffering/streaming constraints.
- Fault resolver, request tracing, security interceptors, and environment-specific URI.

Exact API names depend on the sender/HTTP client and Spring Boot version. Spring Boot supports configuring senders/timeouts via `WebServiceTemplateBuilder`; **never copy legacy HttpClient setters** onto a newer client without checking compilation and runtime behavior.

### 8.3. A pool does not give infinite throughput

If 300 concurrent tasks arrive while the HTTP pool allows only 20 connections to the partner, excess tasks will queue, time out, or fail. The shared template remains **thread-safe**, yet throughput may miss SLAs.

Measure:

- In-flight concurrent calls and queue wait times.
- Time-to-connect, time-to-first-byte, and total latency.
- Ratio of SOAP Faults vs. transport timeouts.
- Connection pool exhaustion, stale connections, and TLS handshake latency.
- XML/JAXB CPU time and payload sizes.

Apply **bounded concurrency**, realistic timeouts, backpressure, bulkheads/circuit breakers where appropriate, and capped retries with jitter. Never "fix" pool exhaustion by constructing `new WebServiceTemplate()` per request—that can spawn **unbounded connection pools** that are hard to control.

### 8.4. Shutdown and resource lifecycles

If your application builds its own HTTP client/pool and injects it into the message sender, wire lifecycle hooks so the pool shuts down cleanly when the application context stops. Also handle draining in-flight requests during rolling deploys or certificate rotations.

Making the template a singleton **does not automatically guarantee** every custom pool shuts down cleanly. Rely on the real sender/HTTP client lifecycle rather than assuming Spring closes every custom resource automatically.

## 9. TLS, mTLS, and WS-Security with multiple callers

One template can send many concurrent SOAP requests to **the same partner under the same security profile**. However, never mutate shared security settings per tenant or per request.

### 9.1. Separating three security layers

| Layer | Examples | Safe configuration |
| --- | --- | --- |
| **TLS server authentication** | Trusting partner CA/certificate, hostname verification | Configure SSL context / HTTP sender once |
| **mTLS client identity** | Client certificate/keystore representing app or tenant | Sender/HTTP client holds fixed key material; never mutated mid-call |
| **WS-Security message security** | XML Signature, tokens, timestamps, encryption | Client security interceptor/callback/crypto configured per policy |

Certificate/trust failures at transport produce **no SOAP Fault**. WS-Security failures may return a SOAP Fault per security policy, though they may bypass application fault translators.

On Spring-WS clients, `org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor` can be registered as a `ClientInterceptor` to apply WS-Security (such as UsernameToken, signature, timestamp, or encryption per policy). **Configure the interceptor, crypto, callback handler, and credentials before putting the template into service**; audit any custom callback handler for mutable state and thread safety. Never mutate `securementActions`, keystores, or shared credentials before individual calls.

### 9.2. Mistake: swapping certificates/tokens on a shared object at runtime

~~~text
Thread A: wants to send on behalf of Tenant-A
          → mutates shared sender keystore/credentials to A
Thread B: wants to send on behalf of Tenant-B
          → mutates shared sender keystore/credentials to B
Thread A: sends message
          → risks authenticating as B or using wrong policy
~~~

If partners or tenants use **different mTLS certificates**, use **dedicated senders/pools or templates per security profile** (bounded in count) or a credential-selection mechanism proven thread-safe *per connection* by the underlying library. Never call `setMessageSender(...)` or swap shared keystore fields before each request.

For SOAP Header bearer-like tokens or UsernameTokens carrying per-call credentials, use a *per-invocation* mechanism supported by your security library—**never store `currentPassword`/`currentUser` in a singleton interceptor**. Bind tokens strictly to the invocation and keep them out of logs; never assemble XML Signatures via string concatenation.

### 9.3. Controlled rotation

When a partner rotates certificates or truststores must update:

1. Prepare the new security configuration and verify chain, hostname, and trust.
2. Construct a new sender/HTTP client/SSL context from the approved config.
3. Build or publish a new template/gateway at a controlled cutover point.
4. Drain older in-flight requests per policy and close the old pool.
5. Test SOAP Faults, TLS handshakes, expiry/rotation, and rollback configuration.

Never assume calling a setter on a `WebServiceTemplate` actively used by hundreds of threads performs an **atomic hot-reload**.

## 10. Dynamic routing, `DestinationProvider`, and trust boundaries

`WebServiceTemplate` supports `defaultUri`, `DestinationProvider`, or passing a URI directly to method overloads. Every approach must enforce a **destination trust** policy.

### 10.1. When to split into multiple templates?

| Scenario | Recommended design |
| --- | --- |
| Same partner, one SOAP version, one marshaller, one security profile | One shared template |
| Same partner, multiple operations/SoapActions, same settings | One shared template, per-call callback/action |
| Two trusted hosts, identical security profile and JAXB binding | One template + explicit URI works; consider separate observability |
| Two partners using different XSD/JAXB contexts | Separate templates/marshallers keep contracts clear |
| SOAP 1.1 and SOAP 1.2 via different message factories | Separate templates per binding |
| Multiple client certificates / WS-Security profiles | Separate templates/senders per profile or proven thread-safe strategy |
| Need a different URL per call | Pass URI into the method; **never** call `setDefaultUri` at runtime |
| Endpoint supplied by untrusted input | **Never send directly**: require allowlist/mapping against SSRF |

### 10.2. User-supplied URIs create SSRF risk

An API taking `targetUrl` from a request and calling:

~~~java
template.marshalSendAndReceive(targetUrl, requestPayload);
~~~

can send SOAP requests and credentials to unintended hosts—such as cloud metadata endpoints, internal admin services, or attacker-controlled servers. **Thread-safe does not mean security-safe.**

Solution: map an authenticated `partnerCode` to a configured/allowlisted URI; validate scheme, host, port, TLS, redirects/DNS, and network policies per your threat model. When partners carry distinct credentials, route to **that partner's dedicated gateway/template** to prevent credential cross-leaks.

### 10.3. Custom `DestinationProvider`s must also be thread-safe

`DestinationProvider` enables dynamic destination resolution, yet if a provider stores a mutable `currentTenantUrl` field updated by concurrent threads, the race condition persists. When routing genuinely varies per request, prefer the explicit-URI overload over a shared mutable provider, or build a routing strategy taking explicit inputs/context with policy checks.

## 11. SOAP errors, network failures, and retries on a shared template

A shared `WebServiceTemplate` can concurrently return success to A, a SOAP Fault to B, and a timeout to C. Each outcome must be handled strictly within its own invocation.

### 11.1. A SOAP Fault is not a normal JAXB result

~~~java
try {
    Object raw = template.marshalSendAndReceive(
        endpointUri,
        request,
        callbackFor(SOAP_ACTION, correlationId));

    return mapSuccess(raw);

} catch (SoapFaultClientException ex) {
    // Inspect ex.getFaultCode(), getFaultStringOrReason(),
    // and ex.getSoapFault().getFaultDetail() if present.
    throw mapKnownFault(ex);

} catch (WebServiceIOException ex) {
    // Transport I/O issue; server-side outcome may be unknown.
    throw mapTransportFailure(ex);
}
~~~

`mapSuccess`, `mapKnownFault`, and `mapTransportFailure` are illustrative application helpers; import `SoapFaultClientException` and `WebServiceIOException` from their Spring-WS packages. Never catch all exceptions and immediately retry infinitely, and never store a mutable `lastFailure` on the gateway.

SOAP Faults typically pass through the template's default `SoapFaultMessageResolver`; custom resolvers or setups behave accordingly. Distinguish **SOAP Faults carrying codes/details** from **transport timeouts lacking any trustworthy SOAP message**.

### 11.2. Retry risks on side-effecting operations

Read-only `GetOrder` queries can usually be retried when policy allows. `SubmitOrder` or `CancelOrder` mutate state: the initial request may **have already committed** on the server before the client timed out. Therefore:

- Use a stable `requestId`/idempotency key for the same logical business intent.
- Retry with the exact same key and payload per contract, or call `GetOrderStatus`.
- Apply backoff + jitter and cap attempt counts and total timeouts.
- Never mutate global retry settings on the template per caller.
- Distinguish `Client/Sender` faults (bad requests) from `Server/Receiver` faults and network errors.
- Never assume `Receiver` means the server rolled back its transaction.

### 11.3. Where do circuit breakers and caches live?

Resilience policies belong at the **gateway/application layer** wrapping calls:

~~~text
Application service
    ↓
Operation-specific retry policy
    ↓
Bulkhead / rate limiter / circuit breaker
    ↓
OrdersSoapGateway
    ↓
Shared WebServiceTemplate
    ↓
MessageSender pool → Partner
~~~

Retry policies can differ per operation while sharing the same template. Never embed a mutable `retryCount` field inside the template where concurrent calls overwrite it; keep retry state/metrics per invocation.

## 12. Async calls, context propagation, and data lifetimes

Reusing the template from `CompletableFuture`, schedulers, batch jobs, or executors works cleanly when dependencies are thread-safe. The danger lies in **passing mutable or request-scoped objects** to worker threads.

### 12.1. Anti-pattern: holding SOAP messages or contexts past the invocation

~~~java
// Avoid: passing a finished call's MessageContext
// or a JAXB request mutated by another thread.
executor.submit(() -> processLater(capturedMessageContext));
~~~

`MessageContext`, SOAP messages, response streams, and connections belong to a single exchange—not durable state. Never retain them after the call finishes.

### 12.2. Minimal immutable snapshot

~~~java
record OrderLookupTask(String orderId, String correlationId) {}

OrderLookupTask task = new OrderLookupTask(orderId, correlationId);

CompletableFuture<GetOrderResponse> future =
    CompletableFuture.supplyAsync(
        () -> ordersGateway.getOrder(task.orderId(),
                                    task.correlationId()),
        executor);
~~~

This assumes `ordersGateway.getOrder(...)` follows section 5's contract. `OrderLookupTask` is an immutable snapshot; the gateway's callback constructs a fresh JAXB DTO and SOAP message on the worker thread. If tasks must survive restarts, use a queue/outbox/workflow instead of an in-memory `CompletableFuture`.

### 12.3. Principal, MDC, and tracing

MDC/`ThreadLocal`, security contexts, and transactions do not automatically cross thread boundaries. When the gateway needs an authenticated identity, tenant selection, or correlation ID, use an official propagation mechanism or an authorized, validated immutable metadata DTO. Never dump raw tokens or private keys into unguarded executor payloads.

A shared template provides no "sticky" user session. **Never store `currentTenant`, `lastSoapAction`, or `currentRequestId` in template or interceptor fields.**

## 13. Testing thread safety: what is enough?

Calling `template.marshalSendAndReceive(...)` successfully once **proves nothing about thread safety**. You must execute concurrent overlapping calls and assert that data **never leaks across invocations**, while exercising transport errors and connection pools.

### 13.1. Test matrix

| Scenario | Expected outcome | Aspect verified |
| --- | --- | --- |
| 100 concurrent `GetOrder` calls with 100 distinct `orderId`s | Each response matches its request `orderId` | No shared mutable JAXB DTOs |
| Interleaved `GetOrder`/`CancelOrder` operations | Right `SOAPAction` and payload QName per call | Per-invocation callbacks |
| Multiple correlation IDs | Headers match each request without trace mixing | Interceptor/callback state |
| Varying XML prefixes sharing namespace | Client unmarshals cleanly | Namespace/XML interoperability |
| Two tenants with distinct security profiles | Credentials A never sent to B | Template/sender isolation |
| One call gets SOAP Fault while others succeed | Fault affects only the failing call | Fault resolver and per-call results |
| One call times out while others complete | No mixed exceptions or responses | Transport isolation |
| HTTP pool smaller than concurrency | Queuing/timeouts behave per config, no deadlock | Pool capacity |
| Requests with JAXB live lists | Items never mix or vanish across calls | Per-call object graphs |
| Payloads using `JAXBElement` roots | Each call keeps the right QName | JAXB marshalling |
| Interleaved explicit URIs A/B | No request hits the wrong host | No runtime `setDefaultUri` |
| Controlled client cert rotation | No cross-tenant or partial configs | Lifecycle/security |
| Interceptor cleans up MDC | Subsequent requests carry no stale trace | Thread reuse |
| 1.1 `SOAPAction` and 1.2 Action/binding | Each template follows its protocol | SOAP version isolation |
| Stress test with large payloads | Bounded memory/latency | Resource usage and backpressure |

### 13.2. Gateway unit test: never mutate the template

You can mock `WebServiceTemplate` and assert the overload taking explicit URI/action callbacks, yet such tests **verify API usage only**, not live HTTP or JAXB behavior:

~~~java
@Test
void usesExplicitUriRatherThanChangingSharedDefaultUri() {
    WebServiceTemplate template = mock(WebServiceTemplate.class);
    OrdersSoapGateway gateway = new OrdersSoapGateway(template);

    // Invoke gateway.getOrder(...) using appropriate test fixtures/mocks.
    // verify(template, never()).setDefaultUri(anyString());
    // verify(template).marshalSendAndReceive(
    //    eq("https://partner.example.test/soap/orders"),
    //    any(), any(WebServiceMessageCallback.class));
}
~~~

In a complete test, invoke the call, set up fixtures, and stub responses matching real JAXB types. Commented assertions describe **what to verify**, not a standalone runnable unit test.

### 13.3. Concurrent integration test

Use a SOAP test server capable of handling concurrent requests and echoing back the received `orderId` in each matching response. Run against a localhost HTTP test server with **one real shared template bean** and one real marshaller bean:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(8);
CountDownLatch start = new CountDownLatch(1);

List<Callable<GetOrderResponse>> tasks =
    IntStream.range(0, 80)
        .mapToObj(i -> (Callable<GetOrderResponse>) () -> {
            start.await();
            return gateway.getOrder(
                "ORD-" + i,
                "corr-" + i);
        })
        .toList();

List<Future<GetOrderResponse>> futures =
    tasks.stream().map(pool::submit).toList();

start.countDown();

try {
    for (int i = 0; i < futures.size(); i++) {
        GetOrderResponse response =
            futures.get(i).get(10, TimeUnit.SECONDS);
        assertEquals("ORD-" + i, response.getOrderId());
    }
} finally {
    pool.shutdownNow();
}
~~~

This is a **JUnit/Java concurrency test skeleton**; add imports (`java.util.concurrent.*`, `java.util.stream.IntStream`, `java.util.List`), the server fixture, and the gateway implementation. The 10-second timeout is an **illustrative test guard**, not a recommended SLA. The test server itself must handle concurrent requests safely; never assume every mock server or fake transport is thread-safe.

Beyond response IDs, the test server should **record and assert** `SOAPAction` and correlation IDs per request, and confirm tokens/tenants never cross over. Asserting only the Java response can miss subtle Header leaks.

### 13.4. What is `MockWebServiceServer` for?

`MockWebServiceServer` excels at **sequential, deterministic testing** of `WebServiceTemplate`: checking XML payloads, `SOAPAction`, SOAP Headers, faults, and response handling. Do not assume a single mock server instance is a high-concurrency stress harness or that stateful matchers are thread-safe. For race conditions and connection pools, use a **genuinely concurrent HTTP server/harness** or a thread-safe stub.

A complete test suite covers:

1. Unit tests of gateway mapping/binding per operation.
2. Spring-WS client tests with `MockWebServiceServer` for normal requests, responses, and faults.
3. Multi-threaded integration tests with a real HTTP sender and marshaller.
4. Failure-injection tests for timeouts, disconnects, pool pressure, and TLS/cert rotation.
5. Cross-stack interoperability tests against WSDLs with independent clients/servers.

### 13.5. Test security separately

- One test group verifies mTLS certificates match each partner.
- Another verifies WS-Security signatures/tokens **per invocation**.
- Never treat the mere presence of `<wsse:Security>` as proof of security.
- Test certificate/keystore rotation so in-flight requests are handled cleanly per policy.
- Confirm tokens and private keys never appear in logs, exceptions, or correlation IDs.
- When callers lack access to an order, test authorization on the **server**, not merely that the client built a schema-valid request.

## 14. Common anti-patterns

| Anti-pattern | Why it fails | Solution |
| --- | --- | --- |
| `new WebServiceTemplate()` per call for identical config | Wastes setup; fragments sender/connection pools | Shared, fully configured bean |
| Calling `setDefaultUri` before each call | Race condition across threads | Explicit-URI overload |
| Calling `setMarshaller` while serving traffic | Inconsistent configuration visibility | Reconfigure outside hot paths |
| Swapping `setInterceptors` between calls | Unpredictable interceptor chains | Freeze at startup; versioned config |
| Keeping `currentRequestId` in singleton gateway | Cross-call data leak | Local variables / `MessageContext` |
| Interceptor storing `currentUser`/`currentToken` | Cross-tenant security breach | Per-invocation security context |
| Reusing mutable JAXB request DTOs | Request A overwritten by Request B | Fresh JAXB graph per call |
| Sharing raw JAXB `Marshaller` across threads | No thread-safety guarantee | `Jaxb2Marshaller` or properly isolated per-call objects |
| Sharing `SoapMessage` across requests | Mixed headers and bodies | Message factory creates a fresh message per call |
| Storing SOAP Headers in a shared array and mutating | Header races across calls | Fresh callback per invocation |
| Non-thread-safe custom message sender/pool | Corrupted responses or leaked sockets | Concurrency-verified sender |
| Unbounded concurrency and missing timeouts | Pool exhaustion and queue buildup | Capacity limits and backpressure |
| Assuming thread-safe template means TLS/WS-Security is safe | Can leak credentials or break signatures | Audit security dependencies and profiles |
| Calling arbitrary user-supplied URLs | SSRF and credential leaks to untrusted hosts | Allowlist / partner routing |
| Sharing one template across distinct client certs and mutating certs | Cross-tenant identity leak | Separate security profiles/senders |
| Retrying `SubmitOrder` with a new `requestId` after timeout | Risks duplicate orders | Idempotent retries / status queries |
| Running only single-threaded unit tests | Misses races and pool exhaustion | Concurrent wire integration tests |

## 15. Thread-safe client design workflow

~~~mermaid
flowchart TD
    A["Identify XSD/WSDL + SOAP binding"] --> B["Identify partners and security profiles"]
    B --> C["Create Jaxb2Marshaller / MessageFactory"]
    C --> D["Configure sender: timeouts, TLS, pool"]
    D --> E["Audit ClientInterceptors / custom callbacks"]
    E --> F["Configure WebServiceTemplate once"]
    F --> G["Inject into singleton gateway"]
    G --> H["Per call: fresh JAXB DTO + callback"]
    H --> I["marshalSendAndReceive with right URI/action"]
    I --> J["SOAP Fault / timeout / retry per operation"]
    J --> K["Concurrent wire tests + fault/security tests"]
~~~

### Pre-production review checklist

1. **Contract:** root QNames, SOAPAction/WS-Addressing Actions, WSDL bindings, SOAP version, and JAXB types align.
2. **Template:** configured only at startup; no setter mutations on request paths.
3. **Beans:** gateway, template, marshaller, interceptors, and sender have clear scopes and lifecycles.
4. **Per-call data:** JAXB object graphs, callbacks, SOAP Headers, principal metadata, and `requestId` are never shared mutable state.
5. **Interceptors:** all fields and dependencies are thread-safe; tracing/MDC cleaned up per lifecycle.
6. **Transport:** sender/HTTP pool handles concurrent requests with timeouts, max connections, cleanup, and backpressure.
7. **Security:** certificates/truststores, hostname verification, mTLS, and WS-Security are isolated per partner/profile.
8. **Routing:** URIs come from configuration/allowlists; never accept arbitrary target hosts from callers.
9. **Faults:** SOAP Faults are separated from transport errors; client parses details by QName and never logs credentials.
10. **Retries:** read queries and side-effecting commands have separate policies; idempotency keys are preserved cleanly.
11. **Testing:** mock tests, concurrent HTTP tests, failure injection, TLS/WS-Security, and Java/.NET interoperability.
12. **Operations:** certificate/config rotation plan, pool/latency/timeout metrics, and resource cleanup verified.

## 16. Practice exercises

**Exercise 1 — Race on `defaultUri`.** Two threads A and B share one template; A calls `setDefaultUri(urlA)` and B calls `setDefaultUri(urlB)` before A sends. Describe the resulting bug and rewrite using the proper `marshalSendAndReceive` overload.

**Exercise 2 — JAXB object graph.** A singleton gateway stores `GetOrderRequest request` in a field and calls `request.setOrderId(...)` before sending. Rewrite the method so mutable requests are never shared.

**Exercise 3 — `SOAPAction` and tracing.** Design a per-call callback sending `SoapAction` and `CorrelationId`. Explain why neither value may live in a field on a singleton interceptor.

**Exercise 4 — Custom interceptor.** A `ClientInterceptor` stores `long startedAtNanos` in a field and computes latency in `handleResponse`. Refactor it to use `MessageContext.setProperty` and `afterCompletion`.

**Exercise 5 — JAXB thread safety.** Distinguish `JAXBContext`, raw JAXB `Marshaller`, and Spring `Jaxb2Marshaller`. How can a custom `XmlAdapter` break thread safety even when the template is shared properly?

**Exercise 6 — Security profiles.** Two partners require different mTLS certificates and different truststores. Would you separate senders/templates or mutate a shared template between calls? Explain the credential-leakage risk.

**Exercise 7 — Pool capacity.** 200 concurrent requests arrive while the pool permits only 16 connections to the host. Is the template still thread-safe? Which timeout, queue, and backpressure tests are needed?

**Exercise 8 — Retries.** `SubmitOrder` times out after sending the request without receiving a SOAP response. Why is retrying with a new `requestId` dangerous, and what does server-side idempotency solve?

**Exercise 9 — Dynamic URLs.** A client extracts `partnerUrl` from a caller's SOAP Body and passes it straight into the template. What risks exist beyond thread safety? Propose a mapping/allowlist.

**Exercise 10 — Concurrency test.** Write an integration test firing 80 concurrent calls, each with a distinct `orderId` and correlation ID. Which fields should be asserted on both server and client to prove requests, responses, and Headers never mix?

**Exercise 11 — Async.** A background task captures references to a JAXB request and an old `MessageContext`. Why is that unsafe? Design an immutable snapshot and build a fresh payload on the worker thread.

**Exercise 12 — SOAP versions.** Partner A uses SOAP 1.1 and Partner B uses SOAP 1.2. Which components must be checked beyond changing `SoapAction`? Why are two separate templates with clear message factories/bindings easier to maintain?

## References

- [Spring Web Services Reference 4.1.4 — Client](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): explicitly states `WebServiceTemplate` is *thread-safe once configured* provided its dependencies are thread-safe; introduces `WebServiceGatewaySupport` and client APIs.
- [Spring-WS API 4.1 — WebServiceTemplate](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceTemplate.html): marshaller/unmarshaller, sender, URI, interceptors, and `marshalSendAndReceive` overloads.
- [Spring-WS API 4.1 — ClientInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/support/interceptor/ClientInterceptor.html): request/response/fault/`afterCompletion` callbacks.
- [Spring-WS API 4.1 — Wss4jSecurityInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html): SOAP security configuration and crypto/callback handler dependencies.
- [Spring-WS API 4.1 — WebServiceMessageCallback](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceMessageCallback.html): per-invocation message customization.
- [Spring-WS API 4.1 — SoapMessage](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/soap/SoapMessage.html): `setSoapAction` and SOAP Header/Body APIs.
- [Spring Boot Reference — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html): `WebServiceTemplateBuilder` and why Boot does not auto-create a singleton template bean.
- [Spring Framework Reference — OXM/JAXB](https://docs.spring.io/spring-framework/reference/data-access/oxm.html): `Jaxb2Marshaller`, JAXB context, and marshalling/unmarshalling.

**Remember:** **Reusing a configured `WebServiceTemplate` is idiomatic and efficient, provided all shared dependencies are also thread-safe.** Configure the template, marshaller, sender, interceptors, and security profile **once**; create JAXB payloads, SOAP callbacks/Headers, request metadata, and responses **fresh per invocation**. Never mutate `setDefaultUri` or credentials on hot paths. Combine bounded connection pooling, timeouts, profile-matched WS-Security/TLS, idempotent retries, and concurrent integration tests so your SOAP client runs reliably under multi-threaded load.
