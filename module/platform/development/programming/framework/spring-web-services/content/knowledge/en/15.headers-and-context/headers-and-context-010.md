# Keeping Per-Request Data Out of Singleton Bean Shared State

## 1. Scenario: SOAP Endpoint Returns the Wrong Partner's Data

Suppose a **Spring Web Services (Spring-WS)** application exposes a `GetOrder` operation for multiple enterprise partners. Each SOAP request carries a partner identity verified via mTLS or WS-Security, along with a correlation ID for error tracking. A developer wants to reuse that identity across processing steps and stores it in a field of a Spring bean:

```java
import org.springframework.stereotype.Component;

@Component
public class UnsafePartnerContext {
    private String currentPartnerId;

    public void setCurrentPartnerId(String value) {
        this.currentPartnerId = value;
    }

    public String getCurrentPartnerId() {
        return currentPartnerId;
    }
}
```

`@Component` defaults to **singleton scope** in Spring. Only one `UnsafePartnerContext` instance exists in that application context, shared by many requests. When request A writes `partner-A`, and request B writes `partner-B` before A reads the field back, A can receive B's identity and return unauthorized data.

```mermaid
sequenceDiagram
    participant A as SOAP request A
    participant S as Singleton bean
    participant B as SOAP request B
    A->>S: currentPartnerId = partner-A
    B->>S: currentPartnerId = partner-B
    A->>S: read currentPartnerId
    S-->>A: partner-B (WRONG)
    B->>S: read currentPartnerId
    S-->>B: partner-B
```

This is not merely a concurrency race causing scrambled logs. When the mixed value is `partnerId`, `tenantId`, account ID, token, or permission, it becomes a **cross-partner data isolation vulnerability**.

In the **SPRING_WEB_SERVICES** module, this lesson belongs to the **Headers and Context** chapter. It explains how to keep *per-invocation SOAP* data in its proper scope when building **contract-first** services with XSD/WSDL, JAXB, endpoints, and SOAP clients; while safeguarding SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise integration.

**After this lesson, you will be able to:**

1. Distinguish **shared configuration state** from **per-request data**.
2. Use `MessageContext` and immutable objects to pass metadata between interceptors and endpoints.
3. Read SOAP Headers in their proper role without treating client-declared values as authenticated identities.
4. Know when to use `@RequestScope`, method parameters, or `ThreadLocal`/MDC, and the limits of each.
5. Prevent context mix-ups under concurrency, thread pools, async execution, and retries.
6. Test partner/tenant isolation and verify SOAP Headers, responses, Faults, security, and logs.

## 2. Understanding Spring Bean Lifecycles vs SOAP Request Lifecycles

### 2.1. Singleton Does Not Mean One Request at a Time

In Spring, `@Endpoint`, `@Service`, `@Component`, `@Configuration`, and registered interceptor beans are singletons by default unless configured with another scope. One instance handles many requests:

```text
Spring application context
├── OrderEndpoint             [singleton]
├── OrderQueryService         [singleton]
├── OrderMapper               [singleton]
├── PartnerContextInterceptor [singleton]
└── RequestLogger             [singleton]

SOAP request A ─┐
SOAP request B ─┼─> share the singletons above
SOAP request C ─┘
```

This **does not make singletons inherently unsafe**. A singleton is safe when it holds **properly designed shared dependencies** and **never stores per-request data in mutable instance fields**. For instance, an endpoint holding only `private final OrderQueryService service` and `private final OrderMapper mapper`, while keeping `orderId` in local variables, is a sound design.

### 2.2. Which Data Is Allowed to Be Shared?

| Data Kind | Examples | Typical Appropriate Location |
|---|---|---|
| Immutable configuration | XML namespaces, XSD paths, endpoint URIs, payload limits | `static final` or immutable configuration beans |
| Stateless services | Stateless mappers, repository adapters, thread-safe signers | Singletons via constructor injection |
| Concurrency-controlled resources | Connection pools, HTTP clients, properly keyed caches | Singletons with concurrency control |
| Per-request data | `partnerId`, `correlationId`, received timestamp, idempotency key | Local variables, immutable context objects, `MessageContext`, or appropriate request scope |
| SOAP Header/Body | XML message for the current invocation | `WebServiceMessage` / `MessageContext` of this invocation |
| Business results | Response DTOs, exceptions, order lists | Created and consumed per request |
| Logging context | Trace/correlation metadata | Scoped MDC/observation with cleanup and propagation |
| Security principal | Verified identity and claims | Framework-managed security context; pass verified snapshots into app |

A `final` field only makes the reference constant; **it does not make the referenced object immutable or thread-safe**. For example, `private final HashMap<String,Object> currentRequest` inside a singleton remains an improperly scoped shared map if it holds per-call data.

## 3. Distinguishing SOAP Headers, HTTP Headers, and `MessageContext`

To put data in the right place, understand three nearby yet distinct mechanisms.

### 3.1. SOAP Headers Are Part of the XML Protocol

Example request with a correlation header:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:ctx="urn:example:context:v1">
  <soap:Header>
    <ctx:CorrelationId>req-20261127-001</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soap:Body>
</soap:Envelope>
```

`ctx:CorrelationId` is an XML element with QName `{urn:example:context:v1}CorrelationId`. It assists tracing, yet **never proves caller identity or permissions**. `wsse:Security`, `wsu:Timestamp`, or `wsa:Action` are also SOAP Headers, each governed by its own standard/policy processing rules.

### 3.2. HTTP Headers Belong to Transport

A SOAP-over-HTTP request may carry:

```http
POST /ws HTTP/1.1
Host: orders.example.org
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:GetOrder"
X-Correlation-Id: req-20261127-001
```

HTTP's `X-Correlation-Id` differs from the `ctx:CorrelationId` element in the SOAP Header. A system may define a policy picking one or cross-checking both, yet they are not automatically identical. Proxies can add, strip, or overwrite HTTP headers. Trust an identity-bearing HTTP header only when it comes from **trusted infrastructure that authenticates origin and prevents spoofing**.

### 3.3. `MessageContext` Is Spring-WS's Internal Processing Context

Spring-WS provides `org.springframework.ws.context.MessageContext` to access request/response `WebServiceMessage` instances and store **properties for the currently executing invocation**.

```java
// Illustrative usage inside an interceptor/endpoint:
messageContext.setProperty("request.correlationId", "req-20261127-001");

