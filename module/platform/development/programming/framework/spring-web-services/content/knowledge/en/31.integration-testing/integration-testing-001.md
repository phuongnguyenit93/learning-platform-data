# Starting the Server and Client with a Real HTTP Transport

> **Chapter:** Integration Testing  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing in enterprise integration.

## 1. Why Test with a Real HTTP Transport?

Endpoint unit tests and `MockWebServiceServer` are very useful, but they do not prove that the entire SOAP application works over HTTP. An endpoint might pass when called directly while the server has not properly registered `MessageDispatcherServlet`; a mocked client might marshal payloads correctly while the HTTP message sender sends the wrong `Content-Type`; the WSDL might exist on the classpath while the published URL is unreachable.

Integration tests with a real HTTP transport start the Spring application context, create the SOAP servlet, and send requests over an HTTP socket to the running server. As a result, the tests cover:

- Server startup, servlet mapping, and endpoint discovery.
- WSDL/XSD publication and accessible URLs.
- HTTP request/response, SOAP version, `Content-Type`, and `SOAPAction`.
- `MessageFactory`, JAXB marshalling/unmarshalling, and interceptors.
- Request validation, response serialization, and SOAP Fault mapping.
- Error handling and business side effects when requests are invalid.

After this lesson, you will be able to start a Spring-WS server on a random port, create a `WebServiceTemplate` using a real HTTP sender, inspect WSDL and SOAP messages over HTTP, test Fault/validation/transport errors, and distinguish mock tests from end-to-end integration tests.

**Principle:** A test is only an HTTP integration test when the request goes through a real HTTP stack to a server started for the test. Calling endpoint methods directly or using `MockWebServiceServer` does not meet this goal.

## 2. End-to-End Testing Architecture

~~~mermaid
flowchart LR
    T["JUnit integration test"] --> C["WebServiceTemplate"]
    C --> H["HTTP message sender"]
    H --> S["Embedded servlet container: random port"]
    S --> M["MessageDispatcherServlet"]
    M --> I["Endpoint interceptors"]
    I --> E["@Endpoint"]
    E --> B["Business service"]
    B --> E
    E --> M
    M --> S
    S --> H
    H --> C
    C --> T
~~~

This is a real server within the same test JVM/process, not a production server or remote vendor. The client opens a TCP loopback connection to the port assigned by the container. The test covers the application's servlet/filter/HTTP/message sender behavior, though it may not include a reverse proxy, gateway, production TLS termination, or network policies.

| Component | Tested? |
|---|---|
| Spring application context and bean wiring | Yes |
| Embedded servlet container and HTTP socket | Yes |
| `MessageDispatcherServlet` mapping | Yes |
| Endpoint mapping/interceptors | Yes |
| Client's real HTTP message sender | Yes |
| SOAP parsing and marshalling | Yes |
| HTTP headers/status/content type | Yes |
| External proxy/load balancer | No, unless included in the test environment |
| Production TLS/mTLS topology | Not automatically |
| Independent vendor SOAP implementation | No, requires separate cross-vendor testing |

## 3. Contract-First Server Structure

A contract-first Spring-WS server typically consists of XSD, WSDL, `MessageDispatcherServlet`, endpoint mappings, JAXB/OXM binding, interceptors, and business services.

~~~text
src/main/resources/
  xsd/
    orders.xsd

src/main/java/
  config/
    SoapWebServiceConfiguration.java
  endpoint/
    OrdersEndpoint.java
  service/
    OrderService.java
~~~

Integration tests should use the exact same schema/WSDL that the server publishes. Do not create a separate schema just for tests, because the tests would no longer prove that the production contract is packaged properly.

## 4. Configuring MessageDispatcherServlet and WSDL

### 4.1. Registering the Servlet

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.transport.http.MessageDispatcherServlet;
import org.springframework.ws.wsdl.wsdl11.DefaultWsdl11Definition;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
@EnableWs
public class SoapWebServiceConfiguration {

    @Bean
    ServletRegistrationBean<MessageDispatcherServlet>
    messageDispatcherServlet(ApplicationContext context) {
        MessageDispatcherServlet servlet =
                new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }

    @Bean
    XsdSchema ordersSchema() throws Exception {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders.xsd"));
    }

