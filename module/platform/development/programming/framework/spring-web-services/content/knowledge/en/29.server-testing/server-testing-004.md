# ResponseMatcher, ResponseMatchers, and Declaring Expected Responses

## Learning objectives

In the **SPRING_WEB_SERVICES** module, SOAP server testing must verify that a service returns the exact content required by the WSDL/XSD, the right SOAP version, headers, and Fault behavior. Spring Web Services (Spring-WS) provides a server-side testing API with `MockWebServiceClient`, `ResponseMatcher`, and the utility class `ResponseMatchers`. This lesson focuses on declaring expected responses with built-in matchers, chaining assertions, and writing custom matchers when specialized contract rules cannot be expressed out of the box.

After this lesson, you will be able to distinguish `ResponseMatcher` from `ResponseMatchers`; understand `MockWebServiceClient`; use `payload`, `soapEnvelope`, `soapHeader`, `xpath`, `validPayload`, `noFault`, and fault matchers; verify SOAP Faults; write custom matchers; avoid overly loose assertions; and understand the limits of dispatcher tests compared to HTTP/TLS integration tests.

## 1. What does a SOAP response consist of?

A response has multiple layers:

| Component | What to verify |
| --- | --- |
| Payload | Business element inside the SOAP Body, QName, and fields. |
| Envelope | SOAP version, Header, Body, and namespaces. |
| Header | Correlation ID, WS-Addressing, or custom business headers. |
| Fault | SOAP code, reason, and typed detail. |
| Schema | Whether the payload conforms to the XSD. |
| Transport | HTTP status, `Content-Type`, TLS, MIME/MTOM, and framing. |

An assertion that only checks the payload can miss the SOAP version or required headers. Conversely, comparing XML as a raw string can fail solely due to prefixes, whitespace, or formatting differences that are still equivalent as XML.

Example response payload:

```xml
<ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-42</ord:orderId>
  <ord:status>ACCEPTED</ord:status>
</ord:GetOrderResponse>
```

Tests should verify QNames, critical data, and schemas where needed. You do not necessarily require output bytes to match a fixture identically unless the wire contract demands byte-level identity.

## 2. Place of ResponseMatcher in server testing

| Component | Responsibility |
| --- | --- |
| `MockWebServiceClient` | Creates a mock client, sends SOAP requests through the Spring-WS server-side dispatcher, and receives responses. |
| `ResponseMatcher` | Contract for a single response check. |
| `ResponseMatchers` | Static factory methods creating built-in matchers. |
| `RequestCreator` | Creates a SOAP request from a payload or envelope to send into the dispatcher. |

Flow:

```mermaid
flowchart TD
    T["JUnit test"] --> C["MockWebServiceClient"]
    C --> R["RequestCreator"]
    R --> D["Spring-WS MessageDispatcher"]
    D --> M["EndpointMapping / EndpointAdapter"]
    M --> E["@Endpoint"]
    E --> O["SOAP response or Fault"]
    O --> X["ResponseMatcher"]
    X -->|Pass| P["Test succeeds"]
    X -->|Fail| F["Assertion failure"]
```

`MockWebServiceClient` exercises the Spring-WS dispatcher inside an application context. It is useful for testing endpoint mappings, endpoint invocation, interceptors in the dispatcher chain, and response serialization. It **does not open a TCP socket**, and does not run the full servlet filter chain, TLS, reverse proxies, or gateways.

## 3. What is ResponseMatcher?

`ResponseMatcher` is the interface representing a single assertion on the response of a SOAP invocation. Spring-WS API signature:

```java
package org.springframework.ws.test.server;

public interface ResponseMatcher {
    void match(
        java.net.URI uri,
        org.springframework.ws.WebServiceMessage request,
        org.springframework.ws.WebServiceMessage response)
        throws java.io.IOException, AssertionError;
}
```

