# RequestMatcher, RequestMatchers, and Verifying Outbound Messages

## 1. Why Verify Outbound SOAP Requests on the Client Side?

In the **SPRING_WEB_SERVICES** module, SOAP services are developed **contract-first**: XSD defines the payload structure, WSDL describes operations and bindings, JAXB/OXM maps objects to XML, and `WebServiceTemplate` builds and sends SOAP messages to the partner. A client can still receive a valid response even when the outbound request violates the contract: wrong endpoint URI, QName, namespace, SOAP Header, action, or business field.

If you only assert on the returned object, tests can miss bugs in serialization or transport configuration. For example, JAXB might marshal the wrong namespace; an interceptor might fail to add a WS-Security Header; the client might call the wrong URL; or a payload might be valid for the Java object yet violate the partner's XSD.

Spring-WS provides **`MockWebServiceServer`** to inspect the exact request that `WebServiceTemplate` sends out. Expectations use:

- **`RequestMatcher`**: a strategy that receives the target URI and the request `WebServiceMessage`, and verifies whether the request meets the condition.
- **`RequestMatchers`**: a factory providing built-in matchers such as `anything`, `connectionTo`, `payload`, `validPayload`, `xpath`, `soapHeader`, and `soapEnvelope`.
- **`ResponseCreator` / `ResponseCreators`**: creates a mock response after the request matches the expectation.
- **`verify()`**: confirms that all declared expectations were fulfilled.

The goal of this lesson is to test **the actual message sent by the client** at the `WebServiceTemplate` boundary, rather than merely checking that a Java method was invoked.

### Learning Objectives

After this lesson in the **Client Testing** chapter, you will be able to:

1. Explain the roles of `MockWebServiceServer`, `RequestMatcher`, `RequestMatchers`, `ResponseCreator`, and `ResponseActions`.
2. Create a mock server using `WebServiceTemplate`, `WebServiceGatewaySupport`, or `ApplicationContext`.
3. Write expectations by URI, XML payload, XSD, XPath, SOAP Header, and SOAP Envelope.
4. Combine multiple matchers for the same request using `andExpect(...)`.
5. Build success responses, SOAP Faults, or transport errors using `ResponseCreators`.
6. Understand why calling `verify()` is necessary and how to detect missing or extra requests.
7. Write a custom matcher when verification requirements go beyond built-in matchers.
8. Distinguish client-side `RequestMatcher` from server-side `ResponseMatcher`.
9. Recognize the limitations of a mock transport compared to real HTTP/TLS/proxy and real SOAP endpoint testing.

## 2. Client Testing Architecture with MockWebServiceServer

### 2.1. The Mock Server Replaces WebServiceMessageSender

Normally `WebServiceTemplate` uses a `WebServiceMessageSender` to open a connection to the SOAP endpoint. In tests, `MockWebServiceServer` attaches a mock message sender to the template. When the client calls the template:

1. The template marshals the Java object into a SOAP request message.
2. The template invokes the mock sender instead of the real network sender.
3. The mock server captures the URI and the outbound `WebServiceMessage`.
4. `RequestMatcher` verifies the request against the expectation.
5. If the expectation passes, `ResponseCreator` builds a mock response.
6. `WebServiceTemplate` receives the response and proceeds to unmarshal/return the result to the client.
7. The test calls `verify()` to ensure all expectations were consumed.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as SOAP client
    participant W as WebServiceTemplate
    participant M as MockWebServiceServer
    participant RM as RequestMatcher
    participant RC as ResponseCreator
    T->>M: createServer(template)
    T->>M: expect(matcher).andRespond(creator)
    T->>C: Call operation on client
    C->>W: marshalSendAndReceive(request)
    W->>M: Send URI + SOAP WebServiceMessage
    M->>RM: match(uri, request)
    RM-->>M: Expectation passed
    M->>RC: createResponse(...)
    RC-->>M: Mock SOAP response
    M-->>W: Return response WebServiceMessage
    W-->>C: Unmarshal response
    C-->>T: Java result
    T->>M: verify()
    M-->>T: Confirm expectation
~~~

The mock server intercepts the connection at Spring-WS's `WebServiceMessageSender` layer. Therefore, tests can verify **the URI requested by the template** and **the SOAP message before it goes out**, while simulating responses without needing the partner server.

### 2.2. Three Concepts Not to Confuse

| Component | Data Direction | Purpose |
| --- | --- | --- |
| `RequestMatcher` | URI + request from client | Verifies outbound requests. |
| `ResponseCreator` | Matched request | Creates a mock response for the client. |
| `ResponseMatcher` | Request + response in server tests | Verifies the response returned by an endpoint. |

`RequestMatcher` and `ResponseMatcher` both contain "Matcher" in their names, but they belong to two different test flows:

- Client tests use the `org.springframework.ws.test.client` package.
- Server tests use the `org.springframework.ws.test.server` package.

Do not use `ResponseMatchers` to verify outbound requests of `WebServiceTemplate`; use `RequestMatchers`.

## 3. The RequestMatcher Contract

### 3.1. Interface Receiving URI and WebServiceMessage

Spring-WS defines the strategy interface as follows:

~~~java
public interface RequestMatcher {
    void match(URI uri, WebServiceMessage request)
            throws IOException, AssertionError;
}
~~~

The two parameters carry distinct meanings:

- `uri`: the destination that `WebServiceTemplate` is connecting to. The matcher can verify the endpoint URI, scheme, path, or host against the expectation.
- `request`: the SOAP message created by the client. The matcher can inspect the payload, SOAP Header, Envelope, or related XML data.

The matcher does not return a boolean. If the request satisfies the expectation, the method returns normally. If it does not, the matcher throws `AssertionError`; errors reading data can be represented as `IOException`.