String correlationId = (String)
        messageContext.getProperty("request.correlationId");
```

This property is **not automatically serialized into a SOAP Header** and **never sent to the SOAP client**. It is internal data shared among components in the same pipeline without touching singleton fields.

| Concept | Where It Lives | Who Can See It? | Suitable For Storing |
|---|---|---|---|
| SOAP Header | Inside SOAP Envelope on the wire | Authorized hops/recipients processing the message | Correlation metadata, WS-Security, WS-Addressing per contract |
| HTTP Header | HTTP request/response over transport | Client, reverse proxies, HTTP server | Content type, action, transport metadata |
| `MessageContext` property | Inside Spring-WS invocation | Interceptors, endpoints, adapters sharing that context | Validated metadata, request-local snapshots |
| Local Java variable | Call stack / method frame | Code receiving the argument | Domain commands, request payloads, correlation |
| Singleton instance field | Inside shared bean | Every request hitting that bean | Only config / synchronized shared state, **never per-request state** |

A `MessageContext` is not a persistent store: never retain it after the request finishes, serialize it into queues, or pass the raw object to background jobs.

## 4. Anti-Pattern: Storing Per-Request State in Singleton Endpoints

Look at this example:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;

@Endpoint
public class UnsafeOrderEndpoint {
    private String currentCorrelationId;
    private String currentPartnerId;

    public void updateContext(String correlationId, String partnerId) {
        currentCorrelationId = correlationId;
        currentPartnerId = partnerId;
    }

    public String describeCurrentCall() {
        return currentCorrelationId + ":" + currentPartnerId;
    }
}
```

Adding `volatile` to these two fields **does not fix the bug**: another request can still overwrite them. Making methods `synchronized` might hide races in trivial cases while destroying concurrency, missing other code/beans, and failing to guarantee multi-step isolation; it is the wrong way to hold caller data.

### 4.1. Why Is This Bug Hard to Catch?

- Single-threaded sequential tests always pass.
- Keep-alive connections, thread pools, and schedulers shift thread execution unpredictably.
- Endpoints calling repositories or external systems widen the window for another request to overwrite the field.
- Correlation logs mix values, misleading operators into thinking they are viewing another request.
- When a field holds tenant/authorization data, the bug escalates into a data leak rather than just messy logs.

### 4.2. Alternative Design Rules

**Stop asking: "How do I create a `currentPartnerId` field every class can read?"** Instead ask: "Which request did this data come from, where was it verified, who needs it, and how should it be passed?"

Practical preference order:

1. **Method parameters or immutable commands:** clearest at application/domain boundaries.
2. **`MessageContext` properties:** handy when multiple interceptors/endpoints collaborate on one SOAP exchange.
3. **Request-scoped beans:** consider in servlet applications with a genuine need; understand scoping and async limits.
4. **MDC/ThreadLocal:** only for strict lifecycle-managed diagnostics/logging with guaranteed cleanup; never as an identity source of truth.

## 5. Designing an Immutable Object for Request Context

Suppose each request needs three pieces of data:

- `partnerId`: verified partner identity used for authorization.
- `correlationId`: tracing identifier, optionally proposed by the caller yet validated before use.
- `receivedAt`: timestamp when the system accepted the request, generated by the server.

Define a record:

```java
package com.example.orders.soap.context;

import java.time.Instant;

public record SoapCallContext(
        String partnerId,
        String correlationId,
        Instant receivedAt) {

    public static final String KEY =
            SoapCallContext.class.getName();

    public SoapCallContext {
        if (partnerId == null || partnerId.isBlank()) {
            throw new IllegalArgumentException("partnerId is required");
        }
        if (correlationId == null || correlationId.isBlank()) {
            throw new IllegalArgumentException("correlationId is required");
        }
        if (receivedAt == null) {
            throw new IllegalArgumentException("receivedAt is required");
        }
    }
}
```

**Why a record?** Each call creates its own instance with no setters; its `String` and `Instant` fields are immutable. You can pass this object to downstream code without worrying that an interceptor mutates `partnerId` mid-flight.

Notes:

- A record holding a `List` or `Map` can still reference a mutable collection. Make defensive copies or use immutable collections when needed.
- `partnerId` is a verified identity key, not permission to run every operation on every `orderId`; application services must enforce ownership/permissions.
- Never put passwords, private keys, bearer token contents, or full XML with sensitive payloads into request contexts.
- `KEY` is for internal properties, not SOAP Header names; avoid generic keys like `"user"` that collide with other extensions.

## 6. Obtaining Identity from Authenticated Sources, Not Unverified Headers

A secure design separates two data flows:

**Flow A — trusted identity:** mTLS, WS-Security signatures/UsernameTokens, or another infrastructure-verified authentication mechanism per policy. Mapped to `VerifiedPartner`.

**Flow B — client-proposed metadata:** correlation IDs in SOAP Headers/HTTP Headers. Used solely for observability after validating length, characters, and precedence; **never** proof of authorization.

Example application-defined boundary ports:

```java
package com.example.orders.soap.context;

import java.util.Optional;
import org.springframework.ws.context.MessageContext;

public record VerifiedPartner(String partnerId) {
    public VerifiedPartner {
        if (partnerId == null || partnerId.isBlank()) {
            throw new IllegalArgumentException("Verified partner id missing");
        }
    }
}

public interface VerifiedPartnerSource {
    /**
     * Returns only after upstream authentication completes.
     * If verification fails, throws and blocks business execution.
     */
    VerifiedPartner requireVerifiedPartner(MessageContext context);
}

public interface CorrelationIdReader {
    /**
     * Reads correlation data potentially supplied by the client.
     * Not treated as trusted security information.
     */
    Optional<String> readCandidate(MessageContext context);
}
```

These interfaces define **architectural boundaries**, not a complete TLS/WS-Security implementation. In production, `VerifiedPartnerSource` must connect to a verified security context/adapter. Never implement it by reading `<partnerId>partner-A</partnerId>` from the SOAP Body or an arbitrary HTTP header.

Place the three `public` declarations in **three separate Java files** (`VerifiedPartner.java`, `VerifiedPartnerSource.java`, `CorrelationIdReader.java`) in real projects.

