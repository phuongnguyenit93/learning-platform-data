# MockWebServiceClient and Creating a Client from ApplicationContext

## 1. Role of MockWebServiceClient in SOAP server testing

**Spring Web Services (Spring-WS)** builds SOAP services contract-first: XSD defines the payload structure, WSDL describes messages/operations/bindings, JAXB maps XML to Java objects, and endpoints handle business logic. When testing the server, simply calling an endpoint's Java method directly is usually not enough: that approach bypasses XML payloads, namespaces/QNames, SOAP Envelopes, endpoint mappings, message factories, and response serialization.

`MockWebServiceClient` belongs to the `org.springframework.ws.test.server` package and is the entry point for **server-side integration tests**. It constructs a SOAP request message, sends it to the configured `WebServiceMessageReceiver` (usually `MessageDispatcher`) so Spring-WS resolves the endpoint and processes the request, and then lets the test verify the response.

With `MockWebServiceClient.createClient(ApplicationContext)`, a test can pull configuration from an existing Spring `ApplicationContext`. This is convenient when you want to verify that endpoint beans, mappings, adapters, interceptors, and the message factory work together as configured on the server. The API also supports `createClient(WebServiceMessageReceiver, WebServiceMessageFactory)` when a test provides its own explicit receiver and message factory.

Importantly, this is an **in-memory message-processing pipeline test**: it does not start an HTTP server, open sockets, or test TLS, a servlet container, a reverse proxy, or real networking. Therefore, `MockWebServiceClient` is suited for testing endpoint/server configuration and SOAP message semantics; you still need HTTP/container integration tests for behavior at the transport boundary.

### Learning objectives

After this lesson, you will be able to:

1. Explain how `MockWebServiceClient` differs from unit tests calling endpoint methods directly and from HTTP integration tests.
2. Create a client from an `ApplicationContext` or an explicit receiver and message factory.
3. Use `RequestCreators` to build SOAP requests from XML `Source`s.
4. Use `ResponseMatchers` to verify payloads, XSD validity, XPath expressions, SOAP headers/envelopes, and Faults.
5. Write tests for `@PayloadRoot`, namespaces, SOAPAction, endpoint adapters, and interceptors.
6. Verify SOAP 1.1/1.2 behavior, request headers, attachments, and relevant response metadata.
7. Separate domain tests, Spring-WS message pipeline tests, and HTTP transport tests.
8. Manage test data, external dependencies, ApplicationContext caching, and parallel execution.
9. Identify what `MockWebServiceClient` cannot prove.
10. Build a reliable test suite for a SOAP server.

## 2. Direct endpoint test, MockWebServiceClient, or real HTTP?

These three test layers complement each other:

| Test style | Path exercised | Best suited for verifying |
|---|---|---|
| Unit test calling endpoint method | Java method → domain collaborators | Business rules, validation, orchestration |
| `MockWebServiceClient` | SOAP message → Spring-WS receiver/dispatcher → endpoint mapping/adapter/endpoint → SOAP response | XML/QName, mappings, interceptors, marshalling, and SOAP Faults |
| HTTP integration test | TCP/HTTP → servlet/container/filter/TLS (if configured) → Spring-WS → endpoint | URL, HTTP headers/status, servlet wiring, TLS, proxy, and transport |

For example, an endpoint method might work when invoked directly in Java, yet a SOAP payload with the wrong namespace causes `@PayloadRoot` to fail to locate the operation. A unit test will not catch that; `MockWebServiceClient` can, because it routes the message through the dispatcher.

Conversely, a passing `MockWebServiceClient` test does not prove the application is deployed at the right URL, that the SOAP servlet is mapped to `/ws/*`, that the HTTPS certificate is valid, or that a reverse proxy forwards headers properly. Those belong in HTTP/container tests.

**A sound strategy:** test business logic fast at the unit layer; test the contract and Spring-WS message pipeline with `MockWebServiceClient`; run targeted HTTP end-to-end tests to verify transport and deployment.

## 3. How MockWebServiceClient works

Processing flow:

```mermaid
flowchart LR
    T["JUnit test"] --> C["MockWebServiceClient"]
    C --> RC["RequestCreator"]
    RC --> MF["WebServiceMessageFactory"]
    MF --> M["SOAP WebServiceMessage"]
    M --> R["WebServiceMessageReceiver"]
    R --> D["MessageDispatcher"]
    D --> MAP["Endpoint mapping"]
    MAP --> AD["Endpoint adapter"]
    AD --> EP["@Endpoint"]
    EP --> DS["Domain service"]
    EP --> RESP["SOAP response / Fault"]
    RESP --> C
    C --> MATCH["ResponseMatcher assertions"]
```

Components:

- `RequestCreator` builds the request message from the message factory.
- `WebServiceMessageFactory` creates the appropriate SOAP message.
- `WebServiceMessageReceiver` receives the request; typically `SoapMessageDispatcher`.
- The dispatcher selects the endpoint mapping, endpoint adapter, and endpoint method.
- The endpoint handles the business request and returns a payload or Fault.
- `ResponseMatcher` inspects the response message and throws an assertion failure if expectations are not met.

### 3.1. Two factory methods

`MockWebServiceClient` provides two ways to create a client:

| Factory | When to use |
|---|---|
| `createClient(ApplicationContext)` | When you want receiver/message factory configuration from a Spring context, closely matching the configured server context |
| `createClient(WebServiceMessageReceiver, WebServiceMessageFactory)` | When you want to supply an explicit receiver and message factory without pulling them from a context |

With the `ApplicationContext` factory method, Spring-WS looks up `WebServiceMessageReceiver` and `WebServiceMessageFactory` in the context. If no receiver is found, the implementation creates a default `SoapMessageDispatcher`; if no factory is found, it creates a default `SaajSoapMessageFactory`. However, a default dispatcher does not magically conjure up unregistered endpoint beans, mappings, or adapters. The test must configure an appropriate application context so endpoints can actually be resolved.

This is a key detail: `createClient(applicationContext)` does not mean "automatically initialize the entire production configuration" or auto-scan the whole project. It relies strictly on the context passed to it.

## 4. Test dependencies and version namespaces

`MockWebServiceClient` lives in the Spring-WS test module. With Maven, add a test-scoped dependency matching the exact Spring-WS version in use:

