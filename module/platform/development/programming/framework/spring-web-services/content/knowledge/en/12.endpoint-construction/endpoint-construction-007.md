# Singleton Endpoints, Per-Request Data, and Thread Safety

In **Spring Web Services (Spring-WS)**, a SOAP endpoint is typically a **singleton Spring bean**: a single instance of the `@Endpoint` class serves many requests over the application's lifetime. When two partner systems send SOAP requests concurrently, both calls can enter **the exact same Java object** yet must be processed with **isolated per-request data**. If an endpoint stores the current request, SOAP Header, token, or in-progress response in a mutable field, Customer A's data risks leaking to Customer B.

This lesson belongs to the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module, within **contract-first** SOAP development: XSD/WSDL defines QNames and message shapes; JAXB/OXM maps XML to objects; endpoints execute business delegation; interceptors handle validation, SOAP Faults, XML security, and WS-Security; and clients test against the contract for interoperability. The focus here is not "making everything a singleton," but **decoupling shared bean lifecycles from per-invocation state**.

> Design principle: a singleton endpoint should hold only **configured, thread-safe dependencies**, while requests, responses, correlation IDs, SOAP messages, tokens, and processing buffers must belong to a **single invocation's scope** or an explicitly managed scoped context.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences among **singleton bean**, **thread**, **HTTP request**, **SOAP message**, and **business transaction**.
- Build stateless `@Endpoint` classes using `@PayloadRoot` and `@RequestPayload` without storing request data in instance fields.
- Detect race conditions and data leakage when endpoints or dependent services hold mutable state.
- Distinguish **request-local** data, **shared immutable** data, and **synchronized shared** resources.
- Apply dependency injection, services/repositories, transactions, and idempotency safely under concurrent requests.
- Recognize concurrency hazards in JAXB/OXM, SOAP interceptors, WS-Security callbacks, `ThreadLocal`, and asynchronous execution.
- Write multi-threaded tests and SOAP/XSD/WSDL tests verifying no data crosses between requests.
- Establish a pre-release checklist for enterprise endpoints.

## 2. Understanding a Singleton `@Endpoint`'s Lifecycle Properly

By default, Spring creates `@Endpoint` beans with **singleton scope** unless another scope is specified. That means one managed instance per Spring application context—it **does not mean** only one copy exists globally when running multiple instances/pods or multiple application contexts.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant D as Spring-WS dispatcher
    participant E as OrderEndpoint singleton
    participant S as OrderService

    par Request A
        A->>D: SOAP request (REQ-A)
        D->>E: getStatus(requestA)
        E->>S: findStatus(orderA)
        S-->>E: resultA
        E-->>D: responseA
        D-->>A: SOAP response REQ-A
    and Request B
        B->>D: SOAP request (REQ-B)
        D->>E: getStatus(requestB)
        E->>S: findStatus(orderB)
        S-->>E: resultB
        E-->>D: responseB
        D-->>B: SOAP response REQ-B
    end
```

Two calls can interleave on the same endpoint instance. However, the Java parameters `requestA` and `requestB` are **two distinct objects** when the runtime creates/unmarshals one per message. Each method invocation gets its own stack frame and local variables; those variables are not shared merely because both calls run on the same object.

### Four Scopes to Distinguish

| Scope | Typical Lifetime | Examples | Rule |
|---|---|---|---|
| **Singleton bean** | Lifetime of the Spring application context | `OrderEndpoint`, stateless services, configured marshallers | Do not store mutable per-request state in fields. |
| **Execution thread** | Managed by thread pool; reused across many requests | Servlet worker thread | Never treat one thread as permanently bound to one request. |
| **Single SOAP request** | From message receipt until that request completes | JAXB request DTO, SOAP header, correlation ID, writer | Data must stay isolated from other requests. |
| **Business transaction** | Managed transaction boundary | Reading/writing orders, idempotency keys | Maintain atomicity/isolation at the data store, not via singleton fields. |

**Singleton does not mean thread-safe.** Singleton only governs instance count. A **stateless** singleton is naturally safe for concurrent calls; a singleton with mutable fields still breeds race conditions. Conversely, a shared dependency like a connection pool can be thread-safe through proper internal synchronization.

## 3. Starting from XSD/WSDL to Scope Data Correctly

In **contract-first** design, the XSD defines the exact XML request/response structure while the WSDL describes operations linked to those global elements. Never let bean names or endpoint state implicitly define the API.

Abbreviated `orders-v1.xsd` example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="https://example.org/contracts/order/v1"
    targetNamespace="https://example.org/contracts/order/v1"
    elementFormDefault="qualified">

    <xs:simpleType name="NonEmptyToken">
        <xs:restriction base="xs:token">
            <xs:minLength value="1"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:element name="GetOrderStatusRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="ord:NonEmptyToken"/>
                <xs:element name="orderId"
                            type="ord:NonEmptyToken"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="GetOrderStatusResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="requestId"
                            type="ord:NonEmptyToken"/>
                <xs:element name="orderId"
                            type="ord:NonEmptyToken"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="OrderNotFoundFault">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="code" type="ord:NonEmptyToken"/>
                <xs:element name="orderId" type="ord:NonEmptyToken"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
```