    @Bean(name = "orders")
    DefaultWsdl11Definition ordersWsdl(XsdSchema ordersSchema) {
        DefaultWsdl11Definition definition =
                new DefaultWsdl11Definition();
        definition.setPortTypeName("OrdersPort");
        definition.setLocationUri("/ws");
        definition.setTargetNamespace("urn:example:orders:v1");
        definition.setSchema(ordersSchema);
        return definition;
    }
}
~~~

This is a common illustrative configuration; method signatures and servlet registration must match the project's Spring Boot/Spring-WS version. The WSDL may be published at a path such as `/ws/orders.wsdl`; verify the actual URL generated by the application.

### 4.2. Why Fetch the WSDL over HTTP?

Reading the XSD from the classpath only proves that the file exists in the artifact. Performing an HTTP GET on the WSDL via the server URL tests servlet mapping, WSDL transformation, `soap:address`, imports/includes, and HTTP publication.

Do not hardcode port `8080`. That port might be in use by another process or cause parallel tests to conflict.

## 5. Endpoint and Business Service

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderService service;

    public OrdersEndpoint(OrderService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return service.getOrder(request.getOrderId());
    }
}
~~~

DTOs are JAXB-generated/application classes. Use the real Spring-managed endpoint and business service to test wiring, endpoint mapping, and marshalling. The database can be a test database or a fake repository depending on the goal.

For write operations, assert that success creates exactly one record/event; an XSD-invalid payload writes no record; a security-invalid request does not invoke the protected service; and a business-invalid request does not write a success state. HTTP 500 does not prove that the transaction rolled back.

## 6. WebServiceTemplate Using a Real HTTP Transport

Client adapter:

~~~java
public class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponse getOrder(String endpoint, String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);
        return (GetOrderResponse)
                template.marshalSendAndReceive(endpoint, request);
    }
}
~~~

JAXB configuration:

~~~java
@Bean
Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.schema");
    return marshaller;
}
~~~

Creating the template in a test:

~~~java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("com.example.orders.schema");
marshaller.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate(marshaller);
template.setDefaultUri(endpointUrl);
~~~

Use the application/Spring-WS version's real HTTP message sender; do not replace it with a mock and do not bind `MockWebServiceServer`. If connect/read timeouts or connection pooling are needed, configure the sender according to the dependency version and keep that configuration in integration tests.

To test the production adapter, inject the exact `WebServiceTemplate` bean that the adapter uses. Avoid creating a separate test template and concluding that the production client is configured the same way.

## 7. Spring Boot Test with Random Port

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class SoapHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void publishesWsdlOverHttp() {
        String wsdlUrl =
                "http://localhost:" + port + "/ws/orders.wsdl";

        String body = RestClient.create()
                .get()
                .uri(wsdlUrl)
                .retrieve()
                .body(String.class);

        assertNotNull(body);
        assertTrue(body.contains("urn:example:orders:v1"));
        assertTrue(body.contains("OrdersPort"));
    }
}
~~~

Choose the right `LocalServerPort` package for your Spring Boot version; different versions may use different annotation packages. This example tests WSDL HTTP publication and does not replace contract parser tests that resolve all imports/includes.

`RANDOM_PORT` avoids port conflicts and lets the test obtain the runtime URL. Spring TestContext may cache the application context; do not assume every test method always starts a new server.

## 8. Calling the Running SOAP Endpoint

A helper can create a `WebServiceTemplate` using the real HTTP endpoint:

~~~java
private WebServiceTemplate createHttpSoapTemplate()
        throws Exception {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.schema");
    marshaller.afterPropertiesSet();

    WebServiceTemplate template =
            new WebServiceTemplate(marshaller);
    template.setDefaultUri(
            "http://localhost:" + port + "/ws");
    return template;
}
~~~

Testing request/response:

~~~java
@Test
void callsRunningSoapEndpointOverHttp() throws Exception {
    WebServiceTemplate template = createHttpSoapTemplate();

    GetOrderRequest request = new GetOrderRequest();
    request.setOrderId("ORD-1001");

    GetOrderResponse response =
            (GetOrderResponse)
            template.marshalSendAndReceive(request);

    assertEquals("ORD-1001", response.getOrderId());
    assertEquals("PAID", response.getStatus());
}
~~~

This is a simplified example. In a real project, use the production adapter with the endpoint URI overridden via a test property/constructor to test the callbacks, interceptors, marshaller, and error mapping actually deployed.

## 9. Inspecting HTTP and SOAP Wire Behavior

