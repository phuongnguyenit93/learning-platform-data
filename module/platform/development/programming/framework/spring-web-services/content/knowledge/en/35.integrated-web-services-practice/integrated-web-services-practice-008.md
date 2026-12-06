# Writing Server Mock Tests, Client Mock Tests, and Real Transport Tests

## 1. Objectives and Context

In an enterprise integration system using **Spring Web Services (Spring-WS)**, a SOAP call traverses many layers: XSD-compliant XML, SOAP Envelope, JAXB mapping, `MessageDispatcher`/`@Endpoint`, interceptors, SOAP Faults, HTTP, and sometimes TLS, certificates, and WS-Security. A test that merely invokes an endpoint's Java method directly cannot prove the SOAP contract is handled properly. Conversely, starting a real server for every single test is slow, makes root causes harder to isolate, and introduces environment coupling.

This lab uses three complementary testing tiers:

| Tier | Primary Tool | Path Exercised | What It Does Not Test |
| --- | --- | --- | --- |
| **SOAP server mock** | `MockWebServiceClient` | XML request → Spring-WS config → endpoint → XML response/SOAP Fault | Real HTTP, sockets, ports, TLS |
| **SOAP client mock** | `MockWebServiceServer` | SOAP gateway code → `WebServiceTemplate` → payload/request → mocked response or Fault | Remote server, DNS, real HTTP/TLS |
| **Real transport** | `@SpringBootTest(RANDOM_PORT)` + `HttpClient`/`WebServiceTemplate` | HTTP → servlet → SOAP → endpoint → HTTP response; verifies status/headers | Network paths and security policies of external deployment environments |

`MockWebServiceClient` is a **test client targeting server-side Spring-WS in memory**. `MockWebServiceServer` is a **mock server intercepting calls from a client-side `WebServiceTemplate`**. Their names look similar, yet they serve opposite directions.

```mermaid
flowchart TB
    subgraph S["Server-side testing"]
        T1["JUnit"] --> MC["MockWebServiceClient"]
        MC --> MD["MessageDispatcher + Endpoint + Interceptor"]
    end
    subgraph C["Client-side testing"]
        T2["JUnit"] --> GW["OrderSoapGateway"]
        GW --> WT["WebServiceTemplate"]
        WT --> MS["MockWebServiceServer"]
    end
    subgraph H["Real HTTP testing"]
        T3["JUnit + HttpClient"] --> HTTP["localhost:randomPort /ws"]
        HTTP --> SERVLET["MessageDispatcherServlet"]
        SERVLET --> ENDPOINT["Endpoint"]
    end
```

By the end of this lesson, you will be able to write tests covering the **happy path**, invalid payloads, and SOAP Faults; ensure the client makes no external network calls in mock tests; build a real HTTP test using a random port; and diagnose whether an error originates from the XML contract, Spring-WS configuration, client code, or transport.

## 2. Sample Contract and Test Data

Suppose an ordering system publishes a `GetOrder` service **contract-first**. The domain namespace is `urn:example:orders:v1`, and the SOAP servlet is mapped at `/ws/*`. All examples below share the same contract so results across all three testing tiers can be compared directly.

Minimal XSD (e.g., `orders.xsd`):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:orders:v1"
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
```

Request and response payloads **exclude** the SOAP Envelope. These are the body fragments that both mock APIs typically accept for matching:

```xml
<!-- Request payload -->
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-42</ord:orderId>
</ord:GetOrderRequest>

<!-- Response payload -->
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-42</ord:orderId>
    <ord:status>CONFIRMED</ord:status>
</ord:GetOrderResponse>
```

When sent over HTTP using SOAP 1.1, the request payload sits inside an Envelope:

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-42</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

Place shared fixtures in test code so every test uses consistent data. XML strings use Java text blocks, so these examples require **Java 17 or newer**:

```java
// src/test/java/com/example/orders/SoapFixtures.java
package com.example.orders;

public final class SoapFixtures {
    private SoapFixtures() {}

    public static final String REQUEST_PAYLOAD = """
        <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
          <ord:orderId>ORD-42</ord:orderId>
        </ord:GetOrderRequest>
        """;