In WSDL 1.1, `GetOrderStatus` is typically a request–response operation whose `input` references a WSDL message with `wsdl:part element="ord:GetOrderStatusRequest"` and `output` references `ord:GetOrderStatusResponse`. Business faults, when declared, link via `wsdl:fault` to a message carrying detail element `ord:OrderNotFoundFault`.

```text
WSDL operation: GetOrderStatus
  input:  {https://example.org/contracts/order/v1}GetOrderStatusRequest
  output: {https://example.org/contracts/order/v1}GetOrderStatusResponse
  fault detail (per contract):
          {https://example.org/contracts/order/v1}OrderNotFoundFault
```

**Do not confuse** the operation name `GetOrderStatus` with the payload local name `GetOrderStatusRequest`. Spring-WS typically uses `@PayloadRoot` to route by the SOAP Body element's QName, independent of instance fields, Java method names, or prefix `ord`.

Illustrative SOAP 1.1 request:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <ord:GetOrderStatusRequest>
            <ord:requestId>REQ-A-001</ord:requestId>
            <ord:orderId>ORD-100</ord:orderId>
        </ord:GetOrderStatusRequest>
    </soap:Body>
</soap:Envelope>
```

Within each invocation, this request's `requestId` and `orderId` must stay paired all the way to the response/Fault, even while another request executes concurrently.

## 4. The Right Endpoint: Shared Dependencies, Request-Local Data

Suppose `GetOrderStatusRequest` and `GetOrderStatusResponse` are generated from the XSD by a compatible JAXB tool with proper root element mappings. The endpoint can be written as:

```java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {

    private static final String NS =
        "https://example.org/contracts/order/v1";

    private final OrderQueryService orderQueryService;

    public OrderEndpoint(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        String orderId = request.getOrderId();
        String requestId = request.getRequestId();

        String status = orderQueryService.getStatus(orderId);

        GetOrderStatusResponse response =
            new GetOrderStatusResponse();

        response.setRequestId(requestId);
        response.setOrderId(orderId);
        response.setStatus(status);

        return response;
    }
}
```

`OrderQueryService` is a project business interface or service exposing `getStatus(String orderId)`. This snippet illustrates the endpoint signature; JAXB imports and data-access logic are omitted. In a project where XJC generates `JAXBElement<T>` instead of `@XmlRootElement` classes, adapt the signature and return handling to match your `ObjectFactory`/marshaller.

### Why Is This Safer?

- `NS` is an immutable constant, safe to share.
- `orderQueryService` is a `final` reference injected once; it is never reassigned across requests.
- `request` is supplied by Spring-WS for the current SOAP exchange and never stored in an endpoint field.
- `orderId`, `requestId`, and `status` are local variables bound to the active invocation.
- `response` is freshly instantiated inside the method and returned solely to the current caller.
- The endpoint holds no shared `currentRequest`, `lastResponse`, or `currentCustomer` field.

**Crucial caveat:** a `final` reference does not prove `OrderQueryService` itself is thread-safe. If the service holds mutable state or uses non-thread-safe resources, the endpoint can still break. Audit the **entire dependency chain**, not only the endpoint class.

### Distinguishing Request-Local from Immutable

XJC-generated `GetOrderStatusRequest` objects are normally **mutable** due to setters. They remain safe when each call owns a dedicated instance and no other thread modifies it during processing. You do not need every DTO to be immutable to achieve request isolation, though **you must never place a mutable DTO into a shared cache and mutate it concurrently**.

An immutable value like `String requestId` can pass across methods within a call without locking. The danger lies in shared mutable containers, not in parameter passing itself.

## 5. Anti-Pattern: A `lastRequest` Field Causing Cross-Request Data Leakage

Inspect the following endpoint:

```java
@Endpoint
public class UnsafeOrderEndpoint {

    private GetOrderStatusRequest currentRequest;

