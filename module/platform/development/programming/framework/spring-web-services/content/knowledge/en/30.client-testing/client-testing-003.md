# Matching Payload, Namespace, Headers, and Call Actions

## 1. Why Must We Verify the Actual Outbound SOAP Request?

In the **SPRING_WEB_SERVICES** module, SOAP clients are built contract-first. XSD defines the payload; WSDL describes operations, messages, bindings, and endpoints; JAXB maps Java objects to XML; Spring-WS uses `WebServiceTemplate`, a message factory, a marshaller, a sender, and interceptors to send requests.

A Java method can accept a valid object yet produce wire XML that violates the contract due to mismatched namespaces, QNames, element ordering, SOAP version, `SOAPAction`, WS-Addressing Action, or security headers. Two XML elements with the same local name but different namespace URIs are two distinct QNames. The `SOAPAction` HTTP header and the WS-Addressing `Action` header are also two separate mechanisms.

Client testing must prove that the final request after marshalling and interceptors has the right Envelope, Body, QName, schema structure, headers, action, SOAP version, and security metadata. It must also verify that the client properly classifies SOAP Faults, HTTP errors, timeouts, and transport failures.

### Learning Objectives

1. Distinguish Java types, XML element QNames, and XSD types.
2. Verify namespace URIs, prefixes, local names, and schema imports.
3. Match payloads, element order, attributes, cardinality, `nil`, and absent elements.
4. Distinguish SOAP 1.1/1.2, `Content-Type`, `SOAPAction`, and WS-Addressing Action.
5. Verify SOAP headers, correlation, and `mustUnderstand`.
6. Use `MockWebServiceServer` to verify requests from `WebServiceTemplate`.
7. Test marshalling, interceptors, WS-Security, and the message factory.
8. Design positive/negative fixtures, schema assertions, and transport tests.
9. Separate request expectation tests from TLS/interoperability tests.

## 2. From Java Object to SOAP Wire Message

~~~mermaid
flowchart TD
    A["Application request DTO"] --> B["JAXB / Marshaller"]
    B --> C["SOAP MessageFactory"]
    C --> D["WebServiceMessage"]
    D --> E["ClientInterceptor chain"]
    E --> F["SOAP headers / WS-Security"]
    F --> G["WebServiceMessageSender"]
    G --> H["HTTP or other transport"]
    H --> I["Remote SOAP provider"]
~~~

This is a conceptual breakdown. Interceptors can modify the message before sending or inspect the response upon receipt. The message factory determines the SOAP envelope version; the marshaller creates the payload; the sender handles transport.

### 2.1. A Valid Object Does Not Guarantee a Valid Payload

~~~java
public record GetOrderRequest(String orderId) {}
~~~

A DTO does not inherently carry full XML contract metadata. JAXB mapping can generate elements with the wrong namespace, wrong local name, different wrapper, or missing root element if schema/code generation did not produce the desired global element mapping.

Do not assert only Java properties:

~~~java
assertEquals("ORD-100", request.orderId());
~~~

Assert that the XML after marshalling has the exact root QName and child structure.

### 2.2. Contract Identity

A request is identified by its namespace URI, local element name, declared XSD type, SOAP Envelope namespace, operation/action binding, and required headers. Prefixes such as `ord`, `o`, or `ns2` are merely aliases. If a prefix changes while the namespace URI and local name remain unchanged, the QName does not change; if the URI changes, the QName changes.

## 3. QName and Namespace

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-100</ord:orderId>
</ord:GetOrderRequest>
~~~

Root QName:

~~~text
{urn:example:orders:v1}GetOrderRequest
~~~

### 3.1. A Prefix Is Not Contract Identity

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<o:GetOrderRequest xmlns:o="urn:example:orders:v1"/>
~~~

The two documents have equivalent root QNames. A test that enforces the `ord` prefix can fail even when the XML is valid. Use namespace-aware XML matchers, QName assertions, or XPath with namespace mappings.

### 3.2. Different Namespace URIs Mean Different Requests

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v2"/>
~~~

