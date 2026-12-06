# Matching XML, XPath, and Namespaces in Response Data

## 1. Context: valid response data yet tests still fail

An ordering system publishes a contract-first SOAP contract. The XSD defines `SubmitOrderRequest` and `SubmitOrderResponse`; the WSDL describes operations and SOAP bindings. JAXB maps XML to Java classes, and Spring Web Services receives messages via `MessageDispatcherServlet`, invokes `@Endpoint`, and returns a SOAP response to the consumer.

After a serializer change, tests comparing the entire XML fail even though the response still satisfies the contract. The XML prefix changed from `o` to `ns2`, indentation changed, and namespace declarations moved. Meanwhile, another test using only `contains("ACCEPTED")` passes even when `status` is in the wrong namespace.

With SOAP, **XML is structured, namespace-aware data**. Response testing must verify what consumers actually rely on: the right SOAP Envelope version, payload QName, elements/values, cardinality, attributes, namespace URIs, and allowed elements.

This lesson covers **"Matching XML, XPath, and Namespaces in Response Data"** in the **Server Testing** chapter of the **SPRING_WEB_SERVICES** module. It connects to building SOAP endpoints and clients, XSD/WSDL design, JAXB, SOAP Faults, interceptors, and interoperability testing.

After this lesson, you will be able to:

- Distinguish raw XML string comparison from structural/XML infoset comparison.
- Write XPath assertions that remain stable when prefixes change.
- Use `NamespaceContext` to check QNames and namespace URIs.
- Use XMLUnit to compare XML according to contract semantics.
- Test response payloads, SOAP Headers, and SOAP Faults with Spring-WS test support.
- Verify nil/optional elements, sequences, attributes, collections, and SOAP 1.1/1.2.
- Avoid overly loose tests, prefix-dependent tests, or tests that accidentally ignore namespaces.

## 2. An XML response is not an arbitrary text string

### 2.1. Two XML documents written differently with identical QNames

Response A:

```xml
<o:SubmitOrderResponse xmlns:o="urn:example:orders:v1">
  <o:orderId>ORD-1001</o:orderId>
  <o:status>ACCEPTED</o:status>
</o:SubmitOrderResponse>
```

Response B:

```xml
<ns2:SubmitOrderResponse xmlns:ns2="urn:example:orders:v1">
  <ns2:orderId>ORD-1001</ns2:orderId>
  <ns2:status>ACCEPTED</ns2:status>
</ns2:SubmitOrderResponse>
```

Both responses share the same expanded names:

```text
{urn:example:orders:v1}SubmitOrderResponse
{urn:example:orders:v1}orderId
{urn:example:orders:v1}status
```

The prefixes `o` and `ns2` are merely local aliases for the namespace URI. **A prefix is not a namespace identifier.** When the contract specifies the namespace URI and local part, the two responses above are equivalent in element naming.

### 2.2. A different namespace URI is a real breaking change

```xml
<o:SubmitOrderResponse xmlns:o="urn:example:orders:v2">
  <o:orderId>ORD-1001</o:orderId>
  <o:status>ACCEPTED</o:status>
</o:SubmitOrderResponse>
```

The root QName is now `{urn:example:orders:v2}SubmitOrderResponse`, no longer the V1 QName. A test that ignores namespaces may still pass, masking a breaking contract change.

### 2.3. String comparison causes false negatives and false positives

| Assertion approach | Problem |
|---|---|
| Full string equality | Brittle to prefixes, whitespace, attribute ordering, XML declarations, and formatting |
| `contains("ACCEPTED")` | Can match the wrong node, ignore namespaces/paths, and collide on values |
| XPath `//*[local-name()='status']` | Ignores namespaces completely; can match unrelated elements with the same local name |
| XPath with exact namespace URI | Verifies the element per contract |
| XMLUnit semantic comparison | Compares structure per configuration; requires choosing the right node/ignore rules |

**Not every difference between two XML documents is insignificant.** Prefixes and indentation usually do not matter, whereas namespace URIs, QNames, element order inside `xs:sequence`, values, occurrences, and attributes can all be mandatory contract requirements.

## 3. Namespaces and QNames: the foundation of XPath assertions

### 3.1. Expanded name

An element's expanded name consists of its namespace URI and local name.

```xml
<o:status xmlns:o="urn:example:orders:v1">ACCEPTED</o:status>
```

The expanded name is `{urn:example:orders:v1}status`. Prefixes can change; namespace URI and local name define the QName.

### 3.2. Default namespaces still apply to unprefixed elements

```xml
<SubmitOrderResponse xmlns="urn:example:orders:v1">
  <orderId>ORD-1001</orderId>
  <status>ACCEPTED</status>
</SubmitOrderResponse>
```

These elements still belong to namespace `urn:example:orders:v1` despite having no prefix. An XPath without a namespace declaration such as `//status` **does not automatically** mean "`status` in the document's default namespace".

This is a common mistake that causes tests to match zero nodes even when the XML has the right elements.

### 3.3. An element's default namespace does not apply to unprefixed attributes

```xml
<o:order xmlns:o="urn:example:orders:v1"
         id="ORD-1001"
         o:source="PARTNER_A"/>
```

- `o:order` has QName `{urn:example:orders:v1}order`.
- Unprefixed `id` is a **no-namespace** attribute.
- `o:source` has QName `{urn:example:orders:v1}source`.