    @PayloadRoot(
        namespace = "https://example.org/contracts/order/v1",
        localPart = "GetOrderStatusRequest"
    )
    @ResponsePayload
    public GetOrderStatusResponse getStatus(
            @RequestPayload GetOrderStatusRequest request) {

        currentRequest = request;

        String status = orderQueryService.getStatus(
            currentRequest.getOrderId()
        );

        GetOrderStatusResponse response =
            new GetOrderStatusResponse();

        response.setRequestId(currentRequest.getRequestId());
        response.setOrderId(currentRequest.getOrderId());
        response.setStatus(status);

        return response;
    }
}
```

This example intentionally omits imports and the `orderQueryService` declaration to highlight the bug. This code is **unsafe under two concurrent requests**:

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant E as Endpoint singleton

    A->>E: currentRequest = requestA
    Note over E: currentRequest points to A
    B->>E: currentRequest = requestB
    Note over E: currentRequest points to B
    A->>E: read getOrderId from currentRequest
    Note over A,E: A can read B's orderId
    B->>E: getStatus for B
```

Even if A already fetched `status` for order A, it can still read B's `requestId` and `orderId` when building its response. This causes a **data race**, contract-violating data, and a potential security incident if the two requests belong to different organizations/customers.

### Do `volatile`, `synchronized`, or `AtomicReference` Fix It Properly?

Usually **none of these is the right design fix**:

- `volatile currentRequest` only guarantees reference visibility; Thread A can still observe Request B.
- `AtomicReference<GetOrderStatusRequest>` makes reading/writing the reference atomic, yet remains **a single storage slot shared across requests**; it provides no isolation.
- `synchronized` on the entire method prevents interleaving within one instance, but serializes all requests, creates a bottleneck, and gives no isolation across multiple instances/pods.
- Manual locks do not replace database transactions or idempotency mechanisms.

**The proper fix is removing `currentRequest` and using parameters + local variables.** If a resource genuinely must be shared, synchronize at **that resource**, rather than locking the entire SOAP endpoint to compensate for a flawed data model.

## 6. Race Conditions Can Originate in Dependent Services

A stateless endpoint can still invoke a stateful service:

```java
@Service
public class UnsafeOrderQueryService
        implements OrderQueryService {

    private String lastOrderId;

    @Override
    public String getStatus(String orderId) {
        lastOrderId = orderId;
        return repository.findStatus(lastOrderId);
    }
}
```

Between assigning `lastOrderId` and reading the field, another thread can overwrite it. Even though `OrderEndpoint` stores no request state, sharing this singleton service still introduces a race condition.

Fix by passing parameters directly:

```java
@Service
public class OrderQueryServiceImpl
        implements OrderQueryService {

    private final OrderRepository repository;

    public OrderQueryServiceImpl(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public String getStatus(String orderId) {
        return repository.findStatus(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

This example assumes `OrderRepository.findStatus` returns `Optional<String>` and `OrderNotFoundException` is application-defined. Dependencies (`repository`, `service`) are injected once; `orderId` flows strictly as a parameter. `@Service`, `@Transactional`, and Spring Data do not magically make developer-added mutable fields thread-safe.

### Which Fields Are Valid in a Singleton?

| Field Kind | Example | Assessment |
|---|---|---|
| Immutable constant | `private static final String NS = "...";` | Appropriate. |
| Dependency injected once | `private final OrderQueryService service;` | Appropriate if the shared dependency is thread-safe. |
| Immutable configuration | `private final Set<String> allowedStatuses;` immutable copy | Appropriate when no mutable nested objects exist. |
| Thread-safe metrics | Metrics library counter | Usually appropriate; verify API and avoid sensitive labels. |
| Shared cache | `ConcurrentHashMap<Key, Value>` | Can work if keys, values, eviction, consistency, and access controls are sound. |
| Current request | `private GetOrderStatusRequest request;` | Inappropriate. |
| In-progress response | `private StringBuilder responseBuffer;` | Inappropriate. |
| Current token/user | `private String currentToken;` | Cross-request leak risk; inappropriate. |
| Raw JDBC `Connection` / JPA `EntityManager` | Shared instance outside transaction management | Never hold as per-request state on a singleton. |

A shared collection is not inherently wrong; the question is whether it holds **genuinely shared data** versus **the current request's data**. Using `ConcurrentHashMap` neither makes check-then-act logic atomic nor prevents missing tenant keys from leaking data.

## 7. Dependency Injection, Bean Scopes, and Request-Scoped Data

### Constructor Injection for Long-Lived Dependencies

Prefer constructor injection with `final` fields:

```java
@Endpoint
public class OrderEndpoint {
    private final OrderQueryService service;
    private final AuditPublisher auditPublisher;

    public OrderEndpoint(
            OrderQueryService service,
            AuditPublisher auditPublisher) {
        this.service = service;
        this.auditPublisher = auditPublisher;
    }
}
```

Both beans can be singletons if thread-safe. Avoid instantiating a new service or SOAP client per request just to "avoid sharing," as configuration and connection pools can be expensive. Instead, share thread-safe dependencies and isolate per-invocation state.

### When to Use `@RequestScope`?

In a Spring Web servlet HTTP application, you can declare a request-scoped bean when metadata truly needs to be shared within **the same HTTP request** across multiple components:

```java
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope
public class RequestAuditContext {