The local name is identical, but the QNames differ; a server dispatching on v1 may reject v2.

### 3.3. Default Namespace and Attributes

~~~xml
<GetOrderRequest xmlns="urn:example:orders:v1">
  <orderId>ORD-100</orderId>
</GetOrderRequest>
~~~

The default namespace applies to unprefixed elements in scope. Unprefixed attributes do not automatically belong to the default namespace. Test element QNames and attribute QNames separately.

### 3.4. Unnamespaced Elements

~~~xml
<GetOrderRequest>
  <orderId>ORD-100</orderId>
</GetOrderRequest>
~~~

If the XSD requires a target namespace, this payload is not equivalent. A missing prefix by itself is not an error; each element's namespace URI determines its QName.

## 4. XSD Global Elements, Types, and Wrappers

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    targetNamespace="urn:example:orders:v1"
    xmlns:ord="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:element name="GetOrderRequest"
              type="ord:GetOrderRequestType"/>

  <xs:complexType name="GetOrderRequestType">
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>
</xs:schema>
~~~

`GetOrderRequestType` is a type; `GetOrderRequest` is a global element. JAXB may generate a class for the type along with an `ObjectFactory` method returning a `JAXBElement` for the global element depending on generation settings.

### 4.1. Testing the Global Element

Do not inspect only the Java class; verify the root QName after marshalling. Spring-WS endpoint mappings commonly dispatch by root QName.

### 4.2. elementFormDefault

- `qualified`: local elements are qualified with the target namespace.
- `unqualified`: local elements can be unnamespaced.
- `form` on individual declarations can override the default.

Having a prefix on the root does not guarantee child elements have the right namespace. Test multiple child levels and attributes.

### 4.3. JAXBElement and ObjectFactory

~~~java
JAXBElement<GetOrderRequestType> element =
    objectFactory.createGetOrderRequest(requestType);
~~~

Depending on schema generation, passing the type object directly might not supply the expected root element metadata. Test the generated artifacts and actual XML root QName.

## 5. Payload Structure, Order, and Cardinality

XSD `xs:sequence` requires elements to appear in the declared order. `xs:choice` and `xs:all` have different semantics; never sort XML alphabetically if the schema declares a sequence.

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-200</ord:orderId>
  <ord:customerId>CUST-10</ord:customerId>
  <ord:quantity>2</ord:quantity>
</ord:SubmitOrderRequest>
~~~

### 5.1. Occurrence

- `minOccurs=0`: element may be absent.
- `minOccurs=1`: element must appear at least once.
- `maxOccurs=1`: at most one occurrence.
- `maxOccurs=unbounded`: multiple occurrences.

Test zero, one, boundary, and multiple values. An empty Java `List` and `null` may marshal differently.

### 5.2. Attributes

XSD attributes have their own `use=required/optional`, qualification, `default`, and `fixed` rules. Assert presence, namespace, and lexical value.

### 5.3. Absent, Empty, and Value

~~~xml
<!-- Absent -->
<ord:Request xmlns:ord="urn:example:orders:v1"/>

<!-- Present but empty -->
<ord:Request xmlns:ord="urn:example:orders:v1">
  <ord:reference/>
</ord:Request>

<!-- Present with value -->
<ord:Request xmlns:ord="urn:example:orders:v1">
  <ord:reference>ABC-1</ord:reference>
</ord:Request>
~~~

An empty string may be valid for `xs:string` yet fail `minLength`/`pattern`; an absent element may fail `minOccurs=1`.

## 6. Optional, Nillable, and Defaults

| XSD rule | XML form | Meaning |
|---|---|---|
| `minOccurs=0` | Element absent | Not provided |
| `nillable=true` | `xsi:nil=true` | Element present but nil |
| `default=X` | Absent element or schema default handled per rules | Default value |
| `fixed=X` | Value per fixed constraint | Non-customizable |

~~~xml
<ord:middleName
    xmlns:ord="urn:example:person:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

### 6.1. JAXB Null May Produce Absent or Nil

