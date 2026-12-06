# ResponseCreator, ResponseCreators, and Building Mock Responses

## 1. Why Do We Need Mock Responses When Testing SOAP Clients?

**Spring Web Services (Spring-WS)** supports building SOAP clients with `WebServiceTemplate`. A client typically marshals a Java object into a SOAP request, sends it via `WebServiceMessageSender` to a partner, receives the SOAP response, and unmarshals it into a Java object or handles SOAP Faults/transport exceptions.

In unit and integration tests, calling a real partner endpoint has several drawbacks: external network/environment dependencies, unstable data, potential side effects, difficulty reproducing rare errors, and slow tests. `MockWebServiceServer` solves this by replacing `WebServiceTemplate`'s sender with an in-memory mock server. The test declares which request is expected and **which `ResponseCreator` will generate the corresponding response**.

`ResponseCreator` is a strategy interface that creates a `WebServiceMessage` to return to the SOAP client. `ResponseCreators` is a factory class providing built-in implementations for success responses, SOAP Faults, connection errors, or exceptions. By choosing the right creator, you can test how the client converts responses into Java results, maps Faults, retries/falls back, or propagates errors.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `MockWebServiceServer` from `MockWebServiceClient` and identify the right test boundary.
2. Create a mock server bound to `WebServiceTemplate`, `WebServiceGatewaySupport`, or `ApplicationContext`.
3. Declare request expectations using `RequestMatcher` and attach a `ResponseCreator` via `andRespond`.
4. Use `ResponseCreators.withPayload` and `withSoapEnvelope` for valid SOAP responses.
5. Use `withClientOrSenderFault`, `withServerOrReceiverFault`, `withMustUnderstandFault`, and `withVersionMismatchFault` to simulate SOAP Faults.
6. Use `withError` and `withException` to test transport/response failures.
7. Write a custom `ResponseCreator` when fixtures need dynamic data or logic dependent on the request/URI.
8. Combine request matchers, response creators, and `verify()` for in-process client testing.
9. Handle SOAP versions, XML fixtures, namespaces, attachments, and test isolation.
10. Understand the limits of the mock sender and when real HTTP/TLS testing is required.

## 2. Where ResponseCreator Fits in the MockWebServiceServer Lifecycle

A client test follows a clear sequence:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as MockWebServiceServer
    participant W as WebServiceTemplate
    participant C as Mock connection/sender
    T->>M: expect(RequestMatcher)
    T->>M: andRespond(ResponseCreator)
    T->>W: Call client operation
    W->>C: Create/send SOAP request
    C->>M: Match request expectations
    M->>M: ResponseCreator.createResponse(...)
    M-->>C: Mock SOAP response/error
    C-->>W: Return response or throw
    W->>W: Unmarshal / Fault handling
    W-->>T: Java result or exception
    T->>M: verify()
```

Corresponding steps:

1. Create `MockWebServiceServer` bound to the client/template under test.
2. Register a request expectation with `expect(RequestMatcher)`.
3. Optionally chain multiple matchers using `andExpect` to verify URL, payload, headers, XPath, or schema.
4. Call `andRespond(ResponseCreator)` to specify which response the mock server creates when the request matches.
5. Call the real client method; it uses `WebServiceTemplate` normally.
6. The template receives the response, unmarshals it, or throws an error depending on the response creator.
7. Call `mockServer.verify()` to confirm all expectations were consumed.

**`ResponseCreator` neither invokes the client nor verifies the request itself.** It only describes the response to generate once a request has matched the expectation.

## 3. ResponseCreator Is a Strategy Interface

In Spring-WS 4.1.x, the interface resides in package `org.springframework.ws.test.client`:

```java
package org.springframework.ws.test.client;

public interface ResponseCreator {

    WebServiceMessage createResponse(
        URI uri,
        WebServiceMessage request,
        WebServiceMessageFactory messageFactory
    ) throws IOException;
}
```

The three parameters have distinct meanings:

| Parameter | Meaning | Can Be Used To |
|---|---|---|
| `uri` | The URI called by the client | Generate responses per endpoint/operation |
| `request` | The actual outbound SOAP request | Read payload/headers/correlation to build an appropriate response |
| `messageFactory` | Factory creating SOAP messages | Build response messages matching the SOAP implementation/version |

The method returns a `WebServiceMessage`. It can build a SOAP response, a SOAP Fault, or a message constructed by the message factory; to simulate connection errors or exceptions, use the built-in `ResponseCreators` so they perform the proper mock connection error behavior.

### 3.1. Why Does the API Pass Both Request and URI?

A simple response creator may only need a static XML fixture. However, a custom creator can inspect the request to respond dynamically, such as:

- Echoing the exact customer ID from the request.
- Copying a correlation ID into the response SOAP Header.
- Selecting a response payload based on the operation/URI.
- Returning a specific fault when the request carries a certain test business ID.
- Producing different responses on sequential calls when simulating a retry scenario.

Do not use a custom creator to re-test the client's business logic. The response should represent the remote service's contract behavior; client test assertions should verify that the client reacts properly.

### 3.2. ResponseCreator and ResponseCreators

| Component | Role |
|---|---|
| `ResponseCreator` | Interface describing how to create a response for a request |
| `ResponseCreators` | Factory of built-in response creators |
| `ResponseActions` | API returned by `MockWebServiceServer.expect`; chains matchers and ends with `andRespond` |
| `MockWebServiceServer` | Orchestrates expectations, mock sender, and `verify` |

`ResponseActions.andRespond(ResponseCreator)` binds the creator to the expectation. Once an expectation is satisfied, its corresponding response creator generates the result for that request.

## 4. Creating MockWebServiceServer and Declaring Your First Response

You can create the mock server via the main factory methods:

- `MockWebServiceServer.createServer(WebServiceTemplate)`.
- `MockWebServiceServer.createServer(WebServiceGatewaySupport)`.
- `MockWebServiceServer.createServer(ApplicationContext)`.

Choose the factory method according to your application wiring. If the client holds a specific `WebServiceTemplate`, bind the mock server directly to that template so the test does not accidentally target another template.

### 4.1. JUnit 5 Example with WebServiceTemplate

Suppose the application has a `CustomerClient` calling an operation to fetch the customer count:

```java
public class CustomerClient {