    private String correlationId;

    public String getCorrelationId() {
        return correlationId;
    }

    public void setCorrelationId(String value) {
        this.correlationId = value;
    }
}
```

If a singleton accesses a request-scoped bean, Spring must resolve the scope via a scoped proxy or `ObjectProvider<RequestAuditContext>` rather than holding a concrete instance created outside a request. By default, `@RequestScope` uses a proxy in compatible web configurations, though you should verify runtime behavior.

**Limitation:** `@RequestScope` is tied to the **web request context**; it does not automatically exist across non-HTTP SOAP transports like JMS, nor does it propagate into async worker threads. Never assume "SOAP request" always equals HTTP request or runs on a single thread.

In most straightforward endpoints, **passing data as method parameters** is clearer than introducing a request-scoped bean. Reserve request scope for clear needs with well-defined transport boundaries.

### `ThreadLocal` Is a Tool, Not a Default Request Scope

A `ThreadLocal<String>` isolates data per thread, yet servers use thread pools and reuse threads across consecutive requests. Storing a correlation ID in a `ThreadLocal` without clearing it lets subsequent requests observe stale values.

```java
try {
    correlationIdHolder.set(correlationId);
    handleMessage();
} finally {
    correlationIdHolder.remove();
}
```

This conceptual snippet assumes `correlationIdHolder` is an application `ThreadLocal<String>`. In asynchronous execution, values do not automatically transfer to worker threads; with virtual threads or reactive transports, you should especially avoid equating thread identity with business context.

Prefer explicit parameter passing or framework-managed context APIs with guaranteed cleanup even when SOAP Faults occur.

## 8. SOAP Headers, Interceptors, and WS-Security Must Also Isolate Requests

Spring-WS supports `EndpointInterceptor`s receiving `MessageContext` to coordinate pre- and post-processing of SOAP messages. Interceptors are normally shared beans, so they must likewise never store current headers, exceptions, tokens, or messages in mutable fields.

**Unsafe:**

```java
public class UnsafeCorrelationInterceptor
        implements EndpointInterceptor {

    private String lastCorrelationId;

    @Override
    public boolean handleRequest(
            MessageContext messageContext, Object endpoint) {
        lastCorrelationId = readCorrelationId(messageContext);
        return true;
    }

    // Remaining interface methods omitted.
}
```

Do not treat the code above as a complete implementation; `EndpointInterceptor` includes other API callbacks. The defect is the shared `lastCorrelationId` field. If another callback reads it to write a response header, concurrent requests can stamp B's ID onto A's response.

**Proper design:** read/write through **this invocation's `MessageContext`**, using local variables or message-scoped properties via the API rather than interceptor fields. For logging, attach the correlation ID per log event instead of keeping a global "last request ID."

### WS-Security and Sensitive Data

WS-Security may verify `UsernameToken`, `Timestamp`, XML Signature, or Encryption. When configuring `Wss4jSecurityInterceptor` and related callbacks/crypto providers:

- Immutable **policies**, certificate/keystore configurations, and static metadata may be shared in appropriately scoped beans.
- **Per-message** SOAP signatures, nonces, tokens, timestamps, and identities must never be cached in singleton fields for reuse across requests.
- Never log plaintext passwords or tokens; log only sanitized error codes/correlation IDs.
- Enforce replay protection and timestamp checks per policy; a stateless singleton endpoint does not prevent replay attacks on its own.
- Verify XML signatures on the contract message before trusting data; XSD validity never implies caller authorization.

Transport security is a separate layer: TLS/mTLS and certificates are verified at or before the HTTP/gateway boundary. Requests rejected at TLS/HTTP security may never reach `@PayloadRoot` or any SOAP endpoint.

## 9. JAXB/OXM, Marshallers, and Object Mutability

When using XSD-generated JAXB classes, servers and clients may use Spring OXM's `Jaxb2Marshaller` or JAXB-capable endpoint adapters to convert between SOAP payloads and Java objects.

Distinguish these key lifecycles:

| Component | Proper Usage |
|---|---|
| `JAXBContext` | JAXB metadata; typically initialized/cached and shared. |
| JAXB `Marshaller` | Create a separate instance per marshal call; never share one instance across threads. |
| JAXB `Unmarshaller` | Create separately per unmarshal call; never share one instance across threads. |
| `Jaxb2Marshaller` | Long-lived configuration bean, usually singleton; never mutate contextPath/schema/properties per request. |
| JAXB request/response DTO | Per-message instance; never mutate concurrently while marshalling. |
| Stateful `XmlAdapter`/listener | Keep stateless or instantiate per invocation. |
| XML `Source`/`Result`, reader/writer | Per-invocation; close resources according to ownership. |

Spring OXM configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class JaxbConfiguration {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("org.example.contract.order");
        return marshaller;
    }
}
```