Because the interface is a strategy, you can write custom matchers. However, for most contract tests, the built-in `RequestMatchers` are sufficient.

### 3.2. RequestMatchers Is a Factory

The factory methods live in `org.springframework.ws.test.client.RequestMatchers`. Static imports keep tests concise and readable:

~~~java
import static org.springframework.ws.test.client.RequestMatchers.*;
~~~

Typical matchers include:

| Matcher | Verifies |
| --- | --- |
| `anything()` | Accepts any request. |
| `connectionTo(String)` | Request connects to the specified URI. |
| `connectionTo(URI)` | Same, using a `URI` object. |
| `payload(Source)` | Request XML payload matches `Source`. |
| `payload(Resource)` | XML payload matches resource. |
| `validPayload(Resource, Resource...)` | Payload is valid against the provided XSD schemas. |
| `xpath(String)` | XPath exists/does not exist or evaluates to the expected value. |
| `xpath(String, Map<String,String>)` | XPath with explicit namespace mapping. |
| `soapHeader(QName)` | Request contains a SOAP Header block with that QName. |
| `soapEnvelope(Source)` | Full SOAP Envelope matches the XML source. |
| `soapEnvelope(Resource)` | Full SOAP Envelope matches the resource. |

`RequestMatchers` is a factory class; you do not need to instantiate it. Tests typically call `payload(...)`, `connectionTo(...)`, `xpath(...)` directly via static imports.

## 4. Initializing MockWebServiceServer

### 4.1. Binding to WebServiceTemplate

This is the most common approach when testing a client with a specific `WebServiceTemplate`:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.test.client.MockWebServiceServer;

class OrderClientTest {
    private WebServiceTemplate webServiceTemplate;
    private MockWebServiceServer mockServer;
    private OrderClient orderClient;

    @BeforeEach
    void setUp() {
        webServiceTemplate = createWebServiceTemplate();
        orderClient = new OrderClient(webServiceTemplate);
        mockServer = MockWebServiceServer.createServer(
            webServiceTemplate);
    }
}
~~~

`createWebServiceTemplate()` is a test helper responsible for configuring the SOAP message factory, marshaller/unmarshaller, and default URI or URI passed at call time. `OrderClient` is an illustrative application class.

When `createServer(webServiceTemplate)` is called, Spring-WS replaces the template's message sender with a mock sender for testing. Create the mock server **after the template has been configured** and before the client sends requests.

### 4.2. Binding to WebServiceGatewaySupport

If the client extends `WebServiceGatewaySupport`, you can bind the mock server to the gateway:

~~~java
MockWebServiceServer mockServer =
    MockWebServiceServer.createServer(orderClient);
~~~

Spring-WS retrieves the configured `WebServiceTemplate` inside the gateway. This works well when the client encapsulates the template in a dedicated gateway class.

### 4.3. Creating from ApplicationContext

You can create the mock server from a Spring context:

~~~java
MockWebServiceServer mockServer =
    MockWebServiceServer.createServer(applicationContext);
~~~

The factory method looks up the configured `WebServiceTemplate` or `WebServiceGatewaySupport` in the context. If none is found, it throws `IllegalArgumentException`. Therefore, the test context must contain the exact client/template bean whose sender the test intends to replace.

### 4.4. Do Not Arbitrarily Create Two Mock Servers for the Same Template

The mock server attaches a mock sender to the template. If multiple setups modify the same template, expectations may belong to the wrong instance or the sender may be overwritten. Each test fixture should have a clear lifecycle: create template/client for the test; create one mock server; register expectations; call the client; `verify()`; reset or create a fresh fixture for the next test.

If tests run in parallel, do not share a mutable `WebServiceTemplate`/`MockWebServiceServer` across test executions without isolation.

## 5. RequestCreators and ResponseCreators in a Client Test

### 5.1. Server-Side RequestCreator Differs from Client-Side RequestMatcher

A server test's `RequestCreator` builds a message to send into an endpoint. A client test's `RequestMatcher` verifies a message created by the client. In client tests, you do not need to create a `RequestCreator`.

### 5.2. ResponseCreator Builds a Mock Response

Once a request matches, `MockWebServiceServer` needs a response to return to `WebServiceTemplate`. `ResponseCreators` provides common factories:

| Factory | Behavior |
| --- | --- |
| `withPayload(Source)` | Returns an XML payload response. |
| `withPayload(Resource)` | Returns a payload from a resource. |
| `withSoapEnvelope(Source)` | Returns a complete SOAP Envelope. |
| `withSoapEnvelope(Resource)` | Returns an Envelope from a resource. |
| `withClientOrSenderFault(String, Locale)` | Creates a Client/Sender Fault. |
| `withServerOrReceiverFault(String, Locale)` | Creates a Server/Receiver Fault. |
| `withMustUnderstandFault(String, Locale)` | Creates a MustUnderstand Fault. |
| `withVersionMismatchFault(String, Locale)` | Creates a VersionMismatch Fault. |
| `withException(IOException)` | Causes the mock connection to throw an `IOException`. |
| `withException(RuntimeException)` | Causes the mock connection to throw a runtime exception. |
| `withError(String)` | Sets connection error status/message. |

Client tests need responses matching the SOAP version and how the client parses Faults. If the application expects an exception, test exception mapping/unmarshalling behavior matching your `WebServiceTemplate` configuration.

### 5.3. A Complete Request Expectation

~~~java
mockServer.expect(payload(expectedRequest))
    .andRespond(withPayload(responsePayload));
~~~

`expect(...)` accepts a `RequestMatcher`. `andRespond(...)` accepts a `ResponseCreator`. In the same chain, the two components have distinct duties: **first verify the request, then build the response**.

## 6. connectionTo(): Verifying the Destination URI

### 6.1. The Endpoint URI Is Part of the Integration Contract