An mTLS system may map the identity from a TLS-verified certificate to a registered partner; a WS-Security system must verify signatures/timestamps, algorithms, key trust, and policies before mapping. Merely seeing `<wsse:Security>` **does not prove** authentication occurred.

### 6.1. Treat Correlation IDs as Untrusted Input

A client may send an oversized string or control characters to break logs. Accept a correlation ID if it matches your pattern, otherwise mint a fresh ID—or reject per bilateral contract. The example below chooses a policy that **mints a server ID** when the candidate is invalid:

```java
import java.util.UUID;
import java.util.regex.Pattern;

public final class CorrelationIds {
    private static final Pattern SAFE =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private CorrelationIds() {}

    public static String normalizeOrCreate(String candidate) {
        if (candidate != null && SAFE.matcher(candidate).matches()) {
            return candidate;
        }
        return UUID.randomUUID().toString();
    }
}
```

The 64-character limit and character set are **illustrative policies**, not mandatory SOAP standards. For WS-Addressing, `wsa:MessageID` is a URI with its own semantics; validate per that spec rather than substituting this pattern.

## 7. Writing Context into `MessageContext` via a Stateless Interceptor

An `EndpointInterceptor` is an ideal place to assemble shared data for **one SOAP invocation**. The interceptor itself can be a singleton as long as it never stores `currentPartner` or `currentCorrelation` in mutable fields.

### 7.1. Complete Interceptor

```java
package com.example.orders.soap.context;

import java.time.Clock;
import java.util.Optional;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.EndpointInterceptor;

public final class SoapCallContextInterceptor
        implements EndpointInterceptor {

    private final VerifiedPartnerSource verifiedPartnerSource;
    private final CorrelationIdReader correlationIdReader;
    private final Clock clock;

    public SoapCallContextInterceptor(
            VerifiedPartnerSource verifiedPartnerSource,
            CorrelationIdReader correlationIdReader,
            Clock clock) {
        this.verifiedPartnerSource = verifiedPartnerSource;
        this.correlationIdReader = correlationIdReader;
        this.clock = clock;
    }

    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) {

        VerifiedPartner verified =
                verifiedPartnerSource.requireVerifiedPartner(messageContext);

        String proposed = correlationIdReader
                .readCandidate(messageContext)
                .orElse(null);

        SoapCallContext perCall = new SoapCallContext(
                verified.partnerId(),
                CorrelationIds.normalizeOrCreate(proposed),
                clock.instant());

        // Property scoped to the CURRENT exchange,
        // never state on the singleton interceptor.
        messageContext.setProperty(SoapCallContext.KEY, perCall);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext messageContext, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext messageContext,
            Object endpoint,
            Exception ex) {
        // No mutable request state in bean, so no fields to reset.
        // If external ThreadLocal/MDC is used, clean up per lifecycle.
    }
}
```

Breakdown:

1. All three constructor dependencies are **shared services**; they must be thread-safe under concurrent calls.
2. `VerifiedPartnerSource` returns a verified identity or throws to block business processing.
3. `CorrelationIds` applies policy bounds on client-proposed values.
4. `clock.instant()` records arrival time from an injectable clock for easy testing; never taken from an untrusted external SOAP Header.
5. `SoapCallContext` creates **a fresh instance per message context**.
6. `setProperty` shares metadata with endpoints and downstream interceptors in the same exchange without writing to singleton fields.

**Interceptor ordering matters:** authentication and schema validation layers must run per designed policy, and `VerifiedPartnerSource` must be called only after security verification completes. Never assume `handleRequest` replaces upstream security steps; project-specific interceptor/transport configurations must guarantee this precondition.

### 7.2. Registering the Interceptor

In `@EnableWs` Spring-WS configuration, register interceptors using `WsConfigurer` (or `WsConfigurerAdapter` if provided by your framework version). To avoid deprecated/version-specific adapters, the example below implements `WsConfigurer` directly per modern Spring-WS stacks:

```java
import java.time.Clock;
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

// VerifiedPartnerSource and CorrelationIdReader are provided as
// beans by separate security and SOAP Header configurations.
```

The snippet above only lists guiding imports. Confirm the exact `WsConfigurer#addInterceptors` API for your version, as configurations pass `List<EndpointInterceptor>`; `PayloadRootSmartSoapEndpointInterceptor` is unnecessary when applying to all endpoints.

A common registration setup:

```java
@EnableWs
@Configuration
public class SoapInterceptorsConfiguration implements WsConfigurer {

    private final VerifiedPartnerSource verifiedPartnerSource;
    private final CorrelationIdReader correlationIdReader;

    public SoapInterceptorsConfiguration(
            VerifiedPartnerSource verifiedPartnerSource,
            CorrelationIdReader correlationIdReader) {
        this.verifiedPartnerSource = verifiedPartnerSource;
        this.correlationIdReader = correlationIdReader;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(new SoapCallContextInterceptor(
                verifiedPartnerSource,
                correlationIdReader,
                Clock.systemUTC()));
    }
}
```

This illustrates registration on versions with `WsConfigurer#addInterceptors(List<EndpointInterceptor>)`. The interceptor is instantiated once when building the chain, **not per SOAP request**; per-request state still lives solely in `MessageContext`. To inject a fixed `Clock` in tests, expose a `Clock` bean in an independent configuration and inject it into the constructor. If your project uses Spring Boot auto-configuration, check for duplicate `@EnableWs`, servlet, or interceptor registrations. Test the **actual execution order** among WS-Security, XSD validation, the context interceptor, and endpoints.

## 8. Reading Context in `@Endpoint` Without Shared Mutable State

### 8.1. A Typed Context Reader

To avoid casting `Object` in every endpoint, create a stateless helper:

```java
package com.example.orders.soap.context;

import org.springframework.stereotype.Component;
import org.springframework.ws.context.MessageContext;

@Component
public final class SoapCallContextReader {

    public SoapCallContext require(MessageContext messageContext) {
        Object value = messageContext.getProperty(SoapCallContext.KEY);
        if (value instanceof SoapCallContext context) {
            return context;
        }
        throw new IllegalStateException(
                "Verified SOAP call context was not initialized");
    }
}
```

`SoapCallContextReader` is a singleton yet **holds zero request state**. It reads strictly from the supplied `MessageContext`, so one request cannot overwrite another's state inside the helper.