    public static final String RESPONSE_PAYLOAD = """
        <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
          <ord:orderId>ORD-42</ord:orderId>
          <ord:status>CONFIRMED</ord:status>
        </ord:GetOrderResponse>
        """;

    public static final String REQUEST_ENVELOPE = """
        <soap:Envelope
            xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:ord="urn:example:orders:v1">
          <soap:Header/>
          <soap:Body>
            <ord:GetOrderRequest>
              <ord:orderId>ORD-42</ord:orderId>
            </ord:GetOrderRequest>
          </soap:Body>
        </soap:Envelope>
        """;
}
```

In a contract-first project, `GetOrderRequest` and `GetOrderResponse` are **generated from the XSD via JAXB/XJC**. The Java examples below assume JAXB has generated these classes and they map directly as XML roots. If your XJC version emits `JAXBElement<T>` via `ObjectFactory`, wrap the request and unwrap the response accordingly when calling `marshalSendAndReceive`; never edit generated code by hand.

### Dependencies and Startup Prerequisites

Gradle example (relying on the Spring Boot BOM for dependency versions):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web-services")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.ws:spring-ws-test")
    testImplementation("org.xmlunit:xmlunit-core") // XML comparison, when needed
}
```

The project needs an `@Endpoint`, JAXB marshaller/unmarshaller beans if using generated objects, and active Spring-WS configuration. For the HTTP test later, the servlet must be registered at `/ws/*`. Explicit configuration example:

```java
@Configuration
@EnableWs
public class SoapServletConfig {
    @Bean
    ServletRegistrationBean<MessageDispatcherServlet> soapServlet(
            ApplicationContext context) {
        var servlet = new MessageDispatcherServlet();
        servlet.setApplicationContext(context);
        servlet.setTransformWsdlLocations(true);
        return new ServletRegistrationBean<>(servlet, "/ws/*");
    }
}
```

Corresponding imports: `org.springframework.context.ApplicationContext`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Configuration`, `org.springframework.boot.web.servlet.ServletRegistrationBean`, `org.springframework.ws.transport.http.MessageDispatcherServlet`, and `org.springframework.ws.config.annotation.EnableWs`. If the application already uses Spring Boot's auto-configured servlet, verify the active path and **do not register a duplicate servlet**.

The endpoint under test has this minimal form:

```java
@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:example:orders:v1";
    private final OrderQueryService orders;

    public OrderEndpoint(OrderQueryService orders) {
        this.orders = orders;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getStatus(@RequestPayload GetOrderRequest request) {
        var response = new GetOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(orders.findStatus(request.getOrderId()));
        return response;
    }
}

public interface OrderQueryService {
    String findStatus(String orderId);
}
```

Here `OrderEndpoint` uses annotations from `org.springframework.ws.server.endpoint.annotation`. `OrderQueryService` is a business port that can be mocked in tests without touching a database. Tests verify that requests dispatch properly by `QName` (namespace + local name), the business service is invoked with `ORD-42`, and the response marshals in compliance with the XSD.

## 3. Server-Side Mock Testing with MockWebServiceClient

This tests **the application's own endpoint**. No HTTP port is opened; `MockWebServiceClient` feeds requests directly through Spring-WS's message-handling pipeline inside the `ApplicationContext`.

```java
package com.example.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import static com.example.orders.SoapFixtures.REQUEST_PAYLOAD;
import static com.example.orders.SoapFixtures.RESPONSE_PAYLOAD;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

@SpringBootTest
class OrderEndpointMockTest {
    @Autowired
    private ApplicationContext applicationContext;

    @MockitoBean
    private OrderQueryService orders;

    private MockWebServiceClient mockClient;