A client may marshal valid XML yet call the wrong URL due to environment configuration, a typo, or the wrong WSDL endpoint. `connectionTo(...)` verifies the URI used by `WebServiceTemplate`.

~~~java
import static org.springframework.ws.test.client.RequestMatchers.connectionTo;

mockServer.expect(connectionTo(
        "https://partner.example.com/services/orders"))
    .andRespond(withPayload(responsePayload));
~~~

There is also an overload accepting `URI`:

~~~java
URI endpoint = URI.create(
    "https://partner.example.com/services/orders");

mockServer.expect(connectionTo(endpoint))
    .andRespond(withPayload(responsePayload));
~~~

### 6.2. With defaultUri vs. Passing URI at Call Time

If the template is configured with `defaultUri`, tests can verify the default destination:

~~~java
template.setDefaultUri(
    "https://partner.example.com/services/orders");
~~~

Or the client may pass a URI dynamically:

~~~java
template.marshalSendAndReceive(
    partnerEndpoint,
    request);
~~~

`connectionTo(...)` checks the URI actually requested by the template, so it catches cases where the client selects the wrong endpoint even if `defaultUri` looks right.

### 6.3. Do Not Hard-Code Environments into Client Logic

Production, staging, and local test endpoints typically differ. Provide the URI via configuration/properties; tests supply the expected URI for the test environment.

Do not write tests that only pass when matching a fixed production URL if the client is designed to be environment-configurable. Instead, tests can verify the specific scheme/host/path of the test configuration or inject a known URI.

The `connectionTo(...)` matcher checks the URI used by the Spring-WS mock connection. It does not verify DNS resolution, TLS certificates, reverse proxies, or firewalls for that URI.

## 7. payload(): Verifying the Outbound SOAP Body

### 7.1. Checking XML After JAXB Marshalling

`payload(...)` is the most commonly used matcher. It verifies the XML payload generated by the client from a Java object:

~~~java
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.client.RequestMatchers.payload;

var expectedRequest = new StringSource("""
    <ord:GetOrderRequest
        xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
    """);

mockServer.expect(payload(expectedRequest))
    .andRespond(withPayload(responsePayload));
~~~

This checks the XML output of the marshalling/client pipeline. If a JAXB annotation has the wrong namespace, element name, or structure, the expectation fails.

### 7.2. payload(Source) and payload(Resource)

Use `Source` when the fixture is short or constructed inline in the test:

~~~java
var expected = new StringSource("""
    <ord:CancelOrderRequest
        xmlns:ord="https://example.com/orders/v1">
        <ord:orderId>ORD-1001</ord:orderId>
        <ord:reason>CUSTOMER_REQUEST</ord:reason>
    </ord:CancelOrderRequest>
    """);

mockServer.expect(payload(expected))
    .andRespond(withPayload(cancelResponse));
~~~

Use `Resource` when fixtures are managed as XML files:

~~~java
import org.springframework.core.io.ClassPathResource;

mockServer.expect(payload(
        new ClassPathResource("soap/requests/cancel-order.xml")))
    .andRespond(withPayload(
        new ClassPathResource("soap/responses/cancel-order.xml")));
~~~

`Resource` is ideal when XML fixtures are long, reused, or reviewed independently from Java code. Keep fixtures synchronized with the contract version.

### 7.3. XML Comparison and XMLUnit Placeholders

`payload(...)` supports XMLUnit Placeholders. They are useful when a few values are generated dynamically at runtime, such as a request ID or timestamp. Only mark volatile nodes; do not ignore entire critical payload sections.

If a request ID is auto-generated, tests can use XPath to verify the ID is non-empty and matches the expected format; use fixture placeholders if your XMLUnit setup supports them; or write a custom matcher to verify regex/business invariants.

Do not replace a request ID check with a broad placeholder that prevents the test from verifying correlation semantics.

### 7.4. Namespaces Are Part of the Contract

Two different prefixes with the same namespace URI and local name can represent the same QName. However, a wrong namespace URI is a contract violation. Do not rewrite fixtures with `local-name()` so that the matcher unconditionally ignores namespaces.

`payload(...)` compares XML using Spring-WS/XMLUnit's XML comparison mechanism; do not treat it as `String.equals(...)` on raw SOAP bytes. Prefixes/whitespace formatting do not carry the same semantic weight as QNames, element hierarchy, and text values.

## 8. validPayload(): Verifying XSD Compliance

### 8.1. Why Do We Need Schema Assertions?

A request can look plausible yet violate XSD: missing required elements; wrong element order against `xs:sequence`; wrong data type/pattern; value outside an enumeration; violating `minOccurs`/`maxOccurs`; wrong QName/namespace for the contract; or missing required attributes.

`validPayload(...)` verifies that the outbound SOAP payload is valid against the provided schemas.

### 8.2. Example

~~~java
import org.springframework.core.io.ClassPathResource;
import static org.springframework.ws.test.client.RequestMatchers.validPayload;

mockServer.expect(validPayload(
        new ClassPathResource("xsd/order-request.xsd")))
    .andRespond(withPayload(responsePayload));
~~~

If the schema imports or includes other schemas, pass the additional resources:

~~~java
mockServer.expect(validPayload(
        new ClassPathResource("xsd/order-request.xsd"),
        new ClassPathResource("xsd/common-types.xsd")))
    .andRespond(withPayload(responsePayload));
~~~

The factory signature takes the first schema and varargs `furtherSchemas`. It can throw `IOException` when loading resources. Use the exact XSD versions published by the WSDL, not an older schema just to make tests pass.

### 8.3. payload and validPayload Answer Two Different Questions

| Matcher | Question |
| --- | --- |
| `payload(expected)` | Does the request have the exact expected XML content? |
| `validPayload(schema)` | Does the request comply with the XSD schema? |