```xml
<dependency>
    <groupId>org.springframework.ws</groupId>
    <artifactId>spring-ws-test</artifactId>
    <scope>test</scope>
</dependency>
```

Manage versions through the Spring-WS or Spring Boot dependency management your project already uses; avoid adding an independent version that causes `spring-ws-core`, `spring-ws-test`, and Spring Framework to drift out of sync.

With Gradle:

```kotlin
dependencies {
    testImplementation("org.springframework.ws:spring-ws-test")
}
```

Examples targeting Java 17+/Spring Framework 6+/Spring-WS 4.x may use `jakarta.*` for Jakarta EE APIs. The Spring-WS test package and `ApplicationContext` types remain under Spring APIs; do not confuse Jakarta XML Web Services/JAX-WS with Spring-WS. Legacy projects may be on the `javax.*` generation; all Spring modules and XML/SOAP providers must align on the same dependency line.

## 5. Preparing an ApplicationContext for server-side tests

When using `createClient(ApplicationContext)`, use **a context that contains the server-side Spring-WS beans**. In classic configurations, those beans live in the `MessageDispatcherServlet` context; in Spring Boot or Java configuration, the test context must import or scan the proper endpoint configuration.

A simple layout:

```text
src/main/java/
  com/example/orders/
    endpoint/
      OrdersEndpoint.java
    service/
      OrderApplicationService.java
    ws/
      OrdersWsConfiguration.java

src/main/resources/
  xsd/
    orders.xsd

src/test/java/
  com/example/orders/
    endpoint/
      OrdersEndpointTest.java
```

Beans typically needed:

- `@Endpoint` beans or equivalent endpoint objects.
- Appropriate endpoint mappings, such as annotation-driven payload root mapping.
- Endpoint adapters supporting annotations like `@PayloadRoot`, `@RequestPayload`, and `@ResponsePayload`.
- `WebServiceMessageFactory`, typically SAAJ or an equivalent factory.
- Marshaller/unmarshaller if the endpoint adapter uses JAXB.
- Interceptors, validators, exception resolvers, and related collaborators.

You do not need an HTTP server configuration just to use `MockWebServiceClient`. However, if the context imports a configuration containing a `ServletContext`, container startup hooks, real network clients, or a real message broker, the test may pull in those dependencies. Keep the test context minimal enough to stay focused, while retaining every server message pipeline component your test aims to verify.

### 5.1. Example Java configuration for an endpoint

```java
package com.example.orders.ws;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@EnableWs
@Configuration
public class OrdersWsConfiguration {

    @Bean
    public SaajSoapMessageFactory messageFactory() {
        return new SaajSoapMessageFactory();
    }

    @Bean
    public OrdersEndpoint ordersEndpoint(OrderApplicationService service) {
        return new OrdersEndpoint(service);
    }
}
```

This illustrates the role of the beans, not a complete server configuration for every version. `@EnableWs` and Spring-WS infrastructure register endpoint adapters and mappings in the supported way; avoid declaring duplicate beans that conflict with auto-registered infrastructure. If you use XML configuration, Spring Boot auto-configuration, or a dedicated servlet context, keep a single consistent configuration source.

### 5.2. Context importing endpoint dependencies

In a test, the domain service can be a real bean or a mock depending on the goal:

- Use the real service when you want to verify orchestration and service logic in the same test.
- Use a Mockito mock when you only want to verify message → endpoint → collaborator invocation.
- Use a real repository/database in separate integration tests to verify transaction and query behavior.
- Never mock `MessageDispatcher`, endpoint mappings, or the message factory in tests meant to verify those very components.

`MockWebServiceClient` only exercises beans loaded into the context. If an endpoint relies on a validator or interceptor that the test configuration accidentally omits, tests can pass while the production pipeline fails. Conversely, loading the entire production context can be heavy and hard to control. Document clearly which context slice each test represents.

## 6. Creating MockWebServiceClient from ApplicationContext

The common pattern is to inject the Spring context into the test and call `MockWebServiceClient.createClient(applicationContext)` once per test instance/context.

### 6.1. JUnit 5 example with Spring TestContext

```java
package com.example.orders.endpoint;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

import javax.xml.transform.Source;

import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;
import static org.springframework.ws.test.server.ResponseMatchers.noFault;

@SpringJUnitConfig(OrdersWsTestConfiguration.class)
class OrdersEndpointTest {

    @Autowired
    private ApplicationContext applicationContext;

    private MockWebServiceClient mockClient;

    @BeforeEach
    void setUp() {
        mockClient = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void submitsOrder() throws Exception {
        Source request = new StringSource("""
            <ord:SubmitOrderRequest
                xmlns:ord="https://example.org/orders/v1">
                <ord:requestId>REQ-1001</ord:requestId>
                <ord:customerId>C-42</ord:customerId>
            </ord:SubmitOrderRequest>
            """);

        Source expected = new StringSource("""
            <ord:SubmitOrderResponse
                xmlns:ord="https://example.org/orders/v1">
                <ord:orderId>ORD-9001</ord:orderId>
                <ord:status>ACCEPTED</ord:status>
            </ord:SubmitOrderResponse>
            """);

        mockClient.sendRequest(withPayload(request))
            .andExpect(noFault())
            .andExpect(payload(expected));
    }
}
```

Imports in the example illustrate how to write the test. `Source` comes from the Java XML transform API; `StringSource` is a Spring XML utility. Packages and versions must match your project's dependency line.

### 6.2. Explicit test context

```java
package com.example.orders.endpoint;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;

@Configuration
@EnableWs
class OrdersWsTestConfiguration {

    @Bean
    OrderApplicationService orderApplicationService() {
        return request -> new OrderResult("ORD-9001", "ACCEPTED");
    }

    @Bean
    OrdersEndpoint ordersEndpoint(OrderApplicationService service) {
        return new OrdersEndpoint(service);
    }
}
```

This is a simple fake service for deterministic results, not a domain implementation. `@EnableWs` provides the Spring-WS infrastructure for endpoint annotations. If the production server uses interceptors, validators, a JAXB marshaller, or custom exception resolvers, the test configuration must import those configurations whenever the test aims to verify them.

### 6.3. Lifecycle and test isolation

Creating the client in `@BeforeEach` ensures each test method gets a client bound to the proper context. You do not need to recreate the client before every matcher or treat it as a JVM-wide singleton. Because Spring TestContext caches contexts, singleton beans and configuration can be shared across tests; reset mock interactions and mutable test data so state does not leak between tests.