Tests must distinguish namespaced attributes from unnamespaced attributes; never assume that because an element is namespaced, its attributes share that namespace.

### 3.4. QNames inside a SOAP Body

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:o="urn:example:orders:v1">
  <soap:Header/>
  <soap:Body>
    <o:SubmitOrderResponse>
      <o:orderId>ORD-1001</o:orderId>
    </o:SubmitOrderResponse>
  </soap:Body>
</soap:Envelope>
```

The SOAP Body has QName `{http://schemas.xmlsoap.org/soap/envelope/}Body`; the payload root is `{urn:example:orders:v1}SubmitOrderResponse`. When testing an endpoint, know whether your matcher inspects the **SOAP message**, **SOAP Body**, or **payload source**.

## 4. XPath: querying XML by structure

XPath locates nodes using paths, predicates, and functions. XPath 1.0 is commonly used in JAXP and many Spring-WS/XMLUnit matchers.

Given the payload:

```xml
<o:SubmitOrderResponse xmlns:o="urn:example:orders:v1">
  <o:orderId>ORD-1001</o:orderId>
  <o:status>ACCEPTED</o:status>
  <o:total currency="USD">125.50</o:total>
</o:SubmitOrderResponse>
```

The XPath expressions below assume prefix `o` is bound in the XPath context:

| Target | XPath |
|---|---|
| Root element | `/o:SubmitOrderResponse` |
| Order ID | `/o:SubmitOrderResponse/o:orderId` |
| Status text | `string(/o:SubmitOrderResponse/o:status)` |
| Total amount | `/o:SubmitOrderResponse/o:total/text()` |
| Unnamespaced currency attribute | `/o:SubmitOrderResponse/o:total/@currency` |
| Number of `orderId` elements | `count(/o:SubmitOrderResponse/o:orderId)` |
| At least one item | `count(/o:SubmitOrderResponse/o:items/o:item) > 0` |

**Prefixes in XPath are declared by the test**, and need not match the prefixes in the XML response.

### 4.1. Absolute vs relative paths

`/o:SubmitOrderResponse/o:status` starts at the document root. `//o:status` matches every descendant with that QName; the latter is more flexible but can accidentally match a `status` nested inside another object.

With a well-defined contract, prefer sufficiently specific paths over matching any element with the same local name.

### 4.2. Checking node existence and count

Expressions such as:

```xpath
count(/o:SubmitOrderResponse/o:orderId) = 1
count(/o:SubmitOrderResponse/o:status) = 1
count(/o:SubmitOrderResponse/o:warning) = 0
```

detect missing, duplicated, or unexpected elements. This is essential when the contract specifies `minOccurs`, `maxOccurs`, or single-occurrence elements.

### 4.3. Checking values and attributes

```xpath
normalize-space(string(/o:SubmitOrderResponse/o:status)) = 'ACCEPTED'
/o:SubmitOrderResponse/o:total/@currency = 'USD'
```

Note: XPath 1.0 `number()` uses floating-point arithmetic and is unsuitable for verifying monetary precision. For money, extract the text node as a `String`, parse it into `BigDecimal` in Java, and assert exact equality.

### 4.4. Checking order in `xs:sequence`

If the contract requires `orderId` to precede `status`, you can check positional order with XPath or use XML schema validation to enforce the sequence. Avoid overusing positional XPath when the real goal is schema validity; an XSD validator expresses ordering constraints accurately and is easier to maintain.

## 5. Using NamespaceContext in Java XPath

JAXP XPath does not automatically inherit prefix mappings from the XML document. The test must supply namespace mappings for the **XPath expression** via `NamespaceContext`.

### 5.1. A simple NamespaceContext

```java
import java.util.Iterator;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;

public final class MapNamespaceContext implements NamespaceContext {
    private final Map<String, String> namespaces;

    public MapNamespaceContext(Map<String, String> namespaces) {
        this.namespaces = Map.copyOf(namespaces);
    }

    @Override
    public String getNamespaceURI(String prefix) {
        if (prefix == null) {
            throw new IllegalArgumentException("Prefix must not be null");
        }
        if (XMLConstants.XML_NS_PREFIX.equals(prefix)) {
            return XMLConstants.XML_NS_URI;
        }
        if (XMLConstants.XMLNS_ATTRIBUTE.equals(prefix)) {
            return XMLConstants.XMLNS_ATTRIBUTE_NS_URI;
        }
        return namespaces.getOrDefault(prefix, XMLConstants.NULL_NS_URI);
    }

    @Override
    public String getPrefix(String namespaceURI) {
        return namespaces.entrySet().stream()
                .filter(entry -> entry.getValue().equals(namespaceURI))
                .map(Map.Entry::getKey)
                .findFirst()
                .orElse(null);
    }

    @Override
    public Iterator<String> getPrefixes(String namespaceURI) {
        return namespaces.entrySet().stream()
                .filter(entry -> entry.getValue().equals(namespaceURI))
                .map(Map.Entry::getKey)
                .iterator();
    }
}
```

This is a **test-only helper**. It keeps prefix → URI mappings explicit and handles the two standard XML namespaces (`xml`, `xmlns`). Avoid relying on an implicit default namespace for XPath prefixes; declaring an explicit prefix such as `o` is clearer.

### 5.2. Building XPath and reading values

```java
import java.io.StringReader;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.NamespaceContext;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.xpath.XPath;
import javax.xml.xpath.XPathConstants;
import javax.xml.xpath.XPathFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;

public final class SoapResponseXPath {
    private SoapResponseXPath() {}

    public static Document parse(String xml) throws Exception {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities", false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities", false);
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        return factory.newDocumentBuilder().parse(
                new InputSource(new StringReader(xml)));
    }

    public static String evaluateString(
            Document document, String expression) throws Exception {
        XPath xpath = XPathFactory.newInstance().newXPath();
        NamespaceContext context = new MapNamespaceContext(Map.of(
                "o", "urn:example:orders:v1"));
        xpath.setNamespaceContext(context);
        return (String) xpath.evaluate(
                expression, document, XPathConstants.STRING);
    }
}
```

This helper demonstrates JAXP and DOM usage. Depending on the XML parser/provider, some features or attributes may be unsupported and throw an exception; in security-sensitive tests, never ignore hardening failures. In a real project, centralize hardened parser configuration in a tested utility instead of repeating ad-hoc setup.

Usage example:

```java
Document document = SoapResponseXPath.parse(responseXml);
String orderId = SoapResponseXPath.evaluateString(
        document, "/o:SubmitOrderResponse/o:orderId");
assertEquals("ORD-1001", orderId);

String status = SoapResponseXPath.evaluateString(
        document, "normalize-space(/o:SubmitOrderResponse/o:status)");
assertEquals("ACCEPTED", status);
```

### 5.3. Checking node count

```java
XPath xpath = XPathFactory.newInstance().newXPath();
xpath.setNamespaceContext(new MapNamespaceContext(Map.of(
        "o", "urn:example:orders:v1")));

Double count = (Double) xpath.evaluate(
        "count(/o:SubmitOrderResponse/o:orderId)",
        document,
        XPathConstants.NUMBER);
assertEquals(1.0, count);
```

XPath 1.0 returns `count` as a number, mapped in JAXP to `Double`. For integer count assertions, convert or check intentionally; never compare floating-point numbers for money or domain calculations.

### 5.4. Do not use an empty namespace URI to "fix" XPath

When XPath returns empty results, do not immediately switch to `local-name()`. First check:

1. Does `DocumentBuilderFactory` have `setNamespaceAware(true)`?
2. Which namespace URI does the element actually belong to?
3. Does the XPath `NamespaceContext` bind the right prefix?
4. Are you querying the payload document or the SOAP Envelope document?
5. Does the response use a default namespace or a nested namespace declaration?

Disabling namespace awareness or stripping namespaces from XPath can make tests pass falsely.

## 6. XMLUnit: comparing XML by structure and semantics

XMLUnit provides an API for comparing XML, inspecting differences, and writing assertions less sensitive to formatting than `String` equality.

### 6.1. When to use XMLUnit

- Comparing expected XML and actual XML structurally.
- Ignoring whitespace nodes known to be insignificant.
- Comparing elements/attributes by namespace URI and local name.
- Customizing node matching or difference evaluators.
- Producing readable diffs on test failure.

Do not use XMLUnit to ignore every difference. Ignoring `status`, `currency`, or namespace URIs strips the test of critical contract checks.

### 6.2. XMLUnit 2 example

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;
import org.xmlunit.builder.DiffBuilder;
import org.xmlunit.diff.Diff;

class OrderXmlComparisonTest {
    @Test
    void responseMatchesExpectedXmlStructure() {
        String expected = """
            <o:SubmitOrderResponse xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
              <o:status>ACCEPTED</o:status>
            </o:SubmitOrderResponse>
            """;
        String actual = """
            <ns2:SubmitOrderResponse xmlns:ns2="urn:example:orders:v1">
              <ns2:orderId>ORD-1001</ns2:orderId>
              <ns2:status>ACCEPTED</ns2:status>
            </ns2:SubmitOrderResponse>
            """;

        Diff diff = DiffBuilder.compare(expected)
                .withTest(actual)
                .ignoreWhitespace()
                .checkForSimilar()
                .build();

        assertFalse(diff.hasDifferences(), diff.toString());
    }
}
```

`DiffBuilder` returns a `Diff`; when expecting two XML documents to be equivalent, assert that `hasDifferences()` is false. Include `diff.toString()` in the failure message so any differing nodes are immediately visible.

### 6.3. Different prefixes should not break tests

XMLUnit compares XML using node and namespace semantics rather than raw prefix strings. Even so, namespace URIs must still be verified. Two elements with the same local name and different URIs remain a contract difference.

### 6.4. Ignore whitespace intentionally

`ignoreWhitespace()` strips whitespace-only text nodes. However, in mixed content or text where whitespace is significant, overly broad normalization can hide bugs.

For example:

```xml
<description>Express  delivery</description>
```

and:

```xml
<description>Express delivery</description>
```

can differ in meaningful text content. Do not enable whitespace normalization across every XML response if your contract includes mixed content, signature-sensitive content, or text formatting semantics.

### 6.5. checkForSimilar vs checkForIdentical

| Configuration | Purpose |
|---|---|
| `checkForSimilar()` | Treats two documents as similar across differences XMLUnit considers non-breaking |
| `checkForIdentical()` | Requires zero differences under the configured comparison rules |
| Custom `DifferenceEvaluator` | Applies custom policies to specific difference types |
| `NodeMatcher` | Controls how repeating or sibling nodes are paired during comparison |

Do not use `checkForSimilar()` to ignore namespaces or element ordering when those properties belong to the contract. Inspect `Diff.toString()` on failures and evaluate each difference explicitly.

## 7. Matching response payloads with Spring-WS MockWebServiceClient

Spring-WS provides `MockWebServiceClient` to send a SOAP request to an endpoint inside a test context and assert results using response matchers.

### 7.1. Setting up the server test client

A typical structural test:

1. Initializes a Spring application context containing endpoints and endpoint mappings.
2. Creates a `MockWebServiceClient` bound to the application context.
3. Sends the request XML via `withPayload(...)`.
4. Asserts response payload, XPath, SOAP Faults, or other contract conditions.

### 7.2. Testing response payloads with matchers

```java
import static org.springframework.ws.test.server.RequestCreators.withPayload;
import static org.springframework.ws.test.server.ResponseMatchers.payload;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.context.ApplicationContext;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ws.test.server.MockWebServiceClient;
import org.springframework.xml.transform.StringSource;

@SpringBootTest
class SubmitOrderEndpointTest {

    @Autowired
    private ApplicationContext applicationContext;

    private MockWebServiceClient client;

    @BeforeEach
    void setUp() {
        client = MockWebServiceClient.createClient(applicationContext);
    }

    @Test
    void returnsOrderConfirmation() {
        String request = """
            <o:SubmitOrderRequest xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
              <o:customerId>C-01</o:customerId>
              <o:amount>125.50</o:amount>
            </o:SubmitOrderRequest>
            """;

        String expected = """
            <o:SubmitOrderResponse xmlns:o="urn:example:orders:v1">
              <o:orderId>ORD-1001</o:orderId>
              <o:status>ACCEPTED</o:status>
            </o:SubmitOrderResponse>
            """;

        client.sendRequest(withPayload(new StringSource(request)))
                .andExpect(payload(new StringSource(expected)));
    }
}
```

This example uses Spring-WS test support inside a Spring Boot context. `MockWebServiceClient.createClient(applicationContext)` builds a test client from the Spring context, which must contain the endpoint, mapping, marshaller, and service dependencies. The sample request does not yet include SOAP Headers, WS-Security, or transport-level HTTP headers.

The `payload(...)` matcher focuses on the **SOAP Body payload**, so do not rely on it to verify HTTP status codes, `Content-Type`, SOAP Headers, or TLS/mTLS. Verify those at their respective layers.

## 8. Payload matchers vs Envelope matchers

### 8.1. Body payload tests do not check SOAP Headers

`withPayload` takes the payload content and test support wraps it in an appropriate message. That works well for endpoint logic, but it does not prove:

- The SOAP Header contains the exact `wsa:Action`.
- `wsa:MessageID`/`wsa:To` are right.
- `wsse:Security` carries a valid `Timestamp`/`Signature`.
- SOAP `mustUnderstand` is handled properly.
- HTTP `Content-Type`/`SOAPAction` is right.

If an operation depends on these headers, test them explicitly with full request/envelope fixtures and interceptor behavior tests.

### 8.2. Choosing the SOAP version in tests

SOAP 1.1 Envelope namespace:

```text
http://schemas.xmlsoap.org/soap/envelope/
```

SOAP 1.2 Envelope namespace:

```text
http://www.w3.org/2003/05/soap-envelope
```

Do not send a SOAP 1.1 Envelope into an endpoint/message factory configured only for SOAP 1.2 and treat the parse failure as a business error. Keep `SaajSoapMessageFactory`/message factory configuration aligned with the WSDL binding.

### 8.3. Choosing a matcher based on what you need to prove

| Goal | Verification approach |
|---|---|
| Endpoint receives the right payload | `withPayload` + `payload` matcher |
| Response element/value by QName | XPath matcher with namespace map |
| Required SOAP Header | Envelope/header-level matcher or inspect SOAP message |
| WS-Addressing action | Header assertion by QName and URI |
| SOAP Fault | Fault matcher + code/detail assertion |
| HTTP status/headers | Embedded server or HTTP integration test |
| TLS/mTLS | HTTPS integration test with test trust/key material |
| WS-Security Signature | WSS4J processing with signed fixtures/test peer |

### 8.4. Do not parse a SOAP Envelope as a payload document

If your XPath uses:

```xpath
/o:SubmitOrderResponse/o:status
```

then the XPath context must point to a document whose root is the `SubmitOrderResponse` payload. If the document is a full SOAP Envelope, the path must traverse the SOAP `Body`:

```xpath
/soap:Envelope/soap:Body/o:SubmitOrderResponse/o:status
```

with both `soap` and `o` prefixes declared. Starting from the wrong document root is a frequent reason XPath returns empty results.

## 9. Verifying SOAP Headers and WS-Addressing

SOAP Headers carry routing, correlation, security, or extension metadata. For endpoints that depend on these headers, tests must verify **both QName and value**, as well as behavior when headers are missing or invalid.

### 9.1. SOAP 1.1 Header example

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:o="urn:example:orders:v1">
  <soap:Header>
    <wsa:Action>urn:example:orders:v1:SubmitOrder</wsa:Action>
    <wsa:MessageID>urn:uuid:123e4567-e89b-12d3-a456-426614174000</wsa:MessageID>
    <wsa:To>https://api.example.org/soap/orders</wsa:To>
  </soap:Header>
  <soap:Body>
    <o:SubmitOrderRequest>
      <o:orderId>ORD-1001</o:orderId>
    </o:SubmitOrderRequest>
  </soap:Body>
</soap:Envelope>
```

This is an illustrative WS-Addressing 1.0 fixture. Real contracts must use the published namespace version, action URI, `To` endpoint, and policy.

### 9.2. XPath across the full Envelope

With the namespace context:

```java
NamespaceContext namespaces = new MapNamespaceContext(Map.of(
        "soap", "http://schemas.xmlsoap.org/soap/envelope/",
        "wsa", "http://www.w3.org/2005/08/addressing",
        "o", "urn:example:orders:v1"));
```

You can assert:

```xpath
/soap:Envelope/soap:Header/wsa:Action
/soap:Envelope/soap:Header/wsa:To
/soap:Envelope/soap:Body/o:SubmitOrderRequest
```

Never use `//*[local-name()='Action']` when multiple extension headers could share the same local name.

### 9.3. Verifying mustUnderstand

If a SOAP header carries `soap:mustUnderstand="1"` in SOAP 1.1, the recipient node must understand and process it according to its role. Tests should cover:

- Supported header: server processes it and continues.
- Required (`mustUnderstand`) but unsupported header: server returns an appropriate SOAP Fault.
- Optional and unsupported header: server handles it per policy.
- Role/actor targeting when the contract involves intermediaries.

Attribute names and semantics differ in SOAP 1.2's namespace/version, so do not copy SOAP 1.1 XPath expressions blindly.

### 9.4. Do not use XPath to verify cryptography

XPath can confirm that `ds:Signature` or `wsse:BinarySecurityToken` is present, but it **never proves that a signature is valid**, that a certificate is trusted, or that the Body was signed.

WS-Security tests require real WSS4J verification, signed fixtures, and negative tests that tamper with content after signing. Use XPath only to inspect supporting structure and metadata.

## 10. Verifying SOAP Faults by QName and detail

Faults are public responses in the SOAP contract. Tests must distinguish Fault code/reason and typed details rather than checking only for a string like `"failed"`.

### 10.1. SOAP 1.1 Fault example

```xml
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
               xmlns:o="urn:example:orders:v1">
  <soap:Body>
    <soap:Fault>
      <faultcode>soap:Client</faultcode>
      <faultstring>Invalid order request</faultstring>
      <detail>
        <o:OrderFault>
          <o:code>ORDER_NOT_FOUND</o:code>
          <o:message>Order does not exist</o:message>
        </o:OrderFault>
      </detail>
    </soap:Fault>
  </soap:Body>
</soap:Envelope>
```

`faultcode` is a lexical QName value, so parsing requires resolving prefix `soap` via the namespace context. `OrderFault` is an application-namespaced detail element. A fault detail does not automatically become a standard SOAP fault code.

### 10.2. SOAP 1.2 Fault has a different structure

```xml
<env:Envelope xmlns:env="http://www.w3.org/2003/05/soap-envelope"
              xmlns:o="urn:example:orders:v1">
  <env:Body>
    <env:Fault>
      <env:Code>
        <env:Value>env:Sender</env:Value>
      </env:Code>
      <env:Reason>
        <env:Text xml:lang="en">Invalid order request</env:Text>
      </env:Reason>
      <env:Detail>
        <o:OrderFault>
          <o:code>ORDER_NOT_FOUND</o:code>
        </o:OrderFault>
      </env:Detail>
    </env:Fault>
  </env:Body>
</env:Envelope>
```

SOAP 1.2 uses `Code`, `Reason`, and `Detail` in the SOAP 1.2 namespace. Do not use SOAP 1.1 matchers to verify SOAP 1.2 responses.

### 10.3. XPath for Fault details

For SOAP 1.1:

```xpath
/soap:Envelope/soap:Body/soap:Fault/faultstring
/soap:Envelope/soap:Body/soap:Fault/detail/o:OrderFault/o:code
```

For SOAP 1.2:

```xpath
/env:Envelope/env:Body/env:Fault/env:Reason/env:Text
/env:Envelope/env:Body/env:Fault/env:Detail/o:OrderFault/o:code
```

The XPath context must bind the matching `soap`/`env` and `o` URIs. In SOAP 1.1, `faultcode` is a text QName; if you need to verify the code's namespace, parse the QName text and resolve its prefix against the Fault node's namespace declarations.

### 10.4. Do not assert Fault details solely by reason text

`Reason`/`faultstring` is for human readers and can change across languages or wording updates. If consumers rely on machine-readable behavior, assert the **Fault QName/code and typed detail element** per contract. Avoid coupling to punctuation or internal error messages.

### 10.5. Fault tests must verify no side effects

For invalid requests:

1. Assert the Fault matches the SOAP version and typed detail.
2. Assert the domain method did not execute or the transaction rolled back per policy.
3. Assert the fault detail contains no stack traces, SQL, private file paths, or credentials.
4. If the Fault occurred after authentication/security processing, assert identity/security behavior is accurate.

Simply asserting that a Fault exists is not enough to prove the server handled the request safely.

## 11. XSD validation: checking the contract instead of guessing from responses

XPath assertions verify specific nodes, but they do not replace XSD validation. A response containing both `orderId` and `status` can still violate element sequence, types, namespaces, occurrences, or facets.

### 11.1. Example response schema

```xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1"
    xmlns:o="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:element name="SubmitOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId" type="xs:string"/>
        <xs:element name="status" type="o:OrderStatus"/>
        <xs:element name="trackingId"
                    type="xs:string"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:simpleType name="OrderStatus">
    <xs:restriction base="xs:string">
      <xs:enumeration value="ACCEPTED"/>
      <xs:enumeration value="REJECTED"/>
    </xs:restriction>
  </xs:simpleType>
</xs:schema>
```

The response must have the right root QName, `orderId` followed by `status` in order, `status` within the enum, and `trackingId` appearing at most once. XPath checks help with targeted diagnostics, while an XSD validator enforces every declared schema constraint.

### 11.2. Validating schemas in tests

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.SchemaFactory;
import org.junit.jupiter.api.Test;

class OrderResponseSchemaTest {
    private static final String XSD = """
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
                   targetNamespace="urn:example:orders:v1"
                   xmlns:o="urn:example:orders:v1"
                   elementFormDefault="qualified">
          <xs:element name="SubmitOrderResponse">
            <xs:complexType>
              <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
              </xs:sequence>
            </xs:complexType>
          </xs:element>
        </xs:schema>
        """;

    private static final String RESPONSE = """
        <o:SubmitOrderResponse xmlns:o="urn:example:orders:v1">
          <o:orderId>ORD-1001</o:orderId>
          <o:status>ACCEPTED</o:status>
        </o:SubmitOrderResponse>
        """;

    @Test
    void responseIsValidAgainstPublishedSchema() throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        var schema = factory.newSchema(
                new StreamSource(new StringReader(XSD)));
        var validator = schema.newValidator();

        assertDoesNotThrow(() -> validator.validate(
                new StreamSource(new StringReader(RESPONSE))));
    }
}
```

This is a self-contained schema test suitable for illustration. For real schemas using `xs:include`/`xs:import`, use an allowlisted catalog/resolver and package dependencies locally. Never enable external schema access just to fetch arbitrary XSDs over the network during tests.

### 11.3. Testing that schema-invalid responses fail

Negative fixtures should include:

- Wrong root namespace URI.
- Missing required element.
- Swapped element positions in a sequence.
- Status outside the enum.
- Too many elements exceeding `maxOccurs`.
- `xsi:nil="true"` when disallowed by the schema.
- Decimal/number violating facets or invalid lexical format.

Negative tests prove schema validation is actually executing. A single passing positive fixture does not prove the endpoint has validation enabled in the production path.

### 11.4. External schema tests vs server-side schema validation

A test that runs a validator on a response **after the endpoint returns** proves the fixture is valid, but does not prove the Spring-WS server itself validates outbound responses. If the goal is ensuring endpoints always comply with XSD:

1. Configure Spring-WS response validation / interceptors appropriately.
2. Send a request through the endpoint test harness.
3. Intentionally return an invalid response from a test-only endpoint or stub.
4. Confirm the pipeline rejects or reports the error per policy.
5. Confirm a schema-invalid response is never returned as success.

## 12. XML parsing safety in tests

Tests often parse XML returned by endpoints directly. If a test utility can accept XML from external sources, harden its parser just like production ingress. **An insecure XXE-vulnerable test helper can still read files or access networks on the CI runner.**

### 12.1. Settings to pay attention to

- Enable namespace awareness.
- Disallow `DOCTYPE` if the SOAP contract does not need DTDs.
- Disable external general entities and parameter entities.
- Disable XInclude if unused.
- Disallow external DTD/schema access, except via an intentional allowlisted catalog/resolver.
- Limit message size and node depth if test services handle untrusted input.
- Never use an unhardened default parser simply because test XML is a fixture.

### 12.2. Negative tests for DTDs and external entities

Example malicious fixture:

```xml
<!DOCTYPE request [
  <!ENTITY secret SYSTEM "file:///not-a-real-secret">
]>
<request>&secret;</request>
```

A hardened parser must reject or refuse to resolve external entities per policy. **Never test by pointing to real secret files.** Use a dummy/canary URI in the test environment and verify the parser never calls an external resolver.

### 12.3. XML Signature and XML normalization

Never take signed XML, re-parse/re-serialize it for string comparison, and conclude the signature remains valid. XML Signatures depend on canonicalization, transforms, and signed references. Tests must run real WSS4J verification after simulated transformations.

XMLUnit and XPath are great for inspecting parsed payloads, but they do not replace signature verification and should not be used to mutate signed messages.

## 13. Organizing fixtures and test suites by contract

A clear test layout:

```text
src/test/
  java/
    .../endpoint/
      SubmitOrderEndpointTest.java
    .../contract/
      OrderResponseSchemaTest.java
      OrderXmlComparisonTest.java
      OrderFaultContractTest.java
    .../security/
      SignedSoapResponseTest.java
  resources/
    contracts/
      orders/
        v1/
          request-valid.xml
          response-accepted.xml
          response-invalid-namespace.xml
          response-missing-status.xml
          fault-order-not-found.xml
        v2/
          ...
