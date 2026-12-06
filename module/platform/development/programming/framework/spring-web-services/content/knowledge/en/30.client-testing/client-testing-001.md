
# MockWebServiceServer and Binding to the WebServiceTemplate Under Test

> **Chapter:** Client Testing  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing in enterprise integration.

## 1. Why Do We Need MockWebServiceServer?

A SOAP client can send the wrong QName, namespace, XML element order, SOAPAction, or headers; the client can also mishandle responses, SOAP Faults, and transport errors. Testing a business service that calls a fake interface does not prove that `WebServiceTemplate` produced the right SOAP message.

Spring-WS provides `MockWebServiceServer` to test `WebServiceTemplate` requests and responses without calling a real SOAP server. The mock server receives the message sent by the client, checks expectations, and returns a response defined by the test.

The key point: **MockWebServiceServer must be bound to the exact WebServiceTemplate that production client code uses**. If the test creates a mock for a different template than the one injected into the client, the test can pass while real requests do not go through the mock.

After this lesson, you will be able to:
1. Distinguish between `createServer` and `bindTo`.
2. Bind the mock server to the right template.
3. Declare request expectations and verify QName, payload, SOAPAction, and headers.
4. Create XML responses, SOAP Envelopes, and SOAP Faults.
5. Verify JAXB marshalling and unmarshalling.
6. Control invocation counts, expectation order, and mismatch errors.
7. Isolate the mock between tests.
8. Recognize the limits of the mock compared to real HTTP/TLS/WS-Security.

**Principle:** `MockWebServiceServer` tests the message contract at the `WebServiceTemplate` boundary. It does not replace integration tests with a real HTTP server, TLS, mTLS, WSS4J, or a partner's actual implementation.

## 2. Where MockWebServiceServer Sits

A SOAP client typically has this flow:

~~~mermaid
flowchart LR
 A["Application service"] --> B["SOAP client adapter"]
 B --> C["WebServiceTemplate"]
 C --> D["Marshaller / Unmarshaller"]
 C --> E["ClientInterceptor"]
 C --> F["MessageSender"]
 F --> G["Remote SOAP service"]
~~~

In tests, the mock server replaces the message-sending boundary:

~~~mermaid
flowchart LR
 A["Application service"] --> B["SOAP client adapter"]
 B --> C["WebServiceTemplate"]
 C --> D["MockWebServiceServer"]
 D --> E["Request matchers"]
 D --> F["Response creators"]
 F --> C
 C --> B
~~~

The mock can verify requests passing through the bound template, XML payload/QName, SOAPAction, headers, invocation counts, response unmarshalling, and Fault mapping.

The mock does not prove DNS, proxies, HTTP sockets, TLS/hostname verification, mTLS handshakes, content types on real transport, timeouts, connection pools, or WS-Security interoperability with other vendors. Nor does it prove that the SOAP server executed business logic.

## 3. Dependencies and Core APIs

Spring-WS Test provides the commonly used APIs:

- `org.springframework.ws.test.client.MockWebServiceServer`
- `org.springframework.ws.test.client.RequestMatchers`
- `org.springframework.ws.test.client.ResponseCreators`
- `org.springframework.ws.test.client.ResponseMatchers`

Common static methods include `payload`, `xpath`, `soapAction`, `withPayload`, `withSoapEnvelope`, `withConnectionFault`, and response creators for SOAP Faults. Overload names may differ across Spring-WS releases; check your project's dependency version.

Maven test dependency:

~~~xml
<dependency>
  <groupId>org.springframework.ws</groupId>
  <artifactId>spring-ws-test</artifactId>
  <scope>test</scope>
</dependency>
~~~

Gradle:

~~~groovy
testImplementation("org.springframework.ws:spring-ws-test")
~~~

Let the project's dependency management/BOM manage the version, and avoid mixing a different `spring-ws-test` version with `spring-ws-core`.

## 4. Binding the Mock Server to the Right WebServiceTemplate