    private final WebServiceTemplate webServiceTemplate;

    public CustomerClient(WebServiceTemplate webServiceTemplate) {
        this.webServiceTemplate = webServiceTemplate;
    }

    public int getCustomerCount() {
        CustomerCountResponse response =
            (CustomerCountResponse) webServiceTemplate.marshalSendAndReceive(
                "https://partner.example.org/soap/customer",
                new CustomerCountRequest(),
                new SoapActionCallback("urn:customer:GetCount")
            );

        return response.getCustomerCount();
    }
}
```

The test builds an XML response using `ResponseCreators.withPayload`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.RequestMatchers.payload;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;

class CustomerClientTest {

    private MockWebServiceServer mockServer;
    private CustomerClient customerClient;

    @BeforeEach
    void setUp() {
        WebServiceTemplate template = createTemplate();
        customerClient = new CustomerClient(template);
        mockServer = MockWebServiceServer.createServer(template);
    }

    @Test
    void returnsCustomerCount() {
        var request = new StringSource("""
            <cus:CustomerCountRequest
                xmlns:cus="https://example.org/customer/v1"/>
            """);

        var response = new StringSource("""
            <cus:CustomerCountResponse
                xmlns:cus="https://example.org/customer/v1">
                <cus:customerCount>10</cus:customerCount>
            </cus:CustomerCountResponse>
            """);

        mockServer.expect(payload(request))
            .andRespond(withPayload(response));

        assertEquals(10, customerClient.getCustomerCount());

        mockServer.verify();
    }

    private WebServiceTemplate createTemplate() {
        // Configure the same marshaller, message factory and default URI
        // that the production CustomerClient uses.
        return new WebServiceTemplate();
    }
}
```

This is a test skeleton: `createTemplate()` must return a template configured with the appropriate default message sender/URI, SOAP message factory, and marshaller/unmarshaller actually used by `CustomerClient`. The example focuses on wiring expectations to response creators; it does not replace production client configuration.

### 4.2. Why Call verify()?

`verify()` ensures all request expectations were consumed as defined on the mock server. If the client never calls the remote service or calls it the wrong number of times, expectations remain unfulfilled and the test fails. Call `verify` after the client method finishes, directly inside the test method or an appropriate lifecycle hook.

Skipping `verify()` misses cases where the client silently sends no request, satisfies only part of the expectations, or takes a control flow path where the mock response is never used.

## 5. Built-In ResponseCreators

Spring-WS 4.1.x provides the following factory methods in `org.springframework.ws.test.client.ResponseCreators`:

| Factory method | Simulated response/error | Used to test |
|---|---|---|
| `withPayload(Source)` | SOAP Body with XML payload | Success response |
| `withPayload(Resource)` | SOAP Body from XML Resource | Fixtures in test resources |
| `withSoapEnvelope(Source)` | Full SOAP Envelope from XML Source | Specific Header/Body/Envelope |
| `withSoapEnvelope(Resource)` | Full Envelope from Resource | Complete SOAP fixtures |
| `withClientOrSenderFault(reason, locale)` | SOAP 1.1 Client or SOAP 1.2 Sender Fault | Request/client errors |
| `withServerOrReceiverFault(reason, locale)` | SOAP 1.1 Server or SOAP 1.2 Receiver Fault | Server-side processing errors |
| `withMustUnderstandFault(reason, locale)` | MustUnderstand Fault | Unrecognized mandatory header |
| `withVersionMismatchFault(reason, locale)` | VersionMismatch Fault | Incompatible SOAP version |
| `withError(message)` | Connection reports error | Error path on response connection |
| `withException(IOException)` | Throws `IOException` reading response | I/O failure |
| `withException(RuntimeException)` | Throws runtime exception | Runtime failure in transport/mock |

The Fault methods have overloads taking a `String` reason and `Locale` in the corresponding API. When using them, the Fault code/structure matches the message factory's SOAP version. Avoid hard-coding a SOAP 1.1 expectation for a client configured with SOAP 1.2.

**Choose the creator matching the failure class under test.** Connection errors, `IOException`, SOAP Faults, and invalid response payloads are distinct scenarios; test each one separately to verify the client handles each with the right semantics.


## 6. Creating Responses from a Payload or Full SOAP Envelope

### 6.1. withPayload(Source)

`withPayload(Source)` builds a response SOAP message and places the XML `Source` inside the SOAP Body. This is the default choice for standard business responses:

```java
Source responsePayload = new StringSource("""
    <cus:CustomerCountResponse
        xmlns:cus="https://example.org/customer/v1">
        <cus:customerCount>10</cus:customerCount>
    </cus:CustomerCountResponse>
    """);

mockServer.expect(payload(expectedRequest))
    .andRespond(withPayload(responsePayload));
```

The `Resource` overload fits when fixtures live under `src/test/resources`:

```java
mockServer.expect(payload(expectedRequest))
    .andRespond(withPayload(
        new ClassPathResource("soap/responses/customer-count.xml")));
```

Resource-based fixtures can be shared across multiple tests. Ensure the encoding, namespace, root element, and schema version of the fixture match the contract.

### 6.2. withSoapEnvelope(Source)

When you need control over SOAP Headers, Body, namespaces, or the Envelope itself, use `withSoapEnvelope`:

```java
Source responseEnvelope = new StringSource("""
    <soap:Envelope
        xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
        xmlns:cus="https://example.org/customer/v1">
      <soap:Header>
        <cus:CorrelationId>corr-2001</cus:CorrelationId>
      </soap:Header>
      <soap:Body>
        <cus:CustomerCountResponse>
          <cus:customerCount>10</cus:customerCount>
        </cus:CustomerCountResponse>
      </soap:Body>
    </soap:Envelope>
    """);

mockServer.expect(payload(expectedRequest))
    .andRespond(withSoapEnvelope(responseEnvelope));
```

Key difference:

| Creator | Fixture Content |
|---|---|
| `withPayload` | SOAP Body payload only; factory builds the Envelope |
| `withSoapEnvelope` | XML of the entire SOAP Envelope, including Header/Body |

Use the full envelope when the client must read SOAP Headers (correlation, routing metadata) or test a specific message structure. When only the payload is needed, `withPayload` is cleaner and less coupled to serialization details.

### 6.3. Response SOAP Version

Envelope fixtures must match the SOAP version used by the message factory and client. SOAP 1.1 uses namespace `http://schemas.xmlsoap.org/soap/envelope/`; SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope`. If the client uses a SOAP 1.2 SAAJ configuration, a SOAP 1.1 fixture may not parse or be accepted as expected.

A response with a valid body XML but the wrong Envelope namespace is not a contract-compliant success response. Write separate tests for each published SOAP version.

## 7. Simulating SOAP Faults with ResponseCreators

A SOAP Fault is a structured SOAP response, not a TCP error or arbitrary Java exception. The Fault creators let you test how the client reads fault codes/reasons/details and translates them into exceptions or handling logic.

### 7.1. Client/Sender Fault

`withClientOrSenderFault(reason, locale)` creates a `Client` Fault in SOAP 1.1 or a `Sender` Fault in SOAP 1.2:

```java
import java.util.Locale;
import org.springframework.ws.soap.client.SoapFaultClientException;

mockServer.expect(payload(expectedRequest))
    .andRespond(withClientOrSenderFault(
        "Invalid customer identifier",
        Locale.ENGLISH));

assertThrows(
    SoapFaultClientException.class,
    () -> customerClient.getCustomerCount());

mockServer.verify();
```

This is a valid Fault response. By default, `WebServiceTemplate` uses a fault resolver for SOAP Faults; in typical setups, faults are converted into `SoapFaultClientException`. If the client replaces `FaultMessageResolver` or catches errors in a gateway/service wrapper, assert on the public behavior of the client class rather than forcing every implementation to throw the exact same exception.

### 7.2. Server/Receiver Fault

`withServerOrReceiverFault(reason, locale)` creates a `Server` (SOAP 1.1) or `Receiver` (SOAP 1.2) Fault. Use it to simulate a processing failure at the partner:

```java
mockServer.expect(payload(expectedRequest))
    .andRespond(withServerOrReceiverFault(
        "Customer service temporarily unavailable",
        Locale.ENGLISH));

assertThrows(
    SoapFaultClientException.class,
    () -> customerClient.getCustomerCount());

mockServer.verify();
```

This Fault does not automatically mean "retry." Whether to retry depends on the contract, fault detail/code, operation idempotency, and resilience policy. Do not routinely retry Client/Sender Faults when the request itself remains invalid.

### 7.3. MustUnderstand and VersionMismatch

You can use:

- `withMustUnderstandFault(reason, locale)` when the client/consumer sends a mandatory Header that the other side does not understand or accept.
- `withVersionMismatchFault(reason, locale)` when SOAP versions are incompatible.

These scenarios are especially valuable when the client adds WS-Addressing, custom SOAP headers, or switches between SOAP 1.1 and 1.2.

```java
mockServer.expect(payload(expectedRequest))
    .andRespond(withMustUnderstandFault(
        "Unsupported mandatory header",
        Locale.ENGLISH));
```

You do not need to craft an invalid XML request to produce every Fault. Response creators let you simulate the exact Fault returned by the partner; if you want to test server-side Fault generation triggered by a bad request, that belongs in server tests with `MockWebServiceClient`.

### 7.4. Fault Detail with Custom XML

The standard Fault creators focus on building the Fault code/reason by category. If client logic depends on a partner-specific detail element (e.g., `PartnerError`, `RetryAfter`, or `BusinessRuleViolation`), use `withSoapEnvelope` with a complete Fault fixture to control the Detail XML.

SOAP 1.1 example:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:err="https://example.org/errors/v1">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Server</faultcode>
      <faultstring>Partner is temporarily unavailable</faultstring>
      <detail>
        <err:PartnerError>
          <err:code>PARTNER_BUSY</err:code>
          <err:retryable>true</err:retryable>
        </err:PartnerError>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

SOAP 1.2 has a different Fault structure (`Code`/`Reason`/`Detail`); use an Envelope matching that version. Do not rely on a fault string alone to decide retries if the partner contract defines explicit fault detail codes.


## 8. Distinguishing withError and withException

Both creators serve negative tests, yet they simulate **two different kinds of failures**.

### 8.1. withError(message): Connection Reports Error Status

`withError(String)` causes the mock connection to report an error. With the default `WebServiceTemplate`, `checkConnectionForError` is `true`; the template checks the error indicator and the default error handler throws `WebServiceTransportException`. This tests the transport/connection error path.

```java
import org.springframework.ws.client.WebServiceTransportException;

mockServer.expect(payload(expectedRequest))
    .andRespond(withError("Partner endpoint returned an error"));

assertThrows(
    WebServiceTransportException.class,
    () -> customerClient.getCustomerCount());

mockServer.verify();
```

This tests at the `WebServiceConnection` abstraction; with real HTTP transport, the error indicator is typically mapped from the HTTP status. With the mock server, no actual HTTP response status is emitted.

### 8.2. withException(IOException): Raising an I/O Error While Reading Response

`withException(IOException)` simulates an I/O failure while the mock connection reads the response:

```java
import java.io.IOException;
import org.springframework.ws.client.WebServiceIOException;

mockServer.expect(payload(expectedRequest))
    .andRespond(withException(
        new IOException("Simulated response read failure")));

assertThrows(
    WebServiceIOException.class,
    () -> customerClient.getCustomerCount());

mockServer.verify();
```

`WebServiceTemplate` typically wraps transport-level `IOException`s in `WebServiceIOException` when invoked through the client API; verify the specific wrapper for your version and sender/client abstraction. Tests should assert the exception contract exposed by the client class rather than coupling all I/O failures to an implementation detail if the application has its own adapter.

### 8.3. withException(RuntimeException): Runtime Failures

The `RuntimeException` overload is suitable when simulating a runtime failure originating in the response connection or mock transport:

```java
mockServer.expect(payload(expectedRequest))
    .andRespond(withException(
        new IllegalStateException("Unexpected response state")));

