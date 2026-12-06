# Creating Custom Matchers and Responses for Contract-Specific Rules

When testing SOAP clients with Spring-WS `MockWebServiceServer`, default matchers like `payload()` or `xpath()` are often enough to check basic XML. Real contracts, however, frequently enforce multiple simultaneous conditions: the client must call the right endpoint URI, send `SOAPAction`/WS-Addressing Action, pass partner headers with the exact QName, sign or encrypt messages per policy, and serialize decimals/dates according to conventions. Responses may also need to vary based on the request, return SOAP Faults with specific error codes, or simulate failure responses to test retries and fallbacks.

Spring-WS lets you extend tests via two strategy interfaces:

- **`RequestMatcher`**: inspects the request actually sent by `WebServiceTemplate`. The test verifies URI, SOAP message, payload, headers, and related rules. If a condition fails, the matcher throws `AssertionError`.
- **`ResponseCreator`**: builds the response for `WebServiceTemplate` to consume once the request is accepted by matchers. The creator builds a SOAP Body based on input, adds SOAP Headers, creates a Fault, or simulates special failure responses.

This lesson belongs to the **Client Testing** chapter of the **SPRING_WEB_SERVICES** module: contract-first SOAP development with XSD/WSDL, JAXB/OXM, endpoints and clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. The focus is writing **custom matchers and responses for contract-specific rules**, keeping tests close to real messages while isolating external networks and services.

## 1. Where MockWebServiceServer Fits in Client Testing

A Spring-WS client typically calls `WebServiceTemplate` to marshal requests, send SOAP messages, and unmarshal responses. In client integration tests, `MockWebServiceServer` replaces the message sender with an expectation-driven mock sender:

~~~mermaid
sequenceDiagram
    participant T as Test
    participant C as SOAP client
    participant W as WebServiceTemplate
    participant M as MockWebServiceServer
    T->>M: expect(custom RequestMatcher)
    T->>M: andRespond(custom ResponseCreator)
    T->>C: call client operation
    C->>W: marshalSendAndReceive(request)
    W->>M: SOAP request + URI
    M->>M: execute RequestMatcher
    M->>M: execute ResponseCreator
    M-->>W: mock SOAP response
    W->>W: unmarshal response / resolve Fault
    W-->>C: DTO or exception
    C-->>T: result
    T->>M: verify expectations
~~~

The mock server verifies the XML and headers created by the client without opening a real HTTP connection. Per Spring-WS Reference 4.1.4, the standard flow is creating the server from `WebServiceTemplate`, registering `RequestMatcher` via `expect(...)`, supplying `ResponseCreator` via `andRespond(...)`, calling the client normally, and finally calling `verify()`. [Spring-WS 4.1.4 — Client-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)

### 1.1. When Do You Need Custom Strategies?

| Testing Need | Default Matcher/Creator | When Custom Is Needed |
| --- | --- | --- |
| Compare request XML | `payload(...)` | Interdependent fields or specialized canonicalization |
| Check XSD | `validPayload(...)` | Rules outside XSD like decimal scale or cross-field invariants |
| Check XPath | `xpath(...)` | Aggregating multiple nodes and raising domain-meaningful errors |
| Check SOAP Header | `soapHeader(...)` | QName/value/cardinality/multiple headers/WS-A metadata |
| Check URI | `connectionTo(...)` | URI matching host/path/query against policy |
| Static response payload | `withPayload(...)` | Body/headers depending on the request |
| Standard SOAP Fault | `withClientOrSenderFault(...)` | Fault detail/code depending on the request |
| Transport error/exception | `withError(message)`, `withException(exception)` | Scenario-specific conditions and error types |

Do not write a custom matcher just to replace a built-in one. Keep tests simple whenever `RequestMatchers`/`ResponseCreators` already express the contract.

## 2. The Two Interfaces and Their Contracts

### 2.1. RequestMatcher

The interface resides in package:

~~~java
org.springframework.ws.test.client.RequestMatcher
~~~

API contract:

~~~java
public interface RequestMatcher {
    void match(URI uri, WebServiceMessage request)
            throws IOException, AssertionError;
}
~~~

`uri` is the URI used by `WebServiceTemplate` for the exchange; `request` is the outbound message created to be sent. A matcher should:

- Only read and assert on the request.
- Throw `AssertionError` with diagnostic details when an expectation fails.
- Never mutate the request to "fix" the client; mutation can hide serialization bugs.
- Never call real services, open network connections, or write business data.
- Check URI/headers according to contract semantics, not XML attribute order or prefixes.

`MockWebServiceServer.expect(RequestMatcher)` accepts a matcher; you can chain matchers with `andExpect(...)` before configuring the response. [RequestMatcher API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatcher.html)

### 2.2. ResponseCreator

The interface resides in package:

~~~java
org.springframework.ws.test.client.ResponseCreator
~~~

API contract:

~~~java
public interface ResponseCreator {
    WebServiceMessage createResponse(
            URI uri,
            WebServiceMessage request,
            WebServiceMessageFactory messageFactory)
            throws IOException;
}
~~~

The creator receives the URI, the verified request, and the corresponding message factory. It returns a `WebServiceMessage` to the mock sender. Use `messageFactory` to create a message compatible with the test's SOAP version and factory; never construct an unrelated `WebServiceMessage` implementation manually.

`ResponseCreator` may read the request to respond dynamically, but should not treat the request as verified by a real server, access external databases/services that make tests non-deterministic, or reuse the same mutable message across multiple calls.

These are independent strategy interfaces; Spring-WS provides factory methods in `RequestMatchers` and `ResponseCreators` for most common cases. [Spring-WS Reference 4.1.4 — RequestMatcher and ResponseCreator](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)

## 3. Writing a Custom RequestMatcher for URI and SOAP Payload

Suppose the Orders contract requires:

- Calling endpoint `https://partner.example.test/soap/orders`.
- Payload root has QName `{urn:example:orders:v1}GetOrderRequest`.
- `orderId` is non-empty and properly formatted.
- Client sends `SOAPAction` matching the operation.

We can combine these conditions into a clearly named matcher:

~~~java
import java.io.IOException;
import java.net.URI;
import javax.xml.transform.Source;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMResult;
import javax.xml.transform.Transformer;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.RequestMatcher;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class GetOrderRequestMatcher implements RequestMatcher {
    private static final String EXPECTED_URI =
            "https://partner.example.test/soap/orders";
    private static final String NS = "urn:example:orders:v1";
    private static final String EXPECTED_ACTION =
            "urn:example:orders:action:GetOrder";

    @Override
    public void match(URI uri, WebServiceMessage request)
            throws IOException, AssertionError {
        assertEquals(EXPECTED_URI, uri.toString(), "Endpoint URI");

        if (!(request instanceof SoapMessage soap)) {
            throw new AssertionError("Expected SOAP message");
        }
        assertEquals(EXPECTED_ACTION, soap.getSoapAction(), "SOAPAction");

        Document document = toDocument(request.getPayloadSource());
        Element root = document.getDocumentElement();
        assertQName(root, NS, "GetOrderRequest");

        String orderId = childText(root, NS, "orderId");
        if (orderId == null || !orderId.matches("ORD-[0-9]{6}")) {
            throw new AssertionError(
                    "orderId must match ORD- followed by six digits");
        }
    }

    private static Document toDocument(Source source) {
        try {
            DOMResult result = new DOMResult();
            Transformer transformer =
                    TransformerFactory.newInstance().newTransformer();
            transformer.transform(source, result);
            Node node = result.getNode();
            if (node instanceof Document document) {
                return document;
            }
            if (node instanceof Element element) {
                Document document = element.getOwnerDocument();
                if (document != null) {
                    return document;
                }
            }
            throw new AssertionError("Payload did not produce a DOM document");
        } catch (TransformerException ex) {
            throw new AssertionError("Cannot read SOAP payload", ex);
        }
    }

    private static void assertQName(
            Element element, String namespace, String localName) {
        if (!namespace.equals(element.getNamespaceURI())
                || !localName.equals(element.getLocalName())) {
            throw new AssertionError(
                    "Unexpected payload root QName: {"
                            + element.getNamespaceURI() + "}"
                            + element.getLocalName());
        }
    }

    private static String childText(
            Element parent, String namespace, String localName) {
        for (Node node = parent.getFirstChild();
             node != null; node = node.getNextSibling()) {
            if (node instanceof Element element
                    && namespace.equals(element.getNamespaceURI())
                    && localName.equals(element.getLocalName())) {
                return element.getTextContent().trim();
            }
        }
        return null;
    }

    private static void assertEquals(
            String expected, String actual, String label) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + ": expected <" + expected + "> but was <"
                            + actual + ">");
        }
    }
}
~~~

