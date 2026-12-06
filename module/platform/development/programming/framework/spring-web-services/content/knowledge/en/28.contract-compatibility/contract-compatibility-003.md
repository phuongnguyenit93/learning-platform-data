# Changing Types, Order, Occurrences, and Required Fields

> **Chapter:** Contract Compatibility  
> **Module:** SPRING_WEB_SERVICES — developing contract-first SOAP services with Spring Web Services, XSD/WSDL design, JAXB mapping, endpoints and SOAP clients; handling SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing for enterprise integrations.

## 1. Why Small XSD Changes Can Break Integrations

In contract-first SOAP, XSD is part of the public interface. Clients and servers can be developed, compiled, and released independently. One side may continue running with the old model while the other begins emitting XML under a new schema. Seemingly simple changes—such as changing a data type, reordering an element, allowing multiple occurrences, or making a field required—can cause failures in parsers, XSD validators, JAXB, or business logic.

Example initial contract:

~~~xml
<xs:complexType name="SubmitOrderRequest">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="quantity" type="xs:int"/>
    <xs:element name="note" type="xs:string" minOccurs="0"/>
  </xs:sequence>
</xs:complexType>
~~~

A later version changes `quantity` to `xs:long`, moves `note` before `orderId`, adds a required `currency`, and allows `quantity` to repeat. Clients that generated JAXB classes from the old XSD may fail to marshal/unmarshal the new message. Even if the XML parser accepts it, business code might read only a single `quantity` while the producer sends multiple values.

Evaluation must be based on producer–consumer pairs and message direction:

- Request: the client is the producer; the SOAP server is the consumer.
- Response: the SOAP server is the producer; the client is the consumer.
- Faults are also contract messages.
- During rollout, old clients, new clients, old servers, and new servers can coexist simultaneously.

After this lesson, you will be able to predict the impact of XSD changes, distinguish backward/forward compatibility, understand JAXB and Spring-WS validation, plan versioning, and write tests proving compatibility across producer/consumer generations.

**Principle:** A compiling new XSD or building new Java code does not prove SOAP wire compatibility. You must verify whether actual XML produced by old/new producers is accepted and interpreted accurately by old/new consumers.

## 2. Four Change Axes and the Compatibility Model

| Axis | Typical change | Impact |
|---|---|---|
| Data type | `xs:string` to `xs:int`, `xs:int` to `xs:long`, facet changes | Value space, lexical form, JAXB Java type |
| Ordering | Moving elements in `xs:sequence` | XML wire order and validation |
| Occurrences | `minOccurs`, `maxOccurs`, `unbounded` | Absent, scalar vs. collection |
| Requiredness | Optional to required, adding a required field | Old producers may omit the field |

You must also consider `nillable`, `default`, `fixed`, `enumeration`, `pattern`, min/max facets, namespaces, element names, `choice`, substitution groups, and SOAP actions.

- **Backward compatibility:** a new consumer reads messages sent by an old producer.
- **Forward compatibility:** an old consumer reads messages sent by a new producer.
- **Wire compatibility:** XML on the wire still conforms to the grammar and semantics expected by both sides.

The terms backward/forward are sometimes defined differently across products. Always record the explicit version pair, e.g., `client-v1 → server-v2`, instead of merely saying "compatible".

## 3. Producer and Consumer Matrix

| Producer | Consumer | Question |
|---|---|---|
| Client v1 | Server v2 | Does the new server read old requests? |
| Client v2 | Server v1 | Does the old server read new requests? |
| Server v1 | Client v2 | Does the new client read old responses? |
| Server v2 | Client v1 | Does the old client read new responses? |

A change can be backward-compatible with a new server yet not forward-compatible with an old server. Before rollout, establish which version upgrades first and the coexistence window.

## 4. Changing Simple Types

### 4.1. `xs:string` to `xs:int`

~~~xml
<!-- Old contract -->
<xs:element name="quantity" type="xs:string"/>
<!-- New contract -->
<xs:element name="quantity" type="xs:int"/>
~~~