Example client adapter:

~~~java
public class OrdersSoapClient {
    private final WebServiceTemplate template;

    public OrdersSoapClient(WebServiceTemplate template) {
        this.template = template;
    }

    public SubmitOrderResponse submit(SubmitOrderRequest request) {
        return (SubmitOrderResponse) template.marshalSendAndReceive(request);
    }
}
~~~

### 4.1. Using createServer

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;

class OrdersSoapClientTest {
    private WebServiceTemplate template;
    private MockWebServiceServer mockServer;
    private OrdersSoapClient client;

    @BeforeEach
    void setUp() throws Exception {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.schema");
        marshaller.afterPropertiesSet();

        template = new WebServiceTemplate(marshaller);
        template.setDefaultUri("https://soap.example.test/orders");

        mockServer = MockWebServiceServer.createServer(template);
        client = new OrdersSoapClient(template);
    }
}
~~~

`createServer(template)` binds the mock to the passed template. `OrdersSoapClient` must hold that exact same instance.

### 4.2. Using bindTo

~~~java
mockServer = MockWebServiceServer
        .bindTo(template)
        .build();
~~~

This approach makes the bind configuration explicit and allows using options provided by the API version. Whichever approach you choose, the bound template must be the template the client calls.

### 4.3. Anti-pattern: Binding the Wrong Instance

~~~java
WebServiceTemplate templateA = new WebServiceTemplate();
OrdersSoapClient client = new OrdersSoapClient(templateA);

// Wrong: mock is bound to templateB, while client still uses templateA.
WebServiceTemplate templateB = new WebServiceTemplate();
MockWebServiceServer mock = MockWebServiceServer.createServer(templateB);
~~~

The client sends through `templateA`, while the mock intercepts `templateB`. The test could hit real transport or fail unexpectedly. Never allow production endpoints to be reachable from tests.

### 4.4. Spring Application Context

~~~java
@SpringBootTest
class OrdersSoapClientContextTest {
    @Autowired
    WebServiceTemplate ordersWebServiceTemplate;

    @Autowired
    OrdersSoapClient ordersSoapClient;

    MockWebServiceServer server;

    @BeforeEach
    void bindMock() {
        server = MockWebServiceServer.createServer(
                ordersWebServiceTemplate);
    }
}
~~~

If there are multiple `WebServiceTemplate` beans, use explicit bean names or qualifiers. Avoid injecting the wrong template when the Spring context has multiple candidates.

## 5. Request Expectations

Declare expectations before calling the client, then verify to confirm that the expected requests occurred.

### 5.1. Basic Request/Response

~~~java
@Test
void sendsRequestAndReadsResponse() {
    Source expected = new StringSource("""
        <ord:SubmitOrderRequest
            xmlns:ord="urn:example:orders:v1">
          <ord:orderId>ORD-1001</ord:orderId>
          <ord:quantity>2</ord:quantity>
        </ord:SubmitOrderRequest>
        """);

    Source response = new StringSource("""
        <ord:SubmitOrderResponse
            xmlns:ord="urn:example:orders:v1">
          <ord:orderId>ORD-1001</ord:orderId>
          <ord:accepted>true</ord:accepted>
        </ord:SubmitOrderResponse>
        """);

    mockServer.expect(payload(expected))
              .andRespond(withPayload(response));

    SubmitOrderResponse result =
            client.submit(new SubmitOrderRequest("ORD-1001", 2));

    assertEquals("ORD-1001", result.getOrderId());
    assertTrue(result.isAccepted());
    mockServer.verify();
}
~~~

The DTO/constructor/getters are assumed application types. Configure the JAXB context path and imports appropriate for your project. The payload matcher verifies the XML after the client marshals it, rather than only checking the Java DTO before serialization.

### 5.2. Checking QName with XPath

~~~java
mockServer.expect(xpath(
        "local-name(/*) = 'SubmitOrderRequest' and " +
        "namespace-uri(/*) = 'urn:example:orders:v1'"))
    .andRespond(withPayload(response));