This is an illustrative implementation for JDKs with DOM support; imports and exceptions can be tailored to your project's Java/JAXP version. For large payloads, prefer SAX/StAX or XPath over materializing the entire DOM. The matcher only checks the `SOAPAction` exposed via `SoapMessage`; for SOAP 1.2, `action` may be represented as a `Content-Type` parameter depending on binding/provider, so use a matcher matching your message factory/version rather than assuming all versions read it identically.

### 3.1. Notes on DOM and QName

Do not write:

~~~java
assertEquals("GetOrderRequest", root.getNodeName());
~~~

`getNodeName()` depends on prefixes like `ord:GetOrderRequest`. Compare `getNamespaceURI()` and `getLocalName()`. Prefixes can change without changing the QName.

### 3.2. Combining Custom Matchers with Built-In Matchers

~~~java
mockServer.expect(connectionTo(
                "https://partner.example.test/soap/orders"))
        .andExpect(new GetOrderRequestMatcher())
        .andExpect(validPayload(orderRequestSchema))
        .andRespond(withPayload(orderResponsePayload));
~~~

This separates responsibilities: `connectionTo` verifies the URI, the custom matcher checks domain-specific rules, `validPayload` checks XSD compliance, and the response creator builds the payload. Avoid repeating the same assertions across multiple places unnecessarily.

## 4. Custom Matchers for SOAP Headers and WS-Addressing

Many partner contracts mandate specific headers:

~~~xml
<soap:Header>
    <ctx:PartnerContext xmlns:ctx="urn:example:context:v1">
        <ctx:partnerId>PARTNER-42</ctx:partnerId>
        <ctx:correlationId>corr-9001</ctx:correlationId>
    </ctx:PartnerContext>
    <wsa:Action xmlns:wsa="http://www.w3.org/2005/08/addressing">
        urn:example:orders:action:GetOrder
    </wsa:Action>
</soap:Header>
~~~

A matcher can cast the message to `SoapMessage`, iterate over `SoapHeader`, and verify the header QName, cardinality, and values:

~~~java
import java.util.Iterator;
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeader;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

private static SoapHeaderElement requireSingleHeader(
        SoapMessage message, QName expectedName) {
    SoapHeader header = message.getSoapHeader();
    Iterator<SoapHeaderElement> elements =
            header.examineAllHeaderElements();

    SoapHeaderElement found = null;
    while (elements.hasNext()) {
        SoapHeaderElement candidate = elements.next();
        if (expectedName.equals(candidate.getName())) {
            if (found != null) {
                throw new AssertionError(
                        "Duplicate SOAP header " + expectedName);
            }
            found = candidate;
        }
    }
    if (found == null) {
        throw new AssertionError("Missing SOAP header " + expectedName);
    }
    return found;
}
~~~

Then extract the header payload via the `SoapHeaderElement`/`Source` API for your implementation, parse it in a namespace-aware manner, and assert `partnerId`. Checking for duplicate headers is critical when the contract requires exactly one element; checking only "header exists" does not verify cardinality.

### 4.1. Verifying WS-Addressing

Spring-WS's `ActionCallback` can generate WS-Addressing `Action`/`To` and related headers depending on version. A custom matcher can verify:

- `Action` URI matches the operation.
- `To` matches the logical endpoint if required by contract.
- `MessageID` is validly formatted when the client must send it.
- `ReplyTo`/`FaultTo` comply with policy and never point outside allowlists.
- Header namespace/version matches WS-Addressing 1.0 or the partner-agreed draft.

Do not assert that `MessageID` equals a fixed UUID if the production client generates a new ID per call. Instead, check format, uniqueness within tests, or the relationship between request and response `RelatesTo`.

### 4.2. Checking a SOAP Header Is Not Checking WS-Security

Seeing `wsse:Security` only confirms the header exists. It does not prove the signature is valid, the certificate is trusted, the Timestamp has not expired, or the Body was actually signed. For outbound signing tests, use WSS4J/keystore fixtures and verify signatures with the proper cryptographic components; never substitute an element-name-only matcher.