Behavior depends on generated annotations, `JAXBElement`, `nillable`, wrappers, and the marshaller implementation. Java `null` does not always serialize to `xsi:nil`; the element may simply be omitted.

### 6.2. Test Each Case Separately

1. Null Java property.
2. Omitted element.
3. `xsi:nil=true`.
4. Empty element.
5. Normal value.
6. Value violating `pattern`/`min`/`max`.

These cases matter when business logic distinguishes between unknown, not applicable, and empty.

### 6.3. Decimal, Date, and Timezone

Verify XML lexical forms:

- `xs:decimal` uses a dot, not a locale comma.
- `xs:date` and `xs:dateTime` must follow XSD lexical formats.
- `Z`/offsets can change semantics.
- Precision, scale, rounding, and boundaries must be tested.
- Do not rely on the default JVM locale or timezone when serializing.

## 7. Client-Side XSD Validation

A marshaller does not always validate payloads against XSD automatically. You can configure schemas on the JAXB/Spring marshaller or validate fixtures with schema-aware tooling.

~~~java
marshaller.setSchema(
    schemaFactory.newSchema(
        new ClassPathResource("xsd/orders.xsd").getURL()
    )
);
~~~

Exact APIs depend on `Jaxb2Marshaller`/JAXB RI and Spring version.

### 7.1. Schema Dependency Closure

A WSDL may import multiple XSDs; `include`/`import` use relative paths and target namespaces. Tests must resolve the entire dependency closure, not just the root schema.

### 7.2. Invalid Fixtures

Prepare cases for missing required elements, wrong namespaces, wrong order, invalid types/lexical forms, facet violations, unknown enums, disallowed `nil`, duplicate singletons, and unknown elements per policy. Determine whether errors are raised at marshalling/schema validation or by the remote provider.

## 8. SOAP 1.1 and SOAP 1.2

| Property | SOAP 1.1 | SOAP 1.2 |
|---|---|---|
| Envelope namespace | `http://schemas.xmlsoap.org/soap/envelope/` | `http://www.w3.org/2003/05/soap-envelope` |
| Typical HTTP `Content-Type` | `text/xml` | `application/soap+xml` |
| Action | Typically via `SOAPAction` header | `action` parameter / WS-A depending on binding |
| Fault | `faultcode`/`faultstring`/`detail` | `Code`/`Reason`/`Detail` |

### 8.1. Message Factory

`WebServiceTemplate` must use the message factory matching the WSDL binding. Do not use a SOAP 1.1 factory simply because test fixtures were written in SOAP 1.1 when the service requires SOAP 1.2.

### 8.2. Testing Envelope and Content-Type

Assert Envelope QName, Header/Body placement, HTTP `Content-Type`, and binding in transport integration tests. Mock payload tests alone do not prove actual HTTP metadata.

## 9. SOAPAction and WS-Addressing Action Are Different

### 9.1. SOAPAction

In SOAP 1.1 HTTP binding, `SOAPAction` is normally an HTTP request header. The WSDL binding may define an action URI per operation.

### 9.2. WS-Addressing Action

~~~xml
<wsa:Action
    xmlns:wsa="http://www.w3.org/2005/08/addressing">
  urn:example:orders:GetOrder
</wsa:Action>
~~~

This is a SOAP Header element, not the HTTP `SOAPAction`. WS-Addressing `Action` can be signed if the security policy requires it.

### 9.3. Action Consistency Tests

For each operation, verify: `SOAPAction` per WSDL; WS-A `Action` when the binding uses it; Action matches operation/Body QName; `To`/`ReplyTo`/`MessageID` comply with policy; no Action from another operation is sent; and signed `Action` appears in signature references when required. Setting one value does not automatically populate both mechanisms.

## 10. SOAP Headers

Headers can carry routing, correlation, authentication, transaction context, or partner metadata; they are also part of the contract.

~~~xml
<ord:ClientContext
    xmlns:ord="urn:example:orders:headers:v1">
  <ord:correlationId>corr-100</ord:correlationId>
  <ord:clientVersion>2.4.0</ord:clientVersion>
</ord:ClientContext>
~~~