~~~

Compare the namespace URI and local part, not the literal prefix. Different prefixes can still produce the same QName.

You can use XPath to check `orderId`, `quantity`, optional fields, child element counts, nested namespaces, and boundary values.

### 5.3. Checking SOAPAction

~~~java
mockServer.expect(soapAction(
        "urn:example:orders:v1/SubmitOrder"))
    .andRespond(withPayload(response));
~~~

`SOAPAction` must match the WSDL binding or partner specification. It is routing metadata, not authentication or WS-Security proof.

### 5.4. Callbacks and Custom Headers

~~~java
template.marshalSendAndReceive(
        request,
        new SoapActionCallback(
            "urn:example:orders:v1/SubmitOrder"));
~~~

If a callback or `ClientInterceptor` adds SOAP headers, check the final SOAP message using a built-in matcher or a custom `RequestMatcher`. Testing the callback in isolation does not prove that the header appeared in the sent message.

## 6. Response Creators

### 6.1. Payload Response

~~~java
mockServer.expect(anything())
    .andRespond(withPayload(new StringSource("""
        <ord:GetOrderResponse
            xmlns:ord="urn:example:orders:v1">
          <ord:orderId>ORD-1001</ord:orderId>
          <ord:status>PAID</ord:status>
        </ord:GetOrderResponse>
        """)));
~~~

`anything()` is only suitable when the test does not care about the request content. For contract-sensitive tests, use specific payload/QName/XPath/SOAPAction matchers.

### 6.2. SOAP Envelope Response

~~~java
mockServer.expect(anything())
    .andRespond(withSoapEnvelope(new StringSource("""
      <soapenv:Envelope
          xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:ord="urn:example:orders:v1">
        <soapenv:Header/>
        <soapenv:Body>
          <ord:GetOrderResponse>
            <ord:orderId>ORD-1001</ord:orderId>
            <ord:status>PAID</ord:status>
          </ord:GetOrderResponse>
        </soapenv:Body>
      </soapenv:Envelope>
    """)));
~~~

Check the API overloads against your actual Spring-WS version. For SOAP 1.2, the envelope namespace and message factory must be correct; do not just change the HTTP content type of SOAP 1.1.

### 6.3. SOAP Fault

Spring-WS test provides response creators for Sender/Client and Receiver/Server faults; naming varies by version. Example API in some versions:

~~~java
mockServer.expect(anything())
    .andRespond(withClientOrSenderFault(
        "Invalid order identifier", Locale.ENGLISH));
~~~

Tests must verify that the client maps the fault to the right exception or domain error. Do not assert a generic `RuntimeException` if the contract has modeled faults. SOAP 1.1 Client/Server and SOAP 1.2 Sender/Receiver have different fault models.

### 6.4. Connection Fault

~~~java
mockServer.expect(anything())
    .andRespond(withConnectionFault());
~~~

Use this to test how the adapter handles connection failure. It does not fully simulate DNS, TLS handshakes, socket timeouts, half-closed connections, or proxy resets. Those scenarios require HTTP transport tests.

## 7. Ordering and Invocation Counts

### 7.1. Verifying Expectations

Call `mockServer.verify()` at the end of the test or via corresponding lifecycle support. Without verifying, a test can miss cases where the client never sent a request despite declared expectations.

### 7.2. Multiple Requests

~~~java
mockServer.expect(payload(tokenRequest))
    .andRespond(withPayload(tokenResponse));

mockServer.expect(payload(orderRequest))
    .andRespond(withPayload(orderResponse));

client.submitOrder(...);
mockServer.verify();
~~~

When order matters, keep ordered expectations according to your Spring-WS version's semantics. If configuration allows unordered expectations, do not use it in tests that need to verify protocol sequence.

### 7.3. Invocation Counts

Some versions support `ExpectedCount`:

~~~java
mockServer.expect(times(2), payload(statusRequest))
    .andRespond(withPayload(statusResponse));
~~~

Check the static imports and semantics of `times()` for your dependency version. For retries or polling, assert the number of `WebServiceTemplate` invocations and total responses. An unexpected extra request must fail the test.

## 8. JAXB Marshalling and Unmarshalling

Use the production `Marshaller`/`Unmarshaller` configuration:

~~~java
@Bean
Jaxb2Marshaller ordersMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.schema");
    marshaller.setSchemas(
            new ClassPathResource("xsd/orders-v1.xsd"));
    return marshaller;
}

@Bean
WebServiceTemplate ordersTemplate(Jaxb2Marshaller ordersMarshaller) {
    WebServiceTemplate template =
            new WebServiceTemplate(ordersMarshaller);
    template.setDefaultUri("https://soap.example.test/orders");
    return template;
}
~~~

Request expectations should verify:
- Global element name/QName.
- Namespace URI and child qualification.
- Element sequence and required fields.
- Optional/nil behavior.
- Decimal and date-time lexical forms.
- Enum values and repeated elements.

Response assertions should verify collection size/order, decimal precision, absent vs. nil, unknown enum/element behavior, and namespace/version. Do not just assert that the DTO is non-null.

Do not manually edit generated JAXB classes; XSD changes require regenerating the model and verifying wire output.

## 9. SOAP Headers and Client Interceptors

When built-in matchers are not enough, a custom `RequestMatcher` can inspect the SOAP message:

~~~java
mockServer.expect(message -> {
    assertInstanceOf(SoapMessage.class, message);

    SoapMessage soap = (SoapMessage) message;
    assertNotNull(soap.getSoapHeader());

    // Use QName/namespace-aware DOM to assert headers.
})
.andRespond(withPayload(response));
~~~

This is pseudocode; signatures and imports depend on the API. Do not convert the message to a String and compare literal prefixes. Use QName, namespace-aware DOM, or XPath.

A `ClientInterceptor` can add custom headers or correlation IDs, sign/encrypt WS-Security requests, validate responses, log redacted metadata, and normalize errors. The mock can prove the interceptor was invoked and the message was modified. It does not prove signature or certificate compatibility with an external peer; you must test that with real test keys/certificates and an appropriate implementation.

Do not log passwords, tokens, `SignatureValue`, private keys, or sensitive data in matchers or CI output.

## 10. SOAP Versions, Endpoint Versions, and Actions

If both SOAP 1.1 and SOAP 1.2 are supported, create separate tests per message factory/binding. Verify the Envelope namespace, Fault model, SOAPAction/action parameter, headers, `mustUnderstand`, WSDL binding, and response.

Contract v1 and v2 should have clear templates, marshallers, URIs, or routing. Do not validate a v1 payload against a v2 schema and infer compatibility.

## 11. Retry, Timeout, and Idempotency

The mock server can simulate a sequence of transient errors followed by success, a Fault, or a connection failure. Separate:
- Application retry policy.
- HTTP transport retry.
- SOAP Fault retryability.
- Idempotency.
- Timeout/cancellation.
- Connection recovery.

Do not retry every SOAP Fault; business Faults such as an invalid order are usually non-retryable. With side effects, retries can create duplicates if the server already processed the request but the response was lost. Use an idempotency key/correlation per the contract.

The mock verifies `WebServiceTemplate` invocation counts; internal transport retries need to be tested with a real HTTP sender/server.

## 12. Isolating the Mock Server and Avoiding Flaky Tests

Create `MockWebServiceServer` in `@BeforeEach` so each test has independent expectations:

~~~java
@BeforeEach
void setUp() {
    mockServer = MockWebServiceServer.createServer(template);
}
~~~

Call `verify` after each test. If multiple parallel tests share the same singleton `WebServiceTemplate`/mock state, expectations can race. Create separate contexts/templates or disable parallel execution for this group of tests. Usually, creating a fresh server per test is safer than reusing one.