    @BeforeEach
    void setUp() {
        mockClient = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void routesRequestAndReturnsContractPayload() {
        when(orders.findStatus("ORD-42")).thenReturn("CONFIRMED");

        mockClient.sendRequest(withPayload(new StringSource(REQUEST_PAYLOAD)))
                .andExpect(noFault())
                .andExpect(payload(new StringSource(RESPONSE_PAYLOAD)));

        verify(orders).findStatus("ORD-42");
    }
}
```

**What this test proves:**

1. `withPayload(...)` constructs a SOAP request with an XML payload. With a standard SOAP message factory, Spring-WS wraps it in an Envelope for dispatching.
2. `MockWebServiceClient.createClient(applicationContext)` exercises the endpoint adapters, mappings, and interceptors registered in the Spring context. `@PayloadRoot` must match both namespace and element name.
3. `noFault()` rules out a server SOAP Fault even though HTTP does not exist at this test tier.
4. `payload(...)` compares the returned XML payload, catching wrong element names, namespaces, or values. XML comparison is far safer than comparing raw strings containing arbitrary JAXB-generated prefixes.
5. `verify(orders)...` confirms the endpoint passed the right business input to the mocked dependency.

`@MockitoBean` comes from newer Spring Test releases (Spring Framework 6.2+). On older Spring Boot versions, substitute the supported bean-mocking annotation (such as `@MockBean`); Spring-WS's mock SOAP APIs work the same way. This tests **Spring context + SOAP dispatch**, not the servlet or HTTP layer.

### Testing Contract Violations and SOAP Faults

An enterprise system must know which failures translate into SOAP Faults. For example, if the app registers `PayloadValidatingInterceptor` to validate requests against `orders.xsd`, sending a request missing `orderId` must yield the appropriate Fault.

```java
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

// Valid only when request validation interceptor is enabled and
// configured to return a SOAP Sender/Client Fault for XSD validation errors.
@Test
void rejectsInvalidPayloadWithSoapFault() {
    String invalid = """
        <ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
        """;

    mockClient.sendRequest(withPayload(new StringSource(invalid)))
            .andExpect(clientOrSenderFault());
}
```

Do not assume Spring-WS automatically validates every request: **without a configured validation interceptor or equivalent check, this test lacks its premise**. Likewise, business code throwing exceptions only returns a SOAP Fault when a matching exception resolver is registered. Test three scenarios independently: XSD-violating payloads, business rejections, and unexpected server failures.

When testing SOAP Headers, WS-Addressing, or WS-Security, construct requests containing the full Envelope/Header and ensure the real interceptors are loaded in the context. Payload-only tests do not verify digital signatures, timestamps, keys, or certificate validation.

## 4. Client-Side Mock Testing with MockWebServiceServer

Now flip perspectives: the application acts as a **SOAP client** calling an external order service. We want to test `WebServiceTemplate` invocation logic without depending on external partners or real networks.

A minimal gateway:

```java
public final class OrderSoapGateway {
    private final WebServiceTemplate template;

    public OrderSoapGateway(WebServiceTemplate template) {
        this.template = template;
    }

    public GetOrderResponse getStatus(String orderId) {
        var request = new GetOrderRequest();
        request.setOrderId(orderId);
        return (GetOrderResponse) template.marshalSendAndReceive(request);
    }
}
```

The gateway uses a `WebServiceTemplate` bean configured with `Jaxb2Marshaller` and `defaultUri`. In real projects, design clear handling of `SoapFaultClientException`, timeouts, and invalid responses for callers. The example focuses on the message flow.

The test configures the template **actually used by the gateway** and attaches the mock server to it:

```java
package com.example.orders;

import java.util.Locale;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.soap.client.SoapFaultClientException;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static com.example.orders.SoapFixtures.REQUEST_PAYLOAD;
import static com.example.orders.SoapFixtures.RESPONSE_PAYLOAD;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

class OrderSoapGatewayTest {
    private MockWebServiceServer mockServer;
    private OrderSoapGateway gateway;

    @BeforeEach
    void setUp() throws Exception {
        var marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract");
        marshaller.afterPropertiesSet();

        var template = new WebServiceTemplate();
        template.setDefaultUri("http://example.invalid/ws");
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);

        gateway = new OrderSoapGateway(template);
        mockServer = MockWebServiceServer.createServer(template);
    }

