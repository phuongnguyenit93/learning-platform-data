# Injecting Business Services and Keeping Endpoints Lean and Testable

## Learning Objectives

In the **Endpoint Construction** chapter of the **SPRING_WEB_SERVICES** module, we design SOAP endpoints using the **contract-first** approach: the XML contract is defined in XSD/WSDL, data types are mapped via JAXB, and Spring Web Services (Spring-WS) handles the SOAP Envelope, endpoint selection, interceptors, and producing SOAP responses or SOAP Faults.

After this lesson, you will be able to:

1. Explain why a **SOAP endpoint is a communication boundary**, not the place for all business rules, database queries, and security logic.
2. Use **constructor injection** to inject application/business services and needed mappers into an `@Endpoint` class; distinguish dependency injection from instantiating dependencies via `new`.
3. Separate responsibilities cleanly across the **XSD/JAXB model**, **SOAP adapter**, **application service**, **domain model**, and **repository/infrastructure**.
4. Design business-meaningful service interfaces; place validation, authorization, transactions, idempotency, and exception handling in the right layers.
5. Write a clear `@PayloadRoot`/`@RequestPayload`/`@ResponsePayload` example producing contract-compliant XML.
6. Unit-test the endpoint with **JUnit + Mockito** without starting Spring, test business logic independently, and test SOAP mapping with **`MockWebServiceClient`**.
7. Distinguish **Java method unit tests** from **contract tests through `MessageDispatcher`** and **real HTTP/TLS/WS-Security integration tests**.
8. Identify anti-patterns: bloated endpoints, field injection, request state stored in singletons, leaking JAXB into the domain, swallowing exceptions, or returning non-compliant SOAP Faults.

## 1. The Endpoint Is the "SOAP Entryway," Not the Entire Application

A SOAP endpoint receives messages from **Spring-WS `MessageDispatcher`**, extracts the payload per the contract, invokes business logic, and produces a response. Within this architecture, each component has a clear role:

| Component | Intended Responsibility | Should Not Take On |
| --- | --- | --- |
| **XSD/WSDL** | Describes published XML elements, types, operations, bindings, and faults. | Pricing algorithms, SQL, or private key configuration. |
| **JAXB generated model** | Maps XML request/response data to Java and back. | Becoming a domain entity or holding all business rules. |
| **`@Endpoint`** | Selects request payload, performs thin conversion, calls application service, returns response. | Direct DB queries, calling multiple downstream services, opening long transactions, manual signature verification. |
| **Mapper/assembler** | Converts JAXB request/response ↔ command/result/domain DTO when needed. | Reading repositories directly or deciding who can view an order. |
| **Application service** | Orchestrates business use cases, transactions, authorization for the authenticated actor, idempotency rules. | Knowing SOAP Envelope or HTTP header details unnecessarily. |
| **Domain model/domain service** | Expresses business concepts and order invariants. | Depending on Spring-WS annotations or WSDL structure. |
| **Repository/infrastructure adapter** | Reads/writes data, calls databases or external systems. | Manipulating `SoapMessage` directly unless it is a dedicated SOAP client adapter. |
| **SOAP interceptor/security stack** | Schema validation, WS-Security, audit/correlation, cross-cutting policies. | Making complex business decisions in place of the application service. |
| **Exception resolver** | Translates appropriate exceptions into SOAP Faults. | Returning stack traces/SQL/tokens to partners. |

### 1.1. Desired Dependency Flow

```mermaid
flowchart LR
    C[SOAP client] --> WS[Spring-WS Dispatcher]
    WS -->|Payload QName| E["@Endpoint"]
    E --> M[SOAP mapper]
    E --> AS[Application service]
    AS --> D[Domain model/rules]
    AS --> R[Repository port]
    R --> RI[Infrastructure implementation]
    E -->|JAXB response| WS
    WS --> C
    X["XSD / WSDL contract"] -. defines XML .-> C
    X -. defines payload .-> E
    S["Schema / WS-Security interceptor"] -. validates .-> WS
```

Key **dependency directions**:

- The endpoint **knows** the application service via a clean interface, without needing to know the database or downstream SOAP clients.
- The application/domain **does not need to know** `org.springframework.ws.*`, `SoapMessage`, `wsdl:operation`, or generated JAXB classes.
- The mapper bridges the **contract model** and **business types**.
- Protocol rules such as SOAP version, `mustUnderstand`, WS-Security, and HTTP/TLS are resolved at their respective **boundary layers**, never assumed merely because a Java method received an object.

A **lean endpoint** does not mean an endpoint can never contain a single null check or response field assignment. It means the endpoint holds no **reusable rules** or **complex business state**, allowing those rules to be tested independently.

## 2. Running Example: An Order Lookup SOAP Service

Consider an enterprise system publishing a **GetOrder** operation. The client sends an order ID; the server looks up the order and returns its status and total amount.

### 2.1. Contract XSD

This sample schema uses namespace `urn:example:orders:v1`, global request/response elements, and an order ID pattern of `ORD-` followed by six digits:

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
                <xs:element name="total" type="xs:decimal"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

</xs:schema>
```

This is a **complete illustrative XSD** for a simple payload. Real systems may add an enumeration for `status`, monetary digit constraints, currency codes, error codes, or fault detail elements. Global elements are mapped by JAXB/XJC to corresponding Java classes or factories.

A WSDL 1.1 publishes operation `GetOrder` with its input part referencing `tns:GetOrderRequest` and output part referencing `tns:GetOrderResponse` in the declared data namespace; SOAP binding and service port are defined separately in the WSDL. **The WSDL contract and Java endpoint must match QNames**, though Spring-WS does not infer the entire approved contract merely from a Java method name.

### 2.2. SOAP Request

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000042</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

### 2.3. Expected SOAP Response

```xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <ord:GetOrderResponse>
            <ord:orderId>ORD-000042</ord:orderId>
            <ord:status>CONFIRMED</ord:status>
            <ord:total>125.50</ord:total>
        </ord:GetOrderResponse>
    </soap:Body>
</soap:Envelope>
```

The Header in this example is empty. Production services may require WS-Security, correlation IDs, or WS-Addressing per agreed contracts and policies. **Never use an empty Header example as an excuse to skip real security requirements.**

## 3. Organizing Source Code Along Boundaries

A sensible structure for Spring Boot + Spring-WS, adaptable by scale:

```text
src/
├── main/
│   ├── resources/
│   │   ├── xsd/orders-v1.xsd
│   │   └── wsdl/orders.wsdl              # if publishing a static WSDL
│   └── java/com/example/orders/
│       ├── OrdersApplication.java
│       ├── soap/
│       │   ├── endpoint/OrderEndpoint.java
│       │   ├── mapper/OrderSoapMapper.java
│       │   ├── fault/SoapFaultConfiguration.java
│       │   └── config/WebServiceConfiguration.java
│       ├── contract/generated/
│       │   ├── GetOrderRequest.java       # generated by XJC (actual path varies by package)
│       │   └── GetOrderResponse.java
│       ├── application/
│       │   ├── OrderLookupService.java
│       │   └── DefaultOrderLookupService.java
│       ├── domain/
│       │   ├── OrderSummary.java
│       │   └── OrderNotFoundException.java
│       └── persistence/
│           ├── OrderRepository.java
│           └── ...                        # JPA/JDBC implementation
└── test/
    └── java/com/example/orders/
        ├── soap/endpoint/OrderEndpointTest.java
        ├── soap/endpoint/OrderSoapDispatchTest.java
        └── application/DefaultOrderLookupServiceTest.java