`MockWebServiceClient` invokes matchers through the expectation chain; tests normally do not call `match` directly. A matcher receives the URI, request, and response, so it can cross-check relationships between request and response—for example, a correlation ID or `orderId` echoed back.

A matcher should only assert observable contract behavior. Avoid querying databases or duplicating business rules inside a matcher; those rules belong in dedicated service-level tests.

## 4. ResponseMatchers and built-in matcher groups

`ResponseMatchers` is a utility class providing static factory methods for `ResponseMatcher`.

| Matcher | Purpose |
| --- | --- |
| `payload(Source)` | Compares the SOAP Body payload against expected XML. |
| `soapEnvelope(Source)` | Compares the entire SOAP Envelope. |
| `soapHeader(QName, Source)` | Checks a header by QName and expected contents. |
| `xpath(expression, namespaces, matcher)` | Evaluates XPath and checks the result with a Hamcrest matcher. |
| `validPayload(Source)` | Validates the payload against the supplied schema. |
| `noFault()` | Asserts that the response is not a SOAP Fault. |
| `clientOrSenderFault(...)` | Asserts a SOAP 1.1 Client Fault or SOAP 1.2 Sender Fault. |
| `serverOrReceiverFault(...)` | Asserts a SOAP 1.1 Server Fault or SOAP 1.2 Receiver Fault. |

Check exact overloads against the Javadoc for your version/BOM. This lesson targets Spring-WS 4.1.4; do not assume older versions have identical overloads.

## 5. Creating a server test with MockWebServiceClient

Create the mock client from an application context containing the endpoints, mappings, and message factory:

```java
import org.springframework.context.ApplicationContext;
import org.springframework.ws.test.server.MockWebServiceClient;

MockWebServiceClient client =
        MockWebServiceClient.createClient(applicationContext);
```

Send a request and declare the expected response:

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.springframework.xml.transform.StringSource;