    @Test
    void marshalsRequestAndReadsSuccessfulResponse() {
        mockServer.expect(payload(new StringSource(REQUEST_PAYLOAD)))
                  .andRespond(withPayload(new StringSource(RESPONSE_PAYLOAD)));

        GetOrderResponse result = gateway.getStatus("ORD-42");

        assertEquals("ORD-42", result.getOrderId());
        assertEquals("CONFIRMED", result.getStatus());
        mockServer.verify();
    }

    @Test
    void surfacesSoapFaultFromPartner() {
        mockServer.expect(payload(new StringSource(REQUEST_PAYLOAD)))
                  .andRespond(withServerOrReceiverFault(
                          "Partner service unavailable", Locale.ENGLISH));

        assertThrows(SoapFaultClientException.class,
                     () -> gateway.getStatus("ORD-42"));

        mockServer.verify();
    }
}
```

Replace `com.example.orders.contract` with the JAXB package generated from your application's XSD and import `GetOrderRequest`/`GetOrderResponse` from it. If XJC returns `JAXBElement`, adjust the gateway for that JAXB root type; the test itself uses the exact same XML payloads.

**Crucial detail:** `MockWebServiceServer.createServer(template)` attaches a mock transport to the **exact `WebServiceTemplate` instance** used by the gateway. The URI `http://example.invalid/ws` is purely illustrative configuration; the test makes no HTTP call to that address. If the gateway calls `new WebServiceTemplate()` inside a method or uses a different template bean, the mock will not intercept the call.

Client-side test cycle:

1. `expect(payload(...))` verifies the client serializes the expected request content.
2. `andRespond(withPayload(...))` feeds a mocked SOAP response back to the template for decoding.
3. Assertions verify the unmarshalled domain/contract object.
4. `mockServer.verify()` confirms all expected requests were actually sent. Always call `verify()` in fault tests as well.

Further extensions include simulating Sender/Client SOAP Faults to test business error classification, or adding matchers for `SOAPAction`, SOAP Headers, and interceptor callbacks to verify metadata. Raw HTTP errors, connection refusals, invalid certificates, and socket timeouts must be tested at the transport tier or with a specialized fake sender; `withServerOrReceiverFault` simulates a **SOAP Fault**, not a dropped network connection.

## 5. Real Transport Testing with a Random HTTP Port

The two mock tiers above do not open sockets. Consequently, both can pass even if the app registers the wrong `/ws` URL, the servlet never starts, the SOAP Envelope uses the wrong version, an HTTP filter blocks requests, or responses carry an unexpected HTTP status.

To test the **real HTTP flow on the test machine**, start the app on a random port and send a SOAP Envelope via `java.net.http.HttpClient`. Using `RANDOM_PORT` avoids fixed-port collisions so CI can run concurrent jobs.

```java
package com.example.orders;

import java.io.StringReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

import javax.xml.xpath.XPathFactory;
import org.xml.sax.InputSource;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static com.example.orders.SoapFixtures.REQUEST_ENVELOPE;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.when;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderSoapHttpIT {
    @LocalServerPort
    private int port;

    @MockitoBean
    private OrderQueryService orders;

    @Test
    void acceptsSoap11RequestOverRealHttp() throws Exception {
        when(orders.findStatus("ORD-42")).thenReturn("CONFIRMED");

        var url = URI.create("http://127.0.0.1:" + port + "/ws");
        var request = HttpRequest.newBuilder(url)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "text/xml; charset=UTF-8")
                .header("SOAPAction", "\"\"")
                .POST(HttpRequest.BodyPublishers.ofString(
                        REQUEST_ENVELOPE, StandardCharsets.UTF_8))
                .build();

        var client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals(200, response.statusCode());
        assertTrue(response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .toLowerCase(Locale.ROOT)
                .contains("xml"));

        // Verify both the SOAP namespace and business namespace;
        // do not depend on prefixes like "soap" or "ord" generated by JAXB.
        String status = XPathFactory.newInstance().newXPath().evaluate(
                "string("
                + "/*[local-name()='Envelope' and "
                + "namespace-uri()='http://schemas.xmlsoap.org/soap/envelope/']"
                + "/*[local-name()='Body' and "
                + "namespace-uri()='http://schemas.xmlsoap.org/soap/envelope/']"
                + "/*[local-name()='GetOrderResponse' and "
                + "namespace-uri()='urn:example:orders:v1']"
                + "/*[local-name()='status' and "
                + "namespace-uri()='urn:example:orders:v1']"
                + ")",
                new InputSource(new StringReader(response.body())));

        assertEquals("CONFIRMED", status);
    }
}
```