```

Separating fixtures by contract version prevents accidentally asserting V2 XML as the expected output for a V1 endpoint.

### 13.1. Naming fixtures after their purpose

Names like `response-invalid.xml` are too vague. Prefer:

- `response-wrong-root-namespace.xml`.
- `response-missing-required-status.xml`.
- `response-duplicate-order-id.xml`.
- `response-unknown-status-enum.xml`.
- `soap11-fault-order-not-found.xml`.
- `soap12-fault-order-not-found.xml`.

Fixture names should describe a specific error so test failures are easy to read.

### 13.2. Expected responses must be independent of the implementation

Never generate expected XML by invoking the very mapper/serializer under test, or the test will share the same buggy logic for both actual and expected output.

```java
// Easy to create false-positive tests: expected and actual share the same code path.
String expected = marshaller.marshal(responseObject);
String actual = endpointResponse;
```

Instead, maintain XML fixtures reviewed against the WSDL/XSD or independent XPath assertions. You may use generated classes to build test inputs, while expected outputs should validate the real contract.

### 13.3. Avoiding huge unreadable fixtures

For large payloads, you do not always need to compare the entire XML document. Combine:

- Schema validation for overall structure.
- XPath for key fields and cardinality.
- XMLUnit diffs when comparing full documents is needed.
- Domain assertions for amounts, state, and side effects.

Do not omit important elements just to shorten fixtures; select assertions based on requirements.

## 14. Diagnosing failed XPath/XML assertions

| Symptom | Common cause | Troubleshooting step |
|---|---|---|
| XPath returns empty string | Missing namespace mapping or wrong document root | Check `NamespaceContext` and Envelope vs Body |
| `//status` does not match | Element belongs to a default namespace | Bind a prefix in XPath to the URI |
| `local-name()` matches multiple nodes | Same local name exists across namespaces or nested objects | Use full paths + namespace URIs |
| XMLUnit reports prefix differences | Comparator/config not handling namespaces properly | Verify expanded QNames and configure comparator carefully |
| XMLUnit misses value differences | `DifferenceEvaluator`/ignore rule too broad | Narrow ignored differences |
| Test fails due to indentation | Raw string equality or whitespace-only nodes | Use XML-aware comparison when whitespace is non-significant |
| Monetary assertion off | Using XPath `number`/floating-point | Parse decimal text into `BigDecimal` |
| Payload matcher passes, Header is wrong | Payload matcher does not inspect Headers | Add separate envelope/header tests |
| Fault assertion has wrong namespace | SOAP 1.1/1.2 or app detail URI mismatch | Verify full QNames and bindings |
| SOAP Fault code prefix unresolved | Lexical QName value not resolved against namespace declarations | Parse text into QName using node context |
| XSD test passes, endpoint returns invalid schema | Test only validates a static fixture; server validation not enabled | Run integration test through response validation pipeline |
| JAXB object is null despite XML node | Mapping context, nillability, or adapter mismatch | Check XJC bindings and JAXB annotations |
| Duplicate element goes undetected | Test reads only the first matching node | Assert node count and validate XSD |
| V1 response unexpectedly fails | V1 fixture compared against new V2 generated types/namespace | Pin fixtures and versions explicitly |
| Malformed SOAP message in test | Wrong SOAP version/`Content-Type` or Envelope namespace | Check `MessageFactory` and WSDL binding |
| XMLUnit reports element order mismatch | Schema uses `sequence` or different `NodeMatcher` | Verify ordering contract; do not blindly ignore |
| `xsi:nil` indistinguishable from missing | Assertion reads text value only | Assert existence and `nil` attribute separately |
| Security test passes despite fake Signature | XPath only checks `ds:Signature` exists | Verify real signed fixtures via WSS4J |

