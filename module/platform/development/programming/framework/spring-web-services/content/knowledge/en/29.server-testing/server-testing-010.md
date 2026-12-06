# Spring Boot Test Slices and Version-Specific Configuration

A SOAP application built with **Spring Boot and Spring Web Services (Spring-WS)** has many layers to test: endpoint mappings, JAXB, XSD validation, interceptors, SOAP Faults, HTTP security, servlets, TLS, and sometimes JMS brokers. Booting the entire system for every test slows feedback down; shrinking the context too aggressively can omit production configuration.

A **test slice** creates a Spring test context focused on one slice of functionality. Spring Boot supplies slices for certain technologies; Spring-WS supplies message-testing tools such as **MockWebServiceClient**. Those two families serve different purposes. Never assume every project has a dedicated auto-configured SOAP server slice annotation or identical configuration across major versions.

This lesson belongs to the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module. We choose among unit tests, focused contexts, Boot test slices, Spring-WS message tests, and transport-level integration tests. At the same time, it explains how to pin dependencies/versions, profiles, properties, JAXB namespaces, and security configuration so tests accurately reflect the deployed system.

> **Principle:** choose the test based on the boundary you need to prove. Testing a SOAP endpoint, an HTTP Basic filter, and a TLS handshake are three separate tasks. One narrow test slice cannot prove all of them.

## 1. What problem do test slices solve?

| Target | Appropriate scope |
| --- | --- |
| Pure Java business logic | Unit test |
| SOAP payload reaching endpoint | `MockWebServiceClient` with required endpoints/interceptors |
| JAXB/XML serialization | Marshaller and schema tests |
| HTTP filter/security chain | HTTP request test traversing filters |
| Application SOAP wiring | Focused context or `@SpringBootTest` |
| HTTP servlet/path/filters | Random-port integration test |
| TLS/mTLS | HTTPS test server / certificate fixtures |
| JMS selector/redelivery/DLQ | Broker integration test |

Slices reduce bean counts, startup time, and failure blast radius. However, a small context can diverge from production. For instance, a test importing the endpoint while omitting the WS-Security interceptor can pass even when the real server lacks or misconfigures that policy.

## 2. Distinguishing types of test contexts

1. **Boot-provided slices:** built-in annotations for specific technologies, such as `@WebMvcTest`, `@DataJpaTest`, or `@JsonTest` depending on release.
2. **Framework test utilities:** Spring-WS tools like `MockWebServiceClient`, focused on SOAP message processing.
3. **Custom focused contexts:** tests manually selecting beans via `@ContextConfiguration`, `@Import`, `@TestConfiguration`, or `@ImportAutoConfiguration`.

For SOAP servers, verify which test utilities your Spring-WS version provides. `MockWebServiceClient` drives SOAP messages through the message-processing infrastructure, yet **does not start an HTTP servlet container, perform TLS handshakes, or start a JMS broker**.

| Test approach | Can prove | Cannot prove on its own |
| --- | --- | --- |
| Unit test | Class logic | Spring bean wiring |
| Focused context | Wiring of imported beans | Beans left outside the context |
| `MockWebServiceClient` | Endpoint mapping, chain interceptors, payloads/Faults | HTTP/TLS transport |
| Boot slice | Auto-config for supported subsystem | SOAP dispatcher if outside the slice |
| `@SpringBootTest` | Application context and wiring | Network/brokers if not started |
| Random-port integration | HTTP server, paths, filters | Production proxies/certificates if fixtures differ |
| Broker integration | Destinations, selectors, redelivery per provider | Other broker providers |

## 3. Versions determine APIs and auto-configuration

Before writing tests, identify your Spring Boot major/minor version, BOM, Spring Framework, Spring-WS, Spring Security, JAXB API/runtime, XJC, servlet container/API, JMS API/provider, and JDK.

| API group | Common legacy stack | Common modern Jakarta stack |
| --- | --- | --- |
| Servlet | `javax.servlet.*` | `jakarta.servlet.*` |
| JMS | `javax.jms.*` | `jakarta.jms.*` |
| JAXB | `javax.xml.bind.*` | `jakarta.xml.bind.*` |

These are namespace trends, not a complete compatibility matrix. Rely on the Boot BOM's dependency management; never manually override Spring Framework or Security versions just to fix compile errors. Inspect the dependency tree, generated JAXB imports, test annotations, and classes on the classpath.

## 4. @SpringBootTest and focused contexts