In this test, `@MockitoBean` swaps out only the **business data source** for deterministic results; HTTP, the servlet, the SOAP dispatcher, the endpoint, and JAXB all execute through real beans. It proves a real round trip over loopback (`127.0.0.1`). To exercise a real database or message broker too, replace the business mock with test fixtures or Testcontainers.

**Interpreting failures:** If the server mock passes yet the HTTP test returns `404`, check the servlet path and context path. On `415 Unsupported Media Type`, verify SOAP 1.1/1.2 matches `Content-Type`. If HTTP returns `500` with a SOAP Fault, inspect `faultcode`/`faultstring` in the body, then check mappings, JAXB, schema validation, and service exceptions. HTTP `401`/`403` may originate from a security filter before the request ever reaches the Spring-WS endpoint.

This example uses **SOAP 1.1**: `Content-Type: text/xml`, Envelope namespace `http://schemas.xmlsoap.org/soap/envelope/`, and `SOAPAction` per contract. For **SOAP 1.2**, switch consistently to `application/soap+xml` and Envelope namespace `http://www.w3.org/2003/05/soap-envelope`; the action typically moves into a `Content-Type` parameter. Never change one piece in isolation and blame the endpoint for the mismatch.

When parsing XML from untrusted sources with custom parsers, enable namespace awareness, block DTDs/external entities, and enforce resource limits to prevent XXE. In the test above, the response comes from the local test server; in production code, use XMLUnit or a safely configured parser to validate full structure.

### Real Transport Testing with WebServiceTemplate

If the goal is verifying that **the production SOAP client itself** connects over HTTP, configure `WebServiceTemplate` with the real local URL and invoke the gateway **without attaching `MockWebServiceServer`**. The short example below uses a `Source` payload so it does not depend on generated JAXB classes:

```java
@Test
void webServiceTemplateCanCallLocalHttpServer() {
    String uri = "http://127.0.0.1:" + port + "/ws";
    var template = new WebServiceTemplate();
    var result = new StringResult();

    boolean hasResponsePayload = template.sendSourceAndReceiveToResult(
            uri,
            new StringSource(SoapFixtures.REQUEST_PAYLOAD),
            result);

    assertTrue(hasResponsePayload);
    // Compare result.toString() with RESPONSE_PAYLOAD using XMLUnit
    // or namespace-aware XPath; do not rely on arbitrary substrings.
}
```

Relevant imports include `org.springframework.ws.client.core.WebServiceTemplate`, `org.springframework.xml.transform.StringSource`, and `org.springframework.xml.transform.StringResult`. One such test is enough to prove `WebServiceTemplate`'s HTTP sender works; keep detailed business permutations in fast mock tests.

## 6. Expanding Coverage for Errors and Compatibility

Build a test matrix grounded in the contract and integration risks:

| Scenario | Mock Server | Mock Client | HTTP/Transport |
| --- | --- | --- | --- |
| Valid payload, matching namespace and response | Verify dispatch/response | Verify request marshalled/response unmarshalled | Verify HTTP 200 + Envelope/body |
| Missing `orderId`, wrong order, or wrong namespace | Verify validation/Fault if interceptor enabled | Verify client never emits invalid payload | Verify app receives error response over HTTP |
| No matching `@PayloadRoot` | Detect missing dispatch or SOAP Fault | Outside primary scope | Verify real SOAP+HTTP error behavior |
| Partner returns Sender/Receiver Fault | Test server exception resolver | `withClientOrSenderFault` / `withServerOrReceiverFault` | Verify real Fault and status code |
| SOAP Header, `SOAPAction`, WS-Addressing | Provide matching request/headers | Add matching expectation/callback | Send and verify live headers |
| XSD validation, logging, security interceptors | Runs if interceptors are in context | Can test client interceptors | Needs end-to-end test on live port |
| HTTP 401/403/404/415/500; proxy errors | Cannot verify | Plain SOAP mocks cannot verify | Verify status, headers, and filters |
| DNS, timeouts, TLS handshake, mTLS, certificates | Cannot verify | Requires fake sender for dedicated error tests | Requires integration environment with matching transport |
| XSD/WSDL version changes | Compare XML response vs. schema | Compare XML request vs. schema | Send fixture set from real partner versions |