Capture or observe requests at the test server to assert HTTP method `POST`, the path matching the servlet mapping, `Content-Type` matching the SOAP version, charset, `SOAPAction`/action parameter, Envelope namespace, Header/Body QNames, HTTP status, and response `Content-Type`.

If using a test-only servlet filter/interceptor to record headers, store only safe metadata. Redact credentials, WS-Security tokens, signature values, PII, and sensitive payloads.

SOAP 1.1 and SOAP 1.2 have different Envelope namespaces, HTTP media types, action conventions, and Fault models. If both are supported, have separate test profiles. Do not simply change the `Content-Type` of a SOAP 1.1 request to pretend it is SOAP 1.2.

`SOAPAction` is routing/binding metadata, not authentication or authorization.

## 10. Request Validation and Invalid Payloads

Use raw fixtures over HTTP to check:
- Payload valid against the XSD.
- Missing required element.
- Wrong sequence.
- Invalid datatype.
- Violated facets/range.
- Exceeding `maxOccurs`.
- Wrong QName/namespace.
- `nil` when not `nillable`.
- Unknown element when the schema does not allow extensions.

Important assertion: an XSD-invalid payload is rejected before the business service creates side effects. Check both the Fault/status according to the contract and verify raw XML is not echoed back.

~~~java
@Test
void rejectsPayloadThatViolatesSchema() {
    // Send raw SOAP XML via HTTP client.
    // Assert rejection/Fault and business invocation count = 0.
}
~~~

This is a skeleton. When using JAXB, invalid objects may be prevented by the marshaller before the request reaches the server; to test the server-side validator, send raw SOAP XML using an HTTP client.

## 11. SOAP Faults over Real HTTP

Check both the SOAP Body Fault structure and HTTP status/headers. Create tests for modeled business faults, sender/client faults, receiver/server faults, security faults, validation faults, and response serialization failures.

Do not hardcode every Fault to HTTP 500 if the SOAP binding/framework configuration has different behavior; however, ensure no fake success body is returned. Assert that the client receives the expected exception/domain error and that Fault details do not leak stack traces or secrets.

## 12. Raw HTTP Client for Exact Payloads

For malformed XML or XSD-invalid requests, `java.net.http.HttpClient` helps send exact bytes:

~~~java
HttpClient httpClient = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("http://localhost:" + port + "/ws"))
    .header("Content-Type", "text/xml; charset=UTF-8")
    .header("SOAPAction", "\"urn:example:orders:v1/SubmitOrder\"")
    .POST(HttpRequest.BodyPublishers.ofString(rawSoapXml))
    .build();

HttpResponse<String> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofString());
~~~

Import `java.net.http` and `java.net`. `Content-Type`/`SOAPAction` must match the SOAP version/binding. A raw client is suitable for malformed XML, wrong Envelope namespaces, or XSD-invalid payloads; `WebServiceTemplate` is suitable for the client's JAXB workflow.

## 13. Timeouts, Connection Errors, and Retries

HTTP integration tests can verify connection refused, wrong endpoint path, SOAP Faults, slow responses, timeouts, and connection closes. Set finite timeouts on the sender, use a test endpoint with a controlled delay, and bound test duration.

Do not use arbitrary sleeps or rely on CI speed. The retry policy must distinguish transient transport errors from non-retryable business Faults. For operations with side effects, a timeout does not prove the server did not commit; use an idempotency key and reconciliation to prevent duplicates.

`MockWebServiceServer` is suitable for fast retry logic tests; HTTP integration tests verify the real transport. Do not trigger retries against a remote production endpoint in tests.

## 14. TLS and mTLS

Basic HTTP loopback typically uses plain HTTP. If production uses HTTPS:
- Start the HTTPS test server with a test certificate.
- The client truststore contains only the necessary CA/test server certificate.
- Verify hostname/SAN.
- For mTLS, the server requires a client certificate.
- Test valid certificate, missing certificate, and wrong CA.
- Verify certificate-to-principal mapping if using Spring Security X.509.
- Do not use trust-all or disable hostname verification just to make tests pass.

TLS tests use a random HTTPS port and test keys. Do not use production private keys. The TLS handshake only verifies transport identity; WS-Security signatures still require separate tests if required by policy.

## 15. WS-Security and Interceptors

If the endpoint requires WS-Security, use a real WSS4J client interceptor to sign/encrypt requests per policy; the server runs real inbound validation. Test trusted signer, invalid signature, missing required header, expired Timestamp, and Body not properly signed. Assert that invalid requests do not invoke the business method.

