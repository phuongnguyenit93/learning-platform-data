
# Validating XSD-Compliant Payloads and Invalid Cases

> **Chapter:** Server Testing  
> **Module:** SPRING_WEB_SERVICES — developing contract-first SOAP services with Spring Web Services, designing XSD/WSDL, JAXB mapping, and building endpoints alongside SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and interoperability testing in enterprise integrations.

## 1. Why validate XSD right at the SOAP server?

A SOAP request can be well-formed XML, have a valid SOAP Envelope, and even unmarshal via JAXB into Java objects, yet its payload can still violate the published XSD. For instance, the XSD may require `orderId`, constrain `quantity` to a positive integer, and mandate that `orderId` precede `quantity`. A request missing `orderId`, sending text in `quantity`, or swapping element order violates the contract.

If the server does not validate payloads against the schema, bad requests can travel deep into the endpoint and cause unpredictable failures at the business layer. Two common outcomes follow: valid clients get rejected late with confusing internal errors, or malformed payloads are partially accepted, producing missing data, wrong types, or inconsistent business state.

In Spring Web Services, payloads can be checked via an XSD validator or an interceptor such as `PayloadValidatingInterceptor`. The goal is to prove **the payload satisfies the right schema version before the endpoint executes business logic**, while also verifying that invalid payloads are rejected.

After this lesson, you will be able to distinguish well-formed XML, valid SOAP Envelopes, XSD-valid payloads, and business-valid requests; design positive/negative fixtures; verify QNames, sequences, required/optional fields, occurrences, nil, datatypes, and facets; configure request/response validation; write JUnit and Spring-WS integration tests; verify schema-invalid requests cause no side effects; and integrate regression tests into CI.

**Principle:** testing one valid payload proves the server can process a valid case. Testing invalid payloads proves the server actually rejects contract violations. You need both.

## 2. Four validation layers to keep separate

| Layer | Question | Example error |
|---|---|---|
| XML parsing / well-formedness | Is the XML syntactically valid? | Unclosed tag, malformed attribute quotes |
| SOAP protocol | Do Envelope/Header/Body match the SOAP version? | Wrong Envelope namespace, missing Body |
| XSD payload validation | Are QName, order, types, facets, and cardinality valid? | Missing required field, unknown enum |
| Business validation | Schema-valid request, but is it permitted/valid in the domain? | Order already closed, quota exceeded |

A payload can pass an earlier layer and fail a later one. For example, the XML below is well-formed yet invalid per XSD if `quantity` is declared as `xs:positiveInteger`:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:quantity>many</ord:quantity>
</ord:SubmitOrderRequest>
~~~

If `quantity` is `2` and passes XSD, yet warehouse stock is insufficient, that is a business validation failure.

~~~mermaid
flowchart TD
    A["HTTP SOAP request"] --> B["XML parser"]
    B -->|Malformed| R1["Parse rejection"]
    B -->|Well formed| C["SOAP MessageFactory"]
    C -->|Invalid Envelope| R2["SOAP protocol rejection"]
    C -->|Valid SOAP| D["XSD payload validation"]
    D -->|Invalid payload| R3["Validation rejection"]
    D -->|XSD valid| E["Security / endpoint policy"]
    E -->|Denied| R4["Security rejection"]
    E -->|Allowed| F["Business validation"]
    F -->|Invalid state| R5["Business Fault"]
    F -->|Valid| G["Business operation"]
~~~

This is a conceptual model. The exact order of WS-Security, payload validation, and endpoint mapping depends on configuration and version. What tests must prove is that XSD-invalid payloads never trigger business side effects.

## 3. XSD contract used as the test baseline

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified">

  <xs:simpleType name="OrderId">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="30"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="SubmitOrderRequestType">
    <xs:sequence>
      <xs:element name="orderId" type="tns:OrderId"/>
      <xs:element name="quantity" type="xs:positiveInteger"/>
      <xs:element name="note" type="xs:string"
                  minOccurs="0" nillable="true"/>
      <xs:element name="tags" type="xs:string"
                  minOccurs="0" maxOccurs="3"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="SubmitOrderRequest"
              type="tns:SubmitOrderRequestType"/>
</xs:schema>
~~~

The sample schema mandates `orderId` (1–30 characters, uppercase letters/digits/hyphens only); `quantity` as a positive integer; `note` as optional and nillable; `tags` absent or appearing at most three times; and local elements qualified in the target namespace.