assertThrows(
    IllegalStateException.class,
    () -> customerClient.getCustomerCount());

mockServer.verify();
```

Do not use `RuntimeException` for every error. Pick `IOException` when simulating response-read I/O failures; use `withError` when the connection reports an error; use Fault creators when the partner returns a valid SOAP Fault.

### 8.4. Choosing a Creator by Fault/Error Boundary

| Scenario | Creator | Primary Layer Triggered |
|---|---|---|
| Valid XML response | `withPayload` | JAXB/unmarshaller and business client |
| Specific Envelope/Header | `withSoapEnvelope` | SOAP message factory/header processing |
| SOAP Client/Sender Fault | `withClientOrSenderFault` | SOAP fault resolver |
| SOAP Server/Receiver Fault | `withServerOrReceiverFault` | SOAP fault resolver and client policy |
| MustUnderstand/VersionMismatch | Corresponding Fault creator | SOAP protocol handling |
| Connection reports error | `withError` | `WebServiceTemplate` connection error handling |
| `IOException` reading response | `withException(IOException)` | Transport exception handling |
| Runtime exception | `withException(RuntimeException)` | Exception propagation/client adapter |

**Never conflate a SOAP Fault with a transport failure.** A Fault is a structured SOAP message from the partner; a transport failure can occur before a valid SOAP Envelope is even read.

## 9. Error Handling in WebServiceTemplate and Client Wrappers

`ResponseCreator` only establishes the error condition. What the caller observes depends on `WebServiceTemplate` configuration:

- `FaultMessageResolver` determines how a SOAP Fault is converted into an exception or handled otherwise.
- `checkConnectionForError` controls whether the template checks the connection's error indicator.
- `checkConnectionForFault` controls how Fault indicators from the connection/message are evaluated.
- `ClientInterceptor` can observe or transform requests, responses, or Faults.
- Client wrappers can catch `WebServiceClientException` and map it to domain/application errors.

By default, `WebServiceTemplate` uses a SOAP fault resolver; setting the resolver to `null` disables default fault handling so callers handle the SOAP message themselves depending on API usage. Make such changes deliberately, because removing the fault resolver can cause callers to treat a SOAP Fault as a normal response or drop critical details.

### 9.1. Testing the Client's Public Contract

If the client class maps Faults into custom domain outcomes, test through that API:

```java
@Test
void mapsPartnerReceiverFaultToTemporaryFailure() {
    mockServer.expect(payload(expectedRequest))
        .andRespond(withServerOrReceiverFault(
            "Partner is unavailable", Locale.ENGLISH));

    PartnerCallException exception = assertThrows(
        PartnerCallException.class,
        () -> orderClient.submitOrder(validRequest()));

    assertEquals("PARTNER_TEMPORARY_FAILURE", exception.getCode());
    mockServer.verify();
}
```

The example assumes `OrderClient` catches `SoapFaultClientException` and maps fault details to `PartnerCallException`. Without that mapping, do not use this illustrative exception class in assertions.

### 9.2. Checking Fault Details When the Client Reads Codes

If a retry policy depends on an element such as `retryable`, the test response envelope must contain the detail matching the real contract. Then assert the client classifies it properly:

- Retryable partner fault → may retry under a bounded policy.
- Validation/client fault → fail-fast, no blind retries.
- Unknown fault code/detail → safe fallback, record telemetry, preserve error details.

Do not infer retryability solely from a SOAP Server/Receiver Fault. A Receiver Fault may reflect a business rule or a transient outage; the detail contract and policy determine retry behavior.

### 9.3. Distinguishing HTTP Status Errors from SOAP Faults

With HTTP transport, non-2xx statuses can indicate a connection error; SOAP Faults often accompany specific HTTP statuses per SOAP/WS-I conventions. `WebServiceTemplate` has separate logic for checking errors and faults. `withError` tests the mock's connection error indicator; `withServerOrReceiverFault` tests a SOAP Fault message. To verify HTTP 500 + SOAP Fault mapping on a real HTTP sender, add an HTTP integration test.

## 10. Creating a Custom ResponseCreator

Built-in factories suffice for most tests. When responses must depend on the URI/request or generate dynamic headers, implement a custom `ResponseCreator`.

The contract method takes the URI, request message, and message factory:

```java
WebServiceMessage createResponse(
    URI uri,
    WebServiceMessage request,
    WebServiceMessageFactory messageFactory
) throws IOException;
```

### 10.1. Dynamic Response by URI

The example below chooses a payload based on the URI path:

```java
import java.io.IOException;
import java.net.URI;
import javax.xml.transform.Source;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.test.client.ResponseCreator;
import org.springframework.xml.transform.StringSource;

final class RouteBasedResponseCreator implements ResponseCreator {

    @Override
    public WebServiceMessage createResponse(
            URI uri,
            WebServiceMessage request,
            WebServiceMessageFactory messageFactory) throws IOException {

        String payload = switch (uri.getPath()) {
            case "/customer/count" -> """
                <cus:CustomerCountResponse
                    xmlns:cus="https://example.org/customer/v1">
                    <cus:customerCount>10</cus:customerCount>
                </cus:CustomerCountResponse>
                """;
            case "/customer/status" -> """
                <cus:CustomerStatusResponse
                    xmlns:cus="https://example.org/customer/v1">
                    <cus:status>ACTIVE</cus:status>
                </cus:CustomerStatusResponse>
                """;
            default -> throw new IOException(
                "No mock response configured for URI: " + uri);
        };

        WebServiceMessage response =
            messageFactory.createWebServiceMessage();

        try {
            Source source = new StringSource(payload);
            TransformerFactory.newInstance()
                .newTransformer()
                .transform(source, response.getPayloadResult());
        }
        catch (TransformerException ex) {
            throw new IOException("Cannot create mock SOAP payload", ex);
        }

        return response;
    }
}
```

Key points to note:

- The creator uses the supplied message factory so the response has the exact message type used by the client.
- `uri` is the target service URI, not the request body.
- This example does not read the request payload; if the response depends on a request field, parse/read the request cleanly while preserving namespace semantics.
- With a SOAP message implementation, the response built from the message factory gets an Envelope matching that implementation and version.
- Do not build responses with a different SOAP factory than the client uses if you want to verify version/header compatibility.

### 10.2. Attaching a Custom Creator

```java
mockServer.expect(connectionTo("https://partner.example.org/customer/count"))
    .andExpect(payload(expectedRequest))
    .andRespond(new RouteBasedResponseCreator());