To truly protect the contract, asserting `status = CONFIRMED` is insufficient. Also verify:

- **Namespace URI, element names and types, cardinality, and XSD ordering.** XML prefixes can change while remaining equivalent; namespace URIs cannot.
- **SOAP Faults:** distinguish Sender/Client (bad request or business rule) from Receiver/Server (execution failure), verify `detail` structure, and test client-side translation into domain errors.
- **Security behavior:** test missing or tampered signatures, expired timestamps, and untrusted certificates; verify keystores and handshake settings separately. Never store real private keys or credentials in test fixtures.
- **Compatibility:** keep fixtures representing older and newer clients, testing optional fields, enum values, namespaces, and SOAP versions per contract. If older versions must remain supported, run both fixture suites.
- **Resilience under failure:** timeouts, retries, idempotency, and correlation IDs. Enable retries only when operation semantics and business rules allow, avoiding accidental duplicate transactions.

### Structural XML Comparison Instead of String Comparison

XML permits many valid textual forms: differing prefixes, line breaks, whitespace between nodes, or namespace declaration placement. When comparing payloads after client or HTTP tests, use XMLUnit:

```java
import org.xmlunit.builder.DiffBuilder;
import org.xmlunit.diff.Diff;

import static org.junit.jupiter.api.Assertions.assertFalse;

Diff diff = DiffBuilder
        .compare(new StringSource(SoapFixtures.RESPONSE_PAYLOAD))
        .withTest(new StringSource(result.toString()))
        .ignoreWhitespace()
        .checkForSimilar()
        .build();

assertFalse(diff.hasDifferences(), diff.toString());
```

`checkForSimilar()` works well for structural comparison independent of formatting. However, never casually enable element-order ignoring when the XSD uses `xs:sequence`; doing so can mask contract bugs. For dynamic fields such as timestamps or correlation IDs, use namespace-aware XPath assertions checking concrete rules rather than ignoring entire nodes.

## 7. Common Mistakes and Root-Cause Diagnosis

| Symptom | Common Cause | How to Verify/Fix |
| --- | --- | --- |
| `MockWebServiceClient` finds no endpoint | Wrong `@PayloadRoot`, namespace, component scan, adapter, or missing endpoint bean | Print actual payload QName; confirm `@Endpoint` is loaded in context |
| Server mock passes yet HTTP returns `404` | Servlet URL differs from `/ws`, extra context path, or route not registered | Check servlet mapping, HTTP logs, and test URL |
| `No endpoint mapping found` or unexpected SOAP Fault | Request local part or namespace disagrees with contract | Compare XSD QName against live payload; capture failing request XML |
| JAXB marshal/unmarshal failure | Missing context path, wrong generated package, `JAXBElement` root wrapper, namespace mismatch | Verify JAXB context and XSD-generated `ObjectFactory` |
| `MockWebServiceServer` never sees the request | Gateway uses a different `WebServiceTemplate` or skips calling the template | Ensure identical template instance; always call `verify()` in tests |
| Payload assertion fails despite identical-looking text | Different namespace, missing/extra node, wrong order, optional value mismatch | Inspect XMLUnit diff; check QNames and XSD instead of plain strings |
| Mock Fault passes yet live env returns HTTP 401 | Client omits credentials/certificates, filter blocks before Spring-WS | Check security chain, TLS/mTLS, headers, and server logs |
| Flaky HTTP tests | Fixed port, shared mutable test data, overly tight timeouts | Use `RANDOM_PORT`, isolated test data, and sensible timeouts |
| CI hangs calling external services | Mock attached to wrong template; default URI points to real host | Inspect sender/template instance; block outbound network in mock suites where possible |