A payload can be valid against the XSD yet send the wrong `orderId` or business value; thus schema validation does not replace content assertions. Conversely, a fixture might match a few fields while omitting required elements; payload assertions and schema validation complement each other.

## 9. xpath(): Verifying Namespace-Aware Data

### 9.1. XPath with Namespace Mapping

For namespaced XML, use the overload accepting a map:

~~~java
import java.util.Map;
import static org.springframework.ws.test.client.RequestMatchers.xpath;

Map<String, String> namespaces = Map.of(
    "ord", "https://example.com/orders/v1");

mockServer.expect(xpath(
        "/ord:CancelOrderRequest/ord:reason",
        namespaces).evaluatesTo("CUSTOMER_REQUEST"))
    .andRespond(withPayload(cancelResponse));
~~~

The prefix `ord` is chosen by the test and mapped to the namespace URI. This prefix does not need to match the prefix the marshaller serializes in the request.

### 9.2. Expectation Types

`RequestMatchers.xpath(...)` returns `RequestXPathExpectations`, allowing you to build specific matchers:

| Method | Meaning |
| --- | --- |
| `exists()` | XPath selects a node/content. |
| `doesNotExist()` | XPath selects no content. |
| `evaluatesTo(String)` | String XPath result matches expected value. |
| `evaluatesTo(int)` | Integer XPath result matches expected value. |
| `evaluatesTo(double)` | Double XPath result matches expected value. |
| `evaluatesTo(boolean)` | Boolean XPath result matches expected value. |

~~~java
mockServer.expect(xpath(
        "/ord:GetOrderRequest/ord:orderId",
        namespaces).exists())
    .andExpect(xpath(
        "string(/ord:GetOrderRequest/ord:orderId)",
        namespaces).evaluatesTo("ORD-1001"))
    .andExpect(xpath(
        "count(/ord:GetOrderRequest/ord:lineItems/ord:item)",
        namespaces).evaluatesTo(2))
    .andRespond(withPayload(responsePayload));
~~~

Here `andExpect(...)` still chains **RequestMatchers** for the same request. XPath is just one way to build a matcher.

### 9.3. Namespace-Unaware XPath Can Cause False Positives

Avoid overly generic XPath expressions such as:

~~~java
xpath("//*[local-name()='orderId']").evaluatesTo("ORD-1001");
~~~

It can select an `orderId` in an unexpected namespace or branch. Prefer absolute XPath with namespace mappings. If the payload contains multiple nodes with the same local name, the expression must specify the full path.

### 9.4. Verifying Data Is Not Sent

The client must also ensure internal fields are not sent to partners:

~~~java
mockServer.expect(xpath(
        "/ord:GetOrderRequest/ord:internalNotes",
        namespaces).doesNotExist())
    .andRespond(withPayload(responsePayload));
~~~

This is a useful regression assertion when a request model contains internal fields or carries data-exposure risks. It complements data-minimization reviews, not replaces security reviews.

## 10. soapHeader(): Verifying Outbound SOAP Headers

### 10.1. Headers Usually Carry Protocol Metadata

SOAP Headers can contain WS-Addressing `Action`, `To`, `MessageID`, `ReplyTo`; WS-Security `Security`, UsernameToken, Timestamp, Signature; Correlation IDs; or contract-defined business headers.

`soapHeader(QName)` verifies that the request contains a Header block with the expected qualified name:

~~~java
import javax.xml.namespace.QName;
import static org.springframework.ws.test.client.RequestMatchers.soapHeader;

QName securityQName = new QName(
    "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd",
    "Security");

mockServer.expect(soapHeader(securityQName))
    .andRespond(withPayload(responsePayload));
~~~

`QName` is `javax.xml.namespace.QName` from Java SE; namespace URI and local part identify the Header block, not an incidental prefix.

### 10.2. Having a Header Does Not Mean Its Content Is Correct

`soapHeader(QName)` only verifies the presence of the Header block. It does not automatically verify:

- UsernameToken has the right Username/Password type;
- Nonce/Created are valid;
- XML Signature is valid and covers the SOAP Body;
- WS-Addressing Action/To/MessageID have expected values;
- `mustUnderstand`, role/actor, or Header order;
- Headers are not unexpectedly duplicated.

If you need to inspect values, combine with XPath or a custom matcher. Especially with WS-Security, the presence of `wsse:Security` does not prove that the signature or token is configured properly.

## 11. soapEnvelope(): Verifying the Entire SOAP Message

### 11.1. When Both Header and Body Must Be Verified

`soapEnvelope(...)` verifies the full SOAP Envelope of the request rather than only the payload. Use it when the contract requires exact structure for both SOAP Header and Body:

~~~java
import org.springframework.xml.transform.StringSource;
import static org.springframework.ws.test.client.RequestMatchers.soapEnvelope;

var expectedEnvelope = new StringSource("""
    <soap:Envelope
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        xmlns:addr="http://www.w3.org/2005/08/addressing"
        xmlns:ord="https://example.com/orders/v1">
        <soap:Header>
            <addr:Action>https://example.com/orders/GetOrder</addr:Action>
        </soap:Header>
        <soap:Body>
            <ord:GetOrderRequest>
                <ord:orderId>ORD-1001</ord:orderId>
            </ord:GetOrderRequest>
        </soap:Body>
    </soap:Envelope>
    """);

mockServer.expect(soapEnvelope(expectedEnvelope))
    .andRespond(withPayload(responsePayload));
~~~

The example assumes the client actually generates the WS-Addressing Action. If the action is not part of the contract, do not put it in the fixture just to make the test pass.

### 11.2. When a Full-Envelope Matcher Is Too Brittle

A SOAP Envelope may contain dynamic data such as WS-Security Timestamp, Nonce, SignatureValue, WS-Addressing MessageID, or Correlation ID.