### 14.1. Structured debugging workflow

1. Save the actual response fixture safely on failure, excluding real secrets/PII.
2. Confirm whether actual output is a payload or a full SOAP Envelope.
3. Inspect the namespace URIs of the root and relevant elements.
4. Run minimal XPath queries for root QName, node count, and target fields.
5. Read XMLUnit diff output or schema validation errors.
6. Compare against the WSDL/XSD version targeted by the test.
7. Check which differences the matcher is currently configured to ignore.
8. If WS-Security is involved, run cryptographic verification independently.

Never rewrite XPath to `local-name()` or disable namespace validation just to make a test green before understanding the root cause.

## 15. Quality checklist for XML response tests

### Namespaces and structure

- [ ] Test XML parser enables namespace awareness.
- [ ] XPath uses `NamespaceContext` with exact URIs.
- [ ] Full payload root QName is asserted, not just local name.
- [ ] Element namespaces are distinguished from attribute namespaces.
- [ ] Tests do not depend on serializer-chosen prefixes.
- [ ] Element counts, required/optional, and nil/empty/missing cases are asserted.
- [ ] Sequence/order and schema facets are checked with an XSD validator where applicable.

### SOAP message

- [ ] Clarify whether each test compares the payload or full Envelope.
- [ ] SOAP 1.1/1.2 namespaces and `Content-Type` match the binding.
- [ ] SOAP Headers and WS-Addressing are tested separately if the operation depends on them.
- [ ] SOAP Faults are asserted by version, QName/code, and typed detail.
- [ ] WS-Security is verified cryptographically with WSS4J, not only via XPath.