```

In a standard XJC build, generated sources live in `target/generated-sources/jaxb` or `build/generated/...` rather than being hand-written into `src/main/java`. The layout above illustrates **package boundaries**, not a requirement to commit generated Java files. What matters is **never mixing** generator output with business logic.

In the Java code blocks below, we define types across their respective packages. The code uses Java 17+ (`record`) and `jakarta.xml.bind` JAXB types matching modern Spring-WS branches. XJC-generated request/response types are **assumed** to have getters/setters matching the schema and binding; verify your actual generated sources before copying into a project.

## 4. Step 1 — Defining the Application Service Contract

The first thing the endpoint needs is a clear **use case**: "look up order details by ID."

### 4.1. Domain/Application Return Type

```java
package com.example.orders.domain;

import java.math.BigDecimal;

public record OrderSummary(
        String orderId,
        String status,
        BigDecimal total) {
}
```

`OrderSummary` imports neither `jakarta.xml.bind.*` nor `org.springframework.ws.*`. It can be shared by other use cases (REST adapters, batch jobs, message consumers) without forcing them to understand SOAP.

In larger projects, the domain model might include an `OrderId` value object, an `OrderStatus` enum, and explicit invariants. This sample uses `String`/`BigDecimal` to keep the focus on **dependency boundaries**.

### 4.2. Application Service Interface

```java
package com.example.orders.application;

import com.example.orders.domain.OrderSummary;

public interface OrderLookupService {
    OrderSummary findById(String orderId);
}
```

This interface expresses **business capability**, not infrastructure:

- The name `findById` communicates order-lookup intent.
- Input is `String orderId`, not JAXB `GetOrderRequest`.
- Output is `OrderSummary`, not `GetOrderResponse`.
- No `SoapHeader`, `MessageContext`, or `SoapFault`.

An interface is not mandatory in every tiny app. However, when an application service serves as a boundary shared across adapters, an interface makes swapping implementations and **injecting test doubles** effortless. Avoid creating interfaces solely for ceremony with no real benefit.

### 4.3. Protocol-Independent Business Exception

```java
package com.example.orders.domain;

public class OrderNotFoundException extends RuntimeException {
    private final String orderId;

    public OrderNotFoundException(String orderId) {
        super("Order not found");
        this.orderId = orderId;
    }

    public String getOrderId() {
        return orderId;
    }
}
```

We do not attach `@SoapFault` directly onto the domain exception in this example. Why: a **business exception** models a business situation; the SOAP adapter layer decides which Fault code, reason, and detail that situation maps to under the WSDL. Another adapter using HTTP/REST or batch jobs can represent the same exception differently.

The order ID is kept for internal observability and testing, though public replies should never expose potentially sensitive identifiers or log details in SOAP Faults arbitrarily.

## 5. Step 2 — Implementing the Application Service and Injecting the Repository

### 5.1. Repository Port

```java
package com.example.orders.persistence;

import java.util.Optional;
import com.example.orders.domain.OrderSummary;

public interface OrderRepository {
    Optional<OrderSummary> findById(String orderId);
}
```

This is an illustrative application-level port. In a real project, the implementation might use Spring Data JPA, JDBC, an external API, or a cache. **The SOAP endpoint does not need to know this choice.**

### 5.2. Service Implementation

```java
package com.example.orders.application;

import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.orders.domain.OrderNotFoundException;
import com.example.orders.domain.OrderSummary;
import com.example.orders.persistence.OrderRepository;

@Service
public class DefaultOrderLookupService implements OrderLookupService {

    private final OrderRepository repository;