An old producer might send `0012` or a string like `12 boxes`. The new schema accepts only valid `xs:int` lexical values. The JAXB field may change from `String` to `int`/`Integer`. This is usually a breaking change if the field previously held codes, formatting, or free-form text.

### 4.2. `xs:int` to `xs:long`

~~~xml
<xs:element name="quantity" type="xs:long"/>
~~~

`xs:long` has a wider value range than `xs:int`. A new consumer can generally read old values within `int` range, but a new producer sending values exceeding the old range can cause old clients to fail or overflow. This is a conditional widening, not unconditional bidirectional compatibility.

### 4.3. `xs:decimal` to `xs:double`

For monetary amounts, `xs:decimal` is commonly mapped by JAXB to `BigDecimal`; `xs:double` maps to floating point. Binary floating point cannot represent every decimal fraction accurately. Changing types can introduce rounding errors and break comparisons or reconciliation even when XML validates.

~~~java
BigDecimal exact = new BigDecimal("19.90");
double approximate = 19.90d;
~~~

Never switch `decimal` to `double` for money without explicit precision and business-semantic design.

### 4.4. Facets Alter the Value Space

~~~xml
<xs:simpleType name="OrderCode">
  <xs:restriction base="xs:string">
    <xs:minLength value="1"/>
    <xs:maxLength value="20"/>
    <xs:pattern value="[A-Z0-9-]+"/>
  </xs:restriction>
</xs:simpleType>
~~~

The Java field may remain `String`, yet lowercase values, empty strings, or strings longer than 20 characters that were previously valid are now rejected. Compatibility reviews must compare value spaces, not just Java types.

### 4.5. Classifying Type Changes

| Change | Risk | Assessment |
|---|---|---|
| `xs:int` → `xs:long` | Old consumers cannot hold large values | Conditional widening |
| `xs:long` → `xs:int` | Large values are rejected | Breaking |
| `xs:string` → `xs:int` | Old lexical values become invalid | Breaking |
| `xs:decimal` → `xs:double` | Precision and Java type change | Semantic breaking |
| Increase `maxLength` | Old consumers may enforce length limits | Forward risk |
| Decrease `maxLength` | Existing valid payloads get rejected | Breaking |
| Add enum value | Old consumers may not recognize it | Forward risk |
| Remove enum value | Old producers still emit old values | Breaking |

## 5. Element Order in `xs:sequence`

### 5.1. Sequence Enforces Order

~~~xml
<xs:complexType name="Address">
  <xs:sequence>
    <xs:element name="street" type="xs:string"/>
    <xs:element name="city" type="xs:string"/>
    <xs:element name="postalCode" type="xs:string"/>
  </xs:sequence>
</xs:complexType>
~~~

XML must follow the order `street`, `city`, `postalCode`. XML placing `city` before `street` can be well-formed yet invalid against the schema. A parser building a DOM successfully does not mean XSD validation succeeds.

### 5.2. Reordering Is a Wire-Format Change

JAXB marshallers typically emit elements in the order defined by mappings/annotations/models. Changing a sequence can change the XML order emitted on the wire; old clients sending the old order may be rejected by the new server, and vice versa.

Treat reordering existing elements in a sequence as a breaking change unless the contract and all consumers are proven order-independent. Do not rely on permissive parsers.

### 5.3. Inserting an Element in the Middle of a Sequence

~~~xml
<xs:sequence>
  <xs:element name="orderId" type="xs:string"/>
  <xs:element name="currency" type="xs:string" minOccurs="0"/>
  <xs:element name="amount" type="xs:decimal"/>
</xs:sequence>
~~~

A new consumer can read old requests because `currency` is optional. However, an old consumer with strict validation may reject `currency` because the old schema does not know it. Appending an optional element at the end of a sequence can reduce impact for non-validating parsers, though strict consumers are still not guaranteed to accept it.

### 5.4. `xs:all` and `xs:choice`