## 7. Creating a client with WebServiceMessageReceiver and WebServiceMessageFactory

Not every test needs a full `ApplicationContext`. When you already have a receiver and message factory, use the factory overload:

```java
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.ws.soap.server.SoapMessageDispatcher;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

SaajSoapMessageFactory messageFactory = new SaajSoapMessageFactory();
messageFactory.afterPropertiesSet();

SoapMessageDispatcher dispatcher = new SoapMessageDispatcher();

// Configure endpoint mappings/adapters/endpoints on the dispatcher
// using the supported Spring-WS infrastructure of the application.

MockWebServiceClient client =
    MockWebServiceClient.createClient(dispatcher, messageFactory);
```

This overload works well when a test manages its own receiver and factory. However, it does not automatically load endpoints, adapters, mappings, or interceptors from a Spring context; you must configure everything completely before sending requests. If the test goal is to verify Spring bean wiring, use `createClient(ApplicationContext)`.

| Which factory to choose? | Reason |
|---|---|
| ApplicationContext | Testing the loaded Spring server configuration |
| Receiver + MessageFactory | Testing a manually assembled pipeline with less Spring context overhead |

### 7.1. Two concepts not to confuse

- `WebServiceMessageReceiver` is the component that receives and processes SOAP messages. In a Spring-WS server, it is typically a `MessageDispatcher`.
- `WebServiceMessageFactory` creates the corresponding message abstraction; for example, the SAAJ factory creates SOAP messages using the configured SOAP implementation/provider.

Never pass a client-side `WebServiceTemplate` to this factory overload. `MockWebServiceClient` tests the **server receiver**; to test an outgoing SOAP client, Spring-WS provides a different tool, `MockWebServiceServer`.

## 8. RequestCreators: building incoming SOAP requests

`sendRequest(...)` accepts a `RequestCreator`. This is a strategy interface that creates a `WebServiceMessage` using the client's message factory. Spring-WS provides `RequestCreators.withPayload(Source)` to construct a request from a SOAP payload source.

### 8.1. Creating a payload with StringSource

```java
import javax.xml.transform.Source;
import org.springframework.xml.transform.StringSource;

Source requestPayload = new StringSource("""
    <ord:SubmitOrderRequest
        xmlns:ord="https://example.org/orders/v1">
        <ord:requestId>REQ-1002</ord:requestId>
        <ord:customerId>C-84</ord:customerId>
    </ord:SubmitOrderRequest>
    """);

mockClient.sendRequest(withPayload(requestPayload))
    .andExpect(noFault());
```

`Source` belongs to the Java SE XML transform API. In Spring-WS 4.x, XML transform types did not move to a Jakarta namespace. `StringSource` is a Spring XML utility well suited for short XML fixtures in tests.

### 8.2. XML fixtures in Resource files

When requests are long or reused, store fixtures in test resources:

```text
src/test/resources/
  soap/
    requests/
      submit-order.xml
    responses/
      submit-order-response.xml
    faults/
      invalid-order-fault.xml
```

Load the resource into a `Source` using Spring XML utilities or the XML parser used by your test project. Keep fixtures UTF-8 encoded, with explicit namespaces, and avoid relying on whitespace or attribute ordering beyond what the contract requires.

### 8.3. Payload vs SOAP Envelope

`withPayload(Source)` expects an XML payload—that is, the content inside the SOAP Body. The helper creates the SOAP message and places the payload into the body. If a test needs to verify exact Envelope/Header structures or control the SOAP version, build a full envelope via an appropriate request creator or a custom `RequestCreator`.

Never nest a SOAP Envelope inside `withPayload`; if you pass an entire Envelope as the payload, the message will contain an Envelope inside the Body and endpoint mappings will not see the expected operation QName.


## 9. ResponseMatchers: verifying the response

`sendRequest(...)` returns `ResponseActions`, on which the test chains `andExpect(ResponseMatcher)`. You can chain multiple matchers so a single test checks several aspects of the response.

Official matchers in Spring-WS 4.1.x:

| Matcher | What it verifies |
|---|---|
| `payload(Source/Resource)` | The response SOAP Body contains the expected XML payload |
| `validPayload(Resource schema, ...)` | The payload validates against one or more XSD schemas |
| `xpath(expression)` | An XPath expression exists, does not exist, or evaluates to a value |
| `soapHeader(QName)` | The SOAP Header contains a header with the expected QName |
| `soapEnvelope(Source/Resource)` | The entire SOAP Envelope matches the expected fixture |
| `noFault()` | The response does not contain a SOAP Fault |
| `clientOrSenderFault()` | SOAP 1.1 Client or SOAP 1.2 Sender Fault |
| `serverOrReceiverFault()` | SOAP 1.1 Server or SOAP 1.2 Receiver Fault |
| `mustUnderstandFault()` | MustUnderstand Fault |
| `versionMismatchFault()` | VersionMismatch Fault |

Matchers can be combined:

```java
mockClient.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expectedResponse))
    .andExpect(validPayload(orderResponseSchema));
```

Use the narrowest matcher that satisfies the contract. `payload` focuses on the Body; `soapEnvelope` checks Envelope/Header/Body together and can be sensitive to header or namespace differences; `validPayload` checks schema validity without proving business correctness. A schema-valid response can still contain the wrong order ID for a request.

### 9.1. XPath assertions with namespaces

XPath is useful when you only need to inspect a specific field:

```java
import java.util.Map;

mockClient.sendRequest(withPayload(request))
    .andExpect(xpath(
        "/ord:SubmitOrderResponse/ord:status",
        Map.of("ord", "https://example.org/orders/v1"))
        .evaluatesTo("ACCEPTED"));
```

Even when XML uses a default namespace, XPath should still bind an explicit prefix. The XPath prefix is an alias declared by the test; it does not need to match the lexical prefix in the SOAP XML, as long as the namespace URI matches the contract.

XPath expectations support node and value checks depending on the API. Check IDE code completion or Javadoc for your exact version for overloads and matcher methods such as `exists()`, `doesNotExist()`, or `evaluatesTo(...)`. Avoid overly broad XPath expressions that might accidentally match a same-named node in a different namespace.

### 9.2. Verifying SOAP Headers

`soapHeader(QName)` verifies that the response contains a header with the expected QName:

```java
import javax.xml.namespace.QName;

QName correlationHeader =
    new QName("https://example.org/common/v1", "CorrelationId");

mockClient.sendRequest(withPayload(request))
    .andExpect(soapHeader(correlationHeader))
    .andExpect(noFault());
```

This matcher checks for header presence; if you need to check its value, actor/role, mustUnderstand, or XML contents, add an XPath/full-envelope assertion or a custom matcher. A header QName is a pair of namespace URI + local part, not just a display name.

### 9.3. Verifying the entire SOAP Envelope

When the contract specifies exact SOAP Headers, namespaces, Body, and Fault shape, use `soapEnvelope(Source)`:

```java
Source expectedEnvelope = new StringSource("""
    <soap:Envelope
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        xmlns:ord="https://example.org/orders/v1">
      <soap:Header>
        <ord:CorrelationId>corr-1001</ord:CorrelationId>
      </soap:Header>
      <soap:Body>
        <ord:SubmitOrderResponse>
          <ord:orderId>ORD-9001</ord:orderId>
          <ord:status>ACCEPTED</ord:status>
        </ord:SubmitOrderResponse>
      </soap:Body>
    </soap:Envelope>
    """);

mockClient.sendRequest(withPayload(request))
    .andExpect(soapEnvelope(expectedEnvelope));
```

SOAP 1.1 and 1.2 use different Envelope namespaces; fixtures must match the actual message factory and protocol. If you only care about the Body, prefer `payload` so tests do not couple tightly to serialization details outside the contract.

### 9.4. XMLUnit placeholders and XML comparison

Spring-WS payload and envelope matchers support XMLUnit placeholders as documented. Placeholders are useful when a response contains timestamps, UUIDs, or dynamic values. However, do not turn every field into a wildcard: tests must still assert business-critical values such as amounts, customer IDs, order statuses, and namespaces.

If you need rule-based comparisons (ignoring a technical attribute, or comparing unordered child elements semantically), you can use XMLUnit directly or write a custom matcher; document clearly why those differences are outside the contract.

## 10. Verifying the request reaches the right endpoint

A happy-path response assertion alone does not always prove the right endpoint method was invoked. An endpoint mapping could match the wrong namespace/localPart, or a fallback mapping might return a similar response.

Use a mock collaborator to verify the exact invocation while still sending real XML through the dispatcher:

```java
@ExtendWith(MockitoExtension.class)
class OrdersEndpointMessageTest {

    @Mock
    private OrderApplicationService service;

    @InjectMocks
    private OrdersEndpoint endpoint;

    // This test style is a unit test of the endpoint method;
    // it does not exercise the Spring-WS dispatcher by itself.
}
```

The snippet above illustrates mocking the service/endpoint, whereas to test the dispatcher, the endpoint must be registered in the Spring context and the client created from that context. Example assertion in an integration test:

```java
when(service.submit(any(SubmitOrderRequest.class)))
    .thenReturn(new OrderResult("ORD-9001", "ACCEPTED"));

mockClient.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(xpath(
        "/ord:SubmitOrderResponse/ord:orderId",
        Map.of("ord", "https://example.org/orders/v1"))
        .evaluatesTo("ORD-9001"));

verify(service).submit(argThat(
    value -> "REQ-1001".equals(value.getRequestId())));
```

Make sure the mocked service is the actual bean injected into the endpoint. If you instantiate an endpoint separately with `@InjectMocks` while the context uses a different endpoint bean, your assertions will not observe the instance called by the dispatcher.

### 10.1. Negative endpoint mapping tests

Send payloads with QNames that have the wrong namespace or local part:

- Request with matching localPart but wrong namespace.
- Request with matching namespace but an unsupported operation.
- Request with a root element different from any mapping.
- Mismatched SOAPAction (if the mapping uses SOAPAction).

Verify the mapping failure/Fault per your configuration and assert that the domain service is never called. This catches overly broad fallback mappings or endpoints accidentally handling operations outside the contract.

### 10.2. Testing SOAPAction and mappings

SOAPAction depends on the binding/version/profile; endpoint mappings may route by payload root QName or SOAP action depending on configuration. Do not assume every endpoint method checks SOAPAction. If action is part of the interoperability contract, construct requests with the action header/property for your message factory/profile and test it explicitly; add an HTTP test if behavior relies on HTTP headers outside the message abstraction.


## 11. Testing XSD validation and JAXB mapping

`validPayload(schemaResource)` checks whether the response payload conforms to an XSD. This catches output contract errors: missing required elements, wrong datatypes, wrong namespaces, or element ordering violating the schema.

Example:

```java
import org.springframework.core.io.ClassPathResource;

mockClient.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(validPayload(
        new ClassPathResource("xsd/orders-response.xsd")));
```

The `validPayload` matcher accepts a schema `Resource` and can accept additional schemas to resolve imports/includes. Ensure test XSD fixtures share the same encoding and namespaces as the published schema. XSD validation alone does not prove that request/response data maps to the right business objects or that business rules are correct.

### 11.1. Request validation is not the default response matcher

`ResponseMatchers.validPayload` validates the **response payload**. To ensure the endpoint rejects schema-invalid requests, configure request validation in the server pipeline, send a schema-invalid request, and assert both the Fault/exception and that the domain service is never invoked.

Never infer "response is XSD-valid" means "request is also validated". Both directions can use different schemas and validators.

### 11.2. Testing namespaces, element order, and optional fields

Common pitfalls with JAXB/XSD:

- Java packages generated from a different target namespace than the XML fixture.
- Root element requires a `JAXBElement`, but the test sends an object not declared as a global element.
- Case-sensitive local part mismatches.
- Element ordering violating `xs:sequence`.
- Optional elements serialized as empty elements when the contract expects them omitted.
- Confusing `nillable` and `minOccurs` semantics.
- Decimal/date/time timezones serialized in an unexpected format.
- Schema imports/includes failing to resolve on the test classpath.

Tests should use realistic XML payloads and schema matchers; when checking Java mapping, verify the collaborator receives objects with the expected fields. Avoid snapshotting entire XML documents if what really matters is contract semantics.

## 12. Testing SOAP Faults

Spring-WS `ResponseMatchers` provides matchers for standard Fault categories:

| Matcher | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| `clientOrSenderFault()` | Client | Sender |
| `serverOrReceiverFault()` | Server | Receiver |
| `mustUnderstandFault()` | MustUnderstand | MustUnderstand |
| `versionMismatchFault()` | VersionMismatch | VersionMismatch |