## 5. Writing a Request-Dependent Custom ResponseCreator

Some contracts return responses driven by the request:

- `GetOrderStatus` returns status for the given order ID.
- The response carries the matching correlation ID.
- The response uses a versioned namespace matching the operation/request.
- SOAP Headers contain a partner reference.

Example custom creator generating a response Body from the order ID:

~~~java
import java.io.IOException;
import java.net.URI;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerException;
import javax.xml.transform.TransformerFactory;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.ResponseCreator;
import org.springframework.xml.transform.StringSource;

public final class OrderStatusResponseCreator implements ResponseCreator {
    @Override
    public WebServiceMessage createResponse(
            URI uri,
            WebServiceMessage request,
            WebServiceMessageFactory messageFactory)
            throws IOException {
        String orderId = extractOrderId(request);
        String status = orderId.endsWith("000001")
                ? "SHIPPED"
                : "PROCESSING";

        String responseXml = """
            <ord:GetOrderStatusResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>%s</ord:orderId>
                <ord:status>%s</ord:status>
            </ord:GetOrderStatusResponse>
            """.formatted(escapeXml(orderId), status);

        WebServiceMessage response = messageFactory.createWebServiceMessage();
        try {
            Transformer transformer =
                    TransformerFactory.newInstance().newTransformer();
            transformer.transform(
                    new StringSource(responseXml),
                    response.getPayloadResult());
        } catch (TransformerException ex) {
            throw new IOException("Cannot create SOAP response", ex);
        }

        if (response instanceof SoapMessage soapResponse) {
            soapResponse.setSoapAction(
                    "urn:example:orders:action:GetOrderStatusResponse");
        }
        return response;
    }

    private static String extractOrderId(WebServiceMessage request)
            throws IOException {
        // Parse {urn:example:orders:v1}orderId using a namespace-aware
        // XML API and validate format before returning.
        throw new UnsupportedOperationException(
                "Implement namespace-aware extraction for this contract");
    }

    private static String escapeXml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&apos;");
    }
}
~~~

This is an illustrative skeleton: `extractOrderId` is intentionally left for the application to implement with a namespace-aware parser and format validation. `escapeXml` allows safely interpolating escaped text into the template; when mapping is complex or involves mixed content, prefer building DOM/StAX nodes instead of manual XML string serialization.

### 5.1. Avoid Custom Creators When Responses Are Static

When the response is fixed, `withPayload(...)` is simpler and clearer. Only use a request-dependent creator when testing a specific contract rule, such as response correlation or branching on operation input.

## 6. ResponseCreator Adding SOAP Headers

A client may need to receive response headers:

~~~xml
<soap:Header>
    <ctx:Correlation xmlns:ctx="urn:example:context:v1">
        corr-9001
    </ctx:Correlation>
</soap:Header>
~~~

With SOAP implementations supporting `SoapMessage`, the creator can build a message via the factory, write the payload to `getPayloadResult()`, and add headers using `getSoapHeader().addHeaderElement(QName)`:

~~~java
import javax.xml.namespace.QName;
import org.springframework.ws.soap.SoapHeaderElement;
import org.springframework.ws.soap.SoapMessage;

QName correlationName =
        new QName("urn:example:context:v1", "Correlation", "ctx");

SoapMessage soapResponse = (SoapMessage)
        messageFactory.createWebServiceMessage();

SoapHeaderElement correlation =
        soapResponse.getSoapHeader().addHeaderElement(correlationName);
correlation.setText("corr-9001");
~~~

This is the creator body; place it inside a `ResponseCreator` implementation and write the response payload before returning the message. If the response includes WS-Addressing headers, generate them with the appropriate API/header callback adhering to the spec namespace/version; never hand-craft an almost-standard header.

## 7. Building SOAP Faults per Custom Rules

Clients must handle business faults per contract, such as:

- SOAP Sender/Client Faults for invalid requests.
- SOAP Receiver/Server Faults for transient processing failures.
- Fault details containing `errorCode`, `message`, and `correlationId`.
- Distinct Fault codes/reasons for SOAP 1.1 and SOAP 1.2.