### 3.1. Valid payload

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:quantity>2</ord:quantity>
  <ord:note>Deliver after 5 PM</ord:note>
  <ord:tags>priority</ord:tags>
  <ord:tags>gift</ord:tags>
</ord:SubmitOrderRequest>
~~~

This is a positive fixture with valid ordering and values.

### 3.2. Valid payload with optional fields absent

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1002</ord:orderId>
  <ord:quantity>1</ord:quantity>
</ord:SubmitOrderRequest>
~~~

The schema allows omitting `note` and `tags`. This test catches mappings that accidentally treat optional fields as required.

### 3.3. Valid payload with nil

~~~xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <ord:orderId>ORD-1003</ord:orderId>
  <ord:quantity>1</ord:quantity>
  <ord:note xsi:nil="true"/>
</ord:SubmitOrderRequest>
~~~

`note` is present yet nil, which differs from absence and an empty element. JAXB mapping must be tested against the real runtime.

## 4. Negative fixtures per violation

A good test varies one condition at a time. If an XML document has the wrong namespace, a missing field, and a wrong datatype all at once, you cannot tell which violation the validator caught first.

### 4.1. Missing required element

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:quantity>2</ord:quantity>
</ord:SubmitOrderRequest>
~~~

Required `orderId` is missing; the payload must be rejected.

### 4.2. Wrong sequence order

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:quantity>2</ord:quantity>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:SubmitOrderRequest>
~~~

The XML is well-formed yet violates `xs:sequence`, so XSD validation fails.

### 4.3. Wrong datatype/value space

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:quantity>two</ord:quantity>
</ord:SubmitOrderRequest>
~~~

`two` is not a valid lexical value for `xs:positiveInteger`. Add separate tests for `0`, negative numbers, decimal fractions, and out-of-range values.

### 4.4. Facet violations

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>bad_code!</ord:orderId>
  <ord:quantity>1</ord:quantity>
</ord:SubmitOrderRequest>
~~~

`orderId` violates the pattern. Add fixtures for empty values, lowercase letters, exceeding `maxLength`, and disallowed characters.

### 4.5. Exceeding maxOccurs

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:quantity>1</ord:quantity>
  <ord:tags>a</ord:tags>
  <ord:tags>b</ord:tags>
  <ord:tags>c</ord:tags>
  <ord:tags>d</ord:tags>
</ord:SubmitOrderRequest>
~~~

The schema allows at most three `tags`, so four occurrences must be rejected.

### 4.6. Nil when disallowed

For elements declared `nillable="false"` or non-nillable, fixtures carrying `xsi:nil="true"` must be rejected. Do not test nil rejection on `note` in the example schema because `note` is declared `nillable="true"`.

### 4.7. Wrong namespace

~~~xml
<SubmitOrderRequest xmlns="urn:example:orders:v2">
  <orderId>ORD-1001</orderId>
  <quantity>1</quantity>
</SubmitOrderRequest>
~~~

The v1 schema requires `urn:example:orders:v1`. Sharing the same local name does not make QNames equivalent.

### 4.8. Undeclared element

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
  <ord:quantity>1</ord:quantity>
  <ord:unexpected>extra</ord:unexpected>
</ord:SubmitOrderRequest>
~~~

Unless the schema has an extensibility wildcard, extra elements must be rejected. Never assume a JAXB unmarshaller automatically rejects unknown elements when validation is disabled.

## 5. Positive/negative payload matrix

| Group | Fixture | Expected outcome |
|---|---|---|
| Minimal structure | Valid required fields | Accept |
| Optional absent | Omit `note`/`tags` | Accept |
| Nillable | `note` with `xsi:nil="true"` | Accept |
| Required missing | Omit `orderId` | Reject |
| Sequence | Swap `orderId`/`quantity` | Reject |
| Datatype | Text in `quantity` | Reject |
| Value range | `quantity` equals `0` | Reject |
| Pattern | `orderId` with disallowed characters | Reject |
| Length | `orderId` longer than 30 | Reject |
| Cardinality | Four `tags` | Reject |
| Namespace | QName from v2 | Reject against v1 XSD |
| Unknown child | Undeclared element added | Reject |
| Nil prohibited | Nil on non-nillable element | Reject |
| Malformed XML | Unclosed tag | Parse rejection |
| Wrong SOAP version | Unsupported Envelope | Protocol rejection |
| XSD-valid, business-invalid | Non-existent/closed order | Business rejection |