Example when a request is invalid per the business contract and the endpoint returns a Sender/Client Fault:

```java
mockClient.sendRequest(withPayload(invalidRequest))
    .andExpect(clientOrSenderFault());
```

You can pass the expected fault string/reason to overloads that support it:

```java
mockClient.sendRequest(withPayload(invalidRequest))
    .andExpect(clientOrSenderFault("Invalid order request"));
```

### 12.1. SOAP Fault detail and contract

Fault category matchers check the fault code/category and optionally the reason text; they do not replace inspecting the full detail XML when the contract defines a structured fault detail.

If the WSDL/XSD defines a detail element, use XPath or a full SOAP Envelope matcher to verify:

- Fault code QName matches the SOAP version.
- Fault reason/string has stable wording per the contract.
- Detail root element has the right namespace/localPart.
- Required detail fields are present with the right types.
- No stack traces, database URLs, or internal class names are leaked.

Do not assert full runtime-generated exception messages if that text varies across JDKs, providers, or locales. Prefer fault codes, contract-defined reasons, and meaningful detail fields.

### 12.2. MustUnderstand and VersionMismatch

For Headers marked `mustUnderstand`, tests should send a SOAP message with the header block's namespace/role and flag set; `mustUnderstandFault()` checks the outcome. To prove a custom interceptor or endpoint handles the header, test it within the real server pipeline context.

VersionMismatch usually involves an incompatible Envelope namespace/version. Build actual SOAP 1.1 and 1.2 messages rather than just swapping an XML prefix; SOAP version is determined by the Envelope namespace and message factory/protocol behavior.

## 13. Testing SOAP Headers, roles, and mustUnderstand

SOAP Headers can carry correlation IDs, tenants, WS-Addressing, WS-Security, or other metadata. Header tests should verify both QNames and pipeline behavior.

Example Header structure:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="https://example.org/orders/v1">
  <soap:Header>
    <ord:CorrelationId>corr-1001</ord:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:SubmitOrderRequest>
      <ord:requestId>REQ-1001</ord:requestId>
    </ord:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

You can verify header presence with `soapHeader(QName)`. To test that an endpoint or handler uses the correlation value, verify the collaborator receives the expected metadata or write a custom matcher/receiver assertion. Headers may be read by an interceptor rather than the endpoint itself, so identify which layer owns the behavior.

### 13.1. Role/actor and mustUnderstand

SOAP 1.1 uses `actor`; SOAP 1.2 uses `role`. A header block may target a specific intermediary or receiver. Important tests:

- Is a header targeted at the ultimate receiver processed?
- Is a header not targeted at the server's role ignored per protocol rules?
- Does an unhandled header marked `mustUnderstand` produce a Fault?
- Does the interceptor consume/mark the header as understood properly?
- Do SOAP 1.1 and 1.2 behave differently if required by the contract?

A matcher checking only whether a header QName exists does not prove role/mustUnderstand semantics. Use full-envelope requests + Fault matchers to test that behavior.

## 14. Testing interceptors, validators, and exception resolvers

In Spring-WS, interceptors can inspect requests before the endpoint, attach headers, record audit events, verify security, or transform responses. `MockWebServiceClient.createClient(applicationContext)` is especially useful when the context includes real interceptors.

Sample test cases:

| Component | Scenario | Expected outcome |
|---|---|---|
| Payload validation interceptor | XSD-invalid request | Rejected/Fault before domain layer |
| Security interceptor | Invalid signature/token | Rejected; service is not called |
| Locale/tenant interceptor | Valid header | Context propagated properly |
| Audit interceptor | Request received | Audit event recorded per policy |
| Response interceptor | Adds correlation/metadata | Response header matches contract |
| EndpointExceptionResolver | Mapped domain exception | Expected SOAP Fault code/detail |

### 14.1. Verifying interceptor effects

Mocking collaborators makes it easy to confirm an interceptor called a security or audit service, while still routing the message through `MockWebServiceClient` to ensure it is wired into the pipeline:

```java
mockClient.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expectedResponse));

verify(auditService).record(
    argThat(event -> "SubmitOrder".equals(event.operation())));
```

For rejected requests:

```java
mockClient.sendRequest(withPayload(unsignedOrInvalidRequest))
    .andExpect(clientOrSenderFault());

verifyNoInteractions(orderApplicationService);
```

The exact Fault type depends on the interceptor/resolver and SOAP version. Do not hardcode Sender/Client Fault if your standard implementation returns a Server/Receiver Fault or a custom fault detail; assert according to your chosen contract.

### 14.2. Interceptor order

When multiple interceptors are configured, ordering can matter: correlation extraction before auditing, authentication before authorization, validation before business execution. Tests should prove outcomes/interactions in the required order whenever order is a requirement. Avoid asserting the internal ordering of all interceptors if no behavioral contract depends on it.

### 14.3. Security interceptors and limits of in-memory testing

`MockWebServiceClient` can test WSS4J interceptors and message-level security when they are registered and receive real SOAP messages in the context. However, it does not replace testing TLS/mTLS, truststore file permissions, HSMs, hostname validation, or gateway security. When using real cryptographic material, keys and fixtures must be dedicated to testing—never commit production private keys.


## 15. SOAP 1.1, SOAP 1.2, and message factories

The SOAP version determines the Envelope namespace, Fault structure, content type/serialization, and protocol behavior. `MockWebServiceClient` uses the `WebServiceMessageFactory` from the context or the one passed in; therefore, tests must construct and expect messages matching the version supported by the service.

| Property | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Common Fault code for request errors | Client | Sender |
| Common Fault code for server errors | Server | Receiver |
| MustUnderstand | Yes | Yes, with SOAP 1.2 semantics |
| HTTP Content-Type | Usually `text/xml` | `application/soap+xml` |

In-memory tests do not verify the HTTP `Content-Type` header returned by a web server. They verify how the SOAP message factory and dispatcher parse and construct responses. If an endpoint must support both SOAP 1.1 and 1.2, create a test context/message factory for each version and verify the corresponding Envelopes and Faults.

Never assume a test using a SOAP 1.1 fixture proves SOAP 1.2 support.

## 16. Attachments, MTOM, and custom message assertions

SOAP messages may contain MIME attachments or use MTOM/XOP to optimize binary payloads. When an operation uses attachments:

- Configure the message factory appropriately for attachments/MTOM.
- Build request messages containing both payload and attachment via compatible APIs/message factories.
- Verify the endpoint reads the expected attachment content, content type, and Content-ID.
- Check response attachments similarly if the server returns files/binary responses.
- Test large payload sizes and resource cleanup at the integration layer.

`withPayload(Source)` focuses on building the Body payload; it cannot express every MIME multipart/MTOM use case. For attachments, use a custom `RequestCreator` to build the `WebServiceMessage` and attach parts via the SOAP message API; or use an HTTP integration test when you need to verify wire-level MIME formatting over transport.

### 16.1. Do not use payload matchers for attachment bytes

`payload` inspects the XML payload, not attachment contents. To verify attachments, read attachments from the response SOAP message using the message implementation's API or a custom matcher; check content ID, media type, byte length, and checksum. Do not log binary bytes.

### 16.2. Custom RequestCreator

`RequestCreator` is a strategy interface for building request messages. When built-in helpers are insufficient, you can implement it yourself:

`F`java
import java.io.IOException;
import javax.xml.transform.Source;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.test.server.RequestCreator;

final class EnvelopeRequestCreator implements RequestCreator {

    private final Source payload;

    EnvelopeRequestCreator(Source payload) {
        this.payload = payload;
    }

    @Override
    public WebServiceMessage createRequest(
            WebServiceMessageFactory messageFactory) throws IOException {

        WebServiceMessage message = messageFactory.createWebServiceMessage();
        message.getPayloadResult(); // write XML payload using a Transformer
        return message;
    }
}
`F`

This is a skeleton illustrating the interface; a real implementation must use a `Transformer`/XML writer to write the `Source` into the payload result, handle `IOException`/`TransformerException`, and construct SOAP headers/attachments according to message type. Do not treat the placeholder above as a complete copy-paste implementation.

### 16.3. Custom ResponseMatcher

`ResponseMatcher` receives both the request and response messages and can throw `AssertionError` when expectations fail. Use it for specialized assertions such as verifying an attachment digest, SOAP metadata, or a response rule not covered by built-in matchers.

```java
import java.io.IOException;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.test.server.ResponseMatcher;

final class ResponseHasExpectedMessageSize implements ResponseMatcher {

    private final long expectedMinimumBytes;

    ResponseHasExpectedMessageSize(long expectedMinimumBytes) {
        this.expectedMinimumBytes = expectedMinimumBytes;
    }

    @Override
    public void match(
            WebServiceMessage request,
            WebServiceMessage response) throws IOException {

        // Read the relevant response representation and assert here.
        // This is intentionally domain-specific.
        if (response == null) {
            throw new AssertionError("SOAP response is missing");
        }
    }
}
```

The matcher above only demonstrates the interface contract and access to the response. To measure bytes accurately, you must define which representation is being measured (full SOAP serialization vs. payload or attachment alone), since serialized Envelope size differs from payload length. Do not write vague "message size" assertions unless defined by the contract.

## 17. Testing with MockWebServiceServer vs MockWebServiceClient

The two class names look similar, yet their purposes are opposite:

| Tool | Tests | Request direction |
|---|---|---|
| `MockWebServiceClient` | Server-side endpoint/message receiver | Test creates request → Spring-WS server processes |
| `MockWebServiceServer` | Client-side `WebServiceTemplate` | `WebServiceTemplate` sends request → mock server expectations verify |

Use `MockWebServiceClient` to test endpoints and the server pipeline. Use `MockWebServiceServer` to verify that your application's SOAP client sends the expected requests, SOAPAction/headers, and handles responses from a mocked endpoint. They complement rather than replace each other.

An end-to-end integration test can pair a SOAP client with a real server (over HTTP or a broker) when you need to prove both sides plus transport. Never use `MockWebServiceClient` to simulate a remote server for `WebServiceTemplate`.

## 18. Test slices, ApplicationContext caching, and isolation

### 18.1. Keeping contexts small yet accurate

Small contexts keep tests fast and independent. An endpoint test can import the endpoint, message factory, mapper, adapter, and relevant interceptors while mocking the domain service. However, when you need to verify production configuration, import the real server configuration or maintain a set of smoke tests using a near-production application context.

Avoid both extremes:

- A context so stripped down that missing interceptors, validators, or adapters cause false passes.
- A context so large that initializing unnecessary databases, brokers, network clients, or cloud SDKs makes tests slow and flaky.

### 18.2. Spring TestContext caching

The Spring TestContext Framework caches `ApplicationContext` instances across test classes that share identical configuration keys. This speeds up execution, but also means singleton beans retain state. When using Mockito mocks, reset stubbings and interactions per lifecycle; when using mutable singleton state, prevent data leakage across tests.

Do not manually close or recreate contexts in every test unless necessary. Test configuration should make clear which beans are fakes/mocks and which match production.

### 18.3. Parallel execution

Tests can run in parallel when:

- Fixtures are read-only or created per test.
- Mocks are not shared unsafely.
- Database state is isolated per test.
- Endpoints/services hold no shared mutable singleton state.
- Tests do not contend over external resources.

If tests must share an application context containing mutable test beans or static state, avoid parallel execution or design explicit isolation. Do not reuse the same request IDs or business keys across tests if a database or idempotency store retains real state.

## 19. What MockWebServiceClient does not test

`MockWebServiceClient` is valuable, but its scope has clear boundaries:

| Not fully proven | Additional testing needed |
|---|---|
| HTTP URL, servlet path, and dispatcher servlet mapping | Embedded server/container HTTP test |
| HTTP headers/status, SOAPAction transport header | HTTP client/server integration |
| TLS, mTLS, hostname verification, and certificate chains | HTTPS test with test keystore/truststore |
| Reverse proxies, ingress, load balancers, gateways | Deployed environment smoke test |
| Network timeouts, retries, connection pooling | Transport/client integration |
| JMS brokers, queues, delivery/replay | Broker integration tests |
| Multipart MIME on the wire over HTTP | HTTP integration with attachments |
| Real HSM/secret managers/production PKI | Security integration tests with test credentials/providers |
| Deployment packaging/context startup in a real container | Application startup/deployment test |

Do not report a passing `MockWebServiceClient` run as "SOAP API end-to-end PASS". State the scope explicitly: Spring-WS message pipeline or endpoint integration.