Spring-WS `ResponseCreators` provides standard creators: `withMustUnderstandFault`, `withClientOrSenderFault`, `withServerOrReceiverFault`, and `withVersionMismatchFault`. Use them when tests only need standard Fault types. [Spring-WS Reference — ResponseCreators](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)

When you need custom Fault details, create a `SoapMessage` and configure `SoapBody` via the message factory:

~~~java
import java.io.IOException;
import java.net.URI;
import java.util.Locale;
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.WebServiceMessageFactory;
import org.springframework.ws.soap.SoapBody;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.client.ResponseCreator;

public final class PartnerRejectedFaultCreator implements ResponseCreator {
    @Override
    public WebServiceMessage createResponse(
            URI uri,
            WebServiceMessage request,
            WebServiceMessageFactory messageFactory)
            throws IOException {
        WebServiceMessage message = messageFactory.createWebServiceMessage();
        if (!(message instanceof SoapMessage response)) {
            throw new IOException("Expected SOAP message factory");
        }

        SoapBody body = response.getSoapBody();
        body.addClientOrSenderFault(
                "Partner request rejected by contract policy",
                Locale.ENGLISH);
        return response;
    }
}
~~~

The Fault body API differentiates SOAP 1.1/1.2 via the message factory. To test custom Details, obtain `SoapFault` from the body, add a detail element with the right QName, and write content using an XML API. The creator above builds a basic Fault reason; it does **not** yet create a structured detail.

### 7.1. Verifying Faults on the Client

| What to Verify | Why |
| --- | --- |
| SOAP version/Fault code | Client can distinguish Sender vs. Receiver |
| Fault reason | Supports redacted diagnostics |
| Detail QName and error code | Maps to domain exceptions/errors |
| Correlation ID | Links logs and requests |
| Retry decision | Sender/client faults generally do not retry verbatim; receiver faults may retry per policy |
| No internal leaks | Stack traces/SQL/secrets never returned to callers |

Never retry every SOAP Fault. Retry rules depend on fault code, detail/error code, and operation idempotency.

## 8. Matchers Checking Contract Rules Beyond XSD

XSD can validate types, occurrences, patterns, and enumerations. However, some conditions live at the message/business contract level:

- Two fields must satisfy a relation, e.g., `startDate <= endDate`.
- `currency` must belong to the partner's registered currencies.
- If `deliveryMode=EXPRESS`, a signature or insurance reference must be present.
- `requestId` must match the header correlation.
- Specific PII fields must not be sent to a given partner endpoint.

A custom matcher is a great place to verify the client **serialized the rule properly**. Server-side domain rules must still be enforced on the production server; client tests do not replace server validation.

### 8.1. Checking Decimal Lexical/Precision Rules

Suppose the contract requires amounts to have at most two decimal places:

~~~text
Allowed: 12.34
Allowed: 0.10
Rejected by partner contract: 12.345
Policy question: whether 12.3400 is equivalent to 12.34
~~~

Do not assume lexical scale is preserved simply because two values are numerically equal. The contract must clarify whether scale is a business rule or purely formatting.

### 8.2. Checking Timestamps and Timezones

For `xs:dateTime`, a matcher can parse into `OffsetDateTime`/`XMLGregorianCalendar` per contract and assert offset/range. Never compare strings if the contract specifies instants; conversely, do not normalize timezones if the partner requires preserving the local offset.

## 9. Custom Matchers Using XPath Instead of Manual DOM

If conditions are short XPath expressions, use standard `RequestMatchers.xpath(...)`. A custom matcher is helpful when combining multiple XPaths, converting node values to objects, or producing contextual error messages.

Conceptual matcher example:

~~~java
public final class PaymentRequestMatcher implements RequestMatcher {
    @Override
    public void match(URI uri, WebServiceMessage request) {
        // 1. Check URI.
        // 2. Use namespace-aware XPath to read:
        //    paymentId, amount, currency, merchantId.
        // 3. Assert amount > 0.
        // 4. Assert currency is in the fixture allowlist.
        // 5. Assert header correlation matches payload requestId.
    }
}
~~~

This is pseudocode describing the rules. When implementing, compile `XPathExpression` once with explicit namespace mappings rather than creating a new XPath compiler for every field if the matcher checks many fields. Never write namespace-unaware XPath selecting nodes by local name when multiple vocabularies could collide.

## 10. Combining Matchers with XSD, URI, and SOAP Headers