Name fixtures after their intent: `submit-order-valid-minimal.xml`, `submit-order-missing-order-id.xml`, `submit-order-wrong-namespace.xml`. Do not send a schema-invalid payload while expecting a business Fault; that belongs to a different layer.

## 6. Using JAXP Schema/Validator to test XSD independently

Before testing Spring-WS wiring, test the schema directly with JAXP. This distinguishes bad fixtures from unconfigured interceptors.

### 6.1. Validator helper

~~~java
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;
import java.io.InputStream;
import java.io.StringReader;

public final class OrderSchemaValidator {
    private final Schema schema;

    public OrderSchemaValidator(InputStream xsd) throws Exception {
        SchemaFactory factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        this.schema = factory.newSchema(new StreamSource(xsd));
    }

    public void validate(String xml) throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        validator.validate(new StreamSource(new StringReader(xml)));
    }
}
~~~

This is an illustrative helper. Production code must manage resource lifecycles and schema imports/includes through an approved resolver. If a provider does not support mandatory security properties, do not ignore configuration errors; select a compliant provider/configuration and test behavior against your XML security policy.

### 6.2. JUnit positive/negative tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.InputStream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

class OrderSchemaValidatorTest {
    private static OrderSchemaValidator validator;

    @BeforeAll
    static void setUp() throws Exception {
        InputStream xsd = OrderSchemaValidatorTest.class
                .getResourceAsStream("/xsd/orders-v1.xsd");
        assertNotNull(xsd);
        validator = new OrderSchemaValidator(xsd);
    }

    @Test
    void acceptsValidMinimalRequest() throws Exception {
        String xml = """
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1001</ord:orderId>
              <ord:quantity>2</ord:quantity>
            </ord:SubmitOrderRequest>
            """;
        assertDoesNotThrow(() -> validator.validate(xml));
    }

    @Test
    void rejectsMissingRequiredOrderId() {
        String xml = """
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:quantity>2</ord:quantity>
            </ord:SubmitOrderRequest>
            """;
        assertThrows(Exception.class,
                () -> validator.validate(xml));
    }

    @Test
    void rejectsWrongQuantityType() {
        String xml = """
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1001</ord:orderId>
              <ord:quantity>many</ord:quantity>
            </ord:SubmitOrderRequest>
            """;
        assertThrows(Exception.class,
                () -> validator.validate(xml));
    }
}
~~~

In a production suite, catch a specific validation exception such as `SAXException` instead of generic `Exception`, so tests cannot pass accidentally on file-read errors, schema setup issues, or infrastructure failures. You can build an `assertInvalidFixture` helper and log redacted diagnostics.

### 6.3. Never share Validator across threads

`Schema` is reusable; `Validator` is stateful per validation pass and must not be shared concurrently. Create a new `Validator` per call or use a verified thread-safe pool. Never retain a singleton `Validator` and invoke it from multiple servlet threads.

## 7. Configuring PayloadValidatingInterceptor in Spring-WS

Spring-WS provides `PayloadValidatingInterceptor` to validate requests and responses against XSD. The interceptor must be attached to the right `EndpointInterceptor` chain.

### 7.1. Schema and validator beans

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;
import org.springframework.xml.xsd.SimpleXsdSchema;
import org.springframework.xml.xsd.XsdSchema;

@Configuration
public class SoapValidationBeans {

    @Bean
    XsdSchema ordersSchema() throws Exception {
        return new SimpleXsdSchema(
                new ClassPathResource("xsd/orders-v1.xsd"));
    }

    @Bean
    PayloadValidatingInterceptor payloadValidator(
            XsdSchema ordersSchema) {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setSchema(ordersSchema);
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        return interceptor;
    }
}
~~~

Register this exact bean in the Spring-WS interceptor chain:

~~~java
import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfiguration implements WsConfigurer {
    private final PayloadValidatingInterceptor validator;

    public SoapEndpointConfiguration(
            PayloadValidatingInterceptor validator) {
        this.validator = validator;
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(validator);
    }
}
~~~

The two sample classes can live as separate files in the same application. Avoid instantiating another validator inside `addInterceptors`; the bean configured with the schema must be the actual bean registered. Verify the right `MessageDispatcherServlet`/application context and avoid multiple `WsConfigurer` beans with ambiguous ordering or mappings missing interceptors.