Test header QName, namespace, cardinality, placement inside Header rather than Body, absence of duplicates, correlation propagation, and that security-managed fields are not overwritten.

### 10.1. mustUnderstand

SOAP headers can be marked `mustUnderstand`. The receiver must handle them per SOAP version semantics; if it does not understand a required header, it may return a Fault. The client should only send headers supported by the contract/server.

## 11. WebServiceTemplate Pipeline

~~~java
@Bean
public WebServiceTemplate ordersWebServiceTemplate(
        Jaxb2Marshaller marshaller,
        WebServiceMessageSender sender,
        ClientInterceptor[] interceptors) {

    WebServiceTemplate template = new WebServiceTemplate();
    template.setMarshaller(marshaller);
    template.setUnmarshaller(marshaller);
    template.setMessageSender(sender);
    template.setInterceptors(interceptors);
    return template;
}
~~~

This is a skeleton; endpoint URI, message factory, SOAP version, timeouts, error resolver, and credentials must be configured separately.

### 11.1. Marshalling

Test object-to-XML conversion, root QName, field names, attributes, namespace qualification, dates/decimals, and nil behavior.

### 11.2. Client Interceptors

`ClientInterceptor` can add/inspect SOAP headers, log metadata, sign/encrypt messages, or handle responses/Faults. Verify chain ordering and final output after all interceptors run.

### 11.3. Message Callback

`WebServiceMessageCallback` can set `SOAPAction` or additional headers. Test callback output after marshalling; do not overwrite headers managed by security policies.

### 11.4. Sender

The sender handles transport. Mock request tests do not prove timeouts, TLS, mTLS, hostname verification, proxies, or HTTP header behavior. Transport integration tests are required.

## 12. MockWebServiceServer

`MockWebServiceServer` belongs to Spring-WS client testing support. It attaches expectations to `WebServiceTemplate`, checks outbound requests, and returns mock responses.

~~~java
@ExtendWith(SpringExtension.class)
@ContextConfiguration(classes = OrdersClientTestConfig.class)
class OrdersClientTest {

    @Autowired
    WebServiceTemplate webServiceTemplate;

    MockWebServiceServer mockServer;

    @BeforeEach
    void setUp() {
        mockServer = MockWebServiceServer
            .createServer(webServiceTemplate);
    }

    @Test
    void sendsGetOrderWithExpectedPayload() {
        Source request = new StringSource("""
            <ord:GetOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-100</ord:orderId>
            </ord:GetOrderRequest>
            """);

        mockServer.expect(payload(request))
            .andRespond(withPayload(new StringSource("""
                <ord:GetOrderResponse
                    xmlns:ord="urn:example:orders:v1">
                  <ord:orderId>ORD-100</ord:orderId>
                  <ord:status>PROCESSING</ord:status>
                </ord:GetOrderResponse>
                """)));

        ordersClient.getOrder("ORD-100");
        mockServer.verify();
    }
}
~~~

This is an illustrative skeleton; imports, matchers, client, and configuration depend on your Spring-WS version.

### 12.1. Expectations and Verify

Declare expectations, execute the operation, and call `verify()` to ensure the request was actually sent. If a method skips calling the template, a test without `verify()` can falsely pass.

### 12.2. Exact XML or XML-Aware Matcher?

Exact string comparison can fail over whitespace or prefixes. Prefer XML matchers, XPath with namespace mappings, or custom `RequestMatcher`s. Keep exact fixtures only when serialization details are truly part of the contract.

### 12.3. Headers and HTTP Metadata

Custom matchers can inspect the SOAP message/headers exposed by the harness. Real HTTP headers require HTTP/transport integration; do not assume all HTTP metadata resides inside the SOAP object.

## 13. Namespace-Aware Assertions

XPath tests need explicit prefix-to-URI mappings:

~~~java
Map<String, String> namespaces = Map.of(
    "ord", "urn:example:orders:v1"
);
~~~

Prefixes in XPath can differ from the request; what matters is the namespace URI.

### 13.1. Cardinality and Value