If the test does not aim to verify all of those values, `soapEnvelope(...)` can make tests fragile when a valid implementation changes metadata. Use `payload(...)` combined with `soapHeader(...)` or XPath for the parts that actually belong to the contract.

## 12. anything(): When to Accept Any Request?

`anything()` creates a matcher that accepts any request message:

~~~java
mockServer.expect(anything())
    .andRespond(withPayload(responsePayload));
~~~

It can be helpful when a test only cares about the client's response parsing and does not want to repeat payload assertions in a small test. However, it does not prove that the client sent the right endpoint, operation, payload, or security headers.

Do not use `anything()` as the sole expectation in contract/interoperability tests. If the client accidentally drops the payload, calls the wrong URI, or omits WS-Security Headers, the test can still pass as long as the code receives the mock response.

## 13. Combining Multiple RequestMatchers for One Request

### 13.1. andExpect() Adds Expectations

`MockWebServiceServer.expect(RequestMatcher)` returns `ResponseActions`. `ResponseActions.andExpect(RequestMatcher)` lets you add matchers for **the same request expectation**; `andRespond(ResponseCreator)` defines the response once the matchers pass.

~~~java
Map<String, String> ns = Map.of(
    "ord", "https://example.com/orders/v1");

mockServer.expect(connectionTo(
        "https://partner.example.com/services/orders"))
    .andExpect(payload(expectedRequest))
    .andExpect(validPayload(orderRequestSchema))
    .andExpect(xpath(
        "/ord:GetOrderRequest/ord:orderId", ns)
        .evaluatesTo("ORD-1001"))
    .andExpect(soapHeader(actionQName))
    .andRespond(withPayload(responsePayload));
~~~

This test expresses that one request must simultaneously satisfy all conditions: sent to the right URI; payload matches fixture; payload is valid against the XSD; `orderId` is correct; SOAP Header Action is present; and only then receives the mock response.

Each matcher adds a verification angle. If `payload(...)` already verifies all data content and XPath adds no distinct value, you can omit redundant XPath assertions.

### 13.2. Do Not Substitute Generic Matchers for Specific Assertions

A test with only `anything()` returning a success response only tests response parsing, not the request contract. A test using only `soapHeader(Security)` does not prove that the UsernameToken is correct.

| Test Goal | Suggested Matcher |
| --- | --- |
| Selecting the right endpoint | `connectionTo(...)` |
| JAXB marshals the right payload | `payload(...)` |
| XSD compliance | `validPayload(...)` |
| Critical field values | `xpath(...)` |
| Required Header block present | `soapHeader(...)` |
| Full SOAP wire shape | `soapEnvelope(...)` |
| Testing response handling only | May use `anything()` with narrow scope |

## 14. Request Ordering and verify()

### 14.1. Register Expectations Before Calling the Client

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

@Test
void getOrderUsesExpectedSoapRequest() {
    mockServer.expect(payload(expectedRequest))
        .andRespond(withPayload(expectedResponse));

    OrderSummary result = orderClient.getOrder("ORD-1001");

    assertEquals("ORD-1001", result.orderId());
    assertEquals("CONFIRMED", result.status());
    mockServer.verify();
}
~~~

Expectations must be registered before calling the operation that sends the outbound request. If the client runs before the mock server is attached or expectations are set, it may use a different sender or fail with no expectations found.

### 14.2. verify() Confirms Expectations Were Met

`verify()` is a critical step. If a test calls a client that never sends a request, assertions on another branch might still pass; `verify()` catches unfulfilled expectations.

Failures `verify()` can detect:

- Client never called `WebServiceTemplate`;
- Code returned early before sending the SOAP request;
- A conditional branch skipped the expected operation;
- Sent request did not match the matcher;
- Number of invocations did not satisfy expectations.

### 14.3. Multiple Requests in One Test

When a client makes multiple SOAP calls, register each expectation and corresponding response:

~~~java
mockServer.expect(connectionTo(customerEndpoint))
    .andExpect(payload(customerLookupRequest))
    .andRespond(withPayload(customerResponse));

mockServer.expect(connectionTo(orderEndpoint))
    .andExpect(payload(orderLookupRequest))
    .andRespond(withPayload(orderResponse));

CustomerDashboard result =
    dashboardClient.loadDashboard("C-100");

mockServer.verify();
~~~

Place each expectation close to its corresponding request/response in the test setup for readability. By default, design deterministic flows and use explicit expectation ordering; if the client sends requests in parallel or non-deterministic order, check your Spring-WS version's mock server/expectation capabilities and split tests or use an appropriate matcher strategy. Do not assume all mock expectations are thread-safe across arbitrary patterns.

## 15. ResponseCreators for Simulating Client Responses

### 15.1. Success Response

Most common is `withPayload(...)`:

~~~java
mockServer.expect(payload(expectedRequest))
    .andRespond(withPayload(expectedResponse));
~~~

The client then unmarshals the response just as when calling a real server.

### 15.2. Returning a SOAP Fault

You can simulate a Client/Sender Fault:

~~~java
import java.util.Locale;
import static org.springframework.ws.test.client.ResponseCreators.withClientOrSenderFault;

mockServer.expect(payload(invalidRequest))
    .andRespond(withClientOrSenderFault(
        "Invalid order request",
        Locale.ENGLISH));
~~~

Server/Receiver Fault:

~~~java
mockServer.expect(payload(request))
    .andRespond(withServerOrReceiverFault(
        "Temporary processing failure",
        Locale.ENGLISH));
~~~

### 15.3. Transport Exception

When testing client-side retry/error mapping:

~~~java
import java.io.IOException;
import static org.springframework.ws.test.client.ResponseCreators.withException;

mockServer.expect(payload(request))
    .andRespond(withException(
        new IOException("Simulated connection failure")));
~~~