### 8.2. Endpoint Accepting `MessageContext` as a Parameter

Assuming XSD defines `GetOrderRequest` and `GetOrderResponse`, XJC/JAXB generates both classes. Spring-WS supports compatible SOAP endpoint parameter types, including `MessageContext` on standard annotation endpoint adapters.

```java
package com.example.orders.soap.endpoint;

import com.example.orders.application.OrderQueryService;
import com.example.orders.soap.context.SoapCallContext;
import com.example.orders.soap.context.SoapCallContextReader;
import com.example.orders.soap.generated.v1.GetOrderRequest;
import com.example.orders.soap.generated.v1.GetOrderResponse;
import com.example.orders.soap.mapper.OrderContractMapper;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";

    private final SoapCallContextReader contextReader;
    private final OrderQueryService queryService;
    private final OrderContractMapper mapper;

    public OrderEndpoint(
            SoapCallContextReader contextReader,
            OrderQueryService queryService,
            OrderContractMapper mapper) {
        this.contextReader = contextReader;
        this.queryService = queryService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request,
            MessageContext messageContext) {

        SoapCallContext caller = contextReader.require(messageContext);
        var snapshot = queryService.findForPartner(
                caller.partnerId(), request.getOrderId());

        return mapper.toResponse(snapshot);
    }
}
```

Here:

- `GetOrderRequest`/`GetOrderResponse` reflect the XSD/WSDL contract.
- `OrderQueryService#findForPartner` enforces partner-level access permissions for the order, not merely trusting that identity was verified.
- `mapper` converts domain objects back to JAXB responses; generated classes stay free of caller state.
- `MessageContext` is scoped strictly to the **current call**, never stored in fields or caches.
- There are no `currentPartnerId` or `currentRequest` fields on the `OrderEndpoint` instance.

Verify with tests that your annotation endpoint adapter and Spring-WS version resolve `MessageContext` as expected and that the interceptor populates the property before the endpoint runs.

### 8.3. Passing Context to the Application via Immutable Commands

The application layer should not depend on `MessageContext` or `SoapMessage`. Instead of:

```java
// Discouraged in domain/application services:
OrderSnapshot findOrder(MessageContext soapContext, String orderId);
```

let the application contract accept a command:

```java
package com.example.orders.application;

public record GetOrderQuery(
        String partnerId,
        String orderId,
        String correlationId) {
}

public interface OrderQueryService {
    OrderSnapshot find(GetOrderQuery query);
}
```

The endpoint constructs the query from verified data:

```java
SoapCallContext caller = contextReader.require(messageContext);
GetOrderQuery query = new GetOrderQuery(
        caller.partnerId(), request.getOrderId(), caller.correlationId());
OrderSnapshot snapshot = queryService.find(query);
```

This keeps the domain SOAP-agnostic and makes unit tests crystal clear: each `GetOrderQuery` carries the identity of its own invocation. Services may accept correlation as metadata for tracing, yet never use correlation IDs as access-control proof.

## 9. Reading and Writing SOAP Headers: Preserving Trust Boundaries

### 9.1. Receiving a SOAP Header Does Not Mean It Is Verified

Spring-WS provides `SoapMessage`/`SoapHeader` APIs and header access via annotated endpoints or interceptors. Headers are **data sent over the wire**, modifiable by clients unless signed or protected by trust policies.

Verification guidelines:

| SOAP Header | Safe to Use For | Never Assume It Grants |
|---|---|---|
| `ctx:CorrelationId` | Tracing after format validation | Authentication or authorization |
| `wsse:Security` | Input to a security processor | Trusted principal merely by existing |
| `wsu:Timestamp` | Freshness/replay checks per WS-Security policy | Business timestamp unless contract specifies |
| `wsa:MessageID` | Message identity per WS-Addressing policy | Business idempotency key without dedicated rules |
| `ctx:TenantId` | Metadata cross-checked against verified identity | Selecting DB/tenant solely from self-declared value |

If a Header includes `soap:mustUnderstand`, `role/actor`, or routing directives, handle it per SOAP version and WSDL/policy. Never silently ignore mandatory Headers or assume every Header targets the ultimate endpoint.

### 9.2. Writing Correlation Headers to Responses

When the contract permits correlation headers on responses, add them from the **current response's context**, never from a shared field.

```java
import javax.xml.namespace.QName;
import org.springframework.ws.context.MessageContext;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

public final class CorrelationResponseHeaderWriter {
    private static final QName NAME = new QName(
            "urn:example:context:v1", "CorrelationId", "ctx");

    public void write(MessageContext messageContext,
                      SoapCallContext callContext) {
        if (!messageContext.hasResponse()) {
            throw new IllegalStateException("SOAP response is not available");
        }
        if (!(messageContext.getResponse() instanceof SoapMessage response)) {
            throw new IllegalStateException("SOAP response required");
        }

        SoapHeaderElement element = response
                .getSoapHeader().addHeaderElement(NAME);
        element.setText(callContext.correlationId());
    }
}
```

This helper illustrates the SOAP response path; integrate invocation explicitly into `handleResponse`/response generation or an equivalent hook. When the response is a SOAP Fault, follow a dedicated policy governing whether correlation headers are included.

**WS-Security note:** if response bodies/headers are signed, add correlation headers **before signing** if policy requires protecting them, or decide explicitly on unsigned headers. Modifying XML after signing can break signature validation.

### 9.3. Never Store SOAP Header Objects in Singletons

This pattern remains broken:

```java
@Component
public class UnsafeHeaderHolder {
    private SoapHeaderElement lastHeaderElement;

    public void set(SoapHeaderElement element) {
        lastHeaderElement = element;
    }
}
```

A `SoapHeaderElement` is normally tied to the request message; holding references to it retains XML nodes and sensitive metadata, causing data mix-ups and memory leaks. When values are needed downstream, **extract, validate, and construct immutable values** inside `MessageContext` or commands.

## 10. `MessageContext` Is Not HTTP Request Scope

`MessageContext` is the context of **one SOAP exchange handled by Spring-WS**. In SOAP-over-HTTP deployments on Spring Boot, servlet **Spring Web request scope** also exists, yet the two are not synonymous.

### 10.1. Comparing Storage Scopes