client.sendRequest(
        withPayload(new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-42</ord:orderId>
            </ord:GetOrderRequest>
            """)))
    .andExpect(
        payload(new StringSource("""
            <ord:GetOrderResponse
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-42</ord:orderId>
              <ord:status>ACCEPTED</ord:status>
            </ord:GetOrderResponse>
            """)));
```

The application context must contain the endpoint, endpoint mappings, adapters, and contract-matching fixtures. Request/response XML in examples must be adjusted to match your actual XSD.

## 6. Fluent expectation chain

You can chain multiple matchers:

```java
client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expectedPayload))
    .andExpect(xpath(
        "count(/ord:GetOrderResponse/ord:items/ord:item)",
        namespaces,
        org.hamcrest.Matchers.is(2.0)));
```

Each `andExpect` adds an expectation. Put foundational checks first, such as `noFault` and payload root, followed by finer details. When a matcher fails, execution stops at that assertion; a sensible ordering speeds up diagnosis.

## 7. payload: comparing the SOAP Body

`payload(Source expectedPayload)` checks the payload inside the response Body. It is ideal when verifying business elements without asserting every Header or Envelope metadata field.

```java
.andExpect(payload(new StringSource("""
    <ord:GetOrderResponse xmlns:ord="urn:example:orders:v1">
      <ord:orderId>ORD-42</ord:orderId>
      <ord:status>ACCEPTED</ord:status>
    </ord:GetOrderResponse>
    """)));
```

A QName consists of a namespace URI and a local name. Two payloads sharing a local name but using different namespaces (`v1` vs `v2`) do not share the same contract. Prefixes may differ; the namespace URI must match. Avoid `response.toString().equals(expectedXml)`, as attribute order, whitespace, and prefix serialization are not always part of the contract.

## 8. soapEnvelope: verifying the entire Envelope

Use `soapEnvelope(Source expectedEnvelope)` when you need to verify SOAP Headers, Body, and Envelope namespace together.

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1"
    xmlns:ctx="urn:example:context:v1">
  <soap:Header>
    <ctx:CorrelationId>corr-123</ctx:CorrelationId>
  </soap:Header>
  <soap:Body>
    <ord:GetOrderResponse>
      <ord:orderId>ORD-42</ord:orderId>
    </ord:GetOrderResponse>
  </soap:Body>
</soap:Envelope>
```

A full-Envelope matcher is useful when the SOAP version or header structure is a contract requirement. It can be overly strict if serialization adds valid headers or changes prefixes; if you only need to inspect a specific header, use `soapHeader` or XPath.

## 9. soapHeader: verifying a header by QName

`soapHeader(QName, Source)` verifies a header with a specific QName.

```java
import static org.springframework.ws.test.server.ResponseMatchers.soapHeader;
import javax.xml.namespace.QName;

QName correlation = new QName(
        "urn:example:context:v1", "CorrelationId");

client.sendRequest(withPayload(request))
    .andExpect(soapHeader(
        correlation,
        new StringSource("""
            <ctx:CorrelationId xmlns:ctx="urn:example:context:v1">
              corr-123
            </ctx:CorrelationId>
            """)));
```

A QName consists of a namespace URI and local part. The prefix in the expected XML does not need to match the actual runtime prefix.

If the contract requires exactly one header, verify cardinality as well. Checking only that a header exists may miss duplicate headers. If `actor`/`role` or `mustUnderstand` is used, test header-processing semantics at the target node; a header's mere presence does not prove the node understood it.

## 10. xpath: inspecting part of a response

`xpath(expression, namespaces, matcher)` evaluates an XPath expression on the response and checks the result with Hamcrest.

```java
import static org.springframework.ws.test.server.ResponseMatchers.xpath;
import static org.hamcrest.Matchers.equalTo;

Map<String, String> namespaces = Map.of(
        "ord", "urn:example:orders:v1");

client.sendRequest(withPayload(request))
    .andExpect(xpath(
        "/ord:GetOrderResponse/ord:status",
        namespaces,
        equalTo("ACCEPTED")));
```

XPath prefixes are declared by the test; they do not need to match prefixes in the document. The namespace map must bind the right URIs. When using XPath `count`, XPath 1.0 returns a number, typically represented as `Double`:

```java
.andExpect(xpath(
    "count(/ord:GetOrderResponse/ord:items/ord:item)",
    namespaces,
    org.hamcrest.Matchers.is(2.0)));
```

Avoid overly broad XPath expressions like `//*[contains(., 'ACCEPTED')]` where any node containing that text would make the test pass. Use precise paths and explicitly assert presence or absence.

## 11. validPayload: validating the response against XSD

`validPayload(Source schema)` verifies that the SOAP Body payload conforms to the supplied schema.

```java
import static org.springframework.ws.test.server.ResponseMatchers.validPayload;

Source schema = new StreamSource(
        new ClassPathResource("xsd/orders-v1.xsd").getInputStream());

client.sendRequest(withPayload(request))
    .andExpect(validPayload(schema));
```

In real code, manage `InputStream`/`Resource` lifecycles properly and configure a resolver for schema imports/includes. Use the overload types matching your Javadoc version.

Schema validity does not prove business correctness: a status might be schema-valid while violating workflow rules. Pair `validPayload` with XPath or expected payloads. This matcher validates the **response**; to verify the server rejects invalid requests, test the request validation path and assert Faults and no side effects separately.

## 12. noFault: normal response

`noFault()` states the expectation that the response is not a SOAP Fault:

```java
client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expectedResponse));
```

A `payload` matcher would fail anyway when the response is a Fault, yet `noFault` remains helpful because it clarifies intent and produces clearer failure messages. It does not replace payload or schema assertions.

## 13. clientOrSenderFault: caller-side errors

SOAP 1.1 uses the `Client` Fault code; SOAP 1.2 uses `Sender`. This matcher fits invalid requests or caller-supplied data that is rejected:

```java
import static org.springframework.ws.test.server.ResponseMatchers.clientOrSenderFault;

client.sendRequest(withPayload(invalidRequest))
    .andExpect(clientOrSenderFault());
```

Overloads accepting a reason/fault string are available depending on the API version:

```java
.andExpect(clientOrSenderFault("Invalid order identifier"));
```

Do not depend on verbatim reason strings unless the contract guarantees stable wording. Prefer Fault code/detail QName and error category. To inspect detail elements, use XPath or a custom matcher.

## 14. serverOrReceiverFault: server-side errors

SOAP 1.1 uses `Server`; SOAP 1.2 uses `Receiver`. This matcher verifies a server fault when the error-handling policy surfaces an exception as a Fault:

```java
import static org.springframework.ws.test.server.ResponseMatchers.serverOrReceiverFault;

client.sendRequest(withPayload(request))
    .andExpect(serverOrReceiverFault());
```

Do not assume every exception must yield this Fault type. Exception resolvers, security handlers, SOAP versions, or transport layers may produce different outcomes. Public Faults must never leak stack traces or internal details.

## 15. Verifying typed SOAP Fault details

A Fault has a code, reason, and detail. Client/server fault matchers typically verify the Fault category; if the WSDL defines a typed detail, assert the detail QName and code explicitly.

```xml
<soap:Fault xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <faultcode>soap:Client</faultcode>
  <faultstring>Invalid order identifier</faultstring>
  <detail>
    <ord:OrderValidationFault
        xmlns:ord="urn:example:orders:faults:v1">
      <ord:code>ORDER_ID_INVALID</ord:code>
    </ord:OrderValidationFault>
  </detail>
</soap:Fault>
```

Never assert exception class names or stack traces inside public details. In SOAP 1.2, the `Code`/`Reason`/`Subcode` structure differs from SOAP 1.1; write separate tests for each version.

## 16. Chaining expectations without creating brittle tests

A well-structured success test might verify:

```java
client.sendRequest(withPayload(request))
    .andExpect(noFault())
    .andExpect(payload(expectedPayload))
    .andExpect(validPayload(schema))
    .andExpect(soapHeader(correlationQName, expectedHeader))
    .andExpect(xpath(
        "/ord:GetOrderResponse/ord:status",
        namespaces,
        org.hamcrest.Matchers.equalTo("ACCEPTED")));
```

You do not need to assert the full envelope and every single field if payload and header matchers already cover the contract. Each matcher should target a specific concern: SOAP protocol, QName/payload, required header, XSD, Fault semantics, or correlation invariants. Put foundational checks before detailed checks so failures remain easy to read.

## 17. Custom ResponseMatcher

When built-in matchers cannot express a rule—such as verifying that the response echoes the `orderId` from the request—implement `ResponseMatcher`.

```java
package com.example.orders.test;

import java.io.IOException;
import java.net.URI;

import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.soap.SoapMessage;
import org.springframework.ws.test.server.ResponseMatcher;
import org.w3c.dom.Document;
import org.w3c.dom.NodeList;

public final class ResponseOrderIdMatcher implements ResponseMatcher {

    private final String expectedOrderId;

    public ResponseOrderIdMatcher(String expectedOrderId) {
        this.expectedOrderId = expectedOrderId;
    }

    @Override
    public void match(
            URI uri,
            WebServiceMessage request,
            WebServiceMessage response)
            throws IOException, AssertionError {

        if (!(response instanceof SoapMessage soap)) {
            throw new AssertionError("Response is not a SOAP message");
        }

        try {
            Document document = XmlTestSupport.toDocument(
                    soap.getSoapBody().getPayloadSource());

            NodeList nodes = document.getElementsByTagNameNS(
                    "urn:example:orders:v1", "orderId");

            if (nodes.getLength() != 1) {
                throw new AssertionError(
                        "Expected exactly one orderId element");
            }

            String actual = nodes.item(0).getTextContent().trim();
            if (!expectedOrderId.equals(actual)) {
                throw new AssertionError(
                        "Response orderId does not match request");
            }
        } catch (javax.xml.transform.TransformerException ex) {
            throw new AssertionError(
                    "Cannot inspect SOAP response payload", ex);
        }
    }
}
```

`XmlTestSupport.toDocument` is a project test helper that should use a hardened XML parser with DTDs and external entities disabled. The sample code takes an expected ID from a fixture; you can also parse the request to cross-check it, provided you use QNames and a safe parser. Do not include sensitive order IDs in assertion messages or logs if prohibited by policy.

### 17.1. When should you use built-in matchers?

Whenever `payload`, `xpath`, `soapHeader`, or `validPayload` can express the assertion, prefer built-in matchers. Custom matchers fit reusable invariants or checks comparing multiple parts of the messages. Do not turn a matcher into an integration harness or query a database inside it.

## 18. ResponseMatcher vs Hamcrest Matcher

`ResponseMatcher` checks an entire SOAP response at the Spring-WS test level. A Hamcrest `Matcher<T>` checks a Java value, such as a `String` or `Number` returned by XPath.

An `xpath` example using both:

```java
.andExpect(xpath(
    "/ord:GetOrderResponse/ord:status",
    namespaces,
    org.hamcrest.Matchers.equalTo("ACCEPTED")));
```

Do not pass a `ResponseMatcher` where a Hamcrest matcher is expected or vice versa. Both share the word "matcher", yet their contracts and inputs differ.

## 19. SOAP version and envelope assertions

The SOAP 1.1 Envelope namespace is `http://schemas.xmlsoap.org/soap/envelope/`. SOAP 1.2 uses `http://www.w3.org/2003/05/soap-envelope`. A `payload` matcher alone does not necessarily prove the Envelope version is correct.

Use `soapEnvelope` or a custom matcher to verify the version when required by the contract. If the WSDL publishes both SOAP 1.1 and SOAP 1.2 bindings, test each binding separately with appropriate media types and headers.

## 20. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Payload looks identical yet matcher fails | Different namespace URI or different wrapper. | Check QName and SOAP Body root. |
| XPath finds no nodes | Missing or wrong namespace map. | Declare explicit prefix-to-URI mappings. |
| Count assertion fails | XPath `count` returns a number/`Double`. | Compare against `2.0` accordingly. |
| `soapHeader` fails to match | Wrong QName or role. | Verify namespace, local name, and role. |
| `validPayload` fails | XML violates XSD or schema import failed. | Inspect schema fixture and resolver. |
| Fault matcher fails | Resolver maps to a different SOAP fault code than expected. | Check SOAP version and exception path. |
| `noFault` fails | Request produced a Fault instead of a normal response. | Investigate validation, endpoint, and resolver. |
| Mock passes, production HTTP fails | Filters or transport did not run in dispatcher test. | Add an HTTP integration test. |
| Brittle envelope matcher | Asserts non-contract serialization details. | Use separate `payload`/`header`/XPath matchers. |
| Custom matcher I/O error | Improper `Source`/stream lifecycle handling. | Manage sources and exceptions properly. |

## 21. Scope of MockWebServiceClient

| Layer | Appropriate checks | Cannot conclude |
| --- | --- | --- |
| `MockWebServiceClient` | Endpoint mapping, invocation, dispatcher interceptors, SOAP response/Fault. | HTTP sockets, TLS, gateways/proxies. |
| Spring context test | Bean wiring, endpoints, and WSDL/XSD definitions. | External deployment URLs. |
| HTTP integration test | Servlet filter chain, status, method, `Content-Type`, WSDL GET. | Full partner WS-Security/MTOM interoperability. |
| Real HTTP partner test | SOAP 1.1/1.2, senders, certificates, MIME, and stack compatibility. | Capacity/load without load tests. |

To test `MessageDispatcherServlet` serving WSDL/XSD via GET, perform an HTTP GET through an embedded server or an appropriate servlet test. `MockWebServiceClient` focuses on SOAP dispatch, not full HTTP publication.

## 22. Positive and negative response assertions

Positive tests should confirm the request uses the right QName/schema, the endpoint is called the expected number of times, the response has no Fault, the payload validates against the XSD, and required headers are present.

Negative tests should confirm invalid schemas, unknown QNames, security failures, business rejections, and unexpected exceptions are handled properly. At the same time, verify that the application service **produces no side effects** when validation or authorization fails. Asserting only a status or Fault is not enough to prove business safety.

## 23. Test fixtures and stable data

Keep fixtures small, versioned, and named after their purpose:

- `valid-get-order-request.xml`
- `expected-get-order-response.xml`
- `invalid-order-fault.xml`
- `soap12-receiver-fault.xml`
- `orders-v1.xsd`
- `orders-v2.xsd`

Do not reuse a single `expected.xml` across different SOAP versions or namespaces. Test credentials and certificates must be test-only data—never production secrets. If fixtures involve timestamps, control the clock/timezone so tests stay deterministic.

## 24. ResponseMatcher testing matrix

| ID | Expectation | Matcher/strategy |
| --- | --- | --- |
| R01 | Normal response | `noFault` |
| R02 | Body matches expected XML | `payload` |
| R03 | Envelope matches | `soapEnvelope` |
| R04 | Correlation header | `soapHeader` |
| R05 | Status ACCEPTED | `xpath` |
| R06 | Two items present | XPath `count` |
| R07 | Valid against XSD v1 | `validPayload` |
| R08 | Valid against XSD v2 | `validPayload` with v2 schema |
| R09 | Client/Sender Fault | `clientOrSenderFault` |
| R10 | Server/Receiver Fault | `serverOrReceiverFault` |
| R11 | Fault detail QName | XPath/custom matcher |
| R12 | Correlation echoes request | custom `ResponseMatcher` |
| R13 | SOAP 1.1 | Envelope/version assertion |
| R14 | SOAP 1.2 | Envelope/version assertion |
| R15 | Unknown QName rejected | negative dispatcher test |
| R16 | Signature fails, no side effects | WSS4J test + service not called |
| R17 | Missing required header | header matcher/negative assertion |
| R18 | Wrong fault reason/detail | custom Fault assertion |
| R19 | v1/v2 routing | QName + schema matcher |
| R20 | MTOM response | Real MIME integration test |

## 25. Hands-on exercises and answers

1. **Checking only the Body:** use `payload`; no need for `soapEnvelope` when Headers are outside the assertion.
2. **Right local name, wrong namespace:** the matcher must fail because the QName changed.
3. **Different prefix, same URI:** should not fail solely on prefix; URI and local name are what matter.
4. **XPath missing namespace map:** declare the corresponding prefix-to-URI mapping in the map.
5. **`count` returns `2.0`:** use a numeric matcher for `Double`, not a mismatched `Integer` comparison.
6. **Schema-valid response with wrong status:** add XPath or business assertions.
7. **Required header:** use `soapHeader(QName, expected Source)` plus a negative test when missing.
8. **SOAP 1.2 Sender Fault:** use `clientOrSenderFault`.
9. **SOAP 1.1 Server Fault:** use `serverOrReceiverFault`.
10. **Correlation echoes request:** use XPath/Header matchers for static fixtures, or a custom matcher when cross-checking dynamic requests.
11. **Expected success but server returns Fault:** `noFault` makes intent explicit, followed by payload assertions.
12. **Mock passes but HTTP 403:** the dispatcher mock bypasses the servlet filter chain; add an HTTP test.
13. **Prefix serialization changes:** use XML-aware matchers instead of raw string comparison.
14. **Typed Fault:** in addition to fault category, assert the detail QName and code.
15. **Does a passing payload prove the signature is valid?** No; a separate client/security-aware verification test is needed.
16. **Does a valid `xop:Include` CID prove the file is right?** No; wire-level MIME/MTOM tests are required.

## 26. Checklist

- [ ] Test context contains the right version of endpoints and `EndpointMapping`.
- [ ] `MockWebServiceClient` is created from the proper application context.
- [ ] `RequestCreator` sends the expected payload or full SOAP Envelope.
- [ ] Success tests include `noFault` and `payload`.
- [ ] QName/namespace is verified.
- [ ] Required headers are checked by QName.
- [ ] XPath namespace map is explicit.
- [ ] XPath `count` uses the proper numeric matcher.
- [ ] `validPayload` validates schemas where applicable.
- [ ] SOAP 1.1 and 1.2 Faults are tested separately.
- [ ] Typed Fault details are verified.
- [ ] Public Faults leak no stack traces, tokens, or secrets.
- [ ] Custom `ResponseMatcher` uses safe assertion messages.
- [ ] Negative tests confirm no side effects occur.
- [ ] v1 and v2 have corresponding fixtures and schemas.
- [ ] Avoid raw XML string comparisons when serialization is not part of the contract.
- [ ] Dispatcher mocks are never treated as HTTP/TLS proof.
- [ ] HTTP tests cover status codes, filter chain, WSDL GET, and MIME.
- [ ] Partner interoperability tests cover WSS4J, SOAP versions, and attachments.
- [ ] Fixtures contain no production credentials.

## 27. Official references

1. [Spring Web Services 4.1.4 Reference — Testing](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/#server-side-testing) — server-side testing.
2. [ResponseMatcher API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatcher.html) — custom matcher contract.
3. [ResponseMatchers API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/ResponseMatchers.html) — built-in matcher factories.
4. [MockWebServiceClient API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/MockWebServiceClient.html) — `createClient`/`sendRequest`/expectations.
5. [RequestCreators API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/test/server/RequestCreators.html) — `withPayload`/`withSoapEnvelope`.
6. [W3C SOAP 1.1](https://www.w3.org/TR/SOAP/) — Envelope/Fault.
7. [W3C SOAP 1.2 Part 1](https://www.w3.org/TR/soap12-part1/) — Code/Reason/Subcode.
8. [W3C XPath 1.0](https://www.w3.org/TR/1999/REC-xpath-19991116/) — namespace contexts and number functions.
9. [W3C XML Schema 1.1](https://www.w3.org/TR/xmlschema11-1/) — schema validation.
10. [Hamcrest](https://hamcrest.org/JavaHamcrest/) — value matchers.
11. [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — test lifecycle and assertions.
12. [OWASP XML Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_Security_Cheat_Sheet.html) — parser and XML security tests.
13. [Apache WSS4J Documentation](https://ws.apache.org/wss4j/) — security validation tests.

**Example scope:** Code targets Spring-WS 4.1.4 and JUnit 5. Application context, XSD fixtures, endpoint classes, JAXB types, and test helpers must exist in the project. Skeleton snippets have not been executed via Maven/Gradle/JUnit in STEP 4. Check packages and overloads against your actual BOM before copying.

## Summary

**ResponseMatcher** is the contract for a single response check; **ResponseMatchers** provides factories to express expectations over payloads, envelopes, headers, XPath expressions, XSDs, and SOAP Faults. Combined with `MockWebServiceClient`, they enable testing server-side dispatch and response behavior at the Spring-WS layer without an HTTP socket. Use the narrowest matcher for your contract, declare namespaces explicitly, test both successes and Faults, and write custom matchers for specialized request-response invariants.

Respect the tool's boundaries: dispatcher tests do not prove servlet filters, TLS/mTLS, gateways, MIME transport, or client interoperability. Use `ResponseMatchers` for what it tests well, and pair it with HTTP, transport, and security integration tests at the appropriate layers so your SOAP service runs reliably.