`xs:all` allows flexible ordering subject to XSD/provider constraints; `xs:choice` picks one branch instead of all. Do not replace `sequence` with `all`/`choice` between versions without checking XSD version, JAXB binding, and semantics. Changing compositors can alter the generated model or render the schema invalid.

## 6. `minOccurs` and Required Fields

### 6.1. Required to Optional

~~~xml
<!-- Required by default minOccurs=1 -->
<xs:element name="note" type="xs:string"/>
<!-- Optional -->
<xs:element name="note" type="xs:string" minOccurs="0"/>
~~~

The new schema allows omitting `note`; new consumers can usually still read old messages containing `note`. However, a new producer may omit `note` while an old consumer still requires it. Making a field optional is therefore not automatically bidirectionally compatible.

### 6.2. Optional to Required

~~~xml
<!-- Old -->
<xs:element name="currency" type="xs:string" minOccurs="0"/>
<!-- New -->
<xs:element name="currency" type="xs:string"/>
~~~

Old clients omitting `currency` will be rejected by strict validation on the new server before business logic runs. This is typically a breaking change. Never assume JAXB will auto-populate missing fields.

### 6.3. Defaults Are Not a Blanket Solution

Defaults in XSD, schema validation/PSVI, and JAXB bindings have processing-dependent semantics. Normalize defaults explicitly in application mapping when business rules allow. Never guess currency, timezone, or units of measure when a field is absent.

## 7. `maxOccurs` and Scalar vs. Collection

### 7.1. Single Element to Multiple Elements

~~~xml
<!-- Old -->
<xs:element name="tag" type="xs:string"
            minOccurs="0" maxOccurs="1"/>
<!-- New -->
<xs:element name="tag" type="xs:string"
            minOccurs="0" maxOccurs="unbounded"/>
~~~

JAXB may change the field from `String` to `List<String>`. A new consumer can read old payloads with zero or one item; an old consumer cannot necessarily read new payloads with multiple items. Old business code might keep only the first/last item or overwrite values.

### 7.2. Multiple Elements to Single Element

Tightening `unbounded` to `1` causes old producers sending multiple values to be rejected; if a consumer does not validate and reads only one item, data is silently lost. Evaluate both validation and business behavior.

| Change | Old producer → new consumer | New producer → old consumer |
|---|---|---|
| `maxOccurs` 1 → `unbounded` | Usually reads 0/1 | May fail when sending >1 |
| `unbounded` → 1 | May fail on multi-item payloads | New producer sending 1 usually works |
| `minOccurs` 1 → 0 | New consumer can accept | Old consumer may fail when field absent |
| `minOccurs` 0 → 1 | New consumer may reject old producer | New field may be unknown to old consumer |

Actual outcomes also depend on strict validation, JAXB unknown-element policies, and business semantics.

## 8. Absent, Empty, Nil, Default, and Fixed

These states are not synonymous.

Absent: element does not appear. Empty: element is present with empty content. Nil: element is present with `xsi:nil="true"`. For `xs:string`, empty may be valid; other types may disallow it.

~~~xml
<!-- Empty -->
<note/>
<!-- Nil -->
<note xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:nil="true"/>
~~~

| Declaration | Absent | `xsi:nil=true` | Empty |
|---|---|---|---|
| Required, `nillable=false` | Reject | Reject | Type-dependent |
| Optional, `nillable=false` | Accept | Reject | Type-dependent |
| Required, `nillable=true` | Reject | Accept | Type-dependent |
| Optional, `nillable=true` | Accept | Accept | Type-dependent |

`minOccurs` controls presence; `nillable` controls nil values on present elements. `default`/`fixed` also carry specific semantics; test on the real JAXB/XSD provider rather than guessing.

## 9. Enumerations and Facets

Adding `ON_HOLD` to `OrderStatus` can cause an old client whose generated Java enum only knows `NEW`/`PAID`/`CANCELLED` to fail during unmarshalling or produce undefined behavior depending on bindings. This is a forward compatibility risk. Removing an old enum value can cause old producers to be rejected.

