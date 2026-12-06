# Pure Business Testing and Endpoint Testing Are Different Scopes

In a Spring Web Services application, a test that calls a Java service directly can confirm that business rules are correct, but it does not prove that the SOAP endpoint actually receives the message and invokes the right service. Conversely, a test that sends a SOAP request through the endpoint can verify dispatch, JAXB mapping, and SOAP Faults, but it does not prove that all business rules hold across data boundaries.

**Pure business testing** and **endpoint testing** answer two different sets of questions:

- Business testing: given specific domain inputs and state, does the service compute, check conditions, and mutate state correctly?
- Endpoint testing: is the SOAP message received by Spring-WS, dispatched, unmarshalled, validated, translated into an application call, and marshalled into a response/Fault according to the contract?

This lesson belongs to the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module. The module covers contract-first SOAP development, XSD/WSDL design, JAXB mapping, building endpoints and SOAP clients, SOAP Fault handling, interceptors, XML security, WS-Security, certificates, and interoperability testing. Test layers must cover both **domain behavior** and the **SOAP/server pipeline contract**, while keeping clear boundaries so tests stay fast, stable, and easy to diagnose.

Examples use JUnit 5, Mockito, Spring-WS Test, and Spring Boot 3/Jakarta conceptually. Domain and JAXB class names are illustrative; exact APIs must match your project's Spring-WS version.

## 1. Two different testing scopes

### 1.1. Pure business testing (business/service test)

A business test invokes an application/domain service directly without constructing a SOAP Envelope and without running the Spring-WS message dispatcher.

```mermaid
flowchart LR
    T["JUnit business test"] --> S["OrderQueryService"]
    S --> P["Tenant policy"]
    S --> R["Repository port (mock/fake)"]
    R --> S
    S --> A["OrderView / domain exception"]
```

This layer is well suited for checking:

- Order state rules, pricing calculations, limits, and business preconditions.
- Tenant/resource authorization at the service layer when it is part of the use case responsibility.
- Whether dependencies are called appropriately or skipped when conditions are not met.
- Proper state transitions in success and failure scenarios.
- Idempotency/duplicate handling at the application/domain level if required by the use case.
- Mapping domain errors into meaningful application-layer exceptions.

A business test does not need to know about SOAP namespaces, @PayloadRoot, SOAP 1.1/1.2, JAXB annotations, or WS-Addressing Headers, unless domain logic genuinely depends on data that an adapter has already converted into domain types.

### 1.2. Endpoint testing (endpoint/adapter test)

An endpoint test sends a SOAP message into the Spring-WS dispatcher, typically via MockWebServiceClient, to verify:

- The payload QName dispatches to the right @Endpoint/@PayloadRoot.
- The SOAP Body is unmarshalled into the right JAXB request.
- Headers, SOAP Action, or WS-Addressing metadata are read according to contract.
- Interceptors, schema validation, and security hooks execute properly.
- The endpoint calls the application service with the converted data.
- The response is marshalled with the expected QName/namespace/elements.
- Exceptions are mapped to SOAP Faults matching the agreed version/code/reason/detail.

Endpoint tests verify **the contract and adapter**, and should not repeat dozens of domain rule combinations that already belong in business tests.

### 1.3. Comparison table

| Question | Business test | Endpoint test |
| --- | --- | --- |
| Does Partner A only have access to tenant A? | Yes | Only if the endpoint/security adapter is responsible for forwarding the principal |
| Are orders belonging to another tenant blocked? | Yes | Cross-layer cases may be added |
| Is the XML orderId unmarshalled properly? | No | Yes |
| Is a wrong payload QName rejected? | No | Yes |
| Is a missing/duplicate RequestedTenant Header handled? | No, if already converted into valid input | Yes |
| Is @PayloadRoot mapping correct? | No | Yes |
| Are SOAP Fault code/reason correct? | No | Yes |
| Are fees calculated correctly for all edge cases? | Yes | Should not duplicate the full matrix |
| Does real TLS/mTLS handshake work? | No | Requires an HTTP/TLS integration test |