| Mechanism | Scope | Pros | Caveats |
|---|---|---|---|
| Local variables / arguments | Single Java call | Explicit, easy to test, minimal hidden state | Must be passed through layers that need it |
| `MessageContext` property | One SOAP exchange in Spring-WS | Natural fit for interceptors/endpoints | Never retain past request; never assume thread-safe if mutated concurrently |
| `@RequestScope` | One HTTP servlet request when web request context is active | Easy injection of request-only beans via proxy | Coupled to web/servlet scope; does not propagate to async threads automatically |
| `ThreadLocal` | Current thread | Convenient for certain context diagnostics | Thread pool reuse and async cause leaks/bugs without cleanup |
| MDC | Usually thread-based logging context | Enriches logs with correlation fields | Requires cleanup and propagation; never an identity source |
| Singleton field | Bean / app context lifetime | For config and thread-safe caches | **Unsuitable for per-request state** |

### 10.2. Should You Use `@RequestScope`?

In **Spring MVC/Servlet** apps, request-scoped beans can hold certain HTTP metadata:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope
public class HttpRequestDiagnostics {
    private String correlationId;

    public String getCorrelationId() {
        return correlationId;
    }

    public void setCorrelationId(String correlationId) {
        this.correlationId = correlationId;
    }
}
```

Each HTTP request gets a scoped instance when request context is active; injecting into a singleton uses a scoped proxy. However:

- This is **HTTP request scope**, not `MessageContext`, and does not represent SOAP exchanges over non-HTTP transports.
- A normal SOAP exchange maps to one HTTP request, yet batching, callbacks, or async flows may diverge.
- Request-scoped proxies are not guaranteed usable on background threads after the HTTP request closes.
- Before creating a mutable request-scoped bean, check whether an immutable record + explicit method arguments is simpler.

In short, `@RequestScope` can fit specific apps, yet is neither mandatory nor optimal for every SOAP endpoint.

## 11. Why Are `ThreadLocal` and MDC Error-Prone as Request Context?

`ThreadLocal<T>` binds values to a **thread**, not a **SOAP request**. Servlet containers reuse thread pools: the same thread can serve request A and then request B; conversely, one request may hop across threads under async execution.

### 11.1. Dangerous Example

```java
public final class UnsafeThreadPartner {
    private static final ThreadLocal<String> PARTNER = new ThreadLocal<>();

    public static void set(String partner) {
        PARTNER.set(partner);
    }

    public static String current() {
        return PARTNER.get();
    }

    // Missing remove() after request:
    // data can linger on the pooled thread for the next request.
}
```

Two major bugs:

1. **Cross-request context leaks on pooled threads:** if `remove()` is missed on either success or error paths.
2. **Context loss across thread switches:** async tasks on worker threads lack the right value; using `InheritableThreadLocal` with thread pools causes accidental copying and harder cleanup.

Even when a security library uses thread-bound context internally, creating a second application `ThreadLocal` for `partnerId` increases drift risk. Better: extract the framework-verified identity at the boundary and **pass an immutable object** into use cases.

### 11.2. MDC: Strictly for Logging, with Explicit Cleanup

SLF4J/Logback MDC attaches `correlationId` to logs. For a synchronous block:

```java
import org.slf4j.MDC;

public void processWithLogging(
        SoapCallContext call, Runnable businessWork) {

    try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("correlationId", call.correlationId())) {
        businessWork.run();
    }
    // Closing scope restores/removes the entry per MDC API,
    // preventing this request's metadata from bleeding into the next.
}
```

If setting MDC in an interceptor covering the entire pipeline, manage its lifecycle strictly:

- Clean up on normal requests, SOAP Faults, exceptions, and interceptor short-circuits.
- Verify `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion` ordering on your Spring-WS version; never assume cleanup hooks run on pre-interceptor parse/transport errors.
- During async execution, propagate logging context deliberately and clean up on target threads; never pass raw security contexts or SOAP messages ad-hoc.
- Never put tokens, certificates, passwords, personal addresses, or sensitive XML payloads into MDC.

**MDC is not an authorization source of truth.** If MDC holds `partner-A` while authentication established `partner-B`, code must trust verified identity, never the string in logging context.

## 12. Concurrency and Immutability: A Closer Look

### 12.1. Request-Local Variables Are Never Shared

This singleton endpoint keeps per-request scope safe:

```java
@Endpoint
public class StatelessOrderEndpoint {
    private final OrderQueryService service;

    public StatelessOrderEndpoint(OrderQueryService service) {
        this.service = service;
    }

    public OrderSnapshot query(String partnerId, String orderId) {
        GetOrderQuery query = new GetOrderQuery(
                partnerId, orderId, "server-generated-correlation");
        return service.find(query);
    }
}
```

Each invocation constructs its own `GetOrderQuery`; no mutable field holds `partnerId`. Still, **the entire call chain must remain thread-safe**: if `OrderQueryService` stores `currentTenant` in a field for the repository, the cross-request bug simply moves one layer down.

### 12.2. Mistakes in Repositories/Connections Are Equally Dangerous

Suppose a multi-tenant app switches database schemas per tenant. Never write:

```java
@Component
class UnsafeTenantRouter {
    private String tenant;

    void chooseTenant(String newTenant) {
        tenant = newTenant;
    }
}
```

Tenant selection must derive from the use case's verified identity, honor transaction/connection boundaries, and reset connection state when pooling or routing schemas. If using ORM/routing libraries backed by thread-bound tenant contexts, follow framework rules strictly and test under connection reuse, async execution, and exceptions.

Moving `partnerId` into `MessageContext` is not enough if the repository beneath still relies on a mutable singleton field.

### 12.3. Beware of Caches

Caches are intentional shared state, so keys must include full isolation dimensions:

```java
public record OrderCacheKey(String partnerId, String orderId) {
}
```

If caching solely by `orderId` while two partners share an ID, one partner can receive the other's response. Depending on permission models, you may also need versions, permission fingerprints, or to skip caching sensitive entries altogether. Enforce TTLs, invalidation, and leak prevention.

Never cache `MessageContext`, `SoapHeader`, request JAXB DTOs, or security credentials just to "make reuse faster".

## 13. Async, Background Jobs, and Retries: Convert Context into Explicit Data

A SOAP command may accept a request and trigger slow processing on a queue or `@Async`. By the time the background worker runs, the servlet request is finished; `MessageContext` and request-scoped beans are no longer valid live sources.

### 13.1. Create an Immutable Command Before Leaving the Request

```java
package com.example.orders.application;