~~~text
count(/ord:GetOrderRequest/ord:orderId) = 1
count(/ord:GetOrderRequest/ord:tenantId) = 0
string(/ord:GetOrderRequest/ord:orderId) = 'ORD-100'
~~~

The XPath engine must be configured with a `NamespaceContext`.

### 13.2. Order and Attributes

Read DOM child element QNames and assert sequence against the XSD. Do not rely on indices of text nodes or whitespace. Assert attribute namespace URIs separately since unprefixed attributes do not belong to the default namespace.

## 14. SOAPAction and Transport Metadata Tests

| Test | SOAP version | Action/header | Expectation |
|---|---|---|---|
| S1 | SOAP 1.1 | Correct `SOAPAction` | Routes properly |
| S2 | SOAP 1.1 | Missing/wrong `SOAPAction` | Binding/provider behavior |
| S3 | SOAP 1.2 | Correct `Content-Type` | SOAP 1.2 binding |
| S4 | SOAP 1.2 | Wrong `action` parameter | Reject/dispatch Fault |
| S5 | Per policy | Correct WS-A `Action` | Dispatches properly |
| S6 | Per policy | WS-A `Action` differs from Body | Rejects if contract requires |
| S7 | WS-A enabled | Wrong `To`/`ReplyTo` | Addressing Fault/policy reject |
| S8 | Signed headers | `Action` modified after signing | Signature validation fails |

`MockWebServiceServer` can inspect message-level data; real HTTP headers require transport-level integration.

## 15. WS-Security in Outbound Request Tests

Do not just assert that the Security header contains `ds:Signature`. Check:

- Timestamp exists with correct TTL.
- Signature references the right SOAP Body and required headers.
- Signer certificate/key identifier is correct.
- Encryption target/recipient is correct.
- Protection order and algorithms follow policy.
- No credentials are overwritten.
- Securement failure does not send an unprotected request.

Use WSS4J test fixtures to actually verify signatures and decrypt with an independent test truststore/key material. Never use trust-all or just compare `SignatureValue` XML strings. Logs and test reports must never print passwords, private keys, or sensitive plaintext.

## 16. Responses, Faults, and Transport Errors

Test normal SOAP responses, Fault Details, HTTP 4xx/5xx, malformed responses, unexpected SOAP versions/content types, timeouts, and connection resets.

### 16.1. Fault Fixtures

Create SOAP 1.1 or SOAP 1.2 fixtures matching the binding. Assert error codes/details and business exception mapping using XML-aware assertions to avoid brittle prefix/format comparisons.

### 16.2. Retry Classification

Only retry well-defined transient failures. Validation Faults, authentication failures, and business rejections generally should not retry indefinitely. Side-effecting operations need an idempotency key.

### 16.3. No-Body Responses

Some bindings/operations have specific response patterns. Do not treat every response lacking a JAXB payload as success unless specified by the contract.

## 17. Negative Request Tests

| ID | Condition | Expectation |
|---|---|---|
| C01 | Required field null/absent | Local validation/marshalling fails if schema requires |
| C02 | Wrong namespace URI | Matcher/schema test fails |
| C03 | Wrong root QName | Contract test catches mismatch |
| C04 | Wrong element order | XSD validation fails |
| C05 | Invalid enum/lexical value | Fails before send if validation is enabled |
| C06 | Wrong SOAP version | Message factory/binding fails |
| C07 | Wrong `SOAPAction` | Request matcher fails |
| C08 | Mismatched WS-A `Action` | Header/contract test fails |
| C09 | Missing required SOAP header | Local test fails |
| C10 | Missing signing alias | Securement fails, does not send plaintext |
| C11 | Signature missing required parts | Crypto verification fails |
| C12 | Wrong recipient certificate | Receiver interoperability test fails |
| C13 | Timeout | Proper exception/retry policy |
| C14 | SOAP Fault | Proper exception mapping |
| C15 | Malformed response XML | Unmarshal failure, does not return fake object |

Some mismatches are only caught by the provider. In those cases, integration tests must prove the provider rejects them properly.

## 18. Marshalling Edge Cases