## 2. Why cannot one test type replace the other?

A test calling OrderQueryService directly can pass even when @PayloadRoot has the wrong namespace, JAXB mapping drops a field, a Header reader uses the wrong namespace URI, a WSS4J interceptor is not registered, schema validation does not run, an exception resolver returns the wrong Fault, or MessageDispatcherServlet is mapped to the wrong URL.

An endpoint test that only sends a happy path can pass even when a repository query is not tenant-scoped, a business policy allows an invalid state, retries write data twice, amounts/limits fail at boundary values, or a rare business branch is untested.

**Neither test automatically covers the other.** Business tests prove domain logic; endpoint tests prove the SOAP adapter and dispatcher pipeline within test scope; HTTP/TLS integration tests prove real transport.

## 3. Map of Spring-WS server testing layers

```mermaid
flowchart TD
    U["Client / SOAP XML"] --> H["HTTP / TLS / Servlet"]
    H --> D["MessageDispatcherServlet"]
    D --> I["Endpoint interceptors"]
    I --> M["Endpoint mapping + JAXB"]
    M --> E["@Endpoint adapter"]
    E --> A["Application / business service"]
    A --> R["Repository / external dependencies"]
    E --> O["SOAP response or Fault"]
    O --> H
    U1["Business unit tests"] -.-> A
    U2["Endpoint tests"] -.-> D
    U3["HTTP integration tests"] -.-> H
```

| Layer | Common tools | Goal |
| --- | --- | --- |
| Domain/business unit | JUnit, Mockito, AssertJ | Fast, isolated business rules |
| Application integration | Spring Test, test database/fakes | Wiring, transactions, repositories |
| Spring-WS endpoint | MockWebServiceClient | Dispatch, JAXB, Headers, interceptors, Faults |
| SOAP client adapter | MockWebServiceServer | Request/response behavior of WebServiceTemplate |
| HTTP server integration | SpringBootTest + HTTP client | Servlet mapping, filter chain, sender/receiver |
| TLS/mTLS/security integration | Test PKI, HTTP/TLS server, WSS4J fixtures | Certificates, signatures, trust |
| Partner interoperability | Contract fixtures/staging | Serializer, SOAP version, WS-* differences |

Choose test layers based on the risks and boundaries you need to prove; not every problem requires every layer.

## 4. Behavior-focused business tests

Suppose the service receives a tenant and order ID already read by the endpoint adapter; the caller is a verified identity. Tenant policy is managed by the server, and the repository queries with tenant scope.

### 4.1. Domain contracts

```java
package com.example.orders;

import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findByTenantIdAndOrderId(
            String tenantId, String orderId);
}
```

```java
package com.example.orders;

public record Order(
        String id, String tenantId,
        OrderStatus status, long totalMinorUnits) { }

public enum OrderStatus {
    CREATED, PAID, CANCELLED
}
```

The example uses integers in minor currency units to avoid floating-point precision errors; real monetary domains need explicit currency and scale.

### 4.2. Service holding application rules

```java
package com.example.orders;

import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {
    private final OrderRepository repository;
    private final OrderTenantPolicy tenantPolicy;

    public OrderQueryService(
            OrderRepository repository,
            OrderTenantPolicy tenantPolicy) {
        this.repository = repository;
        this.tenantPolicy = tenantPolicy;
    }

    public OrderView getOrder(
            VerifiedPartner caller,
            String requestedTenant,
            String orderId) {
        if (!tenantPolicy.canRead(caller, requestedTenant)) {
            throw new OrderAccessDeniedException();
        }
        Order order = repository
                .findByTenantIdAndOrderId(requestedTenant, orderId)
                .orElseThrow(OrderNotFoundException::new);
        return new OrderView(order.id(),
                order.status().name(), order.totalMinorUnits());
    }
}
```