```

If multiple operations share the same URI, use the request payload QName/action to choose the response; avoid relying solely on URI when one endpoint serves multiple operations. Ensure the expectation still verifies the request matches the intended operation, otherwise the mock creator could mask bugs where the client sends the wrong request.

### 10.3. Custom Creators Can Read the Request

You can inspect the SOAP request to produce a test response with correlation values:

1. Extract payload/headers from the request message using the appropriate SOAP message API.
2. Parse with a safe, namespace-aware XML parser.
3. Build the response message using the provided message factory.
4. Write response payload/headers using the corresponding SOAP API.
5. Throw `IOException` if a valid message cannot be created.

Never do arbitrary string replacement on XML; it easily breaks namespaces, escaping, and encoding. When behavior is straightforward, prefer static fixtures with `withPayload`/`withSoapEnvelope`.

## 11. Verifying the Request Before the Response Creator Runs

`ResponseCreator` is attached after a request expectation; it does not replace `RequestMatcher`. Standard sequence:

```java
mockServer.expect(connectionTo("https://partner.example.org/soap"))
    .andExpect(payload(expectedRequest))
    .andExpect(validPayload(requestSchema))
    .andExpect(xpath(
        "/cus:CustomerCountRequest/cus:customerId",
        Map.of("cus", "https://example.org/customer/v1"))
        .evaluatesTo("C-42"))
    .andRespond(withPayload(responsePayload));
```

Matchers ensure a response is only supplied after the request meets all conditions. If the request has the wrong URI, payload, or schema, the test should fail at the expectation; do not tweak the response creator to mask an invalid request.

Common matchers in `RequestMatchers` include checking payload, connection URI, XSD validity, XPath, and SOAP action (depending on API version). Use static imports or explicit calls for readability.

### 11.1. Multiple Expectations

You can register multiple request/response pairs in the same test:

```java
mockServer.expect(payload(firstRequest))
    .andRespond(withPayload(firstResponse));

mockServer.expect(payload(secondRequest))
    .andRespond(withPayload(secondResponse));

assertEquals("A", client.lookup("first"));
assertEquals("B", client.lookup("second"));

mockServer.verify();
```

Register enough expectations before running the client flow. Do not rely on arbitrary ordering in parallel tests; check your API version if you need one matcher to match multiple times or allow unordered expectations.


## 12. Creating MockWebServiceServer from WebServiceGatewaySupport or ApplicationContext

Not every client holds `WebServiceTemplate` directly in its constructor. Spring-WS offers factory methods supporting common wiring styles.

### 12.1. Clients Extending WebServiceGatewaySupport

For clients extending `WebServiceGatewaySupport`, create the mock server directly from the client:

```java
MockWebServiceServer mockServer =
    MockWebServiceServer.createServer(customerGateway);
```

The factory method retrieves the configured template inside the gateway support class. This is convenient when an application encapsulates client operations in a gateway class.

### 12.2. Creating from ApplicationContext

`createServer(ApplicationContext)` searches for a configured `WebServiceTemplate` in the context; if none is found, it looks for a `WebServiceGatewaySupport` and uses its template. If neither exists, the factory method throws `IllegalArgumentException`.

```java
@SpringJUnitConfig(CustomerClientConfiguration.class)
class CustomerGatewayTest {

    @Autowired
    ApplicationContext applicationContext;

    @Autowired
    CustomerClient customerClient;

    MockWebServiceServer mockServer;

    @BeforeEach
    void setUp() {
        mockServer = MockWebServiceServer.createServer(applicationContext);
    }

    @Test
    void readsCount() {
        mockServer.expect(anything())
            .andRespond(withPayload(new StringSource("""
                <cus:CustomerCountResponse
                    xmlns:cus="https://example.org/customer/v1">
                    <cus:customerCount>10</cus:customerCount>
                </cus:CustomerCountResponse>
                """)));

        assertEquals(10, customerClient.getCustomerCount());
        mockServer.verify();
    }
}
```

The example uses `anything()` solely to keep the factory illustration brief; production-quality tests should use specific matchers like `payload`, `connectionTo`, `xpath`, or `validPayload` to ensure the client sends the right request.

If the context has multiple `WebServiceTemplate`/gateway beans, lookup by your API version's rules may not select the template the test intends. In that case, creating the mock server directly from the specific template or gateway is clearer.

## 13. RequestMatcher and ResponseCreator Are Two Distinct Halves

In an expectation:

```java
mockServer.expect(requestMatcher)
    .andExpect(additionalRequestMatcher)
    .andRespond(responseCreator);
```

- `RequestMatcher` states whether the outbound request matches what the client must send.
- `ResponseCreator` states what the simulated remote service returns once the request satisfies the expectation.
- `ResponseActions` chains additional matchers and the creator.
- `verify()` verifies that expectations were fulfilled.

For example, if a test only sets `withPayload(response)` without strict enough matchers, the client could send the wrong action, URI, or request data and the test would still pass. Design matchers around the outbound contract: operation, QName, `SOAPAction`, required headers, and schema.

### 13.1. A Complete Example with URI, SOAPAction, and Payload

```java
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.RequestMatcher;

RequestMatcher expectedAction = (uri, request) -> {
    if (!(request instanceof SoapMessage soapMessage)) {
        throw new AssertionError("Expected a SOAP message");
    }
    if (!"urn:customer:GetCount".equals(soapMessage.getSoapAction())) {
        throw new AssertionError("Unexpected SOAPAction: "
            + soapMessage.getSoapAction());
    }
};