| Data | Fixtures |
|---|---|
| String | Empty, whitespace, `maxLength`, Unicode, pattern |
| Decimal | Min/max, precision, scale, negative/zero |
| Integer | Min/max, overflow |
| Date | Leap day, boundaries, invalid date |
| DateTime | UTC, offset, fractional seconds, timezone |
| Boolean | XML lexical `true`/`false` |
| Enumeration | All supported values, unknown value |
| Binary/base64 | Empty, small, size limit |
| Collection | Empty, one, max, repeated |
| Optional/nillable | Absent, nil, empty, value |

### 18.1. Locale Independence

Serialize decimals and dates independently of the default locale. Run fixtures under different locales to catch default formatters overriding XML lexical mapping.

### 18.2. Deterministic Time

If requests include a Timestamp or date, inject a `Clock`/time provider where appropriate. Test TTL and clock skew without depending on execution time.

## 19. Custom Callbacks, Interceptor Order, and Concurrency

Example setting `SOAPAction`:

~~~java
webServiceTemplate.marshalSendAndReceive(
    request,
    message -> {
        SoapMessage soapMessage = (SoapMessage) message;
        soapMessage.setSoapAction(
            "urn:example:orders:GetOrder"
        );
    }
);
~~~

This example sets `SOAPAction`; WS-Addressing Action requires its own appropriate integration.

### 19.1. Testing Callbacks

Verify the callback was invoked and headers are accurate; ensure no duplicate security headers, wrong namespaces, or accidental `mustUnderstand` overrides occur.

### 19.2. Interceptor Order

If one interceptor adds a custom header and another signs the message, the signature must run after all protected parts are present. Verify the actual final outbound XML/signature, not just each interceptor in isolation.

### 19.3. Thread Safety

Do not store shared per-request mutable state inside callbacks or interceptors. Run concurrent calls and verify headers/correlation data do not leak across requests.

## 20. Diagnosing Request Mismatches

| Symptom | Possible Cause | Check |
|---|---|---|
| Unknown operation | Wrong root QName/Action | URI, local name, dispatch |
| XSD validation fails | Wrong type/order/cardinality | Sequence/facets |
| Child unrecognized | `elementFormDefault`/namespace | QName of each child |
| JAXB fails to marshal root | Missing global element/`JAXBElement` | `ObjectFactory`/annotations |
| `nil` becomes absent | `nillable`/null mapping | Generated metadata |
| SOAP 1.2 endpoint rejects | 1.1 Envelope/content type | `MessageFactory`/sender |
| Wrong action | `SOAPAction` vs. WS-A mismatch | WSDL binding/headers |
| WS-Security rejects | Signature parts/cert/key ID | WSS4J fixtures |
| Fault unmarshal fails | Fault QName/schema mismatch | SOAP version/detail |
| Fails only in production | Proxy/headers/TLS differ from mock | Transport tests |

### 20.1. Debugging Workflow

1. Confirm endpoint URI and SOAP version.
2. Capture sanitized request in a test environment.
3. Check Envelope namespace.
4. Check Body root QName.
5. Check child/attribute QNames and order.
6. Validate against the full XSD closure.
7. Check `SOAPAction` and WS-Addressing `Action`.
8. Check required headers/`mustUnderstand`.
9. Verify WS-Security using test keys.
10. Check HTTP `Content-Type`/headers and sender.
11. Inspect provider Fault.
12. Save regression fixture.

Never log `Authorization` headers, `UsernameToken`, private keys, decrypted payloads, or production data.

## 21. Contract Fixtures and Version Control

~~~text
src/test/resources/contracts/orders/v1/
  wsdl/orders.wsdl
  xsd/orders.xsd
  requests/get-order.xml
  requests/submit-order.xml
  responses/get-order.xml
  faults/order-not-found.xml
  security/signed-get-order.xml
~~~

This is an illustrative convention. Fixture changes must be reviewed alongside the contract version; never update expected requests just to pass tests without confirming an intentional contract change.

### 21.1. Schema Closure