`withException(...)` simulates an exception from the mock connection. It is useful to check that the client translates network errors into application exceptions, classifies retryable vs. non-retryable errors, or preserves correlation context. Do not use exception fixtures containing credentials or sensitive data.

### 15.4. withError() vs. withException()

`withError(String)` marks the connection as having an error message via `WebServiceConnection.hasError()` / `getErrorMessage()`. `withException(...)` throws an exception during the connection flow. The two cases can trigger different error-handling paths in client transport; test the exact error type your client must handle.

## 16. Writing a Custom RequestMatcher

### 16.1. When Built-In Matchers Are Not Enough

A custom matcher is useful when you need specific checks such as: a Header containing a properly formatted correlation value; an HTTP destination path belonging to a specific tenant; a SOAP Body field with custom metadata; a dynamic value satisfying a regex/range; or consistency between Header and payload.

~~~java
import java.io.IOException;
import java.net.URI;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.test.client.RequestMatcher;

public final class CorrelationHeaderMatcher
        implements RequestMatcher {
    @Override
    public void match(URI uri, WebServiceMessage request)
            throws IOException {
        // Read SOAP message/header using the appropriate API.
        // If expectation is not met, throw AssertionError.
    }
}
~~~

This is a skeleton; implement the Header reading using the SOAP API corresponding to your message type and SOAP version. Do not read raw transport bytes or parse XML with string matching when the SOAP API already provides accessors.

### 16.2. Writing Matchers with Clear Failure Messages

A custom matcher should: clearly check for null or unexpected URI/message types; use QName/namespace-aware APIs; read only data belonging to the contract; throw a specific `AssertionError` showing safe actual values; avoid logging credentials/WS-Security tokens/PII; avoid mutating the request; and avoid consuming streams in a way that prevents subsequent steps from reading them.

Do not write custom matchers just to reimplement `payload` or `xpath` for a different method name. Use built-in APIs whenever they express the requirement cleanly.

## 17. How RequestMatcher Differs from ResponseMatcher and RequestCreator

| Interface | Package | Timing | Responsibility |
| --- | --- | --- | --- |
| `RequestCreator` | `org.springframework.ws.test.server` | Before server test dispatches | Creates a request message for the server. |
| `RequestMatcher` | `org.springframework.ws.test.client` | When `WebServiceTemplate` sends a request in client tests | Verifies the URI and outbound request message. |
| `ResponseMatcher` | `org.springframework.ws.test.server` | After the endpoint returns a response in server tests | Verifies the response message. |

Client-side flow:

~~~text
WebServiceTemplate
    → RequestMatcher verifies request
    → ResponseCreator builds response
    → WebServiceTemplate receives response
~~~

Server-side flow:

~~~text
MockWebServiceClient
    → RequestCreator creates request
    → MessageDispatcher/Endpoint processes
    → ResponseMatcher verifies response
~~~

The names look similar, but their positions are completely different. Identify whether the test verifies **outbound client requests** or **inbound/outbound server responses** before picking an API.

## 18. Common Mistakes When Writing RequestMatchers

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No request expectation matched | Client did not call template, flow returned early, or called a different template. | Check which bean/template is mocked and call `verify()`. |
| `connectionTo(...)` fails | Runtime URI differs from test config, path/context/query mismatch. | Verify config and actual destination. |
| `payload(...)` fails | Wrong JAXB namespace, QName, element order, or value. | Check XML fixture and marshaller context. |
| `validPayload(...)` fails | Wrong XSD version or payload violates schema. | Use the real contract XSD and schema dependencies. |
| XPath finds no nodes | Missing namespace map or wrong absolute path. | Use the `xpath(expression, namespaces)` overload. |
| XPath selects wrong node | Overly broad `local-name()` or unscoped expression. | Use QName/namespaces and absolute XPath. |
| `soapHeader(...)` fails | Interceptor did not add Header or wrong QName. | Check interceptor, SOAP version, and QName. |
| `soapEnvelope(...)` fails | Fixture hard-codes dynamic metadata like timestamp/MessageID. | Switch to specific payload/Header/XPath matchers. |
| Test passes with wrong request | Only using `anything()` or overly loose matchers. | Add assertions matching contract, XSD, and URI. |
| Client fails to unmarshal mock response | Response payload namespace/QName does not match JAXB model. | Fix response fixture per response XSD. |
| Fault test doesn't throw expected exception | Fault type/SOAP version or client fault resolver differs from assumption. | Verify Fault response and template exception mapping. |
| `verify()` reports missing request | Operation was not called or expectation didn't match. | Check branches, URI, request count, and test setup. |
| Custom matcher breaks other assertions | Consumed stream or mutated message. | Use API accessors/deliberate copies and do not mutate the message. |
| Mock tests pass but prod sends wrong TLS/HTTP headers | Mock server does not open real network connections. | Add separate HTTP/transport integration tests. |

### 18.1. A Prefix Is Not a QName

Two XML fragments can represent the same QName:

~~~xml
<ord:orderId xmlns:ord="https://example.com/orders/v1">ORD-1001</ord:orderId>
~~~

~~~xml
<o:orderId xmlns:o="https://example.com/orders/v1">ORD-1001</o:orderId>
~~~

The prefix differs, while the namespace URI and local part are identical. Tests should verify the namespace URI, not hard-code prefixes unless the prefix is a lexical requirement of the partner.

### 18.2. Do Not Use Contract-Violating Payload Fixtures Just to Pass Tests

If an XML fixture is written to match the current buggy implementation rather than the WSDL/XSD, tests can freeze the bug in place. Fixtures must be checked against the versioned contract—especially QNames, sequence, optional elements, SOAP version, and Fault types.

### 18.3. Do Not Log Raw Requests on Test Failure in Environments with Real Secrets