import java.time.Instant;

public record SubmitOrderJob(
        String partnerId,
        String clientRequestId,
        String correlationId,
        Instant acceptedAt,
        String canonicalOrderId) {
}
```

An endpoint can build the job after validation and authorization:

```java
SoapCallContext context = contextReader.require(messageContext);

SubmitOrderJob job = new SubmitOrderJob(
        context.partnerId(),
        request.getClientRequestId(),
        context.correlationId(),
        context.receivedAt(),
        canonicalOrderId);

jobPublisher.publish(job);
```

Classes like `jobPublisher`, `request`, and `canonicalOrderId` are application-specific. The key rule is that **the job holds only necessary data**, never `MessageContext`, `HttpServletRequest`, live JAXB object graphs, or references to a singleton field with `currentPartner`.

### 13.2. Never Confuse Correlation IDs with Idempotency Keys

| Data | Meaning | Example Use |
|---|---|---|
| `correlationId` | Groups logs/traces for an execution | Linking logs across services A and B |
| `clientRequestId` / idempotency key | Identifies one logical command across retries | Avoiding duplicate orders on client retry |
| `orderId` | Business entity identifier | Querying or updating an order |
| `partnerId` | Verified partner identity | Checking permissions and partitioning data |
| `wsu:Timestamp` | Timestamp metadata for WS-Security policy | Checking freshness/replay tokens |

A retry can carry a **different correlation ID** yet the **same idempotency key**. If an app uses correlation ID as the idempotency key, clients generating a fresh correlation ID on retry will create duplicate orders. Define idempotency keys in the contract with durable persistence and policy.

### 13.3. Thread Pools and Context Propagation

When using `CompletableFuture` or task executors, pass the immutable `SubmitOrderJob`/command into the task:

```java
public void enqueue(
        SubmitOrderJob job,
        java.util.concurrent.Executor executor,
        OrderBackgroundProcessor processor) {
    executor.execute(() -> processor.process(job));
}
```

`OrderBackgroundProcessor` is an application-defined interface. In production, add error handling, retry/dead-letter queues, and transaction policies. The task runs on another thread with all required metadata already captured; it depends on neither `ThreadLocal` nor an expired SOAP request context.

**Security caveat:** identity snapshots inside jobs must be authenticated at ingress and tamper-protected in queues/storage. For sensitive or delayed operations, you may need to **re-check permissions at execution time** per business rules; initial ingress authentication is not eternal authorization.

## 14. SOAP Headers, WS-Security, and Context Integrity

### 14.1. Three Easily Confused Timestamps

```text
<wsu:Timestamp>            = security message freshness
<ord:occurredAt>           = business event time (per contract)
SoapCallContext.receivedAt = server arrival timestamp
```

These three values can diverge. Never substitute `wsu:Created` or business `occurredAt` for `receivedAt` without explicit rules.

### 14.2. What Does WS-Security Sign?

When SOAP Headers carry identity or correlation metadata:

- **WS-Security** may sign the Body and specific Headers per policy; verify signatures, trust chains/certificates, timestamps, and replay protection.
- If a field sits outside the signed scope, never treat it as trusted merely because the Body was signed.
- On outbound responses, finish constructing payloads/headers before signing in the pipeline; mutating signed nodes invalidates signatures.
- Certificate verification does not replace authorization: a valid partner is not automatically permitted to read every account.

### 14.3. Recommended Processing Order

```mermaid
flowchart TD
    A["Receive SOAP over HTTPS/mTLS"] --> B["Safe XML parse & limits"]
    B --> C["Verify WS-Security per policy"]
    C --> D["Resolve verified partner identity"]
    D --> E["Create per-request SoapCallContext"]
    E --> F["Validate payload XSD"]
    F --> G["Endpoint + business authorization"]
    G --> H["JAXB response / SOAP Fault"]
    H --> I["Attach response headers per contract"]
    I --> J["Sign/serialize and send SOAP response"]
```

This diagram illustrates **principled ordering**, not an imposition of exact callback order across every Spring-WS interceptor/provider. Some systems validate schemas before security depending on policy and cost; what is non-negotiable is **never trusting unverified identity/metadata and never executing business side effects before security policies pass**.

Additionally, malformed requests may be rejected at HTTP transport/message parsing before any interceptor creates `SoapCallContext`; error handling must not assume a client-supplied correlation ID is always present.

## 15. SOAP Faults and Context Cleanup

When an endpoint throws `OrderNotFoundException` or a security interceptor rejects a request, Spring-WS translates failures into SOAP Faults via exception resolvers depending on placement and configuration.

Classification table:

| Error | Detecting Layer | Handling |
|---|---|---|
| Wrong SOAP Envelope version | Message factory/transport | HTTP error or SOAP VersionMismatch per stack |
| Un-understood mandatory Header | SOAP header processing | Fault per SOAP version and mustUnderstand policy |
| XSD-invalid XML payload | `PayloadValidatingInterceptor` or validator | Invalid-request Fault |
| Invalid signature/timestamp/certificate | Transport/security interceptor | Reject before application layer |
| Verified partner missing | `VerifiedPartnerSource` | Fail closed; never fabricate dummy context |
| Partner unauthorized for `orderId` | Application authorization | Fault compliant with contract and privacy policy |
| Order does not exist | Application service | Versioned business Fault |
| Repository timeout | Infrastructure | Appropriate Server Fault masking internal details |

`SoapFaultMappingExceptionResolver` or a custom resolver emits SOAP Faults with contract codes/reasons/details. **Never return an empty `GetOrderResponse` as success just because request context was missing.** When returning correlation headers on Faults, ensure policy allows it, a response message exists, and adding the header preserves security.

### 15.1. Do Not "Clean Up" Singleton Fields

Some code tries to patch the anti-pattern:

```java
try {
    singleton.setCurrentPartnerId(partnerId);
    return service.execute();
} finally {
    singleton.setCurrentPartnerId(null);
}
```

This remains **unsafe** under concurrent requests. One request can wipe out another request's state. `finally` only runs at the end of the current invocation; it does not make a shared field request-local.

With `MessageContext` and local objects, there are no global fields to reset. If external MDC or `ThreadLocal` is also used, clean up **per thread scope on every exit path**, yet never use them as primary identity stores.

## 16. Unit Testing: Proving the Shared-State Bug and Its Fix

### 16.1. A Reproducible Race Experiment

This test intentionally breaks isolation using a singleton. Two threads write the field, wait at a barrier, and then read. One thread observes the other request's value:

```java
import java.util.concurrent.CyclicBarrier;