mockServer.expect(connectionTo("https://partner.example.org/soap/customer"))
    .andExpect(payload(expectedRequest))
    .andExpect(expectedAction)
    .andExpect(validPayload(requestSchema))
    .andRespond(withPayload(responsePayload));

int result = customerClient.getCustomerCount();

assertEquals(10, result);
mockServer.verify();
```

Standard matchers in `RequestMatchers` do not provide a `soapAction(...)` factory in some versions. The example above uses a custom `RequestMatcher` to read `SOAPAction` directly from `SoapMessage`. Check the Javadoc for your `SoapMessage`/binding; `SOAPAction` can be represented differently between SOAP 1.1 and SOAP 1.2, so do not assume it is always an identical HTTP header across transports.

### 13.2. Combining XSD Validation and Response Creators

Request schema validation ensures the client sends contract-compliant XML; the response creator generates an XML fixture. To test the response contract, validate the Java/marshalled result or use schema tests outside mock response creation. `ResponseCreator` does not automatically validate response fixtures against WSDL/XSD before returning them; use verified fixtures or add separate assertions/schema tests.

## 14. Response Headers, Fault Metadata, and Attachments

### 14.1. Response Headers

When the client reads metadata from a SOAP Header, use `withSoapEnvelope` to construct the full envelope. After the client call finishes, assert that header values are propagated to the appropriate result/context. Payload-only response creators are inconvenient when the fixture requires a specific header block.

For example, response headers might carry a correlation ID, WS-Addressing Action/MessageID, or custom partner metadata. Use the namespace URI and role/actor defined in the contract.

### 14.2. Fault Reason and Locale

The fault creators take `String faultStringOrReason` and `Locale`. `Locale` builds the reason in a language supported by the implementation. Tests should check fault code/category and detail contract; avoid depending on localized text if the application does not commit to locale-specific wording.

### 14.3. Attachments and MTOM

`withPayload` only sets the SOAP Body payload; `withSoapEnvelope` provides envelope XML. These XML helpers are not general-purpose ways to build MIME multipart/MTOM attachments. When a client exchanges attachments:

- Write a custom `ResponseCreator` using the SOAP message implementation/attachment API.
- Configure a message factory supporting attachments/MTOM.
- Verify content IDs, media types, bytes/checksums, and XOP include references.
- Release streams/temp resources in tests.
- Use HTTP integration tests when you need to verify actual MIME serialization and wire headers.

Do not treat a simple payload matcher or envelope XML as proof that attachment bytes were transported properly.

## 15. Lifecycle, verify, and reset of MockWebServiceServer

`MockWebServiceServer` provides two expectation-management operations to understand:

- `verify()` confirms all request expectations were satisfied; if any expectation is missing, it throws `AssertionError`.
- `reset()` clears/resets expectations on the mock message sender, allowing a fresh set of expectations to be configured on the same mock server.

A typical test lifecycle is:

1. Create the server in `@BeforeEach` or bind it to a specific test context.
2. Register all request expectations and response creators.
3. Invoke the client method.
4. Assert results/exceptions on the client class.
5. Call `verify`.
6. If reusing the server across scenarios, `reset` before registering new expectations.

### 15.1. Separate Expectations per Test

The simplest pattern is setting up the mock server per test method. With Spring TestContext caching, contexts/client templates can outlive individual tests; the mock server is test infrastructure attached to that template. Never let unverified or stale expectations from one test leak into the next.

### 15.2. Multiple Calls and Expected Counts

If the client calls the remote service multiple times, declare enough request/response expectations or use an expectation-count mechanism supported by your API version. Do not assume a single expectation matches infinitely by default. If request order matters, test order; if requests are independent, configure appropriate expectation semantics.

### 15.3. Parallel Execution and Shared Templates

`MockWebServiceServer` replaces the message sender on the bound `WebServiceTemplate`. If multiple tests run in parallel sharing the same template/sender, expectations can collide. Solutions:

- Create a separate template/client per test instance when running in parallel.
- Do not share a mutable mock server across unrelated test classes.
- Disable parallel execution for test suites sharing transport state until isolated.
- Explicitly reset state and verify inside each test.
- Never allow a test that thinks it is using a mock server to call a real remote service through a different template bean.


## 16. Response Test Matrix for SOAP Clients

A client integration test suite should cover several response categories to test parsing, mapping, fault handling, and transport policy.

| Category | ResponseCreator | What to Assert |
|---|---|---|
| Happy path | `withPayload` | Java result unmarshals correctly |
| Resource fixture | `withPayload(Resource)` | Classpath fixture loads cleanly |
| SOAP Header | `withSoapEnvelope` | Header/correlation metadata is processed |
| SOAP Fault Client/Sender | `withClientOrSenderFault` | Fault mapping and fail-fast |
| SOAP Fault Server/Receiver | `withServerOrReceiverFault` | Fault mapping, retry classification |
| MustUnderstand | `withMustUnderstandFault` | Client handles protocol Fault |
| VersionMismatch | `withVersionMismatchFault` | Version mismatch is recognized |
| Connection error | `withError` | `WebServiceTemplate`/client error handling |
| I/O exception | `withException(IOException)` | Transport exception path |
| Runtime exception | `withException(RuntimeException)` | Runtime failure propagation |
| Dynamic response | Custom `ResponseCreator` | Response driven by URI/request |
| Full Fault detail | `withSoapEnvelope` | Client parses partner fault detail |
| Attachment response | Custom `ResponseCreator` | Client handles MIME/MTOM bytes |

### 16.1. High-Value Assertions

- Verify the request has the right URI, operation, action, and payload before creating a mock response.
- Verify response object values, including decimals, dates, optional fields, and nested objects.
- Verify SOAP Faults map to the right exceptions/domain results.
- Verify transport errors are not misinterpreted as business Faults.
- Verify the client does not retry non-retryable requests.
- Verify retryable errors bound attempts/backoff and avoid duplicate side effects.
- Verify expectations after the flow, even when the client throws an exception.

### 16.2. Testing Malformed Responses

`withPayload` builds a response from an XML fixture, but the fixture can violate the schema or fail to unmarshal. Use malformed cases to verify the client's unmarshaller/schema validation raises errors properly. This tests serialization/contract failure, unlike `withException`, because the connection can still deliver normal SOAP bytes while the content is invalid.

Distinguish clearly:

1. No response received.
2. Response bytes received, but XML parsing fails.
3. XML parses, but QName/schema does not match.
4. JAXB unmarshals, but data is missing or out of range.
5. Valid SOAP Fault.
6. Valid response whose business content indicates an error.

Each case has different telemetry and remediation.

## 17. Limitations of MockWebServiceServer

`MockWebServiceServer` replaces the template's `WebServiceMessageSender` with a mock sender. The client still executes `WebServiceTemplate`, marshalling, callbacks, client interceptors, and response extraction, but opens no external HTTP connection.

| Well Tested | Needs Additional Testing |
|---|---|
| Request XML, payload, QName, `SOAPAction` in message abstraction | Real HTTP headers/statuses if transport depends on wire behavior |
| Response payload, SOAP Envelope/Header/Fault | HTTP 4xx/5xx mapping from a real server |
| JAXB marshalling/unmarshalling | SOAP toolkit interoperability over the network |
| Client interceptors and fault handling | TLS/mTLS, hostname/certificate validation |
| Client wrappers, retry classification via controlled responses | Connection pooling, real network timeouts |
| XML schema/contract fixtures | Reverse proxies, ingress, DNS, and load balancers |
| Custom `ResponseCreator`/`RequestMatcher` behavior | MTOM MIME wire serialization if helpers do not construct it |

Do not treat `MockWebServiceServer` tests as full remote end-to-end API tests. They verify the client SOAP pipeline's behavior against controlled simulated responses. To prove the partner server actually returns the expected statuses/headers, TLS chain, attachments, or performance, write separate transport integration tests.

## 18. Common Errors and Troubleshooting Table

| Symptom | Common Cause | How to Check |
|---|---|---|
| Request does not match expectation | Payload/URI/action differs from fixture | XML diff, `connectionTo`, `payload`, XPath |
| No mock response created | Request fails matcher or another template was called | Verify the right template has the mock server bound |
| Client still calls real endpoint | Mock server bound to wrong `WebServiceTemplate` | Compare injected template vs. caller template |
| Response unmarshal error | Wrong QName/schema/JAXB context | Response fixture, XSD, `ObjectFactory` |
| SOAP Fault becomes unexpected exception | Custom `FaultMessageResolver`/client wrapper | Inspect resolver and public API |
| `withError` doesn't throw expected error | `checkConnectionForError` changed or custom sender | `WebServiceTemplate` configuration |
| `withException(IOException)` wrapper differs | Transport wrapper/version | Assert appropriate public exception type |
| Missing response Header | Used `withPayload` instead of `withSoapEnvelope` | Full SOAP Envelope fixture |
| SOAP 1.2 response fails to parse | Fixture uses SOAP 1.1 namespace | Message factory/version |
| Fault detail unreadable | Wrong XML Detail namespace/element | XPath/QName and partner schema |
| `verify` fails | Client didn't call or call count differs from expectation | Client flow and expectation list |
| Flaky test | Shared mock server/template or stale expectations | Per-test setup, `reset`, disable unsafe parallel |
| Tests pass but real HTTP fails | Mock sender does not verify transport | HTTP/container integration test |
| Attachment empty/corrupt | Creator does not produce real MIME attachment | Custom message attachment API, MIME test |

### Investigation Steps

1. Confirm the mock server is bound to the exact `WebServiceTemplate` the client uses.
2. Check the first failing request matcher: URI, `SOAPAction`, payload, or headers.
3. Check whether the response fixture matches the SOAP version and namespace.
4. Distinguish Faults, connection errors, and exceptions by the response creator in use.
5. Check `FaultMessageResolver`, `checkConnectionForError`, and `checkConnectionForFault`.
6. Check JAXB context, generated types, XSD imports, and response root QName.
7. Verify `verify()` and the mock server lifecycle.
8. If the issue only reproduces over real HTTP/network, move to a transport integration test instead of adding mock workarounds.

## 19. Hands-On Exercise: Simulating a Customer SOAP Partner

Build a client calling a partner to fetch customer info; use `MockWebServiceServer` to produce scenario-based responses.

### Phase A — Basic Client

1. Create request/response XSDs for `GetCustomerCount`.
2. Generate JAXB classes or create request/response models matching the contract.
3. Configure `WebServiceTemplate` with a message factory, marshaller, and partner URI.
4. Write `CustomerClient` using `marshalSendAndReceive`.
5. Create a JUnit 5 test and bind `MockWebServiceServer` to the right template.

### Phase B — Success Responses

6. Create expectations for request payload and URI.
7. Create a response using `withPayload(Source)`.
8. Assert the Java result.
9. Move the fixture to a `Resource` under `src/test/resources` and use `withPayload(Resource)`.
10. Create a full SOAP Envelope containing `CorrelationId` with `withSoapEnvelope`.
11. Verify the client reads the response header if specified by the contract.

### Phase C — SOAP Faults and Transport Errors

12. Use `withClientOrSenderFault` to simulate a partner-rejected request.
13. Use `withServerOrReceiverFault` to simulate a partner service failure.
14. Use `withMustUnderstandFault` to test mandatory header behavior.
15. Use `withVersionMismatchFault` for version incompatibility.
16. Use a full SOAP Fault envelope to test a partner-specific Detail code.
17. Use `withError` to test connection-level errors.
18. Use `withException(IOException)` to test response-read failures.
19. Use `withException(RuntimeException)` to test runtime propagation.
20. Assert exception classification and retryability per client policy.

### Phase D — Custom Creator and Lifecycle

21. Implement `RouteBasedResponseCreator` selecting responses by URI.
22. Extend the creator to use request QName or request correlation.
23. Register multiple expectations for a sequence of client operations.
24. Call `verify` to confirm all requests occurred.
25. Use `reset` when reusing the mock server in a controlled test scenario.
26. Run tests in parallel if each test has template/mock server isolation; otherwise keep them sequential.

### Phase E — Negative Cases and Integration Scope

27. Return malformed XML; confirm unmarshal failure.
28. Return valid XML that violates the schema; verify validation.
29. Return SOAP 1.1 and 1.2 responses matching each template/message factory.
30. If the client uses MTOM, build an attachment response with a custom creator and verify bytes.
31. Create a separate HTTP integration test to verify status/headers/TLS.
32. Document the test matrix and public error contract of `CustomerClient`.

### Self-Check Questions

1. What role does `ResponseCreator` play in `MockWebServiceServer`?
2. What do the three parameters of `createResponse` mean?
3. How does `ResponseCreators.withPayload` differ from `withSoapEnvelope`?
4. Why should you verify the request with `RequestMatcher` before creating a response?
5. When should you use `Resource` instead of `StringSource`?
6. How does a SOAP Fault differ from a connection error?
7. How does `withClientOrSenderFault` differ from `withServerOrReceiverFault`?
8. Why is a SOAP Fault converted to `SoapFaultClientException` by default?
9. How do `withError` and `withException(IOException)` simulate failures differently?
10. With a custom `FaultMessageResolver`, how must tests adapt?
11. Why is `withSoapEnvelope` suitable when testing SOAP Headers?
12. How do you ensure Fault Detail XML matches the partner contract?
13. When is a custom `ResponseCreator` needed?
14. Why must a custom creator use the passed `WebServiceMessageFactory`?
15. What does `MockWebServiceServer.verify()` confirm?
16. What does `reset()` do?
17. How do you prevent a shared mock server from causing flaky tests?
18. Why can't `MockWebServiceServer` test real TLS/HTTP servers?
19. How do you distinguish malformed response XML from a SOAP Fault?
20. When are HTTP/MTOM integration tests needed in addition to the mock sender?


## 20. Definition of Done — ResponseCreator and ResponseCreators

A SOAP client test suite using `MockWebServiceServer` is complete when:

### Setup and Request Expectations

- [ ] `MockWebServiceServer` is bound to the exact `WebServiceTemplate`/gateway/`ApplicationContext` used by the real client.
- [ ] `spring-ws-test` dependency version matches Spring-WS core and Spring Framework.
- [ ] `RequestMatcher` verifies URI, payload, operation/action/headers per required contract.
- [ ] Expectations are registered before client calls and match the expected count.
- [ ] Client methods are invoked through the public API, not bypassed by calling internal code directly.

### Response Creation

- [ ] Happy paths use `withPayload` or `withSoapEnvelope` matching the response structure.
- [ ] Resource fixtures are read with the right encoding, namespace, and schema.
- [ ] Envelope/Fault SOAP version matches the message factory/client.
- [ ] Fault creators cover Client/Sender, Server/Receiver, and required Fault types.
- [ ] `withError` and `withException` are tested separately per transport failure boundary.
- [ ] Custom `ResponseCreator`s use the provided factory rather than creating messages with an unrelated factory.
- [ ] Fault details/headers/attachments have fixtures when the client depends on that metadata.

### Client Behavior and Lifecycle

- [ ] JAXB/unmarshaller and XSD/namespace mapping are verified.
- [ ] `FaultMessageResolver`/client wrappers are tested via the public exception/result contract.
- [ ] Retry/fallback applies only to faults/errors classified as retryable and is bounded.
- [ ] `verify()` is called to ensure expectations were satisfied.
- [ ] `reset()`/setup prevents stale expectations across scenarios.
- [ ] Test isolation is guaranteed for parallel execution and shared templates.
- [ ] Tokens, credentials, private data, or unmasked SOAP payloads are never logged.

### Test Scope

- [ ] Test documentation clarifies that `MockWebServiceServer` simulates `WebServiceMessageSender`.
- [ ] HTTP statuses/headers, TLS/mTLS, proxies, network timeouts, and pooling are tested separately when important.
- [ ] Attachment/MTOM wire formatting has separate integration tests if used by the client.
- [ ] Interoperability tests against real/staging endpoints exist when required by the contract.

**Remember:** `ResponseCreator` defines how `MockWebServiceServer` builds a response `WebServiceMessage` for a matched request. `ResponseCreators` provides factories for payloads, full SOAP Envelopes, SOAP Faults, connection errors, and exceptions. Choose creators by failure boundary, verify requests independently with `RequestMatcher`, invoke the client through `WebServiceTemplate`, and finish with `verify()`. A passing mock response proves client handling within the test pipeline, not that the real remote HTTP/TLS endpoint works.

## 21. References

- [Spring Web Services 4.1.4 — Client-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#client-side-testing): guide to `MockWebServiceServer`, request expectations, `ResponseCreator`, and `ResponseCreators`.
- [ResponseCreator API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/ResponseCreator.html): `createResponse` interface and the three parameters `uri`/`request`/`messageFactory`.
- [ResponseCreators API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/ResponseCreators.html): factory methods for payloads, envelopes, Faults, connection errors, and exceptions.
- [MockWebServiceServer API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/MockWebServiceServer.html): factory methods, `expect`, `verify`, and `reset`.
- [ResponseActions API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/ResponseActions.html): `andExpect` and `andRespond`.
- [RequestMatchers API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/test/client/RequestMatchers.html): request matchers used in mock client tests.
- [WebServiceTemplate API 4.1.x](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/client/core/WebServiceTemplate.html): `FaultMessageResolver`, error/fault handling, and client execution.
- [Spring Framework — Testing](https://docs.spring.io/spring-framework/reference/testing.html): JUnit, `TestContext`, and `ApplicationContext` integration.
- [W3C — SOAP 1.1](https://www.w3.org/TR/2000/NOTE-SOAP-20000508/): SOAP Envelope, Header, Body, and Fault.
- [W3C — SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/): SOAP 1.2 Envelope, Fault Code/Reason/Detail, and processing model.
- [W3C — XML Schema](https://www.w3.org/TR/xmlschema11-1/): XML schema validation and contract design.
- [W3C — MTOM](https://www.w3.org/TR/soap12-mtom/): SOAP message transmission optimization mechanism.