`@SpringBootTest` fits when verifying component scanning, Boot auto-configuration, endpoint registration, properties, and multi-bean wiring. Still, tests need real assertions; merely starting the context successfully does not prove SOAP messages are processed properly.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class OrdersContextTest {
    @Autowired
    private OrdersEndpoint ordersEndpoint;

    @Test
    void endpointBeanIsRegistered() {
        assertThat(ordersEndpoint).isNotNull();
    }
}
```

This example checks only bean registration; the endpoint class must exist in the application. It does not test payloads, servlets, security filters, or transport. Focused contexts boot faster yet require importing the right configurations; keep broader wiring tests to catch omitted beans or interceptors.

## 5. MockWebServiceClient for SOAP message processing

The Spring-WS test module provides `MockWebServiceClient` to send messages into the message-processing infrastructure and assert responses. Tests can verify payload roots, mappings, interceptors, response XML, and SOAP Faults.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

class OrdersMessageTest {
    @Autowired
    private ApplicationContext applicationContext;
    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void mapsGetOrderPayload() {
        StringSource request = new StringSource(
            "<ord:GetOrderRequest xmlns:ord='https://example.com/orders/v1'>" +
            "<ord:orderId>42</ord:orderId>" +
            "</ord:GetOrderRequest>");
        StringSource expected = new StringSource(
            "<ord:GetOrderResponse xmlns:ord='https://example.com/orders/v1'>" +
            "<ord:orderId>42</ord:orderId>" +
            "<ord:status>CONFIRMED</ord:status>" +
            "</ord:GetOrderResponse>");

        client.sendRequest(withPayload(request))
              .andExpect(noFault())
              .andExpect(payload(expected));
    }
}
```

This illustrates the API style; verify exact imports and matcher overloads against your Spring-WS version. The context must include the endpoint mapping, endpoint adapter, endpoint, and interceptors under test.

This test verifies that the request QName routes properly, the endpoint builds a response, Faults appear or do not appear, and chain interceptors execute. It does not check HTTP Basic, servlet mappings, TLS/mTLS, public WSDL URLs, or JMS brokers.

## 6. Focused SOAP test contexts

You can assemble a focused configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.ws.config.annotation.EnableWs;

@Configuration
@EnableWs
@Import({
    OrdersEndpoint.class,
    OrdersSoapConfiguration.class,
    OrdersTestDependencies.class
})
class OrdersSoapTestConfiguration {
}
```

These configuration/dependency classes are application components. Verify endpoint beans, mapping namespaces/localParts/actions, endpoint adapters, marshallers, schemas, interceptors, and Fault resolvers. Mock business dependencies when appropriate, while keeping real mappings, marshallers, and interceptors when testing the SOAP contract or security.

## 7. @WebMvcTest is not automatically a SOAP test

`@WebMvcTest` targets Spring MVC controllers and partial MVC infrastructure. It fits REST/MVC controllers living alongside a SOAP servlet, yet you should never assume it initializes Spring-WS `MessageDispatcherServlet` and registers all SOAP endpoints.

When SOAP endpoints run via a dedicated servlet, an MVC slice may omit mappings, adapters, servlet mappings, or interceptors. Use `MockWebServiceClient`/focused SOAP contexts for message processing and HTTP integration tests for servlet behavior.

**Never conclude a SOAP server is tested simply because `@WebMvcTest` passes.**

## 8. Mock business dependencies, keep real contract plumbing

Example providing a service stub:

```java
import org.mockito.Mockito;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class OrdersStubConfiguration {
    @Bean
    @Primary
    OrderQueryService orderQueryService() {
        OrderQueryService stub = Mockito.mock(OrderQueryService.class);
        Mockito.when(stub.findOrder(42L))
               .thenReturn(new OrderView(42L, "CONFIRMED"));
        return stub;
    }
}
```

Import test configurations only in the tests that need them. Never mock `EndpointInterceptor` when proving security validation; never mock the marshaller when checking schemas; never allow `@Primary` stubs to replace real beans in full-application integration tests.

## 9. JAXB and XSD validation

Well-formed XML does not equal an XSD-valid payload. Tests should cover schema/namespace-valid payloads; missing required elements; wrong QNames; wrong `xs:sequence` order; values violating patterns/lengths/ranges; `xsi:nil` on non-nillable elements; absent optional fields; and decimal/date/time/binary mappings.

```java
import java.io.StringWriter;
import javax.xml.transform.stream.StreamResult;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