### 7.2. Request and response validation are two separate directions

- `setValidateRequest(true)`: checks the request payload against the schema before the endpoint executes business logic, per the version's interceptor lifecycle.
- `setValidateResponse(true)`: checks the response payload produced by the endpoint before sending it back to the client.

Enabling only request validation allows the server to accept valid requests yet return responses violating the WSDL. Enabling only response validation allows malformed client payloads to enter business logic. Test both directions when required by the contract.

### 7.3. Multiple schemas/versions

A service may accept multiple namespaces/contracts. Never assume a single schema applies cleanly to every endpoint. Use a schema set/imports or per-endpoint/version validators; never validate v1 with v2. Verify imports/includes and version-specific resolvers.

### 7.4. Validator does not replace parser hardening

`PayloadValidatingInterceptor` inspects the payload only after the SOAP message has been constructed. It does not replace hardening `SOAP MessageFactory`/parsers against DTD/XXE or enforcing request size limits. Parser and transport controls belong to a separate layer.

## 8. Testing through Spring-WS instead of calling Validator alone

A JAXP unit test proves the schema and fixtures, not that the interceptor is properly wired into the Spring-WS server. You need endpoint integration tests.

### 8.1. MockWebServiceClient

~~~java
@SpringBootTest
class SubmitOrderEndpointValidationTest {
    @Autowired
    ApplicationContext applicationContext;

    @Autowired
    OrderServiceSpy orderService;