public final class UnsafeSharedStateDemo {
    private String currentPartner;

    public String handle(
            String partner, CyclicBarrier afterWrite) throws Exception {
        currentPartner = partner;
        afterWrite.await();
        return currentPartner;
    }
}
```

This snippet exists strictly to **demonstrate the bug**. Never deploy this pattern to production. Regardless of thread scheduling, once both threads write and pass the barrier, both read a shared field holding the last write. One of the two requests is guaranteed to read the wrong identity when partners differ without additional writes.

### 16.2. Version Without Shared Request State

```java
public final class StatelessHandler {

    public String handle(
            String partner, java.util.concurrent.CyclicBarrier barrier)
            throws Exception {
        String perCallPartner = partner;
        barrier.await();
        return perCallPartner;
    }
}
```

Each invocation owns its own local variable; concurrent requests never overwrite each other's field. Likewise, a fresh `SoapCallContext` stored inside each request's `MessageContext` is the sound Spring-WS design.

### 16.3. Testing `SoapCallContextReader` Independently

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.ws.context.MessageContext;

class SoapCallContextReaderTest {

    private final SoapCallContextReader reader =
            new SoapCallContextReader();

    @Test
    void readsOnlyContextSuppliedByCurrentExchange() {
        MessageContext requestA = mock(MessageContext.class);
        MessageContext requestB = mock(MessageContext.class);

        SoapCallContext a = new SoapCallContext(
                "partner-A", "corr-A", Instant.parse("2026-11-27T01:00:00Z"));
        SoapCallContext b = new SoapCallContext(
                "partner-B", "corr-B", Instant.parse("2026-11-27T01:01:00Z"));

        when(requestA.getProperty(SoapCallContext.KEY)).thenReturn(a);
        when(requestB.getProperty(SoapCallContext.KEY)).thenReturn(b);

        assertEquals("partner-A", reader.require(requestA).partnerId());
        assertEquals("partner-B", reader.require(requestB).partnerId());
        assertEquals("corr-A", reader.require(requestA).correlationId());
    }

    @Test
    void missingContextIsRejected() {
        MessageContext request = mock(MessageContext.class);
        assertThrows(IllegalStateException.class,
                () -> reader.require(request));
    }
}
```

This test exercises the stateless helper; add integration tests proving the interceptor populates the context on real request messages and never resolves spoofed identities through authentication.

## 17. Spring-WS Integration Testing: Go Beyond Direct Java Calls

`spring-ws-test` offers `MockWebServiceClient` for inbound endpoints and `MockWebServiceServer` for outbound `WebServiceTemplate`. For request scoping, calling Java endpoint methods directly skips the dispatcher, interceptors, SOAP Headers, and security pipeline.

### 17.1. Essential Test Matrix

| Scenario | Expectation |
|---|---|
| Request A with verified identity A and A's order | Returns only A's data |
| Request B with verified identity B and B's order | Returns only B's data |
| Concurrent requests A and B | No swapping of partner, order, or correlation in responses/logs |
| Self-declared SOAP Header `partnerId=B` with verified identity A | Declared value never grants B's access |
| Oversized / control-char Correlation ID | Normalized, replaced, or rejected per policy without breaking logs |
| Missing verified identity | Rejected; application service does not run |
| XSD-invalid request | Rejected before business side effects |
| SOAP 1.1/1.2 matching binding | Response Header/Body/Fault match SOAP version |
| Business SOAP Fault | Does not leak this request's state to the next request |
| Invalid TLS/mTLS or WS-Security signature | Zero access granted and zero side effects |
| Async job after HTTP response | Job retains needed immutable metadata; never reads expired request context |
| Connection/cache reuse between A and B | Zero tenant A data appears in B's results |

### 17.2. Golden XML

Maintain contract-aligned test fixtures:

```text
src/test/resources/soap/
  request/get-order-partner-a.xml
  request/get-order-partner-b.xml
  request/get-order-spoofed-header.xml
  request/get-order-invalid-schema.xml
  response/get-order-partner-a.xml
  response/get-order-partner-b.xml
  fault/unauthorized.xml
  fault/order-not-found.xml
```

For SOAP XML, assert namespace URIs and local names rather than just `ctx`/`ns2` prefixes. For WS-Security, run real signature/timestamp verification tools; raw string comparison never proves security requirements.

### 17.3. Run Concurrency Tests Across Real HTTP Boundaries

Some test helpers or mock servlets do not fully replicate container concurrency or security contexts. To test for data leaks:

1. Boot a test server using the same bean scopes and interceptors as production.
2. Send two streams of requests from two distinct trusted identities using separate clients or parallel load.
3. Deliberately inject latency in the application layer at potential interleaving points.
4. Verify every SOAP response and audit record carries the exact partner/correlation of its own request.
5. Repeat with business errors, timeouts, HTTP keep-alive, retries, and thread-pool reuse.
6. For async flows, execute tasks on a dedicated executor and verify explicitly passed metadata.

Never share a non-thread-safe SOAP test client instance across threads unless the library guarantees thread safety. Choose concurrency-safe clients or give each test worker its own client.

### 17.4. Observability Helps Catch Context Leaks

When recording logs/metrics, include:

- Sanitized Correlation ID.
- Operation QName and SOAP version.
- Partner identifier permitted in logs per organizational policy.
- Authorization outcome and fault category, excluding secrets.
- Duration, backend call count, retry count, and status.

Never log raw SOAP Headers containing UsernameTokens/passwords, full certificate chains, signatures, or PII payloads just to debug concurrency. Test correlation/partner pairs using non-sensitive synthetic IDs.