class OrdersJaxbTest {
    @Test
    void marshalsExpectedNamespace() throws Exception {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.v1");
        marshaller.afterPropertiesSet();

        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(42L);
        StringWriter output = new StringWriter();
        marshaller.marshal(request, new StreamResult(output));

        org.assertj.core.api.Assertions.assertThat(output.toString())
            .contains("https://example.com/orders/v1");
    }
}
```

Adjust packages and classes to match XJC output. In the application, let Spring manage the marshaller bean lifecycle. To test schema validation, configure the schema resource and validation handler per API version and send invalid payloads to confirm rejection. Use XML-aware assertions for QNames; substring checks are only smoke checks.

## 10. Endpoint mapping: PayloadRoot, SOAPAction, and WS-Addressing

| Mechanism | What to check |
| --- | --- |
| `@PayloadRoot` | Namespace URI and `localPart` |
| `@SoapAction` | `SOAPAction` URI, binding, and SOAP version |
| `@Action` | WS-Addressing Action URI |
| Custom mapping | Priority, fallback, supported messages, and route coverage |

Do not test only one route if production accepts multiple routes. A `SOAPAction` alias or legacy mapping might invoke the same business service while bypassing an interceptor or security chain. Test both supported routes and invalid routes.

## 11. EndpointInterceptor and SOAP Faults

Test across the message-processing chain:
- Valid requests traverse interceptors.
- Missing required tokens/headers are blocked.
- Interceptors reject/throw per contract.
- Exception resolvers emit the right Fault code/detail.
- Faults leak no tokens, passwords, or stack traces.
- Endpoint methods never run when security validation fails.
- Outbound interceptors process responses/Faults per policy.

```java
// Pseudocode assertion for the test harness
client.sendRequest(withPayload(invalidSoap))
      .andExpect(expectedSecurityFault());
verify(orderService, never()).cancelOrder(...);
```

Specific matchers depend on SOAP version and test API. Always assert that business side effects did not occur, not just a single interceptor method.

## 12. HTTP Security is a separate test layer

If SOAP endpoints are protected by a Spring Security `SecurityFilterChain`, send HTTP requests through the servlet filter chain. `MockWebServiceClient` does not run HTTP Basic filters.

Test cases:
- Missing `Authorization` → HTTP 401 when policy requires Basic.
- Wrong Basic credentials → 401 and endpoint does not run.
- Valid Basic credentials → request reaches the SOAP dispatcher.
- Authenticated yet lacking authority → 403 / access-denied policy.
- Legacy URL/method not matching chain → rejected.
- Evaluate CSRF if browser/session credentials apply.
- Spoofed pre-auth headers never forge a principal.

**An HTTP 401 response may contain no SOAP Envelope.** Never use SOAP Fault matchers on responses rejected by filters before the parser runs.

## 13. HTTP integration with a random port

When you need to prove the servlet, URL, and filter chain work together, start the server on a random port:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.SpringBootTest.WebEnvironment;

@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
class OrdersHttpIntegrationTest {
    // Send SOAP Envelope to the actual servlet path with an HTTP test client.
}
```

Tests must supply the right `Content-Type` for SOAP 1.1/1.2, `SOAPAction`/WS-A where required, Basic credentials, inspect HTTP status separately from the SOAP response, and verify side effects. Random-port tests exercise the in-process server, not production load balancers, TLS certificates, or reverse proxies.

## 14. @Import, @TestConfiguration, and auto-configuration

| Mechanism | When to use | Caution |
| --- | --- | --- |
| `@Import` | Add specific configurations/components | Can widen the context |
| `@TestConfiguration` | Supply test beans/stubs | Import in the right scope |
| `@ImportAutoConfiguration` | Load specific Boot auto-configs | Classes/conditions vary across versions |
| `@ActiveProfiles` | Select test profile | Do not disable production policies under test |
| `@TestPropertySource` | Override properties | Can mask production misconfigurations |
| `@DynamicPropertySource` | Supply container runtime ports/URIs | Manage lifecycle |

Never import all auto-configurations blindly just to get a test to boot. Identify which bean is missing and why the slice did not create it.