Similarly, reducing `maxLength` or raising `minInclusive` narrows the value space; relaxing patterns/enumerations lets new producers send values old consumers do not understand. Test unknown enums and boundary values, not just currently common values.

## 10. Impact on JAXB-Generated Classes and OXM

XSD can produce Java types such as `String`, `Integer`, `Long`, `BigDecimal`, `XMLGregorianCalendar`, collections, enums, or `JAXBElement<T>`. Required/optional, `nillable`, occurrences, and binding customizations affect annotations, getters/setters, `propOrder`, and null semantics.

Scalar example:

~~~java
protected String phone;
public String getPhone() { return phone; }
public void setPhone(String value) { this.phone = value; }
~~~

After changing `maxOccurs` to `unbounded`:

~~~java
protected List<String> phone;
public List<String> getPhone() {
    if (phone == null) {
        phone = new ArrayList<>();
    }
    return this.phone;
}
~~~

The generated API changed. Downstream Java modules can suffer source/binary compatibility breaks. Never hand-edit generated source; use binding customizations or separate mappers/domain DTOs.

### 10.1. `propOrder` and Marshalling

JAXB generated models may use `@XmlType(propOrder=...)`. Changing a sequence can change the marshalled XML order. Do not manually edit annotations to force a request past a different schema; keep schema and model on the same version.

### 10.2. JAXB Does Not Enforce XSD Validation on Its Own

An `Unmarshaller` can read well-formed XML into objects without validating the full schema. Configure validation explicitly using schemas or Spring-WS `PayloadValidatingInterceptor`. XSD validation also does not replace authentication, WS-Security, or authorization.

### 10.3. Illustrative `Jaxb2Marshaller`

~~~java
@Bean
Jaxb2Marshaller orderMarshaller() {
    Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
    marshaller.setContextPath("com.example.orders.schema");
    marshaller.setSchemas(
            new ClassPathResource("xsd/orders/orders.xsd"));
    marshaller.setValidationEventHandler(event -> false);
    return marshaller;
}
~~~

Verify your Spring OXM version, schema imports, and XML parser security settings. Never swallow validation errors just to fake compatibility.

## 11. Wire, Source, Binary, and Semantic Compatibility

| Type | Example |
|---|---|
| Wire | Changing sequence, namespace, type, or adding a required element |
| Source | Getter changes from `String` to `List<String>` |
| Binary | Generated method descriptor changes |
| Semantic | `decimal` to `double`; new enum misinterpreted |
| Operational | Larger payloads, more occurrences, changed action/endpoint |
| Validation | Client and server using different XSD versions |

A successful Maven build does not prove wire compatibility. If generated models are published artifacts used by downstream modules, run API diff/compilation checks for supported consumers.

## 12. Safer Evolution: Optional, Normalize, and Deprecate

### 12.1. Add an Optional Element

~~~xml
<xs:sequence>
  <xs:element name="orderId" type="xs:string"/>
  <xs:element name="amount" type="xs:decimal"/>
  <xs:element name="deliveryNote" type="xs:string"
              minOccurs="0"/>
</xs:sequence>
~~~

This is generally a lower-risk extension for new consumers, though strict old consumers may still reject unknown elements. A new producer should emit the field only when it knows the consumer supports that version/capability.

### 12.2. Transition a Field to Required in Phases

1. Release a transitional schema keeping the field optional.
2. Have the server accept absence and normalize defaults only when semantics are unambiguous.
3. Collect telemetry per authenticated client.
4. Upgrade producers and confirm no requests still omit the field.
5. Release a new strict contract version with a migration window.
6. Retire old clients per notice and policy.

Never guess currency or units if omitting the field could alter business results.

### 12.3. Deprecation and Precedence

Announce deprecations, keep reading old fields during the transition window, define precedence if both old and new fields appear, and record telemetry by authenticated identity. Remove old fields only after usage meets criteria and consumer owners confirm.