### Assertion quality

- [ ] No raw XML string comparison unless formatting/prefixes are part of the contract.
- [ ] Never use `contains()` as proof that a response conforms to schema.
- [ ] Never drop namespaces with `local-name()` when the contract requires QNames.
- [ ] Ignore whitespace/attributes/nodes only when semantics permit.
- [ ] Monetary values are compared using `BigDecimal`, not XPath `number`.
- [ ] XMLUnit failure messages expose helpful diffs.
- [ ] Fixtures are independent of the code path under test.

### Security and maintenance

- [ ] XML parser disables DTDs/external entities or enforces an allowlist policy.
- [ ] Raw SOAP containing tokens/PII is never written to test output or CI artifacts.
- [ ] Fixtures are versioned, stored, and reviewed.
- [ ] Both positive and negative cases exist, including schema and security failures.
- [ ] Tests prove no business side effects occur when requests are rejected.
- [ ] Toolchain, parser, XMLUnit, and Spring-WS versions are pinned and documented.

## 16. Hands-on exercises

### Exercise 1 — Different prefixes, same QName

Take two responses using prefixes `o` and `ns2` with the same URI `urn:example:orders:v1`. Write an XMLUnit test proving they are equivalent by expanded names. Then change the URI to V2 and prove the test fails.

### Exercise 2 — Default namespace