Supporting types:

```java
package com.example.orders;

public record VerifiedPartner(String partnerId) { }
public record OrderView(
        String orderId, String status, long totalMinorUnits) { }
public interface OrderTenantPolicy {
    boolean canRead(VerifiedPartner caller, String tenantId);
}
public final class OrderAccessDeniedException
        extends RuntimeException { }
public final class OrderNotFoundException
        extends RuntimeException { }
```

In a real project, each public type lives in its own file. VerifiedPartner must come from a verified identity, not directly from a SOAP Header.

### 4.3. Unit tests with JUnit and Mockito

```java
package com.example.orders;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderQueryServiceTest {
    @Mock OrderRepository repository;
    @Mock OrderTenantPolicy tenantPolicy;
    private OrderQueryService service;
    private final VerifiedPartner partner =
            new VerifiedPartner("partner-A");

    @BeforeEach
    void setUp() {
        service = new OrderQueryService(repository, tenantPolicy);
    }

    @Test
    void returnsOrderWithinAllowedTenant() {
        when(tenantPolicy.canRead(partner, "TENANT-A"))
                .thenReturn(true);
        when(repository.findByTenantIdAndOrderId(
                "TENANT-A", "ORD-1001"))
                .thenReturn(Optional.of(new Order(
                        "ORD-1001", "TENANT-A",
                        OrderStatus.PAID, 12500)));

        OrderView result = service.getOrder(
                partner, "TENANT-A", "ORD-1001");

        assertEquals("ORD-1001", result.orderId());
        assertEquals("PAID", result.status());
        assertEquals(12500, result.totalMinorUnits());
        verify(repository).findByTenantIdAndOrderId(
                "TENANT-A", "ORD-1001");
    }

    @Test
    void rejectsTenantBeforeRepositoryAccess() {
        when(tenantPolicy.canRead(partner, "TENANT-B"))
                .thenReturn(false);

        assertThrows(OrderAccessDeniedException.class,
                () -> service.getOrder(
                        partner, "TENANT-B", "ORD-2002"));
        verifyNoInteractions(repository);
    }

    @Test
    void reportsMissingOrderInAllowedTenant() {
        when(tenantPolicy.canRead(partner, "TENANT-A"))
                .thenReturn(true);
        when(repository.findByTenantIdAndOrderId(
                "TENANT-A", "ORD-MISSING"))
                .thenReturn(Optional.empty());

        assertThrows(OrderNotFoundException.class,
                () -> service.getOrder(
                        partner, "TENANT-A", "ORD-MISSING"));
    }
}
```

These tests do not construct SOAP messages because they test the service. verifyNoInteractions proves the policy rejects access before reading data. The repository method takes both tenant and order ID to enforce data scope. Do not mock the service under test itself, as that only verifies mock setup.

## 5. Business tests and Spring Method Security

If a service uses @PreAuthorize, distinguish pure policy/domain tests from method-security integration tests. A unit test instantiating objects with `new` does not run through the Spring AOP proxy, so it does not prove that annotations work.

Method-security tests require a Spring context with @EnableMethodSecurity, the service bean, and its dependencies. Populate SecurityContext using Spring Security Test support or a test authentication provider, then clear the context after the test.

Commonly missed details:

- Method security must actually be enabled.
- Self-invocation via `this.protectedMethod()` can bypass the proxy.
- @WithMockUser creates a mock principal for authorization tests; it does not verify JWT signatures, issuers, mTLS, or WS-Security.
- Never assign authorities from self-asserted SOAP Headers.
- Verify repository/object policies independently to prevent IDOR/cross-tenant queries.

## 6. Endpoint testing with MockWebServiceClient

Spring-WS Test provides MockWebServiceClient to send SOAP messages through the Spring-WS MessageDispatcher inside a test context. It is ideal for testing endpoint adapters without starting an HTTP server.