The package above is illustrative; it must contain appropriate JAXB metadata such as `ObjectFactory`/`jaxb.index`, or use `setClassesToBeBound(...)`. Never let a singleton endpoint swap `contextPath` at runtime per tenant to share one mapper across namespaces: that causes state mutation and race conditions.

In Spring Boot 3 / Spring-WS 4, JAXB typically uses `jakarta.xml.bind.*`; older stacks may use `javax.xml.bind.*`. Note that `javax.xml.namespace.QName` and `javax.xml.validation.SchemaFactory` belong to the JDK and still use `javax.xml`.

### Be Careful Putting JAXB Objects in a Cache

Dangerous example:

```java
private final Map<String, GetOrderStatusResponse> cachedResponses =
    new ConcurrentHashMap<>();

// One thread fetches the cached response and calls setRequestId(its requestId),
// while another thread is concurrently returning the exact same object.
```

`ConcurrentHashMap` only protects map structural operations; it **does not turn mutable map values into immutable objects**. When caching shared status data, cache immutable snapshots and **instantiate a fresh JAXB response per request**.

## 10. Transactions, Isolation, and Idempotency on Writes

A stateless endpoint **does not automatically ensure** correctness when two requests modify the same record simultaneously. Race conditions can also happen inside the **database**.

Suppose `CreateOrder` uses `requestId` as an idempotency key. Two SOAP requests with the same ID arrive nearly simultaneously:

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as OrderService
    participant DB as Database
    par Same requestId
        A->>S: CreateOrder(REQ-77)
        B->>S: CreateOrder(REQ-77)
    end
    S->>DB: Check/insert by key
    Note over DB: Requires unique constraint and transaction
    DB-->>S: Single recorded outcome
    S-->>A: Result for REQ-77
    S-->>B: Same result or published duplicate policy
```

If the service runs `if (!exists(requestId)) insert(...)` without an atomic constraint/transaction, both requests can see "does not exist" and create two orders. Putting `synchronized` on the endpoint cannot fix this: multiple application replicas may be running.

A solid design typically combines:

1. A stable **idempotency key** carried in the contract.
2. A **unique constraint** or atomic database write keyed appropriately, including tenant scope.
3. A **transaction boundary** in the service/repository, e.g., `@Transactional` when appropriate.
4. Rules for responding to duplicates, handling payload mismatches under the same ID, and reconciling timeouts.
5. Concurrency tests executing parallel calls, including across multiple replicas.

Conceptual SQL example:

```sql
CREATE TABLE order_request (
    tenant_id VARCHAR(64) NOT NULL,
    request_id VARCHAR(64) NOT NULL,
    order_id VARCHAR(64) NOT NULL,
    PRIMARY KEY (tenant_id, request_id)
);
```

This SQL illustrates a deduplication table; real systems require database-specific constraints, transactions, retention, payload fingerprints, and relational integrity. **A unique key prevents duplicate inserts**, though it does not define full idempotency semantics alone—especially across multi-step workflows or external event publishing.

### Never Store Transaction State in Endpoint Fields

Never write:

```java
private OrderEntity currentOrder;
private EntityManager currentEntityManager;
```

and reassign them per request. With Spring Data/JPA, inject repositories or framework-managed abstractions and let transaction/persistence contexts follow framework-managed lifecycles. A stateful `EntityManager` should never be held directly as per-request state inside a singleton.

## 11. SOAP Faults: Errors Must Map to the Right Request

If an order does not exist, the service can throw `OrderNotFoundException`. The system must specify whether that is represented as a **SOAP Fault** or a valid business response in the WSDL.

Sample SOAP 1.1 Fault if the contract declares `OrderNotFoundFault`:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/contracts/order/v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order does not exist</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:orderId>ORD-404</ord:orderId>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

`soap:Fault` is a SOAP protocol-level element. `ord:OrderNotFoundFault` inside `detail` can be XSD-defined and linked from `wsdl:fault`. Declaring it in the WSDL **does not automatically make** Spring-WS emit the right Fault detail; you need an `EndpointExceptionResolver` or equivalent error handler and output tests.

**Concurrency rules for Fault resolvers:**

- Never store `lastException`, `lastOrderId`, `lastFaultDetail`, or `currentRequestId` in mutable fields.
- Build a fresh Fault detail from **the current invocation's** exception and context.
- Never let one customer's Fault details leak to another customer.
- Never expose stack traces, tokens, passwords, private keys, or SQL details in public SOAP Faults.
- For SOAP 1.2, use SOAP 1.2 Fault structure (`Code`, `Reason`, `Detail`), not the SOAP 1.1 template verbatim.

HTTP 500 alone does not prove a contract-compliant SOAP Fault. Tests must assert the actual SOAP Body, QName, fault code, and detail.

## 12. XSD Validation, XML Security, and Processing Order

In an enterprise SOAP server, the functional flow may look like:

```text
HTTP/TLS request
  -> SOAP parser / message factory
  -> Endpoint mapping + configured interceptors
  -> WS-Security / SOAP header policy checks
  -> XSD payload validation
  -> JAXB unmarshalling
  -> @Endpoint + business service/transaction
  -> JAXB marshalling
  -> SOAP response or Fault