Create a response using a default namespace instead of prefixes. Write an XPath test with an explicit `NamespaceContext` prefix. Prove `//status` does not match the namespace-qualified element, while the prefixed XPath does.

### Exercise 3 — Attribute namespaces

For an element with an unnamespaced `id` attribute and a namespaced `o:source` attribute, write XPath assertions checking each attribute. Add negative tests where `source` loses its namespace or changes URI.

### Exercise 4 — Cardinality and sequence

Create responses with a missing `status`, a duplicate `orderId`, and swapped element order. Use XPath node counts and an XSD validator to see which layer catches which error.

### Exercise 5 — Optional, empty, and nil

Create three responses: `trackingId` absent, empty element, and `xsi:nil="true"`. Write separate assertions for existence, text content, and the `nil` attribute. Do not rely on a single empty-string assertion for all three.

### Exercise 6 — Spring-WS endpoint response

Use `MockWebServiceClient` to send `SubmitOrderRequest` and verify the response payload with an XPath matcher. Assert QName, `orderId`, `status`, `status` count, and optional `trackingId`. Then change the response prefix to prove the test is prefix-independent.

### Exercise 7 — SOAP Header

Build a SOAP 1.1 Envelope with WS-Addressing `Action`, `MessageID`, and `To`. Write XPath assertions checking namespace URIs and values. Create negative fixtures with wrong `Action` and missing Header to verify endpoint behavior.