Test response signing/encryption if required by the contract. Use separate test keystores/truststores. Do not mock WSS4J success and conclude cryptographic interoperability; when needed, verify with an independent implementation/tool. Redact the SOAP Security Header from logs.

## 16. Test Data, Database, and Lifecycle

Use H2/Testcontainers or repository doubles depending on the goal. If you need to test transactions/locking/database dialect, choose a DB closer to production.

Each test should seed deterministic data, call SOAP over HTTP, assert the response and database state, and then clean up or use unique IDs/database reset.

Note that a test transaction on the JUnit thread does not necessarily roll back writes executed by an HTTP request on a different server thread. Do not assume `@Transactional` on a test covers the server request. Use explicit cleanup, unique IDs, or a database reset strategy.

## 17. Avoiding Flaky Tests and Resource Leaks

- Use a random port.
- Do not share mutable test data between tests running in parallel.
- Set finite connect/read timeouts.
- Let the embedded server close according to the Spring context lifecycle.
- Close HTTP clients/connection pools when required by the API.
- Rely on the application test lifecycle to wait for readiness; do not use sleep.
- Do not call remote production endpoints.
- Do not depend on test order.
- Use unique IDs and clean up the database.
- Collect redacted logs/captures.

Only use `@DirtiesContext` when truly necessary because it increases startup cost. Reusing the Spring TestContext can be fast if state is properly isolated.

## 18. Integration Testing Matrix

| Scenario | Transport | Expected Outcome |
|---|---|---|
| GET WSDL | HTTP GET | 200, WSDL accessible |
| SOAP valid request | HTTP POST | Correct response |
| Wrong path | HTTP | Routing rejection |
| Wrong Content-Type | HTTP | Protocol-level rejection |
| Invalid Envelope | HTTP | SOAP protocol rejection |
| XSD-invalid payload | HTTP SOAP | Rejected before side effects |
| Business-invalid request | HTTP SOAP | Modeled business Fault |
| Unknown operation/QName | HTTP SOAP | Dispatch rejection |
| Response serialization fail | HTTP SOAP | Fault/error, no fake success |
| SOAP 1.2 request | HTTP | Passes if endpoint supports it |
| WS-Security invalid | HTTP SOAP | Security rejection |
| Client certificate absent | HTTPS mTLS | Denial per TLS config |
| Timeout/connection close | HTTP | Proper client error/retry |

## 19. Process for Building Reliable Integration Tests

1. Select the contract/WSDL version and endpoint.
2. Start the Spring Boot server on a random port.
3. Fetch the WSDL/XSD over HTTP.
4. Create an HTTP-backed `WebServiceTemplate` and matching marshaller.
5. Invoke the operation using the production adapter.
6. Capture request/response when needed.
7. Assert the SOAP response/Fault and business state.
8. Send negative fixtures via a raw HTTP client.
9. Run separate TLS/WS-Security profiles if required in production.
10. Clean up database/test resources and save redacted diagnostics.

Each test proves a specific risk. Do not change the SOAP version, schema, authentication, and database state all at once in one large test because it makes isolating failures difficult.

## 20. Case Study: Mock Client Passes but HTTP Endpoint Fails

### 20.1. Symptoms

The client's `MockWebServiceServer` test passes; DTOs marshal to the expected XML and fake responses unmarshal successfully. When calling the real server, the client receives HTTP 404 or 415.

### 20.2. Possible Causes

- `MessageDispatcherServlet` is not registered or is mapped incorrectly.
- The client uses a different URI than the server mapping.
- WSDL `soap:address` is wrong after deployment.
- `Content-Type` does not match SOAP 1.1/1.2.
- `SOAPAction` or Body QName is wrong.
- The endpoint bean exists, but mapping/config is not active.
- The client calls the wrong port.
- Production reverse proxy/context path differs from local.

### 20.3. Investigation

~~~mermaid
flowchart TD
 A["Mock client passes, HTTP call fails"] --> B["GET WSDL from random port"]
 B --> C{"WSDL accessible?"}
 C -->|No| D["Check servlet mapping/context"]
 C -->|Yes| E["Check address and binding"]
 E --> F["Capture HTTP request"]
 F --> G["Check path/content-type/action"]
 G --> H["Check Envelope and Body QName"]
 H --> I["Check endpoint mapping/interceptor"]
 I --> J["Assert business call and server logs"]