### 12.4. Version Namespace / Endpoint

~~~text
/v1/orders  → WSDL/XSD v1
/v2/orders  → WSDL/XSD v2

urn:example:orders:v1
urn:example:orders:v2
~~~

Choose URL versioning, namespace versioning, or endpoint versioning according to governance and routing. Never mutate the schema at an existing contract URL/WSDL unexpectedly.

## 13. Spring-WS Endpoint Mapping and Contract Versions

~~~java
@Endpoint
public class OrdersEndpoint {
    private static final String NS = "urn:example:orders:v1";

    @PayloadRoot(namespace = NS,
                 localPart = "SubmitOrderRequest")
    @ResponsePayload
    public SubmitOrderResponse submit(
            @RequestPayload SubmitOrderRequest request) {
        return service.submit(request);
    }
}
~~~

A QName combines a namespace URI and a local part. Namespace v2 yields a different QName. You can add a v2 endpoint/adapter and map JAXB v2 DTOs to internal commands, keeping the business domain independent of schema-generated classes.

~~~text
SOAP v1 XML → JAXB v1 DTO → V1 mapper ─┐
                                       ├→ Internal command/domain
SOAP v2 XML → JAXB v2 DTO → V2 mapper ─┘
~~~

Configure `PayloadValidatingInterceptor` with the schema for the corresponding version. Verify requests, responses, and Faults against the right contract. `SOAPAction` and WS-Addressing `Action` are also binding metadata and must not be overlooked when schemas change.

## 14. Compatibility Test Matrix

Maintain v1/v2 client fixtures covering valid payloads, absent/nil/empty cases, numeric boundaries, enum values, repeated occurrences, ordering, and responses/Faults. Run producer/consumer pairs across the rollout window:

| Producer | Consumer | Goal |
|---|---|---|
| Client v1 | Server v1 | Baseline |
| Client v1 | Server v2 | Backward request |
| Client v2 | Server v1 | Forward request |
| Server v1 | Client v2 | New client reads old response |
| Server v2 | Client v1 | Old client reads new response |
| Client/server v2 | Endpoint v2 | New contract |
| Invalid payload | Protected endpoint | Reject, no side effects |

### 14.1. Sample JUnit Schema Validation Test

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import org.junit.jupiter.api.Test;

class ContractSchemaTest {