Do not abuse `@SpringBootTest(webEnvironment = RANDOM_PORT)` to hide problems by inflating timeouts; keep **a few targeted HTTP tests** alongside comprehensive mock tests for business branches. If the live service includes XSD validation, security interceptors, or SOAP Fault resolvers, include that same configuration in the relevant tests. Overly stripped-down test configurations can pass green while skipping the very components you need to prove.

## 8. Practice Lab with Completion Criteria

Work through the steps in order so failures in each layer are easy to isolate:

1. **Create the contract and endpoint:** use the `GetOrderRequest`/`GetOrderResponse` XSD, generate JAXB classes, map `@PayloadRoot` to `urn:example:orders:v1`, and register the `/ws/*` servlet. Confirm the app starts and discovers the endpoint.
2. **Create shared fixtures:** keep the request payload, response payload, and SOAP 1.1 Envelope for `ORD-42`. Ensure namespaces and element order match the XSD.
3. **Run the server mock:** write `OrderEndpointMockTest`, mocking `OrderQueryService` to return `CONFIRMED`. Assert `noFault`, XML response payload, and service invocation. Add an invalid-request test after enabling the validation interceptor.
4. **Run the client mock:** write `OrderSoapGatewayTest`, configuring `MockWebServiceServer` before invoking the gateway. Verify the outgoing request, read the unmarshalled response, test a Sender/Receiver Fault, and always call `verify()`.
5. **Run HTTP transport tests:** write `OrderSoapHttpIT` with `RANDOM_PORT`; send the Envelope via `HttpClient` to `/ws`, asserting status, `Content-Type`, and XPath into the body. Deliberately alter `Content-Type` or namespace to observe how errors differ.
6. **Add enterprise cases:** SOAP Fault with `detail`, requests from an older WSDL/XSD version, `SOAPAction`, business headers, validation, certificates/WS-Security as required by the module. Run against an integration environment when testing TLS and real partner compatibility.

Example commands to run each tier with Gradle in Windows PowerShell (only when Gradle test tasks are configured in the project):

```powershell
.\gradlew.bat test --tests "*OrderEndpointMockTest"
.\gradlew.bat test --tests "*OrderSoapGatewayTest"
.\gradlew.bat test --tests "*OrderSoapHttpIT"
```

`*IT` tests may be configured under a separate `integrationTest` task. If the project splits test source sets or tasks, run the corresponding task and `--tests` filter rather than assuming `test` executes integration suites automatically.

**A passing test suite** must prove: the server accepts the right QName/payload and returns a compliant SOAP response; the client marshals/unmarshals accurately and handles SOAP Faults; the endpoint works over real HTTP; and schema, namespace, HTTP status, and security misconfigurations are caught at the appropriate testing tier. Mocks give fast feedback and pinpoint bugs; transport tests ensure the integration flow does not break at network or protocol boundaries.

## 9. Self-Assessment Questions

1. Why does `MockWebServiceClient` fail to prove the endpoint is exposed at the expected HTTP URL even when `@PayloadRoot` tests pass?
2. What happens if `MockWebServiceServer` is attached to a different `WebServiceTemplate` instance than the one the gateway actually uses?
3. Why can asserting an XML string with `contains("CONFIRMED")` miss namespace errors or contract structure violations?
4. If a SOAP 1.1 request is sent with `application/soap+xml` instead of `text/xml`, which layer would you inspect first?
5. When a server requires mTLS and WS-Security, what parts do the three test tiers in this lesson prove, and what requires an environment with real certificates and transport?
6. When a request missing a required element is still processed successfully by an endpoint, which interceptor or schema validation settings should you inspect?
7. Which test detects a partner SOAP Fault mishandled by the client, and which test catches an HTTP 401 occurring before any SOAP response is produced?

Once you can answer these questions, you will know how to choose the right tools and scope to build a contract-first SOAP test suite with Spring Web Services that delivers real value in enterprise system integration.