Store all WSDL import/XSD include dependencies or an XML catalog. Builds must not depend on mutable external schema URLs.

### 21.2. Secret Hygiene

Fixtures should use synthetic IDs and certificates. Never commit production credentials or private keys. Keep test key material only in approved locations with ownership and rotation policies.

### 21.3. Signed XML Canonicalization

Do not normalize XML in ways that alter signature semantics. For signed XML, use XML Signature-aware verification/canonicalization instead of regex stripping whitespace or prefixes.

## 22. Interoperability with Other SOAP Stacks

`MockWebServiceServer` verifies Spring-WS client integration, not a real provider. Differences can arise from JAXB RI/MOXy, .NET/WCF, SOAP 1.1/1.2, WS-Addressing versions, WS-Security profiles/algorithms, canonicalization, MTOM, charsets, Fault details, proxies, and HTTP content types.

### 22.1. Partner Certification

Create partner-accepted positive/negative fixtures and test against staging using test certificates and identities.

### 22.2. Consumer Compatibility

When a provider updates WSDL/XSD, regenerate/test the client and compare wire-level requests. A passing build does not prove runtime dispatch/security passes.

### 22.3. Production-Like Environment

Use SOAP version, message factory, TLS, WS-Security, proxy, and sender settings close to deployment. Use dedicated test secrets.

## 23. CI Strategy and Release Gates

| Stage | Tests |
|---|---|
| Unit | DTO mapping, QName metadata, callbacks |
| Component | Marshalling, `WebServiceTemplate` requests, headers/actions |
| Contract | XSD/WSDL, fixtures, bindings |
| Security | WS-Security signatures/parts, redaction |
| Transport | HTTP headers, `Content-Type`, TLS/mTLS, timeouts |
| Integration | Provider endpoint, Fault mapping, partner fixtures |
| Compatibility | Generated clients pinned to contract release |

Fail the build when: root QName is wrong, required elements are missing, ordering is invalid, SOAP version/action is wrong, required headers are missing/duplicated, signatures omit required parts, securement failure still sends a request, Fault mapping is wrong, secrets leak into logs, or imports fail to resolve.

On failure, capture sanitized request/response, contract version/checksum, SOAP version, operation QName, matcher path, and interceptor phase. Never store credentials or raw sensitive production messages.

## 24. Hands-On Exercise: Testing an Orders SOAP Client

Build a client using WSDL/XSD namespace `urn:example:orders:v1` with `WebServiceTemplate`.

### Tasks

1. Pin the WSDL/XSD and all imports/includes.
2. Generate JAXB classes from the schema.
3. Build `GetOrder` and `SubmitOrder` requests.
4. Configure `Jaxb2Marshaller`, message factory, and `WebServiceTemplate`.
5. Use `MockWebServiceServer` to verify payloads.
6. Assert root QName/namespace URI independently of prefixes.
7. Assert child QNames and sequence per XSD.
8. Test optional/required/nillable/empty cases.
9. Test decimal/date/timezone/enum boundaries.
10. Assert SOAP 1.1/1.2 Envelope matches the WSDL.
11. Verify `SOAPAction` separately from WS-Addressing `Action`.
12. Verify custom headers and correlation IDs.
13. Verify interceptor order and the final outbound message.
14. Verify signatures/required parts using WSS4J fixtures if WS-Security is enabled.
15. Test SOAP Faults, HTTP errors, timeouts, and malformed responses.
16. Test HTTP `Content-Type`/headers/TLS with transport integration if needed.
17. Run interoperability tests against the provider/partner stack.
18. Save sanitized fixtures and the contract release identity.

**Acceptance criteria:** Client sends the right QName, payload, headers, action, and SOAP version; invalid values are caught per validation policy; security parts are accurate; Faults/transport errors are not mistaken for business success.

### 24.1. Self-Check Scenarios

**A:** A string test fails because the prefix changed from `ord` to `ns2`, while namespace URI and local name remain the same. Was the contract broken? Which assertion fits better?

**B:** `SOAPAction` is correct, but WS-Addressing `Action` is wrong. Why can't the two values be treated as one?