    private Schema loadSchema(String resource) throws Exception {
        var factory = SchemaFactory.newInstance(
                XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        try (var input = getClass().getResourceAsStream(resource)) {
            assertNotNull(input);
            return factory.newSchema(new StreamSource(input));
        }
    }

    @Test
    void validatesFixtureAgainstItsOwnContractVersion()
            throws Exception {
        Schema v1 = loadSchema("/xsd/v1/orders.xsd");
        String requestV1 = """
            <ord:SubmitOrderRequest
                xmlns:ord="urn:example:orders:v1">
              <ord:orderId>ORD-1</ord:orderId>
              <ord:amount>10.00</ord:amount>
            </ord:SubmitOrderRequest>
            """;

        var validator = v1.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        assertDoesNotThrow(() ->
                validator.validate(
                    new StreamSource(new StringReader(requestV1))));
    }
}
~~~

Fixtures must match their QName, namespace, and version. Do not validate a v1 payload against a v2 schema just because the two files look similar. For nested imports, configure an allowlist resolver and test offline.

### 14.2. JAXB Round-Trip

~~~text
XML fixture
  → Unmarshal with version-matched JAXB context
  → Assert types, collections, absent/nil semantics
  → Marshal object back to XML
  → Validate output against same-version XSD
~~~

Also assert XML ordering if required by the contract, decimal precision, unknown enum behavior, and occurrences. Object equality alone does not prove wire XML preserved all information.

### 14.3. Spring-WS HTTP Tests

Test through `MessageDispatcherServlet`/`WebServiceTemplate` or an independent SOAP client to verify QNames, namespaces, actions, SOAP version, request/response validation, v1/v2 endpoints, Faults, and WS-Security/TLS when required. `MockWebServiceClient` is helpful for endpoint-level tests; use real HTTP integration tests whenever transport, content type, TLS, or servlet configuration matter.

## 15. Schema Change Review Process

1. Identify QNames, namespaces, simple/complex types, and facets.
2. Diff the root XSD along with all imports/includes.
3. Evaluate `min`/`maxOccurs`, `sequence`/`choice`, and wire order.
4. Distinguish absent, empty, nil, default, and fixed.
5. Identify producer/consumer versions for requests, responses, and Faults.
6. Inspect JAXB Java types, API signatures, collections, enums, and `propOrder`.
7. Run the old/new payload matrix against supported schemas/runtimes.
8. Test semantics: decimal precision, enums, nil, absent, boundaries, and repeated values.
9. Plan rollout, deprecation, and namespace/endpoint versioning.
10. Document the verdict as compatible, conditional, or breaking, listing supported version pairs.

## 16. Case Study: Adding `currency` and Changing `amount`

### 16.1. Contract v1

~~~xml
<xs:complexType name="SubmitOrderRequest">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="amount" type="xs:decimal"/>
  </xs:sequence>
</xs:complexType>
~~~

Client v1 sends `orderId` and `amount`. Initial v2 proposal:

~~~xml
<xs:complexType name="SubmitOrderRequest">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="currency" type="xs:string"/>
    <xs:element name="amount" type="xs:double"/>
  </xs:sequence>
</xs:complexType>
~~~

These are two breaking changes: a required `currency` causes v1 clients omitting it to be rejected; `decimal` to `double` alters precision and the JAXB type.

### 16.2. Transitional Phase

Keep `amount` as `decimal` and make `currency` optional at the end of the sequence:

~~~xml
<xs:complexType name="SubmitOrderRequest">
  <xs:sequence>
    <xs:element name="orderId" type="xs:string"/>
    <xs:element name="amount" type="xs:decimal"/>
    <xs:element name="currency" type="xs:string"
                minOccurs="0"/>
  </xs:sequence>
</xs:complexType>
~~~

The new server uses `currency` if supplied. When absent, apply a default only if the partner/operation has an explicit business configuration; otherwise return a controlled business error. Never guess currency from locale or IP address.

Once clients migrate and telemetry confirms no requests still omit the field, release a strict v2 contract with `currency` required, keeping `decimal`, with namespace/endpoint versioning and a migration window.

### 16.3. Acceptance Criteria

| Check | Outcome |
|---|---|
| Client v1 → transitional server | Old requests keep working |
| Client v2 with `currency` | Validated and processed properly |
| Client missing `currency` on strict v2 | Rejected cleanly without guessing |
| Amount precision | No decimal precision loss |
| JAXB model | Type and optionality mappings accurate |
| Response/Fault | Respective clients read accurately |
| Version routing | Payloads never validated against the wrong schema |
| Telemetry | Identifies clients still on v1 |

## 17. Self-Practice Exercises with Answers

**Exercise 1 — `xs:int` to `xs:long`:** Old clients use Java `int`. Is the change always compatible?

**Answer:** No. Old values fit within `long`, but new producers can send values exceeding the old consumer's `int` range.

**Exercise 2 — Required to optional:** The new schema allows omitting the field. Can an old consumer read messages without that field?

**Answer:** No, if the old schema requires the field and validation is strict.

**Exercise 3 — Optional to required:** Does JAXB auto-populate missing fields?

**Answer:** Never assume so; validation can reject the message before JAXB runs.

**Exercise 4 — Reordering sequence:** Is well-formed XML with the wrong element order valid against XSD?

**Answer:** No, if `xs:sequence` defines the old order.

**Exercise 5 — Optional element mid-sequence:** Can an old consumer unaware of the new element reject it?

**Answer:** Yes, especially under strict validation. Placing it at the end of a sequence does not guarantee compatibility on its own.

**Exercise 6 — `maxOccurs` `unbounded`:** Is a getter changing from scalar to `List` just an API detail?

**Answer:** No. Wire contract, generated API, and business semantics all change.

**Exercise 7 — Optional with `nillable=false`:** Is `xsi:nil` valid?

**Answer:** No. Optional allows absent, not nil.

**Exercise 8 — Adding an enum value:** Can an old client fail upon receiving the new enum value?

**Answer:** Yes; unknown-value behavior depends on JAXB binding/runtime and must be tested.

**Exercise 9 — `decimal` to `double`:** Is this suitable for money?

**Answer:** Usually no, because binary floating point does not accurately represent all decimal fractions.

**Exercise 10 — JAXB unmarshal passes:** Does that prove all XSD facets are valid?

**Answer:** No. Schema validation must be enabled explicitly.

**Exercise 11 — Namespace changed:** An optional element is added alongside a namespace change. Do old clients understand automatically?

**Answer:** No. The QName changed, requiring version-aware mapping.

**Exercise 12 — XSD compilation passes:** Is it ready to release?

**Answer:** Not yet. You need the producer/consumer matrix, JAXB checks, validation, endpoint/action verification, and real tests.

## 18. XSD Change Review Checklist

### Types and value space
- [ ] Compare base types, ranges, and lexical representations.
- [ ] Check decimal precision and numeric boundaries.
- [ ] Compare min/max length, patterns, enumerations, and numeric facets.
- [ ] Evaluate real existing production data.
- [ ] Have a strategy for unknown enum values.
- [ ] Do not switch monetary values to floating point without thorough evaluation.

### Structure and occurrences
- [ ] Compare `sequence`, `choice`, `all`, and XML ordering.
- [ ] Identify added, removed, or moved elements.
- [ ] Compare `minOccurs`/`maxOccurs` and scalar/collection mappings.
- [ ] Check optional/required rules.
- [ ] Distinguish absent, empty, nil, default, and fixed.
- [ ] Check nested types, attributes, and imports/includes.

### JAXB and Spring-WS
- [ ] Generate models from the exact versioned schema.
- [ ] Review Java types, getters/setters, collections, enums, `JAXBElement`, and `propOrder`.
- [ ] Never hand-edit generated source.
- [ ] Validate requests/responses in the right direction.
- [ ] Ensure endpoint mappings clearly match QName/version.
- [ ] Check `SOAPAction`/WS-Addressing `Action` and SOAP version.
- [ ] Verify JAXB round-trips preserve precision and nil/absence semantics.

### Producer/consumer rollout
- [ ] Maintain a v1/v2 client/server matrix.
- [ ] Document backward/forward compatibility per direction.
- [ ] Define a version/namespace/endpoint strategy for breaking changes.
- [ ] Track deprecation, telemetry, and owners of old clients.
- [ ] Never mutate the schema at an existing contract URL unexpectedly.
- [ ] Ensure defaults have clear business semantics.

### Testing
- [ ] Validate v1/v2 fixtures against their respective schemas.
- [ ] Test old producer→new consumer and new producer→old consumer as required.
- [ ] Test sequences, boundaries, nil, absent, enums, and repeated values.
- [ ] Test responses, Faults, and actions.
- [ ] Run real HTTP SOAP tests beyond mocks when transport matters.
- [ ] Ensure failed validation triggers no business side effects.
- [ ] Keep compatibility reports and generated API diffs in CI.

**Remember:** An XSD change is safe only when producers and consumers across all supported versions still exchange the right content, types, and semantics. Changes to data types, sequence order, `minOccurs`/`maxOccurs`, `nillable`, enums, or required fields must be evaluated across wire XML, JAXB-generated Java APIs, and business behavior. With Spring Web Services, version contracts when needed, keep mappers/domain independent of generated DTOs, validate against the right schema at the right endpoint, and prove compatibility using a producer/consumer matrix and real payload fixtures.