```

This is a **responsibility diagram**, not an invariant sequence across every Spring-WS setup: a parser/TLS failure can reject a request before endpoint mapping, and interceptors execute strictly according to framework chains and configuration.

### `PayloadValidatingInterceptor` in Spring-WS

Conceptual configuration using an existing schema bean:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationConfiguration implements WsConfigurer {

    private final XsdSchema schema;

    public SoapValidationConfiguration(XsdSchema schema) {
        this.schema = schema;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor validator =
            new PayloadValidatingInterceptor();
        validator.setXsdSchema(schema);
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);
        interceptors.add(validator);
    }
}
```

`XsdSchema` must be declared via a bean loading approved XSDs from the classpath or a trusted source. Validation rejects wrong XML types, missing elements, broken `xs:sequence`, or mismatched QNames as configured; yet it **never replaces** authorization checks, order-existence checks, or transactions.

Note on endpoint mapping: if a wrong payload QName prevents Spring-WS from **finding an endpoint**, endpoint-scoped interceptors may never execute. Therefore, wrong-namespace tests should verify actual behavior rather than assuming all failures yield identical validation Faults.

### XML Parser Safety

Even an XSD-valid payload can pose parsing risks if parsers are configured unsafely. You must:

- Control DTDs, external entities, and external resource access across DOM/SAX/StAX/SAAJ/JAXP.
- Enforce limits on SOAP Body size, element count, XML depth, and attachments/MTOM per environment.
- Load XSDs strictly from trusted configuration; never resolve schemas from client-supplied URLs.
- Validate WS-Security signatures/timestamps/tokens per policy.
- Control logging so XML containing personal data, tokens, or sensitive signatures is never leaked.

These are complementary defenses; a singleton endpoint does not produce XML safety automatically.

## 13. Asynchronous Processing and Long-Running Work

A SOAP request may merely initiate a job and return `ACCEPTED` with a `jobId`. The initial exchange remains **request–response** when the WSDL declares output, while actual execution runs on another thread/worker.

```mermaid
sequenceDiagram
    participant C as SOAP client
    participant E as Endpoint singleton
    participant Q as Queue/Job service
    participant W as Worker
    C->>E: SubmitBatchRequest(requestId)
    E->>Q: Record job with minimal context
    E-->>C: SubmitBatchResponse(jobId, ACCEPTED)
    Q->>W: Job payload/ID
    W->>W: Background processing
    Note over C,W: Track via lookup operation or separate callback
```

To prevent cross-request data contamination:

- Pass **job ID, tenant ID, correlation ID, and required business data** explicitly into the job/payload.
- Never pass references to mutable SOAP messages, servlet requests, mutating JAXB objects, or HTTP-request-bound `ThreadLocal`s.
- Never expect `@RequestScope` or HTTP security contexts to appear automatically on worker threads.
- If workers need security context, use framework-supported propagation carrying only minimal authorized details.
- Define transaction boundaries and error/retry policies on the background job itself, never holding HTTP transactions open across background work.
- For one-way operations without business output, design explicit acknowledgements, retries, and lookup/callback mechanisms if confirmation is needed.

A common bug is an async lambda capturing a mutable request object that the endpoint mutates or releases before the worker reads it. Better yet, extract needed values into an immutable command/snapshot and persist durably when required.

## 14. Testing Endpoints: From Unit Tests to Concurrent SOAP Requests

Tests must verify that two distinct requests **never contaminate** each other across data, responses, Faults, or security.

### 14.1. Direct Concurrency Unit Testing of One Endpoint Instance