~~~

### 20.4. Closure Criteria

WSDL loads over HTTP and imports resolve; the client calls the right random port/path; content type, action, namespace, and payload match; the server dispatches to the right endpoint; response/Fault is parseable; business side effects occur the expected number of times; the regression test runs in CI.

## 21. Practice Exercises

**Exercise 1 — Mock passes:** Does a passing `MockWebServiceServer` test prove the servlet mapping is correct?

**Answer:** No. You need to start the HTTP server and call it over a real port.

**Exercise 2 — Fixed port:** Why use `RANDOM_PORT`?

**Answer:** To avoid conflicts and allow parallel tests; URLs must obtain the port at runtime.

**Exercise 3 — Classpath WSDL:** Does reading the WSDL from the classpath prove consumers can download it?

**Answer:** No. Performing an HTTP GET on the WSDL tests servlet/publication/address.

**Exercise 4 — Invalid DTO:** JAXB prevents invalid objects before sending. Has server-side validation been tested?

**Answer:** Not yet. Send raw SOAP XML over HTTP.

**Exercise 5 — HTTP 415:** What is a common cause?

**Answer:** `Content-Type`/SOAP version mismatch; inspect the request capture and WSDL binding.

**Exercise 6 — Test transaction:** Why might a `@Transactional` JUnit test not roll back server writes?

**Answer:** The HTTP request may run on a different server thread/transaction; use cleanup/unique IDs/DB reset.

**Exercise 7 — Timeout:** Does a client timeout mean the server did not process the request?

**Answer:** No. The server may have committed before the response was lost; idempotency/reconciliation is needed.

**Exercise 8 — TLS:** Does a successful plain HTTP test prove production mTLS works?

**Answer:** No, if the test uses plain HTTP; you need an HTTPS server/client with test certificates.

**Exercise 9 — WS-Security:** Does passing TLS replace SOAP signature verification?

**Answer:** No; those are two different layers.

**Exercise 10 — Side effects:** An XSD-invalid request returns a Fault. What is the key assertion?

**Answer:** The business method was not called and database/event side effects are zero.

## 22. Acceptance Checklist

### Server and Publication
- [ ] Spring context starts the SOAP servlet.
- [ ] `MessageDispatcherServlet` mapping is correct.
- [ ] Endpoint beans/mappings are discovered.
- [ ] WSDL/XSD is downloadable over the HTTP runtime port.
- [ ] WSDL service address has the right port/context path.
- [ ] Imports/includes resolve from the consumer boundary.

### Real HTTP Client
- [ ] `WebServiceTemplate` uses a real HTTP sender, not bound to `MockWebServiceServer`.
- [ ] Production adapter uses the tested template/config.
- [ ] URL comes from the random port, not hardcoded.
- [ ] `Content-Type`, SOAP version, `SOAPAction`, and path are correct.
- [ ] Request/response QName, namespace, and validation are correct.
- [ ] Connect/read timeouts are finite.

### Responses and Side Effects
- [ ] Happy path response matches the contract.
- [ ] SOAP Fault/business faults are handled properly.
- [ ] XSD-invalid requests are rejected before side effects.
- [ ] Business-invalid cases are classified separately.
- [ ] Database/event state reflects the exact expected count.
- [ ] Timeout/retry has idempotency and duplicate protection.

### Security and Operations
- [ ] TLS/mTLS is tested separately if required by production.
- [ ] WS-Security signing/encryption is tested with real configuration.
- [ ] Invalid security messages do not invoke protected business methods.
- [ ] XML parser hardening/XXE and size limits are tested.
- [ ] No logging of credentials, tokens, private keys, or raw PII.
- [ ] Test data, server lifecycle, and DB cleanup are isolated.
- [ ] HTTP integration tests run in CI with redacted captures.

**Remember:** A Spring Web Services HTTP integration test must start the server within the test lifecycle and call it over an HTTP socket using a real `WebServiceTemplate`/message sender. Verify WSDL publication, servlet mapping, SOAP version, `Content-Type`, `SOAPAction`, QName, validation, Faults, and business side effects. `MockWebServiceServer` remains useful at the client unit test layer, but it does not replace proving that the server and client communicate over the transport. TLS/mTLS, WS-Security, proxies, and cross-vendor interoperability must be tested with their corresponding configurations, using test credentials and reproducible evidence.