Requests may contain WS-Security UsernameTokens, signatures, PII, or business payloads. Use synthetic credentials/data in fixtures, redact when logging, and avoid assertions that dump entire sensitive payloads.

## 19. What MockWebServiceServer Can and Cannot Verify

### Can Verify

- The URI requested by `WebServiceTemplate`;
- XML payload after marshalling;
- XSD validity of the request;
- XPath/field values;
- SOAP Header blocks;
- SOAP Envelope;
- Request flow against expectations;
- How the client handles simulated SOAP responses/Faults or exceptions.

### Cannot Verify by Itself

- DNS, routing, firewalls, or partner server endpoints;
- TLS handshakes, certificate chains, hostname verification, mTLS;
- Reverse proxies, gateway auth, HTTP status/headers outside mock connection behavior;
- Real network timeouts and connection pools;
- SMTP/IMAP, XMPP, JMS, or message broker delivery;
- Whether the real SOAP server actually received and processed the request;
- Load/concurrency over a real network.

`MockWebServiceServer` replaces the message sender in tests. Thus it verifies requests at the Spring-WS boundary, not wire-level transport behavior. If requirements include TLS, HTTP headers, proxies, timeouts, or partner server interoperability, add integration tests via an embedded server, staging, or an appropriate test transport.

## 20. Full Example: OrderClient with Request Validation

### 20.1. Illustrative Client

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;

public class OrderClient {
    private final WebServiceTemplate template;

    public OrderClient(WebServiceTemplate template) {
        this.template = template;
    }

    public OrderResponse getOrder(String orderId) {
        GetOrderRequest request = new GetOrderRequest();
        request.setOrderId(orderId);
        return (OrderResponse) template.marshalSendAndReceive(request);
    }
}
~~~

`GetOrderRequest`/`OrderResponse` are XSD-generated model classes. The template needs a `defaultUri` and marshaller/unmarshaller in the test configuration.

### 20.2. Client Test

~~~java
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.xml.transform.StringSource;
import org.springframework.ws.test.client.MockWebServiceServer;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.*;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

class OrderClientTest {
    private MockWebServiceServer mockServer;
    private OrderClient orderClient;

    @BeforeEach
    void setUp() {
        var template = createConfiguredTemplate();
        orderClient = new OrderClient(template);
        mockServer = MockWebServiceServer.createServer(template);
    }