## 13. Client Error Scenarios to Test

Beyond XML payloads, simulate:
- SOAP Faults by code and detail.
- Response without a body.
- Wrong QName.
- Unmarshallable response.
- Connection error.
- Timeout/cancellation.
- Invalid SOAP version.
- Missing required response header.
- New enum values or elements.
- Unexpected additional requests.

Malformed wire data, true timeouts, socket truncation, and TLS handshakes require transport tests outside the mock.

## 14. Error Mapping at the Adapter Layer

The SOAP client should wrap `WebServiceTemplate` so the business layer does not depend directly on Spring-WS exceptions:

~~~java
public class OrdersGateway {
    private final WebServiceTemplate template;

    public OrdersGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public OrderStatus getStatus(String orderId) {
        try {
            GetOrderStatusRequest request =
                    new GetOrderStatusRequest(orderId);
            GetOrderStatusResponse response =
                    (GetOrderStatusResponse)
                    template.marshalSendAndReceive(request);
            return response.getStatus();
        } catch (WebServiceIOException ex) {
            throw new PartnerUnavailableException(ex);
        } catch (SoapFaultClientException ex) {
            throw mapFault(ex);
        }
    }
}
~~~

DTOs, `PartnerUnavailableException`, and `mapFault` are application-defined types. Map according to the actual exceptions of your Spring-WS/transport version; do not catch every exception and return a default success.

Test fault mapping, connection errors, unmarshal failures, and ensure sensitive tokens/XML are not logged.

## 15. Fault Detail and Unknown Faults

If the WSDL defines a modeled business fault, create a detail fixture matching the schema and assert domain mapping. Do not use a generic fault for every error when the contract requires a typed detail.

For SOAP 1.1, check `Client`/`Server` fault codes; SOAP 1.2 uses `Sender`/`Receiver` and subcodes. Test per version. For unknown fault details, verify whether the client returns a safe generic exception, preserves the correlation ID, and does not automatically retry non-retryable business faults.

## 16. Complete Client JUnit Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class OrdersSoapClientTest {
    private WebServiceTemplate template;
    private MockWebServiceServer mockServer;
    private OrdersSoapClient client;

    @BeforeEach
    void setUp() throws Exception {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.schema");
        marshaller.afterPropertiesSet();

        template = new WebServiceTemplate(marshaller);
        template.setDefaultUri("https://partner.test/soap/orders");

        mockServer = MockWebServiceServer.createServer(template);
        client = new OrdersSoapClient(template);
    }

    @Test
    void sendsExpectedRequestAndMapsResponse() {
        var expected = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-2001</ord:orderId>
            </ord:GetOrderRequest>
            """);

        var response = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-2001</ord:orderId>
              <ord:status>PAID</ord:status>
            </ord:GetOrderResponse>
            """);

        mockServer.expect(payload(expected))
                  .andRespond(withPayload(response));

        OrderStatus result = client.getStatus("ORD-2001");

        assertEquals(OrderStatus.PAID, result);
        mockServer.verify();
    }
}
~~~

This is a structural template. Your project needs DTO/client/domain types, context path, imports, and static imports appropriate for your version. If the client uses `SOAPAction`, custom headers, or interceptors, add corresponding expectations. What needs to be tested is that the production adapter calls the exact bound template.

## 17. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Binding mock to a different template | Mock does not intercept requests | Inject the same template instance |
| Testing only the DTO | Fails to test XML/JAXB | Match payload/QName after marshalling |
| Using `anything()` for all requests | Wrong payloads still pass | Specific expectations |
| Not calling `verify` | Misses requests that never occurred | Verify at end of test/lifecycle |
| Shared static mock | State leakage/flaky tests | Create a mock per test |
| Comparing literal prefixes | False negatives | Assert QName |
| Generic Fault for all errors | Inaccurate error mapping | Fixtures per fault/version |
| Treating connection fault as a TLS test | Does not prove handshake | HTTP/TLS integration tests |
| Testing only success | Misses error paths | Negative response matrix |
| Retrying every exception | Duplicate side effects | Retry classification/idempotency |
| Logging SOAP Headers | Exposes credentials | Assert metadata/redact |