A well-structured expectation separates conditions:

~~~java
mockServer.expect(connectionTo(endpoint))
    .andExpect(validPayload(requestSchema))
    .andExpect(soapHeader(new QName(
            "urn:example:context:v1", "PartnerContext")))
    .andExpect(new GetOrderRequestMatcher())
    .andRespond(new OrderStatusResponseCreator());
~~~

Matcher order gives clear diagnostics: URI, schema, basic headers, then custom business rules. All together verify **a single request expectation**; do not split matchers into multiple expectations when the client sends only one SOAP request.

## 11. ResponseCreators for Special Scenarios

Built-in `ResponseCreators` include:

| Creator | Simulates |
| --- | --- |
| `withPayload(Source/Resource)` | Normal SOAP response |
| `withError(message)` | Response connection error |
| `withException(IOException)` | Exception reading response |
| `withMustUnderstandFault(...)` | MustUnderstand Fault |
| `withClientOrSenderFault(...)` | Sender/Client Fault |
| `withServerOrReceiverFault(...)` | Receiver/Server Fault |
| `withVersionMismatchFault(...)` | VersionMismatch Fault |

Use responses matching the failure boundary:

- HTTP/transport errors to test network exception handling.
- SOAP Faults to test protocol/business fault resolution.
- Schema-invalid payloads in completed SOAP exchanges to test response unmarshalling/validation.
- Schema-valid payloads with unusual business values to test client-side mapping/validation.

Never use a SOAP Fault as a stand-in for a TLS handshake error; TLS fails before any SOAP response exists. `MockWebServiceServer` does not open sockets/TLS, so certificate/hostname checks need dedicated transport integration tests.

## 12. Controlling Expectation Order and verify

`MockWebServiceServer` allows registering multiple expectations. Each test should:

1. Create a fresh mock server for the corresponding `WebServiceTemplate`.
2. Register the exact expected number of requests.
3. Specify which matcher and response creator apply to each request.
4. Call the client operation.
5. Assert the business result or exception.
6. Call `verify()` to ensure all expectations were consumed.

If the client retries, register the matching number of expectations or design an explicit expectation sequence. Never let `anything()` match everything and accidentally hide a call to the wrong endpoint or an extra invocation. When testing retries, assert the exact attempt count, URI, payload/idempotency key, and timing/backoff if exposed by the client policy.

### 12.1. Reset and Isolation Between Tests

Create an independent mock server in each test/setup lifecycle. Do not share a mutable mock server across tests running in parallel. Understand how `WebServiceTemplate` binds the mock sender; if two tests mutate a singleton template in the context simultaneously, they can collide. Isolate template beans/test contexts or serialize tests accordingly.

## 13. What Client Security Matchers/Creators Can and Cannot Prove

A custom matcher can verify:

- SOAP Header contains `wsse:Security`.
- Presence of `wsu:Timestamp`, `ds:Signature`, `xenc:EncryptedData`.
- QNames/algorithm attributes per policy.
- URI/`Action`/`To` and correlation metadata.

Checking presence alone does **not** prove:

- The signature is cryptographically valid.
- The certificate belongs to an accepted trust chain.
- Signed parts actually cover the Body and critical headers.
- Timestamp is still valid or replay is blocked.
- Encrypted content can be decrypted with the partner's private key.

To test outbound security, use test keystores/certificates, verify signatures with independent WSS4J/crypto components, and decrypt responses when needed. Never use production private keys or secrets. The mock server only checks the constructed request message; real partner validation/interoperability still requires testing with the proper security stack.

## 14. Message-Layer Client Test Example

Suppose `OrderClient` uses `WebServiceTemplate` and returns `OrderStatus`. A test can look like:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.ws.test.client.ResponseCreators.withPayload;
import static org.springframework.ws.test.client.RequestMatchers.connectionTo;
import static org.springframework.ws.test.client.RequestMatchers.validPayload;

import org.junit.jupiter.api.Test;
import org.springframework.ws.test.client.MockWebServiceServer;
import org.springframework.xml.transform.StringSource;

class OrderClientTest {
    private final WebServiceTemplate template = createTemplate();
    private final OrderClient client = new OrderClient(template);