## 20. Sample test suite for a SubmitOrder endpoint

A solid test suite covers the happy path, contract, negative paths, and side effects. Suppose the `SubmitOrder` operation has request/response XSDs and the endpoint delegates to a domain service.

### 20.1. Happy path

- Send a request XML with the expected namespace/QName.
- Verify no Fault is returned.
- Verify the response payload.
- Validate the response against the schema.
- Verify the business service is called with the exact request ID and customer ID.

### 20.2. Namespace and routing

- Send a root element with the right local name but wrong namespace.
- Send a root element with the right namespace but an unmapped local name.
- Send a wrong action if the mapping uses SOAPAction.
- Verify the domain service is not called when mapping fails.

### 20.3. Validation and business faults

- Missing required element.
- Wrong datatype or facet violation.
- XSD-valid request that fails business validation.
- Service throws a mapped domain exception.
- Verify fault code/reason/detail and ensure no implementation details leak.

### 20.4. Headers and interceptors

- Valid correlation header is propagated to audit/context.
- Missing or invalid header is rejected per policy.
- Unhandled `mustUnderstand` header triggers the expected Fault.
- Invalid security header/Signature is rejected before the endpoint executes.
- Response interceptor adding correlation/metadata is verified via `soapHeader`/XPath.

### 20.5. Transport profile regression

- Test both SOAP 1.1 and 1.2 if the service exposes both.
- Test HTTP path/servlet mapping in a separate HTTP integration suite.
- If the service supports JMS endpoints or attachments/MTOM, maintain dedicated broker/MIME tests.
- Never bake transport-specific assumptions into `MockWebServiceClient` tests and claim wire-level proof.

## 21. Troubleshooting table

| Symptom | Possible cause | What to check |
|---|---|---|
| Endpoint not found | Endpoint bean missing from context or wrong mapping | Context beans, namespace/localPart |
| Client builds, but request never hits mapping | Dispatcher lacks mapping/adapter or configuration wasn't imported | Context config, `@EnableWs`, endpoint adapters |
| `NullPointerException` inside endpoint | Dependency bean not created/injected | Test configuration, constructor injection |
| JAXB marshalling error | Context path or generated root element mismatch | XJC classes, `ObjectFactory`, QName |
| Expected payload mismatch | Namespace/value/element order differs from contract | XML diff, XPath, XSD |
| `validPayload` fails | Response violates XSD or schema imports fail to resolve | Schema resources/classpath/imports |
| XPath does not match | Missing namespace mapping or wrong URI | XPath prefix-to-URI mapping |
| `soapHeader` matcher fails | Wrong header QName or header missing from response | Namespace URI/localPart, message direction |
| Fault matcher fails | SOAP version/code mapping differs from expectation | SOAP 1.1/1.2 Envelope, Fault resolver |
| Tests pass but production fails | Test context omits production interceptors/validators/adapters | Compare context configurations |
| Flaky/non-deterministic failures | Shared singleton mock/state | Reset mocks, isolate test data |
| Test verifies the wrong collaborator | Endpoint instance in context differs from the mock instance being verified | Bean wiring/context injection |
| SOAP 1.2 behaves differently from 1.1 | Message factory/protocol fixture mismatch | Envelope namespace, factory configuration |
| Attachments not asserted | Using payload matcher instead of reading MIME attachments | Custom RequestCreator/Matcher or HTTP test |
| Tests miss URL/TLS issues | Mock client runs in-memory | HTTP/container test |

### Investigation workflow when a test fails

1. Read the first assertion failure reason and the actual SOAP response printed in test output.
2. Inspect the request fixture: Envelope/Body, namespaces, QNames, and SOAP version.
3. Confirm `MockWebServiceClient` is built from the intended `ApplicationContext`.
4. Check the message factory, receiver/dispatcher, mappings, and endpoint adapters.
5. Check the interceptor chain and exception resolvers.
6. Validate the response payload against the XSD, then use XPath to isolate the failing field.
7. Verify the mocked/bean domain collaborator is the exact instance used by the endpoint.
8. If the issue lies outside the in-memory pipeline, move to an HTTP/container integration test.

## 22. Anti-patterns to avoid

### 22.1. Calling the endpoint method directly and calling it a server integration test

Method calls bypass SOAP XML parsing, endpoint mapping, and the dispatcher. Keep unit tests for business logic, but add `MockWebServiceClient` for the message pipeline.

### 22.2. Asserting only HTTP-style status or absence of exceptions

`MockWebServiceClient` does not run over HTTP. Assert SOAP payloads, Faults, headers, and schemas rather than looking for an HTTP status that does not exist at this layer.

### 22.3. Using payload equality for everything

The payload matcher does not verify XSD validity, SOAP headers, security metadata, or attachment bytes. Add matchers suited to each requirement.

### 22.4. Using a test context missing critical interceptors

If the production pipeline includes security, validation, or audit interceptors that the test context omits, passing tests do not prove those interceptors work. Separate minimal unit-slice contexts from a near-production integration context.

### 22.5. Asserting the full SOAP Envelope unnecessarily

SOAP implementations can vary in formatting, prefix ordering, or non-contract metadata. Assert specific payloads, XPath expressions, and headers; reserve full-envelope snapshots for cases where exact wire structure is part of the contract.

### 22.6. Skipping negative paths

An endpoint tested only on the happy path can mis-map QNames or accept invalid requests. Always test namespace mismatches, malformed XML, schema-invalid payloads, unauthorized requests, unknown/mustUnderstand headers, and domain faults.

### 22.7. Sharing mutable mock state across test methods

Spring context caching preserves singleton beans; reset mocks, stubs, and database state. When running in parallel, avoid sharing unsafe mutable state.

## 23. Hands-on lab: testing a SOAP endpoint from ApplicationContext

Build a `SubmitOrder` endpoint from XSD/WSDL and test it with `MockWebServiceClient`.

### Phase A — Prepare the context

1. Define global XSD elements `SubmitOrderRequest` and `SubmitOrderResponse`.
2. Generate JAXB classes and verify namespaces and root elements.
3. Create `OrdersEndpoint` and the `OrderApplicationService` interface.
4. Create a Java test configuration with `@EnableWs`, the endpoint bean, and a mock/fake service.
5. Confirm endpoint mappings, adapters, and message factory are present in the context.
6. Create the test client in `@BeforeEach` using `createClient(applicationContext)`.