### Exercise 8 — SOAP Fault

Create SOAP 1.1 and SOAP 1.2 Faults carrying the same application detail code. Write two distinct XPath sets checking `Code`/`Reason`/`Detail` in the right namespaces. Add a negative test with the wrong detail namespace.

### Exercise 9 — XSD validation

Write a validator test for `SubmitOrderResponse`. Run positive fixtures and negative fixtures for wrong QName, missing required field, unknown enum, invalid sequence, and disallowed `nil`. Verify the test does not fetch external schemas over the network.

### Exercise 10 — XMLUnit differences

Compare expected and actual XML differing in prefixes and whitespace-only indentation. Run `checkForSimilar()` and `checkForIdentical()` in two separate tests. Observe the differences; never ignore element order or namespace URIs if required by contract.

### Exercise 11 — Secure parser

Feed a DTD/external entity fixture into your test utility's XML parser. Verify the external resolver is never invoked and the test fails safely. Never point to real secret files.

### Exercise 12 — Ensuring test independence

Create an expected XML fixture independent of the JAXB mapper. Compare the actual response using schema + XPath + XMLUnit. Modify the mapper to emit the wrong namespace and verify the test catches it.

## 17. Summary

**True XML matching compares structure and namespaces per the contract, not how a serializer happened to format strings.** Prefixes can change while QNames stay intact; when a namespace URI changes, the contract identity changes. XPath requires an explicit `NamespaceContext`, and paths must start from the right document: payload or SOAP Envelope.

In Spring Web Services, `MockWebServiceClient` paired with payload/XPath matchers tests responses in endpoint tests. XMLUnit helps with structural comparisons and readable diffs; XSD validators enforce sequence, types, cardinality, and facets; SOAP Headers and Faults need assertions aligned with the SOAP version and QNames. These layers complement each other and do not replace real WS-Security verification via WSS4J.

A reliable suite combines positive/negative fixtures, optional/nil/missing checks, namespace, sequence, enum, and fault detail assertions, hardened XML parsing, and verification of no side effects. **Pin the contract version, keep fixtures independent, and ignore only differences that truly carry no business meaning.** That keeps response tests resilient to formatting changes while remaining strict enough to catch SOAP interoperability issues in enterprise environments.