    @Test
    void sendsContractCompliantRequestAndReadsResponse() throws Exception {
        MockWebServiceServer server =
                MockWebServiceServer.createServer(template);

        StringSource response = new StringSource("""
            <ord:GetOrderStatusResponse
                xmlns:ord="urn:example:orders:v1">
                <ord:orderId>ORD-000001</ord:orderId>
                <ord:status>SHIPPED</ord:status>
            </ord:GetOrderStatusResponse>
            """);

        server.expect(connectionTo(
                        "https://partner.example.test/soap/orders"))
                .andExpect(new GetOrderRequestMatcher())
                .andExpect(validPayload(orderRequestSchema()))
                .andRespond(withPayload(response));

        OrderStatus actual = client.getStatus("ORD-000001");

        assertEquals("SHIPPED", actual.status());
        server.verify();
    }
}
~~~

This is an example skeleton: `createTemplate()`, `orderRequestSchema()`, `OrderClient`, and DTOs are provided by your project. The matcher must match the client's actual request structure; do not copy `GetOrderRequestMatcher` if your operation or payload differs.

## 15. Testing Failures and Exception Mapping

Example verifying how the client handles a SOAP Receiver Fault:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ws.test.client.RequestMatchers.anything;
import static org.springframework.ws.test.client.ResponseCreators.withServerOrReceiverFault;

@Test
void mapsReceiverFaultToRetryableServiceException() {
    MockWebServiceServer server =
            MockWebServiceServer.createServer(template);

    server.expect(anything())
            .andRespond(withServerOrReceiverFault(
                    "Temporary order service failure",
                    Locale.ENGLISH));

    assertThrows(
            RetryablePartnerException.class,
            () -> client.getStatus("ORD-000001"));
    server.verify();
}
~~~

This test is only accurate if the client actually maps receiver Faults to `RetryablePartnerException`. That is an application-defined policy, not default Spring-WS behavior. Write separate tests verifying that Sender Faults do not retry and Receiver Faults retry only when permitted by the operation and idempotency.

## 16. Common Mistakes When Writing Custom Matchers and Creators

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Comparing `nodeName` instead of QName | Depends on prefixes | Compare namespace URI + local name |
| Checking payload only, ignoring URI | Client might call wrong partner endpoint | Add `connectionTo` or URI assertion |
| Checking `wsse:Security` presence only | Does not verify signature | Crypto verification with test keys |
| Matcher mutates request on failure | Masks real serialization bugs | Matchers only assert, never mutate |
| Creator hard-codes all responses | Fails to test request/response correlation | Use dynamic creator when checking relations |
| Creator builds XML via string concat | Risk of XML injection/escaping bugs | DOM/StAX/Transformer and text nodes |
| Using `anything()` across the suite | Expectations too weak | Operation-specific matchers |
| Skipping `verify()` | Misses requests that were never sent | Verify after client invocation |
| Mocking same template in parallel tests | Request expectations collide | Dedicated template/mock server or isolation |
| Using mock server to test TLS | Does not traverse sockets/TLS | Embedded HTTPS/contract environment |
| Overly broad Fault matcher | Fails to check code/detail | Verify fault code, QName, and domain mapping |
| Strict XML string comparison | False negatives on prefixes/whitespace | XML-aware assertions |

## 17. Test Matrix for Custom Matchers and Response Creators

| ID | Request Condition | Response Creator | What to Assert |
| --- | --- | --- | --- |
| CUS-01 | Valid URI, valid QName | Standard payload | Client unmarshals cleanly |
| CUS-02 | Wrong URI | Matcher fails | Clear URI diagnostic |
| CUS-03 | Wrong namespace | Matcher fails | QName failure |
| CUS-04 | Wrong `SOAPAction` | Matcher fails | Action matches operation |
| CUS-05 | Missing partner header | Matcher fails | Mandatory header |
| CUS-06 | Duplicate partner header | Matcher fails | Exact cardinality |
| CUS-07 | Correlation mismatches payload | Matcher fails | Header/body invariant |
| CUS-08 | Payload violates XSD | Matcher fails | Schema validation |
| CUS-09 | Schema-valid payload violates business rule | Matcher fails | Cross-field invariant |
| CUS-10 | Request A | Creator returns response A | Accurate correlation |
| CUS-11 | Request B | Creator returns response B | No stale response used |
| CUS-12 | Operation needs business fault | Sender Fault creator | Client error mapping |
| CUS-13 | Operation transient failure | Receiver Fault creator | Retry policy |
| CUS-14 | Transport connection error | `withError(message)` | Network error branch |
| CUS-15 | Response read exception | `withException(IOException)` | Exception branch |
| CUS-16 | Signed outbound request | Matcher + crypto verifier | Signature and signed parts |
| CUS-17 | Retry | N corresponding expectations | Attempt count/key/URI |
| CUS-18 | Extra unexpected call | No matching expectation | Test fails, never accepts silently |