**C:** JAXB `null` produces an absent element, while the XSD allows `xsi:nil=true`. How do you test the distinction?

**D:** `MockWebServiceServer` passes, yet the partner rejects `Content-Type` and the TLS profile. What test type needs to be added?

## 25. Pre-Release Checklist for SOAP Clients

- [ ] WSDL/XSD version and imports/includes are pinned.
- [ ] Root QName has the right namespace/local name.
- [ ] Child elements/attributes have the right namespaces.
- [ ] Element order/cardinality/facets comply with XSD.
- [ ] Absent/nil/empty/default cases are tested separately.
- [ ] Decimal/date/timezone/enum lexical values are accurate.
- [ ] SOAP 1.1/1.2 Envelope/message factory are correct.
- [ ] HTTP `Content-Type`/`SOAPAction` match the binding.
- [ ] WS-Addressing `Action`/`To`/`ReplyTo`/`MessageID` follow policy.
- [ ] Custom headers/correlation/`mustUnderstand` are correct.
- [ ] Client interceptors/callbacks run in the right order.
- [ ] WS-Security protects the right parts.
- [ ] `MockWebServiceServer` expectations are verified.
- [ ] SOAP Faults/HTTP errors/timeouts/malformed responses are classified.
- [ ] TLS/mTLS/HTTP headers are integration-tested when needed.
- [ ] Tests do not rely on meaningless prefixes or whitespace.
- [ ] Fixtures are sanitized and versioned.
- [ ] No credentials/private keys appear in logs or artifacts.
- [ ] Interoperability evidence exists when needed.

## 26. Key Takeaways

- **A valid Java object does not prove a valid XML request.** Verify payloads after marshalling.
- **QName = namespace URI + local name; prefixes are only aliases.**
- **XSD types differ from global elements;** JAXB may need `ObjectFactory`/`JAXBElement`.
- **Absent, empty, and `xsi:nil` are distinct.** Test them separately.
- **Element order/cardinality/facets** must match the schema.
- **SOAP 1.1 and SOAP 1.2** differ in Envelope namespace, `Content-Type`, and Faults.
- **`SOAPAction` differs from WS-Addressing `Action`.** Verify both per binding/policy.
- **`MockWebServiceServer`** tests `WebServiceTemplate` requests, not TLS/HTTP/interoperability.
- **Seeing `ds:Signature` alone is not enough.** Verify the signer, references, and required parts.
- **Wire fixtures and transport tests** catch bugs that DTO unit tests miss.

**Self-check question:** A Spring-WS client marshals a valid `GetOrder` object, yet the server reports an unknown operation. The Body root has local name `GetOrderRequest`, prefix `ord`, and the right `SOAPAction`, but the namespace URI is `urn:example:orders:v2` while the WSDL uses `v1`; WS-Addressing `Action` also points to `v2`. Explain the QName mismatch, distinguish the two actions, propose `MockWebServiceServer` assertions, and list the necessary transport/interoperability tests.

## 27. Reference Materials

- Spring Web Services Reference: `WebServiceTemplate`, marshalling, client interceptors, client testing, SOAP message factories.
- Spring Framework Reference: OXM/JAXB support and schema resources.
- Jakarta XML Binding API/specification: global elements, `JAXBElement`, namespaces, and marshalling.
- W3C XML Namespaces/XML Schema: QName, `targetNamespace`, `elementFormDefault`, occurrence/facets.
- W3C SOAP 1.1/1.2 and WSDL 1.1: envelope, HTTP binding, `SOAPAction`, and Faults.
- OASIS WS-Addressing/WS-Security: Action/header semantics, signatures, and token profiles.
- Apache WSS4J documentation: outbound actions, signature parts, `Crypto`, and validation.
- Provider/partner contract: SOAP binding, headers, certificates, and interoperability.

API names, matchers, default SOAP versions, and security behavior vary across Spring-WS/JAXB/WSS4J versions. Pin dependencies, verify the exact WSDL/XSD release, and validate using fixtures plus transport integration on the real stack.