### 6.1. Configuring the endpoint test

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.test.server.MockWebServiceClient;

@SpringJUnitConfig(OrdersEndpointTestConfiguration.class)
class OrdersEndpointTest {
    @Autowired ApplicationContext applicationContext;
    MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(
                applicationContext);
    }
}
```

OrdersEndpointTestConfiguration is the project's test configuration providing the endpoint, schema/JAXB marshaller, interceptors, and mock application service. This example shows how to create the client, not the full dependency graph.

### 6.2. Sending a SOAP request and asserting the response

```java
import org.junit.jupiter.api.Test;
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class OrdersEndpointPayloadTest {
    // client is configured in the Spring test context.
    @Test
    void mapsGetOrderPayloadToResponse() {
        String request = """
                <o:GetOrderRequest
                    xmlns:o="https://example.org/orders/v1">
                    <o:orderId>ORD-1001</o:orderId>
                </o:GetOrderRequest>
                """;
        String expected = """
                <o:GetOrderResponse
                    xmlns:o="https://example.org/orders/v1">
                    <o:orderId>ORD-1001</o:orderId>
                    <o:status>PAID</o:status>
                </o:GetOrderResponse>
                """;
        client.sendRequest(
                withPayload(new StringSource(request)))
            .andExpect(noFault())
            .andExpect(payload(new StringSource(expected)));
    }
}
```

This is an illustrative fragment; the context needs a mocked service returning OrderView and Headers if the endpoint requires them. Matcher APIs should be checked against your Spring-WS Test version. Compare XML payloads semantically rather than comparing the entire Envelope as a string, since prefixes and whitespace can differ while content remains equivalent.

### 6.3. Verifying the endpoint calls the right service

```java
verify(orderQueryService).getOrder(
        verifiedPartner, "TENANT-A", "ORD-1001");
```

This assertion proves the endpoint passes the right inputs across the application boundary; it does not prove domain logic. Business tests verify the logic; other integration tests can wire the real service with a test repository.

## 7. Testing SOAP Headers separately from the Body

A SOAP Header is not automatically part of the JAXB payload mapped from the Body. If an endpoint reads RequestedTenant or CorrelationId via MessageContext, the endpoint test needs to send a full Envelope:

```xml
<s:Envelope
    xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ctx="https://example.org/context/v1"
    xmlns:o="https://example.org/orders/v1">
    <s:Header>
        <ctx:RequestedTenant>TENANT-A</ctx:RequestedTenant>
        <ctx:CorrelationId>corr-1001</ctx:CorrelationId>
    </s:Header>
    <s:Body>
        <o:GetOrderRequest>
            <o:orderId>ORD-1001</o:orderId>
        </o:GetOrderRequest>
    </s:Body>