Suppose `OrderQueryService` is a functional interface with `String getStatus(String orderId)`. You can test the stateless endpoint by **invoking the same instance concurrently**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class OrderEndpointConcurrencyTest {

    @Test
    void parallelRequestsKeepTheirOwnData() throws Exception {
        OrderQueryService service =
            orderId -> "STATUS_FOR_" + orderId;

        OrderEndpoint endpoint = new OrderEndpoint(service);

        ExecutorService pool = Executors.newFixedThreadPool(8);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<GetOrderStatusResponse>> results =
            new ArrayList<>();

        try {
            for (int i = 0; i < 48; i++) {
                final String requestId = "REQ-" + i;
                final String orderId = "ORD-" + i;

                Callable<GetOrderStatusResponse> task = () -> {
                    start.await();

                    GetOrderStatusRequest request =
                        new GetOrderStatusRequest();
                    request.setRequestId(requestId);
                    request.setOrderId(orderId);

                    return endpoint.getStatus(request);
                };

                results.add(pool.submit(task));
            }

            start.countDown();

            for (int i = 0; i < results.size(); i++) {
                GetOrderStatusResponse response =
                    results.get(i).get(10, TimeUnit.SECONDS);

                assertEquals("REQ-" + i, response.getRequestId());
                assertEquals("ORD-" + i, response.getOrderId());
                assertEquals(
                    "STATUS_FOR_ORD-" + i, response.getStatus()
                );
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

This is an **illustrative unit test**: JAXB classes and `OrderQueryService` must exist in your project. It verifies that concurrent Java calls on the endpoint **do not share request/response fields**. It **does not** test SOAP dispatch, XSD, marshalling, HTTP security, or database transactions. Because race conditions are non-deterministic, a single passing run is not absolute proof—combine code review with repeated/load testing.

### 14.2. Testing SOAP Endpoints Through the Dispatcher

Use **`MockWebServiceClient`** to send SOAP payloads through your Spring-WS application configuration. For valid requests, assert:

1. The first element of the SOAP Body has QName `{https://example.org/contracts/order/v1}GetOrderStatusRequest`.
2. The response has QName `GetOrderStatusResponse` and contains the exact `requestId` and `orderId` from the request.
3. The response complies with the XSD and contains no data from prior requests.
4. When a required element is missing, validation rejects the request and the service is not invoked per configuration.
5. When the service throws a business error, the Fault detail carries the expected QName and the `orderId` of **that failing request**, not another request.

On the outbound SOAP client side, **`MockWebServiceServer`** verifies payloads sent via `WebServiceTemplate`, confirms responses/Faults are read cleanly, and ensures callbacks do not share mutable state.

**Caution:** never assume mock test helpers are thread-safe or run concurrent requests against a shared mock context unless the framework guarantees it. End-to-end SOAP concurrency tests should favor **independent HTTP client requests** hitting a live running server or an explicitly concurrency-safe test harness.

### 14.3. Concurrent Integration Testing Over HTTP

Start the application with real servlet mappings, use multiple workers to send SOAP requests with distinct `requestId` and `orderId` values, then parse SOAP responses with a namespace-aware XML parser and verify:

| What to Check | Expectation |
|---|---|
| Response QName | Always `GetOrderStatusResponse` per XSD/WSDL. |
| Correlation | Returned `requestId` matches the sent request. |
| Data isolation | No `orderId` or details from other customers. |
| Fault isolation | Faults from failing requests never appear in another request's success response. |
| Security | Token/signature/tenant from A is never reused for B. |
| No side effects on failure | Requests failing validation/security write zero data. |
| Throughput | No global endpoint lock unnecessarily serializing calls. |
| Timeout/retry | Idempotency keys stay unchanged across retries of the same request. |

When running behind a load balancer with multiple replicas, also check any in-memory state held on a single instance: subsequent requests may route to a different replica. Data that must persist or be shared across replicas belongs in an appropriate data store or queue, never in endpoint fields.

## 15. Real-World Bugs and How to Fix Them

| Symptom | Likely Cause | How to Resolve |
|---|---|---|
| Response A contains B's `requestId` | Endpoint stores `currentRequest`/`lastResponse` in singleton. | Use only method parameters and new response objects. |
| SOAP Fault reports wrong `orderId` | Resolver/interceptor stores `lastException` or `lastOrderId`. | Build fresh Fault details from the current exception. |
| XML occasionally corrupts under load | Sharing a mutable JAXB `Marshaller` or `StringWriter`. | Share configured `JAXBContext`/mapper; create per-call helpers. |
| Request accesses another tenant's data | Cache key lacks tenant, or stale context leaked from prior request. | Enforce authorization at service/data access, include tenant in keys, clear context. |
| Retry after timeout creates two orders | Non-atomic check-then-insert without idempotency key. | Add unique constraints, transactions, and retry/reconciliation policies. |
| Stateless service suffers overlapping transactions | Improperly sharing a mutable persistence context/connection. | Use framework-managed repositories and transaction lifecycles. |
| Interceptor emits prior turn's token | Shared `currentToken` field. | Read credentials from per-invocation `MessageContext`/security context. |
| Background job loses `correlationId` | Relying on request `ThreadLocal`/`@RequestScope` inside worker. | Pass explicit snapshot/correlation ID into the job. |
| Thread pool memory grows steadily | Uncleaned `ThreadLocal` or unbounded XML/DTO cache. | `remove()` in `finally`, bound caches, manage resources. |
| Sequential tests pass, production fails intermittently | Unsimulated race condition. | Add concurrency tests and audit all shared state. |
| Prefix change breaks endpoint match | Comparing prefixes as strings instead of QNames. | Match namespace URI + local name per XML standards. |
| HTTP 401 before reaching endpoint | TLS/HTTP authentication policy rejects request. | Inspect security filters/gateways/certificates ahead of endpoint mapping. |

### Debugging Playbook When Suspecting Data Contamination

1. Log a unique `requestId` or sanitized correlation ID at the start and end of each invocation, along with the SOAP payload QName.
2. Trace the `requestId`–`orderId` pair across input, service invocation, DB transaction, and output/Fault.
3. Hunt for mutable fields in `@Endpoint`, singleton services, interceptors, event handlers, listeners, adapters, and callbacks.
4. Check whether cache keys include tenant/version and whether cached values are mutated after retrieval.
5. Verify `ThreadLocal`/scoped context cleanup, especially on exception and SOAP Fault paths.
6. Re-run with concurrent requests using sharply distinct values; verify independence across responses, Faults, and logs.
7. After fixing race conditions, re-run XSD/WSDL, authentication/authorization, and performance tests to rule out regressions.

## 16. Practical Scenario: Multi-Tenant Endpoint

A SOAP service handles order lookups for three partner companies. A single shared endpoint serves all tenants; SOAP Headers carry authenticated credentials/identities, and payloads contain `requestId` and `orderId`. The service runs multi-threaded across multiple replicas.

### Design Choices to Make

- **Endpoint**: singleton and stateless; receives only per-invocation payloads/contexts.
- **Service**: stateless or properly synchronized shared state; enforces tenant filtering on repository queries.
- **Payloads**: fresh JAXB DTOs per request/response; never store a response with `requestId` already set in a shared cache.
- **Authentication info**: verified by the security layer per policy; pass trusted tenant identity into the service via an appropriate scoped context rather than trusting arbitrary XML tenant fields when the contract forbids it.
- **Cache**: keys must include tenant and every attribute affecting access rights; cached values must never be shared mutable DTOs.
- **Audit**: log masked `requestId`, tenant ID, and status; never log tokens, passwords, or full sensitive SOAP Headers.
- **Errors**: SOAP Faults include correlation ID/contract details without leaking another tenant's orders.
- **Testing**: send concurrent requests with identical `orderId`s across different tenants to prove zero leakage or authorization bypass.

### Self-Check Questions

1. Why can a singleton `@Endpoint` receive two requests simultaneously?
2. Does `final OrderQueryService service` prove the service is thread-safe?
3. Why does `volatile currentRequest` fail to prevent Request A from reading Request B?
4. When can a `ConcurrentHashMap` inside a service still leak data?
5. Should you cache a mutable `GetOrderStatusResponse` and mutate `requestId` per request?
6. What is the difference between `@RequestScope` and `ThreadLocal`?
7. Why does `synchronized getStatus()` fail to prevent duplicate orders across three replicas?
8. If XSD validation passes yet the WS-Security signature fails, should the endpoint execute business logic?
9. What test proves SOAP Fault details never mix `orderId` values across two requests?
10. For background jobs, what data should be passed to the worker?

**Suggested answers:** (1) Spring web/server stacks dispatch multiple worker threads concurrently through the same bean; (2) no, the dependency itself must also be thread-safe; (3) the shared reference is still overwritten; (4) missing tenant in cache keys or shared mutable values; (5) no, build a fresh response; (6) request scope is managed by the web context, while `ThreadLocal` is bound to a thread and requires manual cleanup; (7) JVM locks apply only within one instance and do not replace DB atomicity; (8) no, enforce security policy first; (9) trigger two concurrent failures and assert QNames and `orderId`/correlation values; (10) immutable snapshots/correlation/tenant/job IDs and valid authorization context, never mutable servlet requests.

## 17. Summary

**A singleton endpoint does not mean an endpoint sharing per-request data.** An `@Endpoint` bean can safely serve many concurrent SOAP requests when it is **stateless** and all shared dependencies are thread-safe. Per-invocation JAXB requests/responses, correlation IDs, SOAP Headers, Fault details, and buffers belong in **method parameters, local variables, or explicitly scoped contexts**—never in mutable instance fields.

In **contract-first** Spring Web Services, thread safety must hold end-to-end from QName/XSD/WSDL through marshalling, endpoints, services, transactions, interceptors, and WS-Security to SOAP responses and Faults. Combining strict data isolation with data-store idempotency, concurrency testing, and real contract testing keeps enterprise integrations accurate, secure, and scalable.