### Phase B — Happy path and contract

7. Build a `Source` request from `StringSource` with the right QName and namespace.
8. Send the request using `withPayload`.
9. Assert `noFault`.
10. Assert the response payload with the `payload` matcher.
11. Assert schema compliance with `validPayload`.
12. Assert key fields using XPath with a namespace map.
13. Verify the domain service received the expected request values.

### Phase C — Faults and negative cases

14. Send a request missing required data; verify the server validation Fault.
15. Send a QName with the wrong namespace; verify the mapping failure.
16. Trigger a business exception; verify the SOAP Fault matches the resolver contract.
17. Inspect the fault detail QName and fields via XPath or envelope assertions.
18. Send an unhandled `mustUnderstand` header; verify a MustUnderstand Fault.
19. Send an invalid security header; verify the endpoint/domain service is not called.
20. Verify the response leaks no stack traces, class names, or database details.

### Phase D — Server configuration and interoperability

21. Create a context missing the validator or interceptor to see which tests catch wiring mistakes.
22. Re-import the proper server configuration and verify requests traverse the interceptor.
23. Write a SOAP 1.1 test; then write a SOAP 1.2 test if the service supports both.
24. Create a full-envelope fixture if Header structure is part of the contract.
25. If using MTOM/attachments, build a custom message creator/matcher or HTTP MIME integration test.
26. Run a separate HTTP test verifying servlet URL, HTTP headers, and SOAP version.

### Self-check questions

1. Does `MockWebServiceClient` test the server side or the client side?
2. How do the two `createClient` overloads differ?
3. When `createClient(ApplicationContext)` cannot find a `WebServiceMessageReceiver`, what does the framework use?
4. Why won't the default `SoapMessageDispatcher` automatically find endpoints if the context is missing beans/mappings?
5. What are the responsibilities of `RequestCreator` and `ResponseMatcher`?
6. Which part of a SOAP message does `withPayload` accept?
7. How does the `payload` matcher differ from the `soapEnvelope` matcher?
8. What does `validPayload` verify, and what does it not verify?
9. Why does XPath require namespace mappings?
10. Does `soapHeader(QName)` verify the header's value?
11. How do you verify Fault details match the expected XSD/QName?
12. Which SOAP 1.2 codes correspond to SOAP 1.1 `Client` and `Server`?
13. Why should you test namespace mismatches even when `localPart` matches?
14. How do you prove an interceptor runs before the domain endpoint?
15. When should you use `createClient(receiver, messageFactory)`?
16. Does `MockWebServiceClient` test TLS, servlet mappings, or reverse proxies?
17. Why must the test `ApplicationContext` include the right production interceptors?
18. How does `MockWebServiceServer` differ from `MockWebServiceClient` in request direction?
19. How can you test attachments/MTOM when the `payload` matcher only reads the Body?
20. When are HTTP/container integration tests needed in addition to `MockWebServiceClient`?

## 24. Definition of Done — MockWebServiceClient

A server-side Spring-WS message-pipeline test suite is complete when:

### Setup and context

- [ ] `spring-ws-test` dependency matches the Spring-WS and Spring Framework versions.
- [ ] Tests use an appropriately scoped context without missing required endpoints, mappings, or adapters.
- [ ] `MockWebServiceClient` is created with the right `ApplicationContext` or receiver/message factory.
- [ ] Message factory and SOAP version are explicitly selected.
- [ ] Test fixtures use namespaces and QNames matching the XSD/WSDL.

### Request/response assertions

- [ ] Requests are built via `RequestCreator` or an appropriate custom creator.
- [ ] Happy path asserts `noFault` and response payload.
- [ ] Response schema is validated when required by contract.
- [ ] XPath assertions use explicit namespace mappings.
- [ ] SOAP Headers/Envelope are verified when part of the contract.
- [ ] SOAP Fault code, reason, and detail are asserted.
- [ ] Negative namespace, mapping, validation, and business cases have explicit assertions.
- [ ] Endpoint side effects and collaborator invocations are verified.

### Pipeline/security

- [ ] Endpoint mappings, adapters, marshallers, and interceptors are loaded properly.
- [ ] Security and validation failures are verified before domain processing.
- [ ] Exception resolvers produce Faults conforming to the SOAP version and contract.
- [ ] The test context is close enough to production to catch wiring errors; target components under test are not mocked out.
- [ ] Test data and mocks are reset and isolated, including under parallel execution.

### Scope and operations

- [ ] Test reports clearly note these are in-memory Spring-WS pipeline tests.
- [ ] HTTP URLs, servlet mappings, HTTP headers, and TLS are tested in a separate HTTP integration suite.
- [ ] Brokers/JMS are tested via broker integration tests if the service uses JMS.
- [ ] Attachments/MTOM are tested using appropriate message-level or MIME integration tests.
- [ ] Test failure logs never expose tokens, credentials, or sensitive data.

**Key takeaway:** `MockWebServiceClient` tests SOAP requests across the Spring-WS receiver, endpoint mappings, and endpoints inside a real `ApplicationContext`. Create the client from `ApplicationContext` to verify server wiring; use `receiver + messageFactory` when assembling a pipeline explicitly. Combine `RequestCreators` and `ResponseMatchers` to validate payloads, schemas, XPath, headers, envelopes, and Faults. These tests prove the message-processing pipeline, while HTTP/TLS/container/deployment must be verified in separate integration layers.

## 25. References

- [Spring Web Services 4.1.4 — Server-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#server-side-testing): overview of `MockWebServiceClient`, `ApplicationContext`, `RequestCreator`, and `ResponseMatcher`.
- [MockWebServiceClient API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/MockWebServiceClient.html): the two `createClient` overloads and `sendRequest`.
- [RequestCreators API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/RequestCreators.html): helpers for creating SOAP requests.
- [ResponseMatchers API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/server/ResponseMatchers.html): payload, `validPayload`, XPath, SOAP headers/envelopes, and Fault matchers.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): TestContext Framework, `ApplicationContext` caching, and integration testing.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): JUnit integration, context loading, and test lifecycle.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): SOAP Envelope, Header, Body, and Fault.
- [W3C — SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP 1.2 Envelope, roles, `mustUnderstand`, and Fault.
- [W3C — XML Schema](https://www.w3.org/TR/xmlschema11-1/): schema validation and XML contract.
- [W3C — XPath 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/): XPath expressions for inspecting XML.