    @Test
    void acceptsXsdValidRequest() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        Source request = new StringSource("""
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1001</ord:orderId>
              <ord:quantity>2</ord:quantity>
            </ord:SubmitOrderRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(noFault());

        assertEquals(1, orderService.submitCalls());
    }

    @Test
    void rejectsXsdInvalidRequestBeforeBusiness() {
        MockWebServiceClient client =
                MockWebServiceClient.createClient(applicationContext);

        Source request = new StringSource("""
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:quantity>many</ord:quantity>
            </ord:SubmitOrderRequest>
            """);

        client.sendRequest(withPayload(request))
              .andExpect(soapFault());

        assertEquals(0, orderService.submitCalls());
    }
}
~~~

Imports require Spring Test/JUnit and the matching static imports for `MockWebServiceClient`, `RequestCreators.withPayload`, `ResponseMatchers.noFault`, and your version's SOAP Fault matcher. Fault matcher names/helpers may vary across Spring-WS releases. If your version lacks a `soapFault` helper, write a `ResponseMatcher` checking `SoapMessage.getSoapBody().hasFault()`, or assert the actual exception/result behavior.

`OrderServiceSpy` is a project test helper, not a Spring-WS class. You can substitute a spy or mock fitting your application context. What must be proved: valid requests invoke business logic exactly once; invalid requests never invoke business logic.

### 8.2. Avoiding false-positive passes

A negative fixture should alter only one schema violation. Never use a non-existent `orderId` to test invalid XSD, because that payload may be schema-valid and get rejected by the business service instead. Business-invalid tests must use XSD-valid payloads.

### 8.3. Response validation

To test `setValidateResponse(true)`, create a test endpoint returning a schema-invalid response—such as missing a required response element or using a wrong type. Assert the response is not sent as a valid success. Verify actual Fault mapping/behavior on your Spring-WS version; do not only validate DTOs before marshalling, because errors can arise in the marshalled XML output.

## 9. HTTP end-to-end tests on a real servlet

`MockWebServiceClient` is helpful, yet it does not prove the full HTTP stack: servlet mapping, `SOAP MessageFactory`, content types, transport, parsers, filter chains, and TLS. For critical services, run tests against a real HTTP(S) server or a Spring Boot random-port test.

Verify:
1. Valid SOAP reaches the right endpoint at the published URL.
2. XSD-invalid payloads are rejected before side effects.
3. `Content-Type` and SOAP version are accurate.
4. `SOAPAction`/QName/namespace route properly.
5. Responses/Faults conform to the wire contract.
6. Security interceptors still execute.
7. The parser never fetches external resources, and body/MTOM quotas are enforced.
8. Error responses do not echo raw XML or PII.

| Input | Expected rejection layer | Assertion |
|---|---|---|
| Malformed XML | XML parser | No business call |
| Wrong SOAP Envelope version | `MessageFactory`/protocol | No business call |
| Wrong Body QName | Endpoint mapping/validation | Wrong operation never called |
| Missing required field | XSD validation | No side effects |
| XSD-valid, business-invalid | Business validator | Business Fault |
| Valid schema/authorization | Endpoint/business | Success |
| Oversized payload | Proxy/container limits | Rejected before endpoint |
| Invalid WS-Security | Security layer | Endpoint business logic skipped |

## 10. Assertions proving proper rejection

Do not check only for HTTP 500 or any SOAP Fault. Assert the failure reason at the right layer and verify the endpoint produced no side effects.

### 10.1. Business invocation counter

- XSD-valid payload: service method invoked exactly once.
- XSD-invalid payload: service method never invoked.
- XSD-valid but business-invalid payload: business validator rejects, nothing committed as success.
- Parser/protocol error: zero business invocations.

### 10.2. Contract-compliant responses

Depending on SOAP version, Spring-WS exception resolvers, and transport, validation rejections can surface as a SOAP Fault, an HTTP error, or a transport error. Test against the published behavior, avoiding hardcoded statuses where profiles permit variance. However, always assert no false success is returned, no stack traces or raw payloads leak, Fault details match the contract if present, correlation IDs remain usable, and no side effects occurred.

### 10.3. Separating technical and business outcomes

| Test category | Technical assertion | Business assertion |
|---|---|---|
| XSD-valid | Validator passes | Operation allowed to execute |
| XSD-invalid | Validator rejects | No side effects |
| Business-invalid | Validator passes | Business rule denies |
| Security-invalid | Schema may pass | Security denies before protected method |
| Protocol-invalid | Parser/message factory rejects | Not dispatched |

## 11. Negative test catalog

### 11.1. Simple types

Test alphabetic characters in integers, decimal fractions where integers are required, `min`/`maxInclusive`/`Exclusive`, decimal `totalDigits`/`fractionDigits`, date/time lexical forms, boolean values, empty strings/lengths/patterns, out-of-enum values, and `union`/`list` types.

### 11.2. Complex types

Test missing required elements, unknown elements, wrong sequence order, multiple branches in `xs:choice`, missing required attributes, unknown attributes, wrong type derivation, and disallowed substitution groups or `xsi:type`.

### 11.3. Occurrence and nil

Test occurrence counts of zero, min, max, and max+1; optional absent; required absent; valid nil and prohibited nil; empty elements; and `default`/`fixed` semantics across both XML and Java mappings.

### 11.4. Namespaces and schema graph

Test wrong namespace even with matching local name, unnamespaced child elements, wrong attribute qualification, missing imports/includes or wrong base URIs, and misrouted schema versions. Different prefixes with the same namespace URI must be accepted.

## 12. Boundary testing and property-based tests

For `maxLength=30`: length 0 is invalid if `minLength=1`; lengths 1 and 30 are valid; length 31 is invalid.

For `maxOccurs=3`: zero occurrences are valid if `minOccurs=0`; one and three are valid; four are invalid.

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "A", "ORD-1", "ABC123"
})
void acceptsOrderIdMatchingPattern(String orderId) {
    assertValid(buildSubmitOrderXml(orderId, "1"));
}

@ParameterizedTest
@ValueSource(strings = {
    "", "lowercase", "bad code", "bad_code!"
})
void rejectsOrderIdOutsidePattern(String orderId) {
    assertInvalid(buildSubmitOrderXml(orderId, "1"));
}
~~~

Helpers must wire to the real schema. Avoid raw string concatenation into XML builders; use an XML builder or escape values so tests do not accidentally produce malformed XML instead of an XSD violation.

Property-based testing requires reproducible seeds, bounded payload size/depth, pinned schema/provider versions, clear separation between parser failures and validation failures, and shrinking to produce minimal counterexamples. Run resource-exhaustion tests in an isolated sandbox, never sending huge payloads on shared CI.

## 13. Schema imports and XML security during validation

XSD validation may load imported schemas or external resources. For internal schema sets:
- Package trusted dependencies alongside the artifact.
- Use an allowlisted catalog/resolver where needed.
- Restrict `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA`.
- Never trust caller-supplied `xsi:schemaLocation` to override server schemas.
- Fail startup if a required schema fails to compile or resolve.
- Test offline to guarantee all assets are self-contained.
- Test `DOCTYPE`/external entities through a real HTTP endpoint.

`PayloadValidatingInterceptor` does not replace hardening `SOAP MessageFactory`/parsers. When a SOAP Envelope is parsed before the validator runs, XML security must be configured on the parser/message factory itself.

## 14. Response validation and server contract

The server must return XSD-compliant responses, not merely reject bad requests.

~~~xml
<xs:element name="SubmitOrderResponse">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="orderId" type="xs:string"/>
      <xs:element name="accepted" type="xs:boolean"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
~~~

If the server omits `accepted` or outputs an invalid boolean lexical value after transformation, response validation must catch it before the message is sent.

Test valid responses, missing fields, wrong namespaces/order, enum/cardinality boundaries, and modeled business Faults if defined in the WSDL. Validate the marshalled XML through the Spring-WS pipeline, not just Java DTOs.

## 15. XSD validation does not replace other controls

| Check | Handled by XSD? | Example |
|---|---|---|
| Required element | Yes | `orderId` must be present |
| XML ordering | Yes, if `sequence` | `orderId` before `quantity` |
| Datatypes/facets | Yes | `positiveInteger`, `pattern` |
| Cardinality | Yes | At most three `tags` |
| Nillability | Yes | `note` may be `nil` |
| Authentication | No | mTLS / `UsernameToken` |
| Signature integrity | No | WSS4J |
| Tenant authorization | No | Order belongs to partner |
| Inventory | No | Sufficient stock |
| Idempotency | No | Prevent duplicate orders |
| Database state | No | `orderId` already exists |

An XSD-valid payload does not grant authorization to invoke the operation. Conversely, business validation does not replace XSD validation because it does not enforce full XML structure, namespaces, and cardinality.

## 16. Case study: endpoint accepts payload missing a required field

### 16.1. Symptom

The `SubmitOrder` endpoint publishes an XSD requiring `orderId` and `quantity`. A client sends only `quantity`, yet the server still receives a Java DTO and persists an order with an empty/null ID. The team assumed that generating JAXB classes from XSD automatically enforces schema validation.

### 16.2. Possible causes

1. `PayloadValidatingInterceptor` was not registered in the interceptor chain.
2. One bean was configured with the schema, while the chain registered a different instance.
3. `validateRequest` was not enabled.
4. Another endpoint mapping or servlet lacked the interceptor.
5. `Jaxb2Marshaller` unmarshalling had no schema validation attached.
6. The schema resource did not match the version published in the WSDL.
7. Imports/includes failed to resolve.
8. Tests only called the endpoint method directly, bypassing the server chain.
9. Business code defaulted an empty `orderId`, hiding the mapping bug.

### 16.3. Evidence-based resolution

~~~mermaid
flowchart TD
    A["Payload missing orderId"] --> B["Capture SOAP Body"]
    B --> C["Check schema version/checksum"]
    C --> D["Check XSD resource/imports"]
    D --> E{"Did validator actually run?"}
    E -->|No| F["Wire the right bean into chain"]
    E -->|Yes| G["Check request validation and mapping"]
    F --> H["Resend the same payload"]
    G --> H
    H --> I{"Was business method called?"}
    I -->|Yes| J["Find bypass, fail test"]
    I -->|No| K["Assert rejection and no side effect"]
~~~

Do not patch the business method to silently discard requests missing an ID; fix the validation boundary and add a regression test.

### 16.4. Evidence to close the bug

- Valid payloads continue to succeed.
- Payloads missing `orderId` are rejected through the real HTTP endpoint.
- Business invocation counter equals zero.
- Schema version and interceptor wiring are verified.
- Fault contains no raw input or stack trace.
- Regression tests run in CI pinned to the schema version and checksum.

## 17. Self-study exercises with answers

**Exercise 1 — Well-formed XML:** `quantity` contains `many`, yet tags close properly. Does the parser prove the payload is valid?

**Answer:** No. The XML is well-formed, but XSD `positiveInteger` validation rejects it.

**Exercise 2 — JAXB constructs object:** A request missing `orderId` still unmarshals. Does that mean the XSD is wrong?

**Answer:** Not necessarily. Unmarshalling does not enable schema validation by default; check the interceptor and schema version.

**Exercise 3 — Swapped sequence:** DOM parsing succeeds, yet `quantity` appears before `orderId`. Is it XSD-valid?

**Answer:** No, if `xs:sequence` requires `orderId` before `quantity`.

**Exercise 4 — Optional field:** `note` has `minOccurs="0"` and is omitted. Expected outcome?

**Answer:** Accept if all other constraints pass; the mapper handles absence per contract.

**Exercise 5 — Nil vs absent:** `note` is optional/nillable. Does `xsi:nil` differ from absence?

**Answer:** Yes. `nil` means the element is present with a nil value; absent means the element does not appear.

**Exercise 6 — `maxOccurs`:** Schema sets `maxOccurs="3"`, and the request sends four `tags`?

**Answer:** Rejected at XSD validation without invoking business logic.

**Exercise 7 — Namespace:** Right local name but v2 namespace sent to a v1 endpoint?

**Answer:** Different QName; mapping/validation rejects it.

**Exercise 8 — XSD-valid, business-invalid:** Out of stock, yet `quantity` matches the schema?

**Answer:** Rejected by business validation, not an XSD error.

**Exercise 9 — JAXP test:** Does a passing `Validator` unit test prove the Spring-WS interceptor runs?

**Answer:** No. You need an endpoint integration test.

**Exercise 10 — HTTP 500:** Is returning HTTP 500 on an invalid payload enough?

**Answer:** No. Assert rejection, Fault contract, and no side effects; HTTP status depends on SOAP binding and transport.

**Exercise 11 — Response validation:** Request is valid, yet the response omits a required field?

**Answer:** Enable response validation and test the marshalled XML through Spring-WS.

**Exercise 12 — External schema:** Imports fail offline—should you enable unrestricted external access?

**Answer:** No. Package schemas locally or use an allowlisted resolver/catalog.

## 18. Checklist for XSD payload testing on a SOAP server

### Schema and fixtures
- [ ] Pin the endpoint's exact XSD/WSDL version.
- [ ] Verify global elements, `targetNamespace`, and `elementFormDefault`.
- [ ] Include minimal and full positive fixtures.
- [ ] Include optional-absent, nil, and empty fixtures where allowed.
- [ ] Include dedicated negative fixtures for missing required fields, order, datatypes, ranges, patterns, and lengths.
- [ ] Test `min`/`maxOccurs` boundaries and unexpected extra elements.
- [ ] Test namespace mismatches and prefix-equivalent QNames.
- [ ] Test enums, attributes, `choice`, nested types, and imports/includes.

### Server configuration
- [ ] `PayloadValidatingInterceptor` uses the right schema.
- [ ] Request validation is enabled.
- [ ] Response validation is enabled when required by contract.
- [ ] The configured interceptor bean is actually registered in the endpoint chain.
- [ ] Every servlet, mapping, and version is covered with no bypasses.
- [ ] `Validator`/provider instances are not improperly shared across concurrent requests.
- [ ] Schema imports/includes resolve from packaged artifacts and safe resolvers.
- [ ] SOAP `MessageFactory`/parser hardening is tested separately.

### Assertions
- [ ] Valid requests reach the endpoint and business method the expected number of times.
- [ ] XSD-invalid requests are rejected before any business side effects.
- [ ] Business-invalid yet XSD-valid requests are classified separately.
- [ ] Malformed XML and invalid SOAP Envelopes are classified separately.
- [ ] Response XML is validated against the contract.
- [ ] SOAP Faults/details leak no raw XML, stack traces, or secrets.
- [ ] Tests assert rejection and zero DB/event/payment side effects.

### CI and operations
- [ ] Both JAXP schema tests and Spring-WS integration tests exist.
- [ ] HTTP end-to-end tests cover servlets, message factories, and transport.
- [ ] Fixtures and results are tracked with schema versions/checksums.
- [ ] Re-run tests when upgrading JDK, Spring-WS, JAXB, or XML providers.
- [ ] Never put production secrets or certificates in fixtures.
- [ ] Maintain dedicated tests for body size/depth/attachment limits and XXE.
- [ ] Never run large resource-exhaustion payloads against shared CI/prod.
- [ ] Track rejections by reason code rather than logging full payloads.

**Key takeaway:** XSD payload testing must prove both sides: valid data is accepted and invalid data is rejected at the right layer. With Spring Web Services, validate requests and responses against the exact schema version, test namespaces, sequences, datatypes, facets, occurrences, and nil semantics, and route payloads through the real interceptor chain and HTTP endpoint. Most importantly, assert that XSD-invalid requests cannot invoke business methods or trigger side effects, while keeping separate tests for parsers/SOAP protocol, WS-Security, and business rules.