## 15. Profiles, properties, and conditional beans

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@ActiveProfiles("test")
@TestPropertySource(properties = {
    "orders.contract.validation-enabled=true",
    "spring.webservices.path=/ws"
})
class OrdersConfigurationTest {
}
```

Property names are illustrative; substitute your project's real keys. Test profiles must never silently disable schema validation or security interceptors. Use test credential/certificate fixtures, never production secrets. Test default configs when you need to ensure the app fails fast if a mandatory property is missing.

Conditional beans depend on classpath, properties, or other beans; focused contexts can evaluate conditions differently from production. Inspect the condition evaluation report when auto-configuration fails to create a bean. `ApplicationContextRunner` is helpful when developing custom Boot auto-configurations, using APIs matching your version.

## 16. Spring Security versions and authentication tests

Spring Security DSLs, matchers, and test support evolve across generations. Use the BOM-aligned version and test behavior through real requests.

- `@WithMockUser` populates a test principal for authorization checks; **it does not prove the HTTP Basic verifier**.
- HTTP Basic integration tests send `Authorization` credentials and verify the real filter/provider.
- Method security must be enabled and invoked through the right proxy.
- `SecurityContext` must not leak across requests.
- SOAP usernames should only map to principals after WSS4J verification if bridged.
- Faults must leak no credentials or secrets.

Verify servlet namespaces and `spring-security-test` match your major version.

## 17. WSDL publishing and schema imports

Test WSDL separately from SOAP messages:
- HTTP GET at the right URL after servlet mapping.
- Root namespace and XML encoding.
- Service/port/binding/operation/`SOAPAction`.
- Resolution of XSD imports/includes and policy references.
- Relative URIs working behind context paths and proxies.
- `soap:address` does not point to localhost or internal hosts.
- Snapshot/checksum matches the published contract artifact.
- Catalog/offline resolution in codegen.

`MockWebServiceClient` does not prove public WSDL URLs work. Use an HTTP GET integration test.

## 18. XML security and parser hardening

The parser runs before the endpoint. Verify:
- DTDs/external entities are blocked per policy.
- Entity expansion cannot cause resource exhaustion.
- Payload size/depth limits are enforced.
- `xsi:schemaLocation` does not cause the server to fetch arbitrary schemas.
- Malformed namespaces/schemas are rejected.
- Attachment/MTOM size limits are enforced if enabled.

The test harness must use the exact production message factory and parser configuration. Testing an isolated parser with different settings does not prove the runtime servlet is safe.

## 19. WS-Security and certificate tests

Use SOAP fixtures generated by libraries and test certificates rather than manually concatenating XML strings. Verify `UsernameToken` `PasswordText`/`Digest`, `Nonce`/`Created`/`Timestamp`, replay protection, certificate chain/key usage/trust, XML Signatures over the right SOAP parts, signature wrapping defenses, encryption/decryption if enabled, Faults on bad tokens/signatures, zero endpoint execution on failure, and secret-free logs.

`MockWebServiceClient` can test message-security interceptors when present in the context, yet performs no TLS handshakes. TLS trust, hostname verification, and mTLS require separate HTTPS integration tests.

## 20. JMS transport tests

For SOAP-over-JMS, mock contexts can test correlation logic but do not prove broker semantics. Broker integration tests verify request destinations, `JMSReplyTo`, correlation patterns A/B, temporary destination lifecycles, selectors, redelivery/ack/transactions, TTL/DLQ, broker authentication/ACLs, failover/reconnect, and concurrent requests.

When using Testcontainers or a test broker instance, pin the provider/image version. Confirm the JMS namespace (`javax.jms` vs `jakarta.jms`) aligns across the application and adapters.

## 21. Test selection matrix by goal

| Goal | Primary test | Complement |
| --- | --- | --- |
| Business logic | Unit test | Persistence integration |
| JAXB/XSD | Marshaller/schema tests | Legacy-client fixtures |
| SOAP payload routing | `MockWebServiceClient` | HTTP servlet test |
| SOAP Faults | Message test | SOAP 1.1/1.2 wire test |
| Endpoint interceptors | Message test with real chain | Wiring test |
| HTTP Basic | HTTP/security filter test | Random-port if separate servlet |
| TLS/mTLS | HTTPS integration | Certificate rotation / negative chain |
| WSDL endpoint | HTTP GET integration | Proxy/environment snapshot |
| JMS correlation | Unit/message test | Broker integration |
| App wiring | `@SpringBootTest` | External infrastructure |
| Cross-stack | Consumer/provider integration | Java/.NET fixtures |

## 22. Matrix of 40 server testing cases

| Code | Scenario | Outcome to verify |
| --- | --- | --- |
| S01 | Unit service valid input | Right domain result |
| S02 | Business validation | Structured domain error |
| S03 | Focused context importing endpoint | Endpoint bean created |
| S04 | Context missing endpoint mapping | Test fails clearly |
| S05 | `MockWebServiceClient` valid QName | Endpoint selected |
| S06 | Wrong payload namespace | Not misrouted |
| S07 | XSD-valid request | Unmarshalled/processed successfully |
| S08 | Missing required element | Validation rejects |
| S09 | Wrong sequence order | Schema rejects |
| S10 | `xsi:nil` on non-nillable element | Rejected |
| S11 | JAXB marshal namespace | Right QName |
| S12 | JAXB restriction violated | Validator reports error |
| S13 | Valid `SOAPAction` | Routes properly |
| S14 | Wrong `SOAPAction` | Not misrouted |
| S15 | Valid WS-Addressing `Action` | Routes properly when enabled |
| S16 | Unknown `Action` | Fault/routing failure per policy |
| S17 | Registered endpoint interceptor | Interceptor executes |
| S18 | Interceptor rejects request | Business method never called |
| S19 | SOAP exception | Right Fault code/detail |
| S20 | Fault serialization | Leaks no stack traces or secrets |
| S21 | Basic missing credentials | HTTP 401 before SOAP |
| S22 | Basic wrong credentials | 401, zero side effects |
| S23 | Basic valid credentials | SOAP dispatcher receives request |
| S24 | Missing authority | 403 / access denied |
| S25 | Legacy servlet path | Cannot bypass security |
| S26 | Two separate requests | `SecurityContext` never leaks |
| S27 | GET public WSDL URL | Valid WSDL XML |
| S28 | Wrong XSD import location | Caught by HTTP contract test |
| S29 | `soap:address` points to internal host | Caught by release check |
| S30 | Valid WS-Security token | Message validation passes |
| S31 | Invalid `UsernameToken`/signature | Rejected before business logic |
| S32 | XML external entity | Blocked by parser |
| S33 | Oversized payload | Size limit enforced |
| S34 | Untrusted TLS server cert | Handshake fails |
| S35 | Certificate hostname mismatch | Client aborts |
| S36 | Missing/wrong mTLS cert | Rejected by TLS peer policy |
| S37 | Valid JMS correlation | Request/reply matched |
| S38 | JMS redelivery after rollback | Idempotency/recovery accurate |
| S39 | Boot dependency/namespace mismatch | Build/test fails clearly |
| S40 | Full context test profile | Wiring and properties accurate |

## 23. Common anti-patterns

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Using `@SpringBootTest` for every test | Slow, heavy infrastructure coupling | Unit/focused/message tests |
| Using only `MockWebServiceClient` | Skips HTTP filters, TLS, and WSDL servlet | Add transport tests |
| Context missing interceptors | False passes; production differs | Import chain and run wiring tests |
| Mocking all of Spring-WS | Contract plumbing untested | Keep real mappings, marshallers, and interceptors |
| Test profile disables validation | Masks production failures | Keep policies enabled under test |
| Copying annotations from another Boot version | API/auto-config mismatch | Pin BOM and check dependencies |
| Using `@WithMockUser` to prove Basic auth | Credential verifier never runs | HTTP Basic integration test |
| Parsing Faults with substrings | Brittle to namespaces/versions | XML-aware assertions |
| Testing parser with different config | Misses runtime parser flaws | Test production message factory |
| Mocking JMS to prove broker behavior | Misses selectors, redelivery, and ACLs | Broker integration tests |
| Trust-all TLS tests | Chain and hostname unchecked | Policy-compliant PKI fixtures |

## 24. Diagnosing test slice failures

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Endpoint bean missing | Context did not scan/import | `@ContextConfiguration`/`@Import` |
| `MockWebServiceClient` fails to route | Missing mapping/adapter or wrong QName | Namespace/`localPart` |
| SOAP test passes, production returns HTTP 401 | Message test bypassed filters | HTTP integration |
| Basic passes yet SOAP never arrives | Wrong servlet mapping/matcher | Effective URL/filter order |
| `@WebMvcTest` cannot find SOAP endpoint | MVC slice is outside Spring-WS | SOAP message test |
| Boot condition does not create bean | Classpath/property/bean condition | Condition report / BOM |
| JAXB `javax`/`jakarta` error | Mismatched dependency namespaces | Generated imports/runtime |
| Passes locally, fails in CI | Different JDK, plugin, or properties | Pin toolchain |
| Fault differs from expected | Resolver / SOAP version | Fault code/namespace |
| Interceptor never executes | Not registered in chain | Actual context |
| HTTP passes, TLS fails | Trust/SAN/cert config | Certificate chain |
| Mock JMS passes, broker fails | Provider semantics | ACL/selector/transaction |

Investigation workflow:
1. Confirm Boot, Framework, Spring-WS, and JDK versions.
2. Inspect the dependency tree: JAXB, servlet, JMS, security.
3. Identify whether the test uses a slice, focused context, or full context.
4. Check bean definitions and auto-configuration conditions.
5. Verify endpoint mappings, interceptors, and marshallers.
6. Separate SOAP message errors from HTTP/TLS/JMS transport errors.
7. Check whether the test profile disabled any policies.
8. Run with the exact BOM and toolchain used by CI/deployment.
9. Add a test at the exact failure boundary.
10. Keep regression assertions for side effects and failure layers.

## 25. Exercise: multi-layered SOAP server testing

**Context:** An Orders service uses Spring Boot, Spring-WS, JAXB, and Spring Security. `CancelOrder` has a WSS4J interceptor, HTTP Basic in `SecurityFilterChain`, XSD validation, and a database service. The team has only one slow `@SpringBootTest` plus a mock calling payloads directly; a recent bug showed Basic auth was bypassed via a legacy servlet path.

**Requirement:** design a layered testing strategy.

**Solution approach:**
1. Unit test the business service for authorization/idempotency with fake fixtures.
2. JAXB/XSD tests for QNames, sequences, and required/optional/nillable fields.
3. `MockWebServiceClient` tests for routing, SOAP Faults, and the real WSS4J interceptor.
4. Focused/full-context wiring tests for endpoints, marshallers, mappings, and chains.
5. HTTP integration tests over real servlet paths for missing/wrong/valid Basic auth, legacy paths, and filter ordering.
6. Assert the business method never runs when authentication or security fails.
7. Separate TLS/mTLS tests if the endpoint requires client certificates.
8. Real broker tests if JMS transport is used; never rely on mocks to claim selector/redelivery correctness.
9. Retain targeted `@SpringBootTest` checks for complete configuration.
10. Pin Boot/Spring-WS/JAXB/JMS namespaces and JDK in CI.

**Acceptance criteria:** message tests run fast; Basic auth cannot bypass legacy paths; invalid tokens produce zero side effects; full-context tests prove production wiring and configuration.

## 26. Checklist for choosing Spring Boot/Spring-WS test slices

1. Identify the behavior you need to prove before picking an annotation.
2. Use unit tests for Spring-independent logic.
3. Use `MockWebServiceClient` for SOAP messages, mappings, interceptors, and Faults.
4. Never treat the mock message client as an HTTP/TLS test.
5. Use only Boot slices supported by your current dependency/version line.
6. Never assume `@WebMvcTest` auto-configures the SOAP dispatcher.
7. Use focused contexts and import the proper SOAP configuration.
8. Keep wiring/full-context tests for critical auto-configurations.
9. Test the HTTP `SecurityFilterChain` with requests traversing real servlet filters.
10. Distinguish mock principal tests from HTTP Basic credential verification.
11. Test public WSDL URLs over HTTP.
12. Test JAXB/XSD against the published contract version.
13. Keep real WSS4J interceptors when testing security behavior.
14. Test parser hardening using the production message factory.
15. Test TLS/mTLS and JMS/brokers at their respective integration layers.
16. Pin Boot BOM, Spring-WS, JDK, JAXB/XJC, and JMS namespaces.
17. Never arbitrarily override framework versions just to make tests compile.
18. Ensure profiles and properties do not accidentally disable validation or security.
19. Use fixture secrets/certificates, never production credentials.
20. Assert zero side effects when auth, schema, or interceptors fail.
21. Include legacy routes and mapping aliases.
22. Use XML-aware assertions for QNames, Faults, and payloads.
23. Inspect condition evaluation reports when auto-configuration omits beans.
24. Use real broker tests for provider-specific semantics.
25. Organize the test matrix by risk instead of booting the whole app for every test.

**Conclusion:** Test slices keep Spring Boot tests fast and focused, provided you select them around the boundary you need to verify. In Spring-WS, `MockWebServiceClient` fits SOAP message processing; Boot slices test only the subsystems they were designed to support; HTTP Basic, TLS/mTLS, WSDL publishing, and JMS brokers must be verified at their respective transport layers. Always pin Spring Boot/Spring-WS/JAXB/JMS versions, load the right configurations, and keep integration tests proving near-production wiring. A multi-layered strategy catches contract bugs, security gaps, servlet routing errors, and version-specific configuration drift.