    @Test
    void sendsContractCompliantGetOrderRequest() {
        var response = new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="https://example.com/orders/v1">
                <ord:orderId>ORD-1001</ord:orderId>
                <ord:status>CONFIRMED</ord:status>
            </ord:GetOrderResponse>
            """);

        mockServer.expect(connectionTo(
                "https://partner.example.com/services/orders"))
            .andExpect(payload(new StringSource("""
                <ord:GetOrderRequest
                    xmlns:ord="https://example.com/orders/v1">
                    <ord:orderId>ORD-1001</ord:orderId>
                </ord:GetOrderRequest>
                """)))
            .andExpect(validPayload(
                new ClassPathResource("xsd/order-request.xsd")))
            .andExpect(xpath(
                "/ord:GetOrderRequest/ord:orderId",
                Map.of("ord", "https://example.com/orders/v1"))
                .evaluatesTo("ORD-1001"))
            .andRespond(withPayload(response));

        OrderResponse result = orderClient.getOrder("ORD-1001");
        assertEquals("ORD-1001", result.getOrderId());
        assertEquals("CONFIRMED", result.getStatus());
        mockServer.verify();
    }
}
~~~

This example assumes `createConfiguredTemplate()` returns a template whose default URI matches the expectation, whose JAXB marshaller knows the model classes, and whose XSD resource exists. `OrderResponse` is a JAXB class generated from the response XSD. The example focuses on the test pattern and does not replace per-project dependency/bean configuration.

### 20.3. Testing Fault Handling

~~~java
import java.util.Locale;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

mockServer.expect(payload(expectedRequest))
    .andRespond(withServerOrReceiverFault(
        "Temporary partner failure",
        Locale.ENGLISH));

// Call the client and assert the exception per the Fault resolver/client behavior.
// Call verify() after the request has been sent.
~~~

Mock Fault responses allow you to test client exception mapping. Do not assume every Fault throws the exact same Java exception across all configurations; verify the actual behavior of `WebServiceTemplate`, `SoapFaultMessageResolver`, and application exception handling.

## 21. SOAP Client Testing Checklist

### Setup

- [ ] `MockWebServiceServer` is bound to the exact `WebServiceTemplate`/client.
- [ ] Template has the right message factory and JAXB marshaller/unmarshaller.
- [ ] Expectations are declared before calling the client.
- [ ] `verify()` is called after the client finishes.

### Request Contract

- [ ] `connectionTo(...)` verifies the URI when the destination is part of the requirement.
- [ ] `payload(...)` verifies QName, namespace, and critical fields.
- [ ] `validPayload(...)` uses the right XSD version and schema imports.
- [ ] XPath uses explicit namespace maps and appropriate absolute paths.
- [ ] `soapHeader(...)` verifies required Header blocks.
- [ ] `soapEnvelope(...)` is used only when the entire Envelope is a requirement.
- [ ] Custom matchers have clear failure messages and do not mutate messages.

### Response Simulation and Reliability

- [ ] `withPayload(...)` simulates XSD-compliant success responses.
- [ ] Fault responses use the right SOAP version/category.
- [ ] `withException(...)`/`withError(...)` are used when testing transport error mapping.
- [ ] Tests exist for retries, timeouts, and duplicates when operations have side effects.
- [ ] `anything()` is not used as the sole expectation for contract tests.

### Limitations

- [ ] Separate integration tests exist for TLS/certificates/proxies/HTTP headers if required.
- [ ] Passing mocks are not treated as proof that the partner server received the request.
- [ ] Raw secrets/WS-Security tokens or sensitive data are not logged.

## 22. Self-Check Questions

1. What parameters does `RequestMatcher.match(...)` receive?
2. Why does a matcher need both the URI and the `WebServiceMessage`?
3. How does `RequestMatchers` differ from `RequestCreators`?
4. When do you use `MockWebServiceServer.createServer(WebServiceTemplate)`?
5. What beans must the `createServer(ApplicationContext)` factory find?
6. What does `connectionTo(...)` verify and what does it not verify?
7. How do `payload(...)` and `validPayload(...)` differ in purpose?
8. Why does XPath require namespace mapping?
9. What does `soapHeader(QName)` prove and what does it not prove?
10. When is `soapEnvelope(...)` useful, and when is it too strict?
11. How can `anything()` weaken a contract test?
12. How does `andExpect(...)` add conditions to a request?
13. Which interface does `andRespond(...)` accept?
14. Why do tests need `verify()` after calling the client?
15. How do `withException(...)` and `withError(...)` simulate errors differently?
16. When is a custom `RequestMatcher` needed?
17. Which packages do `RequestMatcher` and `ResponseMatcher` belong to?
18. Why can't a mock sender test TLS handshakes or reverse proxies?
19. How does checking the presence of a WS-Security Header differ from verifying a valid signature?
20. How do you prevent incidental namespace prefixes from causing false test failures or false passes?

## 23. Hands-On Exercise

**Scenario:** You are building `OrderClient` to call a SOAP partner with `GetOrder` and `CancelOrder` operations. The WSDL specifies SOAP 1.1, payload namespace `https://example.com/orders/v1`, and the XSD imports `common-types.xsd`. The client must send a WS-Addressing Action and a WS-Security Header.

### Part A — Mock Server Setup

1. Create a `WebServiceTemplate` with a SOAP 1.1 message factory, JAXB marshaller/unmarshaller, and default URI.
2. Create a `MockWebServiceServer` from the template.
3. Create request/response XML fixtures matching the XSD/WSDL contract.

### Part B — Request Verification

4. Use `connectionTo(...)` to verify the partner URI.
5. Use `payload(...)` to verify `GetOrderRequest` has the right QName/namespace/orderId.
6. Use `validPayload(...)` with the request XSD and common-types XSD.
7. Use XPath to verify `orderId` is non-empty and properly formatted.
8. Use `soapHeader(QName)` to verify the WS-Addressing Action and WS-Security Header are present.
9. Write a custom matcher when you need to compare `MessageID`/`RelatesTo` or dynamic metadata.
10. Add a `CancelOrder` test and verify the `reason` field is marshalled correctly.

### Part C — Simulating Responses/Errors

11. Use `withPayload(...)` to return a success response.
12. Use `withClientOrSenderFault(...)` to simulate a partner-rejected request.
13. Use `withServerOrReceiverFault(...)` to simulate a partner failure.
14. Use `withException(...)` to test network error mapping and retry policy.
15. Call `verify()` and create a negative test that intentionally skips calling the client to see the unfulfilled expectation failure.

### Part D — Robustness

16. Break the namespace in a fixture and verify the matcher catches it.
17. Omit a required field in the request and verify `validPayload(...)` fails.
18. Change the destination URI and verify `connectionTo(...)` fails.
19. Omit the WS-Security Header to verify the Header matcher fails; test real signing in a separate dedicated test.
20. Add an HTTP integration test for TLS/headers if those transport properties are production requirements.

**Acceptance criteria:** client tests prove the right URI, right SOAP payload, XSD compliance, right XPath/Header contract, expected response/Fault/error handling, and `verify()` confirms the request was sent. TLS/network/partner interoperability limits are tested separately in appropriate environments.

## 24. Official References

- [Spring Web Services Reference 4.1.4 — Client-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MockWebServiceServer`, `RequestMatcher`, `RequestMatchers`, and `ResponseCreator` architecture.
- [MockWebServiceServer API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/MockWebServiceServer.html): `createServer`, `expect`, `verify`, `reset`.
- [RequestMatcher API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatcher.html): `match(URI, WebServiceMessage)` contract.
- [RequestMatchers API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatchers.html): `anything`, `connectionTo`, `payload`, `validPayload`, `xpath`, `soapHeader`, `soapEnvelope`.
- [RequestXPathExpectations API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestXPathExpectations.html): `exists`, `doesNotExist`, `evaluatesTo`.
- [ResponseActions API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseActions.html): `andExpect` and `andRespond`.
- [ResponseCreators API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseCreators.html): building payloads, SOAP Envelopes, SOAP Faults, and transport errors.

These Javadoc links reference Spring-WS **4.1.4**. If your project uses another release, check the corresponding dependencies/APIs, SOAP version, and XMLUnit integration before copying examples.

## 25. Summary

**`RequestMatcher` is the strategy that verifies the URI and outbound SOAP request; `RequestMatchers` provides built-in matchers; `MockWebServiceServer` attaches a mock sender to `WebServiceTemplate`, checks requests, and creates responses through `ResponseCreator`.** `andExpect(...)` chains multiple conditions for the same request, while `verify()` confirms expectations were met.

In contract-first SOAP services, verify exactly what partners depend on: destination URI, payload QName/namespace, XSD validity, field values via XPath, and SOAP Headers/Envelope when needed. Use `anything()` sparingly, custom matchers for specialized invariants, and response creators to verify how the client handles successes, Faults, and transport errors.

**Remember:** a passing `MockWebServiceServer` test proves that the request generated by `WebServiceTemplate` satisfies expectations within the mock boundary. It does not by itself prove DNS, TLS, proxies, or the partner's SOAP server work. A solid client test suite combines accurate `RequestMatchers` with integration tests at real transport boundaries.