## 18. Hands-On Exercises

1. Write a `RequestMatcher` verifying URI, QName, and `SOAPAction` for `GetOrderRequest`.
2. Extend the matcher to verify `PartnerContext` has the right QName, single occurrence, and valid `partnerId`.
3. Verify `correlationId` in the SOAP Header equals `requestId` in the Body.
4. Check an XPath business rule: positive `amount` and `currency` inside the fixture allowlist.
5. Write a `ResponseCreator` returning a status response based on the request's `orderId`.
6. Write a response creator adding a correlation SOAP Header.
7. Build Sender and Receiver Faults and verify the application maps them to two distinct exception/domain categories.
8. Simulate a transport error and a response read exception; verify separate handling branches.
9. Combine your custom matcher with `validPayload` and `connectionTo`; keep one expectation per request.
10. Sign requests using a test keystore and verify the actual signature instead of merely checking for `ds:Signature`.
11. Write a retry test keeping the same idempotency key; verify request count and per-attempt responses.
12. Run tests in parallel to prove mock servers/templates do not share expectation state.

## 19. Review Checklist

| Area | Acceptance Condition |
| --- | --- |
| **Strategy contract** | Matcher takes URI + `WebServiceMessage`; creator takes URI/request/message factory |
| **URI** | Scheme/host/path/port/query verified with right semantics |
| **XML** | QName/namespace/cardinality/values checked via XML APIs |
| **SOAP headers** | Partner/custom/WS-A headers have explicit QNames and policies |
| **SOAPAction** | Tested against actual SOAP 1.1/1.2 binding |
| **Schema** | `validPayload`/XSD distinguished from custom business invariants |
| **Response** | Static payloads use default creators; dynamic responses use custom ones |
| **Fault** | Code/reason/detail and exception mapping verified |
| **Transport failures** | Errors and exceptions tested separately from SOAP Faults |
| **Security** | Signatures/certificates verified with crypto tests, not header presence alone |
| **Isolation** | Mock server/template never share mutable expectation state |
| **Verify** | Every expectation is verified; unexpected extra calls fail |
| **Diagnostics** | Assertion messages state redacted operation/field/expected/actual values |
| **Boundary** | Embedded HTTP/TLS/partner stack tests used when real transport is needed |

## 20. References

- [Spring Web Services Reference 4.1.4 — Client-side Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MockWebServiceServer`, `RequestMatcher`, `RequestCreators`, `ResponseCreator`, and `ResponseCreators`.
- [RequestMatcher API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatcher.html): contract matching URI and `WebServiceMessage`, throwing `IOException`/`AssertionError`.
- [ResponseCreator API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseCreator.html): creating `WebServiceMessage` from URI, request, and `WebServiceMessageFactory`.
- [RequestMatchers API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/RequestMatchers.html): `payload`, `validPayload`, `xpath`, `soapHeader`, `soapEnvelope`, `connectionTo`.
- [ResponseCreators API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseCreators.html): payload, error, exception, and SOAP Fault creators.
- [ResponseActions API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/client/ResponseActions.html): chaining request expectations and configuring the response creator.

**Conclusion:** Custom `RequestMatcher` and `ResponseCreator` are the two extension points for expressing exact contract rules beyond default matchers and creators. Matchers verify the URI and outbound message sent by the client; creators build SOAP responses or Faults suited to the request and message factory. When tests use QName/namespace-aware XML, verify headers/actions/correlation, validate against XSD, build deliberate dynamic responses, and separate SOAP Faults from transport errors, your client test suite catches serialization and interoperability bugs early without calling real partner services. `MockWebServiceServer` only replaces transport at the message layer; TLS, certificate trust, and real stack compatibility must be tested in dedicated integration environments.