## 18. Checklist and Exercises

### 18.1. Configuration
- [ ] `spring-ws-test` version matches runtime.
- [ ] `MockWebServiceServer` is bound to the exact production `WebServiceTemplate` bean.
- [ ] Client adapter receives the exact bound template.
- [ ] Default URI/callbacks/interceptors are configured before creating the mock.
- [ ] Marshaller/unmarshaller uses equivalent production configuration.
- [ ] Schema/version/namespace are verified.

### 18.2. Request and Response
- [ ] Positive payload has correct QName, namespace, sequence, and datatypes.
- [ ] `SOAPAction`/custom SOAP headers are correct.
- [ ] Optional/nil/repeated values are verified.
- [ ] Response unmarshals into the right DTO/domain object.
- [ ] SOAP 1.1/1.2 tested separately if both are supported.
- [ ] Faults and error mapping have tests.
- [ ] Invalid responses are not treated as success.
- [ ] Expectations cover exact request count and order.
- [ ] `mockServer.verify()` is called.

### 18.3. Isolation and Scope
- [ ] Fresh mock server per test or controlled state reset.
- [ ] No parallel execution on shared template/mock state.
- [ ] Tests cannot accidentally call production endpoints.
- [ ] No credentials/tokens/signatures/raw PII logged.
- [ ] HTTP integration tests exist for content type/transport.
- [ ] Separate TLS/mTLS/WSS4J tests exist when needed.
- [ ] Cross-vendor interoperability tests exist.
- [ ] Passing mocks are not treated as proof that the remote server works.

### 18.4. Self-Practice Exercises

**Exercise 1 — Binding the wrong template:** The mock server is created for template A, but the adapter uses template B. Why doesn't the expectation match?

**Answer:** The mock only intercepts requests from the bound template; template B uses a different transport. Bind to the exact instance the adapter receives.

**Exercise 2 — QName:** The DTO has the right `orderId`, but XML marshals with the wrong namespace. Which test catches this?

**Answer:** A request payload/QName matcher after marshalling. Testing DTO fields is not enough.

**Exercise 3 — Prefix:** The prefix differs, but the namespace URI and local name match. Should it fail?

**Answer:** No. QName determines identity; use a namespace-aware matcher.

**Exercise 4 — Verify:** The client method is never called, even though an expectation was declared. How do you detect this?

**Answer:** Call `mockServer.verify()` so unfulfilled expectations fail the test.

**Exercise 5 — Connection fault:** Does it prove the TLS client certificate is valid?

**Answer:** No. A TLS handshake requires a real HTTPS server/client test.

**Exercise 6 — Parallel tests:** Two tests share the same template/mock. What is the risk?

**Answer:** Expectations and request state race, causing flaky tests. Isolate the template/context or avoid parallel execution.

**Exercise 7 — Retry:** Can submitting on timeout and retrying create duplicate orders?

**Answer:** Yes, if the server processed the request but the response was lost. Use an idempotency key and retry classification.

**Exercise 8 — Unknown enum:** The mock response contains a new enum value. What should be asserted?

**Answer:** Verify unknown-value behavior according to your binding/runtime policy, not just asserting that the object is non-null.

**Remember:** `MockWebServiceServer` is only valuable when bound to **the exact WebServiceTemplate used by the SOAP client** and when expectations check the message after JAXB/callbacks/interceptors prepare it. Use specific request matchers, response creators for success/Faults, verify request counts/order, and isolate mocks per test. Passing mocks prove client behavior at the Spring-WS boundary; HTTP, TLS/mTLS, WS-Security, timeouts, server-side XSD validation, and cross-vendor interoperability still require tests at their respective layers.