    public DefaultOrderLookupService(OrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    @Override
    @Transactional(readOnly = true)
    public OrderSummary findById(String orderId) {
        return repository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
```

In this design:

1. `OrderRepository` is **constructor-injected**; the service does not write `new JdbcTemplate(...)` or open DB connections itself.
2. The "order does not exist" decision lives in the application service, rather than the endpoint checking `Optional` itself.
3. `@Transactional(readOnly = true)` expresses read-only use-case intent; real transaction management requires a **transaction manager and Spring transaction infrastructure**. It does not create transactions without transaction infrastructure configured.
4. The endpoint only knows `OrderLookupService`. Swapping a JPA repository for another implementation requires zero edits to the SOAP endpoint.
5. Service unit tests can pass a fake/mock repository without any SOAP Envelope.

**Transaction note:** `@Transactional` is typically applied via a Spring proxy; if you invoke an `@Transactional` method from another method on the same object via `this.method()`, the proxy may be bypassed. Place transactions at the **use-case boundary** and run integration tests whenever atomicity/rollback genuinely matters.

If there is no database in an exercise, use an in-memory `OrderRepository` for learning or a stub in tests. Never add JPA + a database just to demonstrate constructor injection.

## 6. Step 3 — Mapping from Domain Model to JAXB Response

The SOAP adapter must build an XSD-compliant response. With only two fields, simple assignments inside the endpoint might suffice; once mapping involves multiple types, multiple XSD versions, or date/currency conversions, extract a **logic-free mapper**.

```java
package com.example.orders.soap.mapper;

import org.springframework.stereotype.Component;

import com.example.orders.contract.generated.GetOrderResponse;
import com.example.orders.domain.OrderSummary;

@Component
public class OrderSoapMapper {

    public GetOrderResponse toResponse(OrderSummary source) {
        GetOrderResponse target = new GetOrderResponse();
        target.setOrderId(source.orderId());
        target.setStatus(source.status());
        target.setTotal(source.total());
        return target;
    }
}
```

Key properties:

- The mapper depends on the **JAXB contract model** and **domain DTO**, while the application service stays independent of JAXB.
- The mapper performs no DB queries, external API calls, or access-control checks.
- The mapper can be unit-tested with pure data.
- If the XSD/WSDL evolves from v1 to v2, you can add a new versioned adapter/mapper while keeping business logic stable.
- If schema-generated JAXB types lack `@XmlRootElement` and require `JAXBElement<T>` from `ObjectFactory`, the endpoint/mapper must use the wrapper expected by your generator and active adapter.

**Never hand-edit generated JAXB classes** to inject business logic into getters or setters. XSD/XJB inputs and the code generator remain the source of the XML model.

### 6.1. What Should the Mapper Handle?

The mapper should own **representation conversions**, such as:

- Converting domain enums into agreed XML string codes.
- Formatting an `OrderId` value object into the expected `String`.
- Preserving money as `BigDecimal` instead of `double`.
- Converting date/time values to the right JAXB XML type with consistent timezones.
- Creating `JAXBElement<T>` when the contract needs a global element wrapper.
- Handling optional fields, `minOccurs=0`, and `xsi:nil`.

Checking "may this customer view this order?" or "is this amount valid under business rules?" is **business/authorization logic**, not mapping.

## 7. Step 4 — The Endpoint Only Orchestrates the Use Case

### 7.1. Lean Endpoint Using Constructor Injection

```java
package com.example.orders.soap.endpoint;

import java.util.Objects;

import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

import com.example.orders.application.OrderLookupService;
import com.example.orders.contract.generated.GetOrderRequest;
import com.example.orders.contract.generated.GetOrderResponse;
import com.example.orders.domain.OrderSummary;
import com.example.orders.soap.mapper.OrderSoapMapper;

@Endpoint
public class OrderEndpoint {

    private static final String NAMESPACE = "urn:example:orders:v1";

    private final OrderLookupService orderLookupService;
    private final OrderSoapMapper mapper;

    public OrderEndpoint(
            OrderLookupService orderLookupService,
            OrderSoapMapper mapper) {
        this.orderLookupService = Objects.requireNonNull(orderLookupService);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @PayloadRoot(
        namespace = NAMESPACE,
        localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        OrderSummary result =
                orderLookupService.findById(request.getOrderId());

        return mapper.toResponse(result);
    }
}
```

Just two steps: **invoke the use case** and **build the XML response**. The endpoint knows nothing about SQL tables, connection pools, downstream retries, transactions, or WS-Security mechanics.

In modern Spring, when a bean has a **single constructor**, `@Autowired` on that constructor is usually **unnecessary**. Spring resolves `OrderLookupService` and `OrderSoapMapper` from the `ApplicationContext`. `@Endpoint` registers the class as an endpoint component under component scanning; `@PayloadRoot` lets `MessageDispatcher` select the method by QName.

If **multiple `OrderLookupService` implementations** exist in the context, Spring needs explicit disambiguation (e.g., `@Primary`, `@Qualifier`, or explicit bean wiring); otherwise, startup fails with a bean ambiguity error—far better than silently picking the wrong service.

### 7.2. Why Is This Code Easy to Test?

Because dependencies are passed through the constructor, tests can **instantiate the endpoint directly** without Spring:

```java
OrderLookupService fake = id ->
        new OrderSummary(id, "CONFIRMED",
                new java.math.BigDecimal("125.50"));

OrderEndpoint endpoint =
        new OrderEndpoint(fake, new OrderSoapMapper());
```

The test controls what the service returns, and the endpoint touches no database. In production, Spring supplies `DefaultOrderLookupService` and `OrderSoapMapper` as managed beans.

### 7.3. "Lean" Does Not Mean Dumping Everything into a Giant Service

Moving all XML parsing, HTTP handling, authorization, transactions, DB queries, mapping, and third-party calls into one 3,000-line `OrderService` merely **relocates the monolith** from the endpoint to the service. Continue separating:

- **Use case/application service**: orchestrates a single business action.
- **Domain services/value objects**: reusable business rules.
- **Repository/gateway ports**: abstractions over DB access and external systems.
- **Infrastructure adapters**: implement DB access, SOAP clients, queues.
- **SOAP mapper**: converts between domain types and JAXB.
- **Cross-cutting policies**: interceptors, authentication, tracing, and transactions in their proper layers.

Class names and interface counts depend on complexity, yet **each piece has an independent reason to change**.

## 8. Anti-Patterns That Make Endpoints Hard to Maintain

### 8.1. Anti-Pattern: Endpoint Reads the Database Directly

**Intentionally poor design example (illustrative only, not a complete class):**

```java
@PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
@ResponsePayload
public GetOrderResponse getOrder(@RequestPayload GetOrderRequest request) {
    Connection connection = dataSource.getConnection();
    // SQL inside endpoint, manual connection handling, direct ResultSet mapping.
    // Plus permission checks, retries, XML logging, and manual SOAP Fault creation...
    return response;
}
```

Drawbacks:

- Testing the endpoint requires a database or mocking massive amounts of JDBC plumbing.
- DB schema changes force edits in the SOAP layer; use cases cannot be reused.
- Mixing transactions, security, and fault mapping makes code unreadable and risks connection leaks.
- An XSD change can ripple into data-access logic.

Fix: route persistence through `OrderRepository`, use-case rules through `OrderLookupService`, and keep the endpoint purely orchestrating.

### 8.2. Anti-Pattern: Instantiating Dependencies with `new` in the Endpoint

```java
@Endpoint
public class BadOrderEndpoint {
    private final OrderLookupService service =
            new SomeConcreteOrderLookupService();
}
```

This illustrates hard coupling with a hypothetical `SomeConcreteOrderLookupService`. Direct instantiation creates **tight coupling** to a concrete class, bypasses Spring proxies such as `@Transactional`/security, and prevents swapping in fakes/mocks.

Fix: **constructor injection** of the right interface/use case. That does not mean never using `new`—creating small, pure data objects like `new GetOrderResponse()` inside a mapper is completely appropriate.

### 8.3. Anti-Pattern: Field Injection

```java
@Endpoint
public class BadOrderEndpoint {

    @Autowired
    private OrderLookupService service;
}
```

Field injection compiles and runs, yet hides dependencies from the constructor, makes instantiating the class in plain Java unit tests awkward, prevents `final` immutability, and risks uninitialized state if misused.

Constructor injection makes dependencies **explicit, mandatory, and substitutable** in tests; prefer it for all new production components.

### 8.4. Anti-Pattern: Storing Request State in a Field

```java
@Endpoint
public class UnsafeOrderEndpoint {

    private String currentOrderId; // Shared mutable state!

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {

        currentOrderId = request.getOrderId();
        // Concurrent requests can overwrite each other.
        return null; // Illustrates design flaw only.
    }
}
```

`@Endpoint` beans are typically **singleton-scoped**. Concurrent requests execute on the same instance; mutable fields like `currentOrderId` cause race conditions and cross-request data leaks.

Keep request data in **local variables**, pass it to services via parameters, or use properly configured request-scoped contexts when genuinely needed. Never store `MessageContext`, tokens, or request JAXB objects in singleton fields.

### 8.5. Anti-Pattern: Swallowing Exceptions and Returning Fake Success

```java
try {
    return mapper.toResponse(service.findById(id));
} catch (Exception ex) {
    return new GetOrderResponse(); // Looks like success, missing data!
}
```

This sends clients invalid payloads or misleading responses while erasing business error signals. Never catch `Exception` just to return an empty response.

Fix: let domain exceptions propagate to an `EndpointExceptionResolver` with explicit mappings; for unexpected system errors, use safe fallbacks and internal logging/metrics.

## 9. Rules for Placing Validation, Authorization, and Transactions Properly

A SOAP request usually undergoes multiple checks. They **should not** be stacked inside a single endpoint method.

| Rule | Primary Responsible Layer | Example |
| --- | --- | --- |
| Well-formed XML and SOAP version | SOAP message factory / transport | Does the Envelope have the right SOAP 1.1 or 1.2 namespace? |
| XSD validation | SOAP schema-validation interceptor | Does `orderId` match `ORD-[0-9]{6}`? |
| WS-Security Headers and signatures | Security interceptor/WSS4J | Are token, timestamp, signature, and certificate valid? |
| TLS/mTLS | Transport/gateway | Do both peers present valid certificates? |
| Order access authorization | Application/domain service | Is the authenticated caller allowed to view orders in this tenant? |
| Business rules | Domain/application | Is the order locked? Can it be cancelled? |
| Transactions/consistency | Application service | Consistent reads; atomic multi-table updates when needed. |
| XML response mapping | SOAP mapper | Correct JAXB types, namespaces, and field order? |
| SOAP Faults | `EndpointExceptionResolver`/security stack | Meaningful not-found, authentication, and schema errors. |

### 9.1. XSD Validation Does Not Replace Business Rules

The sample XSD restricts `orderId` by pattern. However:

- JAXB may bind a Java `String` despite the schema pattern.
- If schema validation is not enabled at runtime, unmarshalling into an object does not enforce every XSD facet.
- "Does the order exist?" is a business question that **cannot be answered by an XSD**.
- "Who may view the order?" must rely on **an authenticated identity and authorization policy**, never blindly trusting a caller-supplied value.

You can configure `PayloadValidatingInterceptor` with approved schemas. **Do not** turn the application into "every endpoint runs a custom SAX parser and regex checks on every field."

### 9.2. Security and Identity Are Not Untrusted Parameters

Suppose the request XML contains:

```xml
<ord:requesterId>admin</ord:requesterId>
```

Never treat this string as proof the caller is an admin. `requesterId` is **client-supplied data** and can be spoofed. Services must receive an **authenticated actor context** from a trusted security layer (via an explicit API/context), or the application service must resolve the actor from the application's authentication mechanism.

A design with an explicit actor might look like:

```java
public interface OrderLookupService {
    OrderSummary findById(String orderId, AuthenticatedActor actor);
}
```

Here `AuthenticatedActor` is an application type constructed **after authentication**, never directly from a field in the SOAP Body. The SOAP endpoint merely bridges the verified identity to the use case.

### 9.3. Transactions Belong at the Use-Case Boundary

For a **write operation** like `SubmitOrder`, the application service coordinates checks and updates:

```java
@Service
public class SubmitOrderService {

    private final OrderRepository repository;

    public SubmitOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public SubmitOrderResult submit(SubmitOrderCommand command) {
        // Check permissions and business preconditions per design.
        // Persist data and maintain use-case consistency.
        // No SOAP/JAXB operations belong here.
        return doSubmit(command);
    }
}
```

This is an **illustrative skeleton** and will not compile standalone because `SubmitOrderResult`, `SubmitOrderCommand`, `doSubmit`, and repository implementations are omitted.

In real services, wrap transactions only around changes needing consistency, never spanning unbounded SOAP/network calls. When a use case invokes partners over SOAP, consider timeouts, retries, outbox/sagas, idempotency, and appropriate transaction boundaries. **There is no automatic distributed transaction** just because an endpoint is annotated `@Transactional`.

### 9.4. Idempotency When SOAP Clients Retry

A client may resend a request after losing its connection before receiving a response. On write operations, inserting a fresh record on every attempt without idempotency creates duplicate orders.

Recommendations:

- Include an appropriate request ID/idempotency key in the contract.
- Have the use case check the key scoped by principal/tenant and business context, backed by uniqueness constraints where needed.
- Trigger retry policies only when safe.
- Never assume `SOAPAction`, `mustUnderstand`, or a lone correlation header is a complete deduplication mechanism.
- Place idempotency logic in the application service or dedicated domain/infrastructure component—**do not duplicate** it across every endpoint.

## 10. SOAP Faults Should Be Built at the Boundary Layer

When the service throws `OrderNotFoundException`, the endpoint should let the error flow through the configured error-handling mechanism instead of concatenating `<soap:Fault>` XML manually.

### 10.1. Business Exceptions Need No SOAP Dependency

In section 4, `OrderNotFoundException` is a plain Java exception. The SOAP adapter layer maps it to a Fault.

Example `SoapFaultMappingExceptionResolver`:

```java
package com.example.orders.soap.fault;

import java.util.Properties;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

import com.example.orders.domain.OrderNotFoundException;

@Configuration
public class SoapFaultConfiguration {

    @Bean
    public SoapFaultMappingExceptionResolver domainFaultResolver() {
        Properties mappings = new Properties();

        mappings.setProperty(
                OrderNotFoundException.class.getName(),
                "CLIENT,Order not found,en");

        SoapFaultMappingExceptionResolver resolver =
                new SoapFaultMappingExceptionResolver();
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return resolver;
    }
}
```

This example maps a missing order to **SOAP 1.1 Client** as a **specific integration convention**; in SOAP 1.2, the corresponding fault code is **Sender**. Whether a business error uses Client/Sender or another profile must be agreed upon in the contract, not treated as a universal rule for every `NotFound`.

**Watch resolver ordering:** specialized resolvers should handle only exceptions they recognize; fallback Server/Receiver fault mappings must be ordered appropriately so they do not swallow business exceptions.

### 10.2. When the WSDL Declares a Fault Detail

If the WSDL defines a typed fault `OrderNotFoundFault` containing `code` and `message`, the simple mapping above **does not automatically generate** an XSD-compliant XML detail element. Add detail-building logic in a customized resolver or equivalent mechanism and verify on the wire.

Illustrative SOAP 1.1 Fault with detail:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Order not found</faultstring>
            <detail>
                <ord:OrderNotFoundFault>
                    <ord:code>ORDER_NOT_FOUND</ord:code>
                    <ord:message>No matching order</ord:message>
                </ord:OrderNotFoundFault>
            </detail>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>
```

This message only **illustrates the format**; it is not generated by the basic resolver configuration shown earlier. To guarantee typed faults, define `OrderNotFoundFault` in the XSD/WSDL and explicitly populate the detail element in code.

**Never let arbitrary exception messages** (especially `SQLException`, stack traces, SQL queries, tokens, or system details) flow directly into `faultstring`. Log detailed causes to controlled internal channels while returning stable, actionable errors to clients.

## 11. Unit-Testing Endpoints with JUnit and Mockito — Without Spring Context

An endpoint with constructor dependencies can be instantiated with `new` in unit tests. This test level is **fast** and highly effective during development.

### 11.1. Happy-Path Unit Test

Assuming the project includes JUnit Jupiter, Mockito Jupiter, and generated JAXB classes:

```java
package com.example.orders.soap.endpoint;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.example.orders.application.OrderLookupService;
import com.example.orders.contract.generated.GetOrderRequest;
import com.example.orders.contract.generated.GetOrderResponse;
import com.example.orders.domain.OrderSummary;
import com.example.orders.soap.mapper.OrderSoapMapper;

@ExtendWith(MockitoExtension.class)
class OrderEndpointTest {

    @Mock
    private OrderLookupService orderLookupService;

    private OrderEndpoint endpoint;

    @BeforeEach
    void setUp() {
        endpoint = new OrderEndpoint(
                orderLookupService,
                new OrderSoapMapper());
    }

    @Test
    void delegatesToServiceAndBuildsSoapResponse() {
        when(orderLookupService.findById("ORD-000042"))
                .thenReturn(new OrderSummary(
                        "ORD-000042",
                        "CONFIRMED",
                        new BigDecimal("125.50")));

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId("ORD-000042");

        GetOrderResponse response = endpoint.getOrder(request);

        assertEquals("ORD-000042", response.getOrderId());
        assertEquals("CONFIRMED", response.getStatus());
        assertEquals(new BigDecimal("125.50"), response.getTotal());

        verify(orderLookupService).findById("ORD-000042");
    }
}
```

This test verifies:

- The endpoint **delegates** to the injected service without accessing any repository directly.
- The JAXB request is translated into the expected use-case parameter.
- The mapper builds the response with expected values.
- No Spring `ApplicationContext` or HTTP server startup is needed.

**Limitation:** this test **does not** verify that `@PayloadRoot` matches the SOAP Body, JAXB marshals XML with the right QName, schema validation executes, WS-Security runs, or real SOAP Faults work. Those require the next testing tier.

### 11.2. Unit-Testing Business Error Propagation

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

// Add inside OrderEndpointTest above:
@Test
void propagatesDomainExceptionToSoapFaultBoundary() {
    when(orderLookupService.findById("ORD-999999"))
            .thenThrow(new OrderNotFoundException("ORD-999999"));

    GetOrderRequest request = new GetOrderRequest();
    request.setOrderId("ORD-999999");

    assertThrows(
            OrderNotFoundException.class,
            () -> endpoint.getOrder(request));
}
```

This tests the **endpoint method**: the domain error propagates cleanly so the resolver layer can handle it. Never force the endpoint to catch exceptions and return fake success responses.

**Note:** `OrderNotFoundException` must be imported into the complete test class. This snippet is an excerpt and not standalone outside the preceding test class.

### 11.3. Using a Fake Instead of Mockito

To minimize test dependencies:

```java
OrderLookupService fakeService = orderId ->
        new OrderSummary(
                orderId,
                "CONFIRMED",
                new BigDecimal("125.50"));

OrderEndpoint endpoint = new OrderEndpoint(
        fakeService,
        new OrderSoapMapper());
```

This is a **simple lambda fake** because `OrderLookupService` has a single abstract method. It works cleanly when verifying returned results; Mockito fits better when asserting exact interactions like invocation counts or arguments.

## 12. Unit-Testing the Business Service Independently of SOAP

Do not test only the endpoint. Because business logic lives in `DefaultOrderLookupService`, test the **use case** directly with a repository test double.

Example:

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.example.orders.domain.OrderNotFoundException;
import com.example.orders.domain.OrderSummary;
import com.example.orders.persistence.OrderRepository;

@ExtendWith(MockitoExtension.class)
class DefaultOrderLookupServiceTest {

    @Mock
    private OrderRepository repository;

    @Test
    void returnsOrderFromRepository() {
        OrderSummary snapshot = new OrderSummary(
                "ORD-000042",
                "CONFIRMED",
                new BigDecimal("125.50"));

        when(repository.findById("ORD-000042"))
                .thenReturn(Optional.of(snapshot));

        OrderLookupService service =
                new DefaultOrderLookupService(repository);

        assertEquals(snapshot, service.findById("ORD-000042"));
    }

    @Test
    void throwsWhenOrderDoesNotExist() {
        when(repository.findById("ORD-999999"))
                .thenReturn(Optional.empty());

        OrderLookupService service =
                new DefaultOrderLookupService(repository);

        assertThrows(
                OrderNotFoundException.class,
                () -> service.findById("ORD-999999"));
    }
}
```

With this structure, service tests have zero SOAP/JAXB dependencies; switching XSD/WSDL or WS-Security **does not break** unit tests of simple use cases.

On the other hand, instantiating the service directly with `new` **does not verify `@Transactional` proxies, rollbacks, isolation, or method security interceptors**. Those behaviors require testing with a Spring context and real transaction infrastructure.

### 12.1. Testing the Mapper Separately When Mappings Grow Complex

```java
@Test
void mapsDomainOrderToJaxbResponse() {
    OrderSummary source = new OrderSummary(
            "ORD-000042", "CONFIRMED",
            new BigDecimal("125.50"));

    GetOrderResponse response =
            new OrderSoapMapper().toResponse(source);

    assertEquals("ORD-000042", response.getOrderId());
    assertEquals("CONFIRMED", response.getStatus());
    assertEquals(new BigDecimal("125.50"), response.getTotal());
}
```

This test method excerpt requires JUnit/JAXB/domain imports. When mappings involve timestamps/timezones, enums, `xsi:nil`, or XML types without direct Java counterparts, test edge cases explicitly.

## 13. Contract Testing via `MockWebServiceClient`

Endpoint unit tests do not traverse `MessageDispatcher`. To verify **SOAP payload root → endpoint mapping → adapter → response XML**, use **Spring-WS Test** with `MockWebServiceClient`. It dispatches requests and asserts responses inside an `ApplicationContext` **without opening an HTTP socket**.

### 13.1. Example Testing Endpoint Configuration and a Stub Service

Below is an example using Spring Test, JUnit 5, Spring-WS Test, and the classes defined above. For clarity, relevant imports are shown in full.

```java
package com.example.orders.soap.endpoint;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import com.example.orders.application.OrderLookupService;
import com.example.orders.domain.OrderSummary;
import com.example.orders.soap.mapper.OrderSoapMapper;

@SpringJUnitConfig(classes = OrderSoapDispatchTest.Config.class)
class OrderSoapDispatchTest {

    @Autowired
    private ApplicationContext context;

    @Configuration
    @EnableWs
    @Import({OrderEndpoint.class, OrderSoapMapper.class})
    static class Config {

        @Bean
        OrderLookupService orderLookupService() {
            return orderId -> new OrderSummary(
                    orderId,
                    "CONFIRMED",
                    new BigDecimal("125.50"));
        }
    }

    @Test
    void dispatchesByPayloadQNameAndReturnsSoapXml() {
        String requestXml = """
            <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000042</ord:orderId>
            </ord:GetOrderRequest>
            """;

        String expectedResponseXml = """
            <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000042</ord:orderId>
                <ord:status>CONFIRMED</ord:status>
                <ord:total>125.50</ord:total>
            </ord:GetOrderResponse>
            """;

        MockWebServiceClient client =
                MockWebServiceClient.createClient(context);

        client.sendRequest(
                withPayload(new StringSource(requestXml)))
              .andExpect(noFault())
              .andExpect(payload(
                      new StringSource(expectedResponseXml)));
    }
}
```

**Prerequisites for running in a real project:**

- Project includes `spring-ws-test`, Spring Test/JUnit, compatible JAXB API + runtime, and `@EnableWs`/`MessageDispatcher` configured.
- `GetOrderRequest`/`GetOrderResponse` are generated by XJC matching the schema and supported by the adapter's JAXB argument/return handlers.
- `OrderEndpoint` and `OrderSoapMapper` are imported into the test context; in the real application, component scanning may register them.
- The test stub returns a valid order; this test **does not** start a DB or call external partners.
- Across Spring Boot/Spring-WS branches, verify Jakarta dependencies/runtime and test APIs for your chosen version.

If the test fails, distinguish **QName failed to map**, **adapter cannot handle JAXB type**, **output XML violates XSD**, or **business service failed**. Never tweak the WSDL arbitrarily when the real cause is a missing JAXB provider.

### 13.2. Testing Faults from the Business Service

Replace the `orderLookupService()` stub in the test configuration to throw `OrderNotFoundException` for `ORD-999999` and import `SoapFaultConfiguration`. Then:

```java
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

// Assumes client/context exist and resolver is registered
String notFoundXml = """
    <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
        <ord:orderId>ORD-999999</ord:orderId>
    </ord:GetOrderRequest>
    """;

client.sendRequest(withPayload(new StringSource(notFoundXml)))
      .andExpect(clientOrSenderFault("Order not found"));
```

This is a **supplementary excerpt**, not a standalone test. It passes only when the stub actually throws the exception and the resolver is registered in the `ApplicationContext`; otherwise a normal response is returned. To verify WSDL typed Faults, add matchers checking the **SOAP Fault detail** namespace and contract element.

### 13.3. Do Not Confuse This with Real HTTP Testing

`MockWebServiceClient` tests `MessageDispatcher` and the endpoints/resolvers/interceptors registered in the Spring context. It **does not prove**:

- Servlet mappings/URLs or reverse proxies are correct.
- TLS/mTLS/certificates and cipher suites are valid.
- Real HTTP `Content-Type`, `SOAPAction`, and chunked/streaming behavior are accepted by gateways.
- External systems using different SOAP libraries interoperate cleanly.
- Proxy/HTTP message size limits or network timeouts are enforced.
- Full WS-Security policies are active if the test context omits security interceptors.

Therefore, your pipeline needs **fast unit tests**, **SOAP dispatch tests**, and **integration/conformance tests over real HTTP/TLS** in an appropriate environment.

## 14. Configuring Endpoints and Validation in Spring-WS

A Spring-WS setup typically combines `MessageDispatcherServlet` for SOAP/HTTP, `@EnableWs` for annotation-driven endpoint mappings/adapters, XSD validation, and security interceptors.

Abbreviated configuration registering a schema validator:

```java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {

        PayloadValidatingInterceptor validator =
                new PayloadValidatingInterceptor();

        validator.setSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
        validator.setValidateRequest(true);
        validator.setValidateResponse(true);

        interceptors.add(validator);
    }
}
```

**Note when adopting in real code:** `setSchema(Resource)` accepts a `ClassPathResource`, whereas `setXsdSchema(...)` accepts an `XsdSchema` object. Do not mix up the two APIs. Servlet registration, WSDL/XSD publication, and JAXB setup must also be configured for the real application.

In a complete Spring Boot application, you may need servlet configuration, WSDL/XSD exposure, and related beans. Adding an interceptor to one config class does not by itself mean the full security runtime or SOAP endpoint is deployed.

### 14.1. Schema Validation vs. Use-Case Validation

- `PayloadValidatingInterceptor` checks XML shape, element ordering, XML types, and XSD facets, emitting appropriate faults when invalid.
- The service checks data conditions beyond XSD capabilities or independent of SOAP, such as order existence, state transitions, and tenant permissions.
- On responses, schema validation detects when mappers or domain output drift from the WSDL.
- XML parsers and gateways must still enforce size limits, entity expansion limits, and DTD/external entity blocks; XSD validation alone does not prevent all XML resource exhaustion.

## 15. Preventing SOAP Dependencies from Leaking into Use Cases

### 15.1. Two Designs to Compare

**Inverted dependencies:**

```text
DefaultOrderLookupService
   ├── GetOrderRequest (JAXB)
   ├── SoapMessage
   ├── WebServiceMessage
   └── ServletRequest
```

If the service directly accepts `GetOrderRequest` and returns `GetOrderResponse`, it becomes locked to one SOAP contract version. Whenever the XSD changes packages or fields, business logic must recompile and unit tests depend on generated classes.

**Recommended boundary:**

```text
OrderEndpoint (SOAP adapter)
   ├── GetOrderRequest (JAXB)
   ├── OrderSoapMapper
   └── OrderLookupService (interface)
          └── OrderSummary (domain DTO)
```

Advantage: when adding a REST endpoint or batch use case, `OrderLookupService` is reusable without pulling in SOAP dependencies. When WSDL v2 diverges from v1, add `OrderV2Endpoint` and a new mapper while keeping the service intact if business rules have not changed.

### 15.2. When Is Using JAXB Directly in Services Acceptable?

In a tiny demo or single-purpose utility, passing JAXB objects directly into the service can trim boilerplate. Still, this is an **intentional trade-off**:

- Simpler initially, fewer mappers.
- Harder later to evolve XSDs or reuse business logic across other interfaces.
- Business unit tests couple to generated classes.
- JAXB models may carry `null` states, `JAXBElement`, `XMLGregorianCalendar`, and wire-only structures.

For enterprise integrations with multiple partners or versions, prefer **separating the contract model from the domain model**; long-term complexity is usually lower.

### 15.3. Separating Mapping Does Not Grant "Permission" to Alter the Contract

The mapper is an internal application component. It must never unilaterally change XML namespaces, SOAP bindings, date types, currency formats, or WS-Security requirements from the published contract.

When updating XSD/WSDL, regenerate JAXB reproducibly, review diffs, run contract tests, and evaluate backward compatibility for existing clients. Keeping endpoints lean **clarifies boundaries**, though it never replaces proper versioning discipline.

## 16. Handling Real-World Cases with Many Dependencies

A `SubmitOrder` use case might need:

- `InventoryPort` to check stock.
- `PricingService` to compute pricing per policy.
- `OrderRepository` to persist the order.
- `EventPublisher` to emit post-commit events.
- `AuthorizationService` to verify the authenticated actor's permissions.

Never inject all five dependencies directly into the SOAP endpoint:

```text
SubmitOrderEndpoint
   └── SubmitOrderUseCase
          ├── InventoryPort
          ├── PricingService
          ├── OrderRepository
          ├── EventPublisher
          └── AuthorizationService
```

The endpoint knows only a single **use-case interface**:

```java
public interface SubmitOrderUseCase {
    SubmitOrderResult submit(
            SubmitOrderCommand command,
            AuthenticatedActor actor);
}
```

The SOAP mapper converts JAXB `SubmitOrderRequest` to `SubmitOrderCommand` and builds `SubmitOrderResponse` from `SubmitOrderResult`. The use-case service controls the order of checks and updates. This also prevents v1 and v2 endpoints from accidentally executing business logic with two divergent algorithms.

**Security note:** construct the actor from an authenticated identity rather than simply reading a `userId` string from the request. XML/WS-Security signing must be verified before business side effects per policy.

## 17. Observability When Endpoints Are Lean

A lean endpoint does not mean lacking tracing or metrics. Cross-cutting policies belong in their appropriate layers:

- **Correlation ID**: extract or generate per policy, validating untrusted input; never let clients inject arbitrary IDs that enable log injection.
- **Latency**: measure SOAP handling time, service execution time, and downstream call latencies.
- **Error metrics**: distinguish schema violations, business SOAP Faults, WS-Security failures, timeouts, and DB failures.
- **Audit**: record critical actions with the verified actor and minimal necessary metadata.
- **Security logging**: never log raw tokens, private keys, credentials, or entire SOAP bodies containing sensitive data.

Avoid repeating dozens of lines of `try/catch + Stopwatch + log XML` in every endpoint. Use interceptors/tracing layers for cross-cutting concerns and service/domain metrics for use-case measurements.

### 17.1. Timeouts and Retries

When an endpoint invokes a downstream SOAP client:

- Configure timeouts on the **SOAP client transport**, never blocking HTTP threads indefinitely.
- Retry only according to the operation's idempotency—never blindly retry writes.
- Avoid holding database transactions open while waiting on multiple downstream calls unless justified by an explicit consistency design.
- Separate communication errors from domain errors; resolvers return contract-compliant Faults without leaking sensitive details.

The goal is keeping operational plumbing out of the endpoint while preserving **consistent failure handling** across the application.

## 18. Diagnosing Failures Along Dependency Boundaries

| Symptom | Area to Investigate | How to Check |
| --- | --- | --- |
| `No qualifying bean of type OrderLookupService` | Dependency injection / bean registration | `@Service`/`@Bean`, component scan, configuration packages, profiles. |
| `NoUniqueBeanDefinitionException` | Multiple service implementations | `@Qualifier`/`@Primary` or configure a single active bean. |
| Null dependency in unit test | Endpoint uses field injection or test forgot to supply dependency | Switch to constructor injection and explicit fake/mock. |
| Endpoint mapping does not trigger | `@PayloadRoot` and WSDL QName | XML namespace/local name, `@Endpoint` bean, and `@EnableWs`. |
| JAXB error / unexpected element | SOAP adapter / generated model | Namespace/schema, `@XmlRootElement`/`ObjectFactory`, JAXB runtime/provider. |
| `No adapter for endpoint` | Spring-WS `EndpointAdapter` | Method signature, argument resolvers, JAXB support, bean configuration. |
| Response XML has wrong element order/type | Mapper or XSD/JAXB generation | Marshalling tests / response schema validation. |
| Domain test requires starting DB and SOAP servlet | Service coupled to infrastructure | Extract repository interfaces and domain DTOs; use mocks/fakes. |
| `@Transactional` has no effect | Proxy / transaction manager | Check Spring context bean wiring, self-invocation, transaction manager. |
| SOAP Fault lacks typed detail | Fault resolver / WSDL | Add `SoapFaultDetail` writing logic and test XML output. |
| Valid XML yet caller lacks permission | Application authorization | Verify actor authentication and tenant/resource permissions. |
| WS-Security fault appears only in production | Security interceptor / TLS / certificates | Test signed messages, truststore, timestamps, roles/headers. |
| Requests leak data from other requests | Mutable singleton endpoint | Remove request-holding fields; use local variables. |
| Client retries create duplicate records | Use-case idempotency | Request keys, uniqueness constraints, transactions, replay policies. |
| XSD change forces edits everywhere | JAXB/domain coupling | Isolate translations inside the SOAP mapper/adapter. |

**Recommended investigation sequence:**

```text
SOAP Envelope / HTTP
  → XSD/WSDL QName and binding
  → Spring-WS EndpointMapping
  → EndpointAdapter + JAXB
  → Endpoint constructor dependencies
  → Application service / domain
  → Repository / downstream
  → Response mapper / SOAP Fault resolver
```

Locate the first boundary **failing its responsibility** rather than adding annotations or dependencies at random.

## 19. Code Review Checklist for a New SOAP Endpoint

- [ ] XSD/WSDL is the contract source; payload QName in `@PayloadRoot` matches the global XSD element.
- [ ] Class has `@Endpoint` and constructor injection; primary dependencies are `final`.
- [ ] Endpoint performs only boundary duties: accept request, invoke use case, return JAXB response.
- [ ] Endpoint does not query the DB directly, manage connections, hold long transactions, or fan out to multiple downstream APIs.
- [ ] No mutable request state is stored in singleton fields.
- [ ] JAXB generated models do not double as domain entities; a dedicated mapper handles non-trivial mapping.
- [ ] Application service expresses a clear use case; domain exceptions carry no SOAP coupling without clear justification.
- [ ] Business authorization uses an **authenticated actor**, never trusting self-declared userIds.
- [ ] XSD validation and WS-Security are enforced at their proper layers, never assumed from unmarshalling alone.
- [ ] Transactions, idempotency, timeouts, and retries are designed in the use-case/infrastructure layers.
- [ ] Exception resolvers build safe SOAP Faults matching the SOAP version; typed fault details follow the WSDL when defined.
- [ ] Endpoint unit tests use a fake/mock business service with no Spring context.
- [ ] Application service unit tests use a fake/mock repository, testing business rules and failures.
- [ ] `MockWebServiceClient` verifies payload QNames, JAXB serialization, resolvers, and interceptors where present.
- [ ] Real HTTP/TLS/WS-Security and partner interoperability tests run beyond unit tests.
- [ ] Logs/metrics suffice for diagnostics without exposing tokens, signatures, passwords, or sensitive XML.
- [ ] XSD/WSDL updates include request/response/Fault compatibility tests and a versioning plan.

## 20. Practice Exercises and Answers

### Exercise 1 — Spotting Single Responsibility Violations

An `@Endpoint` has a 250-line method containing `JdbcTemplate`, discount calculation, checking user roles from `request.getUserId()`, parsing SOAP Headers, and building `<soap:Fault>` manually. Which responsibilities should move out?

**Suggested answer:** DB access → repository; discount calculation → domain/application service; authorization → service using an authenticated identity; SOAP Headers/WS-Security → SOAP adapter/interceptor or security stack; SOAP Fault creation → exception resolver; request/response conversion → mapper when non-trivial. The endpoint only orchestrates the use case.

### Exercise 2 — Constructor Injection

Why is the following hard to unit-test?

```java
@Endpoint
class OrderEndpoint {
    @Autowired
    private OrderLookupService service;
}
```

**Answer:** The dependency is hidden from the constructor, the field cannot easily be set via `new OrderEndpoint()`, and it remains `null` outside a Spring container. Constructor injection lets tests construct the endpoint with a fake/mock service without booting Spring.

### Exercise 3 — Preserving XSD Compatibility

In WSDL v2, the response adds an optional `currency` field. If the endpoint currently returns a `GetOrderResponse` generated from XSD v1, what must change?

**Answer:** Review the XSD/WSDL diff, regenerate v2 JAXB classes if needed, update the SOAP mapper (never hand-editing generated classes), test XML responses against the new XSD, and check whether older clients accept the new element. The business service can remain unchanged if the domain DTO already carries currency, or be extended if business rules require it.

### Exercise 4 — Order Not Found

The service throws `OrderNotFoundException`; the endpoint does not catch it. What should the endpoint unit test expect, and what should the SOAP test expect?

**Answer:** The direct-call unit test should verify the exception propagates. The contract test via `MockWebServiceClient` with a registered resolver should observe a SOAP Fault with the right code/reason (and WSDL detail if implemented). Each test validates a different boundary.

### Exercise 5 — XSD Validation and Domain Logic

The XSD requires `orderId` to match `ORD-[0-9]{6}`. Request `ORD-42` arrives with schema validation enabled. Must the domain service be called to report "not found"?

**Answer:** No. The request can be rejected by the schema-validation interceptor **before reaching the endpoint** due to the pattern violation. "Malformed structure" differs from "valid format that does not exist"; test both cases separately.

### Exercise 6 — Singleton State

Why should you avoid `private GetOrderRequest currentRequest;` inside `@Endpoint`?

**Answer:** Endpoints are normally singletons; concurrent request threads can overwrite the field, causing race conditions and cross-request data leaks. Use local variables/parameters or an appropriately scoped context.

### Exercise 7 — Mocking and Test Scope

A test `new OrderEndpoint(fake, new OrderSoapMapper())` passes. Can you conclude that `SOAPAction`, WS-Security, and `@PayloadRoot` all work?

**Answer:** No. That only unit-tests the Java method. Add `MockWebServiceClient` tests to verify `MessageDispatcher`, mapping, and serialization, plus real HTTP/TLS tests for gateways, `SOAPAction`/`Content-Type`, and security integration.

### Exercise 8 — Where Does Authorization Live?

A client sends `requesterId="admin"` in the SOAP Body. Should the endpoint pass that string as the authenticated actor to `OrderLookupService`?

**Answer:** No. That is a self-declared client field. The actor must be verified by the security layer (TLS/mTLS, WS-Security, or agreed authentication mechanism); the service uses the verified identity to check permissions against specific resources/tenants.

### Exercise 9 — Transactions Across Outbound SOAP Calls

A use case opens a DB transaction and then invokes three external SOAP services, each taking up to tens of seconds. Why is this design risky?

**Answer:** The DB transaction stays open too long, increasing lock contention, timeouts, and connection pool exhaustion; SOAP calls do not automatically participate in a distributed transaction. Use narrow transaction boundaries, timeouts, retries/idempotency, outbox, or sagas based on consistency needs; the endpoint should never own this orchestration.

### Exercise 10 — Changing Mapping Without Changing Business Logic

A partner asks to rename `GetOrderRequest` to `LookupOrderRequest` and move to a v2 namespace. Must `DefaultOrderLookupService` necessarily change?

**Answer:** Not necessarily. The v2 contract adapter updates QName mappings and the JAXB mapper; the `findById` use case can remain intact if business semantics are unchanged. Still, version the XSD/WSDL properly and test both old and new clients.

## 21. Reference Materials

Always cross-check APIs against the **exact Spring-WS/Spring Boot branch used in your project**; below are official references on endpoints, unit/integration testing, and exception handling:

1. [Spring Web Services Reference — Implementing endpoints](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — `@Endpoint`, `@PayloadRoot`, `@RequestPayload`, `@ResponsePayload`, mapping, and XML handling.
2. [Spring-WS API — Endpoint annotations](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/annotation/package-summary.html) — server-side annotations and usage.
3. [Spring-WS API — MockWebServiceClient](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html) — testing `MessageDispatcher` without an HTTP socket.
4. [Spring-WS API — RequestCreators](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/RequestCreators.html) — constructing requests from XML payloads/Envelopes.
5. [Spring-WS API — PayloadValidatingInterceptor](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/endpoint/interceptor/AbstractValidatingInterceptor.html) — `setSchema(Resource)` and XSD payload validation.
6. [Spring-WS API — SoapFaultMappingExceptionResolver](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/server/endpoint/SoapFaultMappingExceptionResolver.html) — mapping exceptions to SOAP Faults.
7. [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html) — dependency injection, constructor arguments, and wiring.
8. [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html) — transaction boundaries, proxies, and `@Transactional`.
9. [Spring Boot Reference — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html) — starter, auto-configuration, WSDL/XSD exposure, and `WebServiceTemplate`.

**Usage note:** these examples focus on architecture, assuming JAXB classes are cleanly generated from XSD and required dependencies exist. Abbreviated snippets and anti-patterns are clearly labeled and are not runnable standalone projects. Before deploying to production, verify APIs, Jakarta packages, and test mechanisms for your chosen versions, and enable validation/security per your enterprise contract.

## Summary

A maintainable SOAP endpoint should answer **"Which payload do I accept, which use case do I invoke, and which response do I return?"** rather than solving database queries, transactions, authorization, and external calls itself. **Constructor injection** keeps dependencies explicit and lets unit tests swap real services for fakes/mocks; the **mapper** isolates the JAXB contract model from the domain; and the **application service** centralizes business rules and transaction boundaries.

In **contract-first** Spring Web Services, combine three verification layers: **endpoint/service unit tests**, **SOAP dispatch tests with `MockWebServiceClient`**, and **real HTTP/TLS/WS-Security integration/conformance tests**. Keeping endpoints lean makes this layered testing straightforward, while ensuring XSD/WSDL contracts, SOAP Faults, XML security, and authorization are enforced thoroughly at their responsible layers.