</s:Envelope>
```

Test Headers for exact QName/namespace; different prefix with the same URI; same local name with a different namespace; missing required Header; duplicate/ambiguous Headers; length/format; nested XML; mustUnderstand and SOAP role/actor. Context Headers remain inputs; principal/authority must come from the security layer.

A reader unit test is faster, but at least one endpoint test is needed to ensure the reader is invoked properly in the pipeline.

## 8. Testing JAXB marshalling and unmarshalling

Contract-first development typically generates JAXB classes from XSD. Common errors include mismatched namespace URI/elementFormDefault, wrong optional/nillable settings, incorrect minOccurs/maxOccurs or sequence order, inconsistent date/time/decimal/enum/timezone mappings, and generated classes going out of sync when the XSD changes.

You should have small mapping tests for sensitive types/schemas and endpoint tests verifying integration in the SOAP Body:

```java
@Test
void unmarshalsOrderRequestWithExpectedNamespace() throws Exception {
    String xml = """
            <o:GetOrderRequest
                xmlns:o="https://example.org/orders/v1">
                <o:orderId>ORD-1001</o:orderId>
            </o:GetOrderRequest>
            """;
    GetOrderRequest request =
            (GetOrderRequest) marshaller.unmarshal(
                    new StreamSource(new StringReader(xml)));
    assertEquals("ORD-1001", request.getOrderId());
}
```

This fragment requires a marshaller configured with the XSD/generated classes and corresponding imports. It tests JAXB mapping, not the Envelope, dispatch, or interceptors.

## 9. Testing XSD validation and payload errors

If the server uses PayloadValidatingInterceptor, test all of the following:

| Input | Expected behavior |
| --- | --- |
| Valid payload | Proceeds to endpoint |
| Missing required orderId | Validation fault |
| orderId with invalid type/pattern | Validation fault |
| Element not in schema | Rejected per configuration |
| Wrong namespace | Not dispatched / validation fault |
| Well-formed XML that is schema-invalid | Rejected |
| Malformed Envelope | SOAP parse/protocol fault at the appropriate layer |

Schema validation is not business validation. An orderId with a valid format that does not exist is a domain error; a decimal-valid amount that exceeds a limit is still rejected by business policy.

For schema-invalid payloads, the endpoint test should verify that the service is never called:

```java
verifyNoInteractions(orderQueryService);
```

Test the actual pipeline rather than assuming every interceptor runs in its intended position.

## 10. Testing SOAP Faults and exception mapping

Business tests verify that the service throws the right domain exception; endpoint tests verify that exceptions are translated into SOAP Faults with the right SOAP version, code/subcode, reason, and publicly allowed detail.

| Scenario | Business test | Endpoint test |
| --- | --- | --- |
| Order does not exist | OrderNotFoundException | Fault code/reason per contract |
| Caller lacks permission | Access denied | Safe Fault/HTTP behavior |
| Invalid XML | Outside domain service scope | SOAP parse/validation Fault |
| Missing required Header | Outside domain service if validated by adapter | Client/Sender Fault |
| Dependency timeout | Application error mapping/retry | Fault/HTTP response contract |
| Unexpected programming error | Do not leak stack trace to API | Generic server Fault without internal leaks |

Do not assert internal stack traces or internal details. Clients need stable error codes; internal logs use correlation IDs. HTTP filters or TLS handshakes may reject requests before the SOAP dispatcher, so a SOAP Fault is not always produced.

## 11. Testing interceptors and WS-Security

Endpoint tests can verify that interceptors are registered and test their basic behavior:

- Requests missing a required security action are rejected if policy requires it.
- Invalid XML Signatures or untrusted certificates are rejected.
- Expired timestamps or replays are handled according to policy.
- Required SOAP Body/Headers are actually signed.
- Schema validation runs as configured.
- Rejected requests do not invoke the service and produce no side effects.

Do not merely check for the presence of ds:Signature or any SOAP Fault. For XML Signatures, use fixtures signed with test keys; include a case where **signature math is valid but the Body is unsigned** if policy requires a signed Body. Verify signer trust, actual signed parts, and that the exact DOM node verified is the one consumed by the endpoint to prevent XML Signature Wrapping.

### 11.1. MockWebServiceClient does not replace HTTP/TLS tests

MockWebServiceClient runs through the Spring-WS MessageDispatcher inside a test context; it does not prove servlet URL mappings, Spring Security FilterChain/HTTP 401-403 handling, TLS/mTLS handshakes, proxy header stripping, DNS rebinding, or egress policies. Those boundaries require HTTP/server/network integration tests.

## 12. Combining business tests and endpoint tests

A balanced test suite for GetOrder:

1. **Business unit tests:** tenant policy, object ownership, missing order, status, amount, and edge cases.
2. **Endpoint tests:** request QName, JAXB field mapping, tenant Header, dispatch, service invocation, and response XML.
3. **Fault tests:** exception mapping and SOAP 1.1/1.2 behavior.
4. **Security integration tests:** JWT/WS-Security/mTLS, signed parts, and principal-based authorization.
5. **HTTP contract tests:** traversing the servlet/filter chain, checking URL, media type, status, and SOAP Envelope.
6. **Partner interoperability tests:** fixtures/responses from partner stacks to catch differences in namespaces, encoding, SOAP Action, and WS-*.

Do not turn every business edge case into a SOAP endpoint test; heavy setup slows the suite down and makes failures harder to pinpoint. Conversely, do not rely solely on business tests and assume WSDL/JAXB/endpoint mapping is right.

## 13. Robust XML response comparison

Semantically equivalent SOAP/XML can differ in namespace prefixes, namespace declaration placement, indentation/whitespace, attribute ordering, or XML declaration. Raw string comparison easily causes false negatives.

Use XML-aware matchers or parse the DOM and assert QNames, attributes, text values, and child order per contract. Do not normalize away meaningful differences such as namespace URIs, element order when XSD uses `sequence`, or `nil` vs absent elements.

A response test should verify the SOAP version, payload QName, namespace URI, required elements/attributes, optional/nillable semantics, Fault vs normal response, and Action/RelatesTo Headers if required by contract.

## 14. Fixtures and test isolation

- Use factories/helpers to create valid Order, VerifiedPartner, and JAXB request objects.
- Keep data deterministic, independent of system clock or execution order.
- Reset mocks, databases, and contexts after every test.
- Never use production certificates or private keys; generate dedicated test PKI.
- Do not call real partners in standard unit/endpoint tests.
- Name XML fixture files after the case they represent: valid request, invalid namespace, missing header, invalid signature.

Do not share mutable SOAP messages or JAXB objects across parallel tests. Avoid depending on data created by other tests.

## 15. Common test design mistakes

| Practice | Problem | Improvement |
| --- | --- | --- |
| Testing only the Java service | Misses dispatch/JAXB/Header/interceptors | Add endpoint tests |
| Testing only the endpoint happy path | Misses business edge cases | Unit test the service separately |
| Mocking both endpoint and service | Real logic never executes | Mock only external boundaries |
| Comparing responses as full Envelope strings | Prefix/whitespace noise | Use XML-aware assertions |
| Calling `new Service()` and trusting @PreAuthorize | Proxy does not run | Test method security via Spring context |
| Using MockWebServiceClient to prove TLS | No real handshake happens | Run HTTP/TLS integration tests |
| Asserting only that a Fault occurred | Cannot confirm Fault mapping is right | Assert the SOAP Fault contract |
| Not checking no-interaction on invalid input | Service might still be invoked | Assert no side effects occur |
| Using production keys in fixtures | Leaks private keys | Use dedicated test PKI |
| Testing too much domain logic in endpoint tests | Slow suite, hard to diagnose | Separate business and adapter tests |

## 16. Recommended test matrix

| Group | Success cases | Rejection/error cases |
| --- | --- | --- |
| Business | Allowed tenant, existing order | Wrong tenant, missing order, invalid state |
| Mapping | Valid payload QName/fields | Wrong namespace, missing required field |
| Header | Well-formed RequestedTenant | Missing, duplicate, unknown namespace |
| XSD | Schema-valid Body | Schema-invalid, unknown element |
| Dispatch | Right operation/action | QName/action mismatch |
| SOAP Fault | Success response | Domain/validation/security exception |
| WS-Security | Trusted signer, signed parts | Bad signature, unknown cert, unsigned Body, replay |
| Authorization | Principal has tenant/object rights | Cross-tenant, missing scope |
| HTTP/TLS | Valid URL/hostname/client cert | 401/403, hostname mismatch, mTLS fail |
| Reliability | Correct retry/idempotency | Timeout, duplicate, dependency failure |

You do not need the Cartesian product of all groups. Select independent cases per policy plus targeted cross-layer cases at boundaries where interactions can occur.

## 17. Workflow for writing a new test

1. Identify the question: domain rule, mapping, or transport?
2. Pick the smallest test layer capable of proving the question.
3. Prepare minimal valid fixtures.
4. Mock only dependencies outside the scope under test.
5. Assert outputs, exceptions/Faults, and key side effects.
6. Add symmetric negative cases for security and validation boundaries.
7. If behavior depends on Spring configuration, run through the real context/proxy.
8. If behavior depends on HTTP/TLS, run an integration test over real transport.
9. When a test fails, classify whether the root cause is domain, adapter, dispatcher, security, transport, or partner compatibility.

A good test fails for one clear, readable reason. Avoid asserting implementation details that are not part of the contract.

## 18. Self-check exercises

**Question 1.** A unit test calling OrderQueryService passes. Does that prove @PayloadRoot mapping is correct?

**Answer:** No. Unit tests do not run the Spring-WS dispatcher; you need an endpoint test sending the SOAP payload QName.

**Question 2.** Does a passing MockWebServiceClient endpoint test prove that all business edge cases are correct?

**Answer:** No. It verifies the adapter against fixtures; edge cases belong in business tests.

**Question 3.** Why not send a full SOAP Envelope for every test?

**Answer:** Heavy setup makes tests slow and failures harder to diagnose. Domain logic can be tested directly; reserve SOAP tests for verifying SOAP boundaries.

**Question 4.** Does testing `new Service()` verify @PreAuthorize?

**Answer:** No, if called outside the Spring proxy. You need a Spring context with method security enabled and must call the bean through the proxy.

**Question 5.** Does a passing JAXB unmarshalling test prove endpoint dispatch works?

**Answer:** Not yet. You still need an endpoint test through MockWebServiceClient.

**Question 6.** A payload is schema-valid against XSD, but the order does not exist. Is this a schema or business error?

**Answer:** Business/domain. XSD checks structure and data types.

**Question 7.** Why should an endpoint test call `verifyNoInteractions(service)` on schema-invalid requests?

**Answer:** To prove validation blocks the request before business logic is invoked.

**Question 8.** Can you compare SOAP responses using plain strings?

**Answer:** You can if the format is strictly fixed, but XML-aware assertions are usually more resilient while still checking namespaces and structure.

**Question 9.** Is `noFault()` enough to test the Fault contract?

**Answer:** No. When testing error paths, assert the Fault code/reason/detail and verify no internal details leak.

**Question 10.** Does MockWebServiceClient prove Spring Security HTTP 401 behavior?

**Answer:** Not necessarily; it typically invokes the dispatcher without going through the servlet filter chain. An HTTP integration test is needed.

**Question 11.** Should a SOAP signature test check that the Body was actually signed?

**Answer:** Yes. The mere presence of a signature does not prove the Body/Headers were signed or that the signer is trusted.

**Question 12.** Does a business test using a mock principal prove the JWT decoder verifies issuer and audience properly?

**Answer:** No. It only tests policy against a principal fixture; you need a resource-server integration test.

## Key takeaways

- **Business/service tests** verify business rules, policies, state, and dependencies; they do not test SOAP dispatch, JAXB, or interceptors.
- **Endpoint tests** verify that Spring-WS receives SOAP messages, dispatches, maps, handles Headers, validates, invokes services, and returns responses/Faults; they do not replace full business edge-case testing.
- **MockWebServiceClient** tests the message dispatcher in a test context; it does not prove HTTP filter chains, TLS/mTLS, DNS, or proxies.
- **MockWebServiceServer** tests SOAP client requests/responses; it does not prove the server endpoint or authorization.
- **XSD validation is not business validation**; JAXB mapping is not authorization.
- Method security tests must run through the Spring proxy; directly instantiated objects do not prove @PreAuthorize.
- Assert SOAP/XML by QName, namespace, and structure rather than relying on prefixes/whitespace; test Faults against the contract.
- Add negative tests for Headers, schema, signatures, tenants, and side effects; choose the smallest test layer that proves the behavior.