## 18. Common Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Request A gets B's `partnerId` | Singleton stores mutable `currentPartner` | Create immutable `SoapCallContext` per message |
| Later request logs old correlation | MDC/ThreadLocal not cleaned up | Use `try/finally` or closeable MDC across all error paths |
| Async worker sees null identity | `ThreadLocal` does not propagate to executor | Pass explicit immutable commands/jobs |
| Another request alters context Map | Shared mutable `HashMap` in singleton | Never store request data in shared Maps; use request-local values |
| Self-declared SOAP Header becomes tenant | Trusting unverified input | Derive identity from verified mTLS/WS-Security; check authorization |
| `@RequestScope` fails in background task | HTTP request already finished | Snapshot immutable values before publishing task |
| Cache returns another partner's order | Cache key lacks tenant/partner | Include isolation keys and domain authorization |
| `MessageContext` retained past request | Stored in queues/singletons/statics | Keep only needed immutable values |
| Response Header carries stale request's correlation | Header writer uses mutable field | Read current context; emit header per response |
| SOAP Fault lacks correlation | Error occurred before request context or response creation | Safe server fallback ID and clear fault/header policy |
| Access granted merely because WS-Security Header exists | Confusing raw input with trusted identity | Verify signatures/timestamps/trust before application layer |
| Modifying Header after XML signature | Mutates signed node | Order header construction and signing properly |
| Using `volatile` or `synchronized` to "fix" tenant bugs | Shared state still wrongly scoped | Eliminate shared mutable state; avoid coarse locking |
| Single-threaded tests pass, production mixes requests | Missing concurrency/HTTP integration tests | Test parallel identities, errors, and timeouts |
| Endpoint scope fixed, yet service beneath keeps `currentTenant` | Fixed only the endpoint | Audit the full call chain and persistence boundaries |

## 19. Workflow for Designing Request Contexts

```mermaid
flowchart TD
    A["Data needed across SOAP steps"] --> B{"Immutable configuration?"}
    B -->|Yes| C["Singleton immutable configuration"]
    B -->|No| D{"Comes from client/header?"}
    D -->|Yes| E["Safe parse + validation + trust policy"]
    D -->|No| F["Mint internal metadata at ingress"]
    E --> G["Verify identity / isolate untrusted metadata"]
    F --> H["Immutable SoapCallContext"]
    G --> H
    H --> I["MessageContext property / method arguments"]
    I --> J["SOAP-agnostic application command"]
    J --> K{"Async processing?"}
    K -->|Yes| L["Immutable job snapshot + re-check permissions if needed"]
    K -->|No| M["Synchronous execution, zero singleton mutable state"]
    L --> N["Concurrency + security + SOAP contract tests"]
    M --> N
```

Pre-merge checklist:

- [ ] No `currentRequest`, `currentPartner`, `currentHeader`, or mutable request fields on singleton endpoints/interceptors/services.
- [ ] Identity comes from verified authentication; self-declared SOAP/HTTP Headers are never used for access control.
- [ ] Each request builds an immutable context object or passes data via method arguments.
- [ ] `MessageContext` properties are set and read strictly within the processing lifecycle.
- [ ] Business services accept commands/domain objects, never raw SOAP/servlet contexts.
- [ ] Correlation IDs are bounded/sanitized and never substituted for idempotency keys.
- [ ] MDC/ThreadLocals (if used) are cleaned on every error path; async propagation is explicit.
- [ ] Response Headers are built from the current request context per WSDL/WS-Security policy.
- [ ] Caches, repositories, tenant routing, and connection pools preserve strict data isolation.
- [ ] Tests cover concurrency, XSD, SOAP Faults, WS-Security, and client interoperability.

## 20. Hands-On Exercises

### Exercise 1 — Exposing Shared-State Bugs

Create a singleton bean with `currentPartnerId` as in section 1. Invoke it concurrently from two threads using the `CyclicBarrier` pattern from section 16. Observe the corruption, then refactor the method to accept `partnerId` as an argument and keep per-invocation state isolated. Explain why `volatile` cannot fix the bug.

### Exercise 2 — Building `SoapCallContextInterceptor`

For a `GetOrder` operation:

1. Create record `SoapCallContext(partnerId, correlationId, receivedAt)`.
2. Mock `VerifiedPartnerSource` returning partner A or B per test message without reading unverified XML fields.
3. Build a correlation reader extracting values from SOAP Headers while enforcing length/character limits.
4. Store the context into `MessageContext` via `setProperty`.
5. Have the endpoint read via context reader and invoke the service with an immutable query.
6. Test that missing context fails closed rather than defaulting to `anonymous`.

### Exercise 3 — Correlation Response Headers and SOAP Faults

Add the `{urn:example:context:v1}CorrelationId` response Header per contract. Send two sequential and then concurrent requests, asserting each response header matches its own ID. Next, trigger an `ORDER_NOT_FOUND` error and decide per policy whether correlation appears on the Fault. If responses are signed, verify the header is added at the right stage.

### Exercise 4 — Background Jobs and Idempotency

A `SubmitOrder` operation accepts `clientRequestId` and spawns an async job. Design `SubmitOrderJob` containing verified partner ID, idempotency key, correlation ID, and arrival timestamp. Pass neither `MessageContext` nor `ThreadLocal` into the queue. Retry with the same `clientRequestId` and a new correlation ID; describe how duplicate order creation is prevented.

### Exercise 5 — Multi-Partner Security Review

Simulate two partners A and B sharing an external `orderId`. Write tests proving:

- A cannot read B's data even by sending SOAP Header `partnerId=B`.
- B never receives A's cached data.
- Concurrent requests maintain exact correlation and authorization.
- Invalid WS-Security signatures reject before causing side effects.
- Logs contain no tokens, private keys, or sensitive SOAP Bodies.

## 21. Summary

The takeaway is not "switch every bean to request scope". **Singletons are the right choice for most endpoints, interceptors, and services when designed with zero mutable request state.** Data belonging to a single SOAP invocation must live in local variables, immutable objects, `MessageContext`, or an appropriate request scope; across async boundaries, pass required metadata explicitly in commands/jobs.

In contract-first Spring Web Services, **XSD/WSDL defines published payloads and Headers**, the **message factory** manages SOAP messages, **interceptors/security** verify metadata, **JAXB/endpoints** handle XML, and **application services** enforce authorization and business logic. Respecting those boundaries prevents mixing identities, correlation, and data across partners—while making SOAP Faults, WS-Security, concurrency testing, and enterprise operations reliable.
