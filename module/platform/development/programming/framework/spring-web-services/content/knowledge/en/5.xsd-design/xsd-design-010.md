# Extension Types, Restriction Types, and Trade-offs of Schema Inheritance

> **Chapter:** XSD Design  
> **Context:** Designing contract-first SOAP services with Spring Web Services (Spring-WS), XSD/WSDL, JAXB, endpoints, SOAP clients, and enterprise compatibility requirements.

## 1. Purpose and Nature of Inheritance in XSD

XML Schema Definition (XSD) allows defining new types based on existing ones, called **type derivation**. Two core mechanisms exist:

- **`xs:extension` (extension):** keeps the base type's content and appends permitted content—for example, a base request with `requestId` and a specialized request adding `orderId`.
- **`xs:restriction` (restriction):** narrows the allowed value set or XML structure—for example, bounding a positive integer between 1 and 100, or turning an optional field into a required one.

Type inheritance in XSD is **not identical** to Java `extends`. XSD describes sets of valid XML instances; JAXB maps schemas to Java objects; Spring-WS and SOAP clients exchange real XML over a WSDL contract. A Java model that compiles cleanly does not guarantee XML satisfies the schema or that legacy clients remain compatible.

This lesson helps you read, design, and test derived types; understand element ordering, value constraints, namespaces, and XML polymorphism; and weigh reuse benefits against versioning and compatibility costs.

## 2. Classifying Simple Types and Complex Types

| Category | Content | Common Derivation |
|---|---|---|
| **Simple type** | A single text value such as string, number, date, or enum; no child elements or attributes | `xs:restriction` with facets, or `xs:list`, `xs:union` |
| **Complex type with complex content** | Child elements and attributes | `xs:complexContent` containing `xs:extension` or `xs:restriction` |
| **Complex type with simple content** | A single text value optionally accompanied by attributes | `xs:simpleContent` containing `xs:extension` or `xs:restriction` |

Do not use `xs:extension` directly on a simple type to add a child element. For example, if an amount needs a currency attribute, use a complex type with **simple content**; if it needs two child elements `amount` and `currency`, use **complex content**.

~~~mermaid
flowchart TD
    A["XSD named type"] --> B["Simple type"]
    A --> C["Complex type"]
    B --> D["Restriction: pattern, enum, min/max"]
    C --> E["Complex content extension: add structure"]
    C --> F["Complex content restriction: tighten structure"]
    B --> G["Simple content extension: value + attribute"]
~~~

Distinguish **global elements** (elements declared directly under `xs:schema` and referenceable by WSDL), **named types** (types with `name` for reuse), and **QNames** (namespace URI + local name). Types and elements can carry different names; XML prefixes are merely namespace aliases.

## 3. Extending Complex Types with xs:extension

### 3.1. XSD Example from a SOAP Request

Suppose every request requires `requestId`; an order lookup request adds `orderId`. XSD 1.0 schema:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:demo:orders:v1"
           targetNamespace="urn:demo:orders:v1"
           elementFormDefault="qualified">

  <xs:complexType name="BaseRequestType">
    <xs:sequence>
      <xs:element name="requestId" type="xs:string"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="GetOrderRequestType">
    <xs:complexContent>
      <xs:extension base="tns:BaseRequestType">
        <xs:sequence>
          <xs:element name="orderId" type="xs:string"/>
        </xs:sequence>
        <xs:attribute name="apiVersion"
                      type="xs:string" use="optional"/>
      </xs:extension>
    </xs:complexContent>
  </xs:complexType>

  <xs:element name="GetOrderRequest"
              type="tns:GetOrderRequestType"/>
</xs:schema>
~~~

Valid XML payload:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:demo:orders:v1"
                     apiVersion="1">
  <ord:requestId>REQ-001</ord:requestId>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

Explanation:

1. `GetOrderRequest` is a **global element** typed as `GetOrderRequestType`. There is no need to add `xsi:type` because the element directly declares the derived type.
2. The derived type inherits the base content and **appends** `orderId`. In `xs:sequence`, `requestId` must precede `orderId`; reversing them causes XML rejection.
3. With `elementFormDefault="qualified"`, child elements are `ord:requestId` and `ord:orderId`. Attribute `apiVersion` remains unnamespaced by default when `attributeFormDefault` is not changed.
4. Extension modifies only **type content**; it does not automatically create a new SOAP operation or alter the root element QName.

### 3.2. What Extension Can and Cannot Do

| Goal | Can Extension Do It Directly? | Why |
|---|---|---|
| Add `orderId` after `requestId` | Yes | Appends derived type structure |
| Add attribute `apiVersion` | Yes | Allowed by extension attribute rules |
| Remove required `requestId` | No | Derived type still retains base content |
| Make `requestId` optional | No | Extension cannot weaken base constraints |
| Override an inherited field's type Java-style | No | Must consider restriction or a new schema |
| Insert an element before base elements in a sequence | Not with standard extension | Extended content follows base sequence |

A base type packed with required fields becomes a burden for every derived type. Base types should stay small, carry clear business meaning, and change rarely.

### 3.3. Simple Content Extension: Value Plus Attributes

A monetary price can be a decimal number paired with a currency code attribute:

~~~xml
<xs:complexType name="PriceType">
  <xs:simpleContent>
    <xs:extension base="xs:decimal">
      <xs:attribute name="currency" type="xs:string"
                    use="required"/>
    </xs:extension>
  </xs:simpleContent>
</xs:complexType>

<xs:element name="price" type="tns:PriceType"/>
~~~

Instance:

~~~xml
<ord:price xmlns:ord="urn:demo:orders:v1"
           currency="VND">250000</ord:price>
~~~

Here text `250000` sits directly inside `price`, **unlike** a structure with a child `<amount>`. If the contract requires child elements, define complex content separately.

## 4. Restricting Simple Types with xs:restriction

Restriction makes the accepted value set **stricter**. For example, an order ID 4–24 characters long using only uppercase Latin letters, digits, or hyphens:

~~~xml
<xs:simpleType name="OrderIdType">
  <xs:restriction base="xs:string">
    <xs:minLength value="4"/>
    <xs:maxLength value="24"/>
    <xs:pattern value="[A-Z0-9-]+"/>
  </xs:restriction>
</xs:simpleType>
~~~

| Value | Valid? | Reason |
|---|---|---|
| `ORD-1001` | Yes | Meets length and character set |
| `A12` | No | Too short |
| `ord-1001` | No | Contains lowercase letters |
| `ORD 1001` | No | Contains whitespace |

XSD regex has its own syntax and matching rules, not identical to Java regex. Test against the target XML Schema validator version.

Restricting status values:

~~~xml
<xs:simpleType name="OrderStatusType">
  <xs:restriction base="xs:string">
    <xs:enumeration value="NEW"/>
    <xs:enumeration value="PROCESSING"/>
    <xs:enumeration value="DONE"/>
  </xs:restriction>
</xs:simpleType>
~~~

Restricting positive integers:

~~~xml
<xs:simpleType name="PageSizeType">
  <xs:restriction base="xs:positiveInteger">
    <xs:maxInclusive value="100"/>
  </xs:restriction>
</xs:simpleType>
~~~

`PageSizeType` accepts only 1–100. **You cannot add a new enum value via restriction** if it was not already valid in the base enum: restriction narrows, never widens, the value domain.

An important note with JAXB: Java setters can accept a pattern-violating string or `200` even though the schema caps at `100`. **Successful marshaling/unmarshaling does not prove XML passed schema validation.**

## 5. Restricting Complex Types with xs:restriction

With complex content, restriction creates a stricter XML variant that must obey **XSD structural derivation rules**, which is more involved than adding facets to a simple type.

### 5.1. Example: Turning an Optional Field Required with Bounded Numbers

XSD 1.0 schema:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:demo:search:v1"
           targetNamespace="urn:demo:search:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="PageSizeType">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="100"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="SearchCriteriaType">
    <xs:sequence>
      <xs:element name="query" type="xs:string"/>
      <xs:element name="pageSize"
                  type="xs:positiveInteger"
                  minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>

  <xs:complexType name="StrictSearchCriteriaType">
    <xs:complexContent>
      <xs:restriction base="tns:SearchCriteriaType">
        <xs:sequence>
          <xs:element name="query" type="xs:string"/>
          <xs:element name="pageSize"
                      type="tns:PageSizeType"
                      minOccurs="1"/>
        </xs:sequence>
      </xs:restriction>
    </xs:complexContent>
  </xs:complexType>

  <xs:element name="SearchOrdersRequest"
              type="tns:StrictSearchCriteriaType"/>
</xs:schema>
~~~

Valid XML:

~~~xml
<s:SearchOrdersRequest xmlns:s="urn:demo:search:v1">
  <s:query>ORD-</s:query>
  <s:pageSize>50</s:pageSize>
</s:SearchOrdersRequest>
~~~

Base `SearchCriteriaType` allows omitting `pageSize`; the derived type requires it and accepts only 1–100. XML missing `pageSize` or carrying `pageSize=200` is invalid against the derived type. When writing a restriction, you must **redeclare the retained structure** consistently with the base; unlike extension, you cannot write only the changed field and expect the rest of the base to merge automatically.

### 5.2. Core Constraints

- You may raise `minOccurs` or lower `maxOccurs` while forming a valid particle restriction; you cannot do the reverse arbitrarily.
- An element's type may be **validly derived by restriction** from the corresponding element's type in the base.
- You cannot drop a required base field, add fields disallowed by the base, or reorder an `xs:sequence`.
- Restrictions over `xs:choice`, wildcards, nested model groups, and attributes carry many extra rules. A structure that looks "like a subset" can still trigger *not a valid restriction of base type* from an XSD validator.

Because complex content restriction can produce confusing or unexpected JAXB classes, compile the schema and test client generation before adopting it in enterprise contracts. For simple needs, **simple type restrictions on specific values** are usually easier to maintain.

## 6. XML Polymorphism via xsi:type

The typical pattern in contract-first SOAP: an element is declared directly with a concrete derived type, such as:

~~~xml
<xs:element name="GetOrderRequest"
            type="tns:GetOrderRequestType"/>
~~~

Then the XML carries `<GetOrderRequest>` with no need for dynamic typing via `xsi:type`.

Another case: an element is declared with a base type, yet an instance carries derived content. If the Section 3 schema adds:

~~~xml
<xs:element name="GenericRequest"
            type="tns:BaseRequestType"/>
~~~

then an XML instance can specify the derived type:

~~~xml
<ord:GenericRequest
    xmlns:ord="urn:demo:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:type="ord:GetOrderRequestType">
  <ord:requestId>REQ-001</ord:requestId>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GenericRequest>
~~~

Prerequisites: the receiver's schema **knows** `GetOrderRequestType`, it is validly derived from `BaseRequestType`, type substitution is not blocked, and the XML satisfies the derived type's constraints. If `xsi:type` is omitted when `GenericRequest` has the base type, the extra `orderId` element is rejected.

| Mechanism | Placed On | Purpose |
|---|---|---|
| `final` | Type declaration | Restricts how **new types may derive** from that type |
| `block` | Element declaration | Prevents certain type/substitution replacements on the element |
| `abstract="true"` | Type or element per XSD rules | Forbids direct use of an abstract type or element |
| `xsi:type` | XML instance | Selects a dynamic derived type when schema and constraints allow |

**Never assume `xsi:type` works safely just because Java has subclasses.** JAXB or .NET clients generated from an older WSDL may not know new derived types; test empirically with your partners' exact tools and contracts.

## 7. From XSD Types to WSDL Messages and SOAP Body

In document/literal design, WSDL 1.1 typically references a **global element**:

~~~xml
<wsdl:message name="GetOrderRequestMessage">
  <wsdl:part name="parameters"
             element="tns:GetOrderRequest"/>
</wsdl:message>
~~~

The SOAP 1.1 payload corresponding to the XSD extension:

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Body>
    <ord:GetOrderRequest>
      <ord:requestId>REQ-001</ord:requestId>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:GetOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

Key relationships:

1. **Global element** `GetOrderRequest` defines the payload root QName: `{urn:demo:orders:v1}GetOrderRequest`.
2. **Derived type** `GetOrderRequestType` defines valid inner fields and order.
3. **WSDL operation** defines the service action; operation names do not create derived types or alter element QNames.
4. **Java/JAXB models** represent XML content as classes/properties, but do not replace the XSD contract.

Changing `BaseRequestType` can affect **multiple SOAP operations** using types derived from it, even if operation names and WSDL element names remain untouched. During contract review, inspect all `xs:include`d and `xs:import`ed XSD files, not merely the main WSDL diff.

## 8. JAXB Mapping and Spring-WS Endpoints

### 8.1. Schema Inheritance Can Become Java Inheritance

JAXB/XJC generators can map complex content extension to classes like:

~~~java
// Illustrates class shape, not complete generated code.
public class BaseRequestType {
    protected String requestId;

    public String getRequestId() { return requestId; }
    public void setRequestId(String value) { requestId = value; }
}

public class GetOrderRequestType extends BaseRequestType {
    protected String orderId;

    public String getOrderId() { return orderId; }
    public void setOrderId(String value) { orderId = value; }
}
~~~

In practice, JAXB adds annotations such as `@XmlType`, `@XmlElement`, and `@XmlAttribute`; depending on the XSD and tool, it may emit `JAXBElement` via `ObjectFactory` instead of `@XmlRootElement` classes. **Complex content restriction is not guaranteed to map into Java subclasses the same way extension does.** Never guess Java shapes from XML; run codegen and inspect generated interfaces, annotations, and marshaled XML.

For example, with `PageSizeType`, a generated setter may accept `200` without throwing: successful JAXB unmarshaling/marshaling does not equal **schema validation**. Pattern, enum, length, upper bound, and structural facets must be verified by a validator.

### 8.2. Spring-WS Dispatch by Payload Element

~~~java
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:demo:orders:v1";

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return orderService.findOrder(request);
    }
}
~~~

This illustrates the endpoint boundary: `orderService`, the response schema, and JAXB classes must be defined in a real app; some XSD designs generate `GetOrderRequestType` and `JAXBElement<GetOrderRequestType>` instead of a `GetOrderRequest` class. Match signatures, endpoint adapters, and XML binding config to your Spring-WS version.

`@PayloadRoot` matches the **SOAP Body root element QName**, not the type name or Java method name. If you rename the global element while keeping the same type, `localPart` must still be updated to match the contract.

SOAP clients using `WebServiceTemplate` or JAX-WS/CXF proxies must all emit XML with the right QName and schema. Spring-WS does not force clients to use Spring; CXF/JAX-WS and .NET interoperate cleanly when WSDL/XSD and operational policies align.

### 8.3. XSD Validation in Spring-WS

Spring-WS provides `PayloadValidatingInterceptor`; illustrative configuration:

~~~java
@Configuration
@EnableWs
public class WsConfig implements WsConfigurer {
    @Bean
    public XsdSchema ordersSchema() {
        return new SimpleXsdSchema(
                new ClassPathResource("orders.xsd"));
    }

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        PayloadValidatingInterceptor interceptor =
                new PayloadValidatingInterceptor();
        interceptor.setXsdSchema(ordersSchema());
        interceptor.setValidateRequest(true);
        interceptor.setValidateResponse(true);
        interceptors.add(interceptor);
    }
}
~~~

You must supply imports, dependencies, and servlet registration appropriate to your Spring Framework/Spring-WS version. This is not a standalone runnable app. If the schema spans multiple files or namespaces, ensure all imports/includes resolve properly. When enabling response validation, test every valid response and fault and handle errors appropriately.

**Schema validation** checks structure, types, facets, and XML order; **business validation** (order existence, credit limits, authorization) belongs in business services. They complement rather than replace each other.

## 9. When Is Composition Better Than Inheritance?

When multiple operations share only a group of metadata fields, building a deep `BaseRequestType` hierarchy is often unwarranted. **Composition** embeds the shared type as a child element:

~~~xml
<xs:complexType name="RequestMetadataType">
  <xs:sequence>
    <xs:element name="requestId" type="xs:string"/>
    <xs:element name="traceId" type="xs:string"
                minOccurs="0"/>
  </xs:sequence>
</xs:complexType>

<xs:complexType name="GetOrderRequestType">
  <xs:sequence>
    <xs:element name="metadata"
                type="tns:RequestMetadataType"/>
    <xs:element name="orderId" type="xs:string"/>
  </xs:sequence>
</xs:complexType>
~~~

Corresponding XML:

~~~xml
<ord:GetOrderRequest xmlns:ord="urn:demo:orders:v1">
  <ord:metadata>
    <ord:requestId>REQ-001</ord:requestId>
    <ord:traceId>TRACE-99</ord:traceId>
  </ord:metadata>
  <ord:orderId>ORD-1001</ord:orderId>
</ord:GetOrderRequest>
~~~

| Criterion | Extension / Restriction | Composition |
|---|---|---|
| Meaning | "A is a variant of B" | "A has component B" |
| XML on the wire | Inherited fields usually sit flat alongside new fields | Shared data sits inside a nested element |
| JAXB mapping | May produce Java inheritance | Usually produces a nested object property |
| Coupling | Subject to type-derivation rules | Coupled to the embedded type |
| Best fit | Semantically stable subtypes | Reusing metadata, addresses, or shared field blocks |

Composition still introduces coupling: changing `RequestMetadataType` affects every message embedding it. Its advantage is clear data boundaries that are easier to reason about when no true subtype relationship exists.

**Never switch inheritance ↔ composition on a live service.** The wire XML shape changes, so treat it as a breaking contract change and coordinate version upgrades with clients.

## 10. Trade-Offs of Schema Inheritance in Enterprise Contracts

### Benefits

- **Reuse:** avoids redeclaring stable request/response fields.
- **Consistency:** constraints on one base type apply across derived types.
- **Clearer modeling:** type derivation expresses subtype relationships more cleanly than copy-pasting XML fields.
- **Tooling support:** validators verify base/derived compatibility per XSD rules.

### Costs

- **Wide coupling:** modifying a base type can ripple through multiple requests/responses using different derived types.
- **Rigid sequence order:** extension appends fields after base content, making mid-sequence insertions awkward.
- **Complex restriction maintenance:** redeclaring particles and obeying derivation rules is error-prone, and code generators vary.
- **Complex XML polymorphism:** `xsi:type` requires clients to know derived types; older clients may reject or fail on unknown ones.
- **Harder versioning:** hard to evolve one operation without touching others sharing the base.
- **Harder contract tracing:** readers must follow type chains and imported/included schemas to know the real XML shape.

This is why you should never create an `EnterpriseBaseRequest` packed with arbitrary fields merely to cut repetition. A good base type has **clear business semantics, stable scope, and clear ownership**. Composition or independent types fit better when operations lack a genuine "is-a" relationship.

## 11. Compatibility and Version Changes

Suppose v1 has a base with only `requestId`. Schema v2 appends `tenantId` at the end of the sequence:

~~~xml
<xs:element name="tenantId" type="xs:string"
            minOccurs="0"/>
~~~

An optional field lets old clients continue sending requests without `tenantId` to a server on the new schema. However, if a server sends a response **containing** the new field, a client running the old schema may reject the unknown element. Hence, **optionality does not automatically guarantee two-way compatibility**.

| Change | Common Impact |
|---|---|
| Add a **required** field to base | Old requests missing the field fail the new schema |
| Add an **optional** field to base | Old requests may pass; new responses can still break old clients |
| Tighten `minLength`, `maxInclusive`, `pattern` | Previously valid values may be rejected |
| Change enum or add status values | Clients may fail on new values; removing values breaks existing contracts |
| Reorder `xs:sequence` | XML in the old order fails schema validation |
| Change global element or namespace | Alters payload QName, risking endpoint dispatch failures |
| Switch inheritance to composition | Changes wire XML structure |
| Introduce dynamic types via `xsi:type` | Legacy clients may not recognize new derived types |

**Rule:** version XSD/WSDL together as a public contract. If a breaking change is unavoidable, publish a new version (namespace, operation, or endpoint per policy), maintain v1 during migration, and test with real clients. Never gauge schema changes by diff line count; assess impact across every derived type and signed XML payload.

## 12. SOAP Faults, XML Security, WS-Security, and Certificates

Type derivation directly impacts XML validation, yet **does not automatically solve** SOAP-level security or error handling. Common requirements:

- **Schema validation:** restrictions can reject XML before reaching endpoints. Map failures cleanly to SOAP Faults without exposing Java stack traces.
- **SOAP Faults:** fault codes, reasons, and details must remain stable per WSDL and partner agreements. Separate business error models from invalid-XML errors.
- **EndpointInterceptor / validation:** Spring-WS provides interceptors and fault resolvers for cross-cutting concerns. Test error flows end to end.
- **XML security:** harden parsers against XXE, external entities, and untrusted schema imports; enforce size, depth, element count, and timeout limits. Valid XSD does not guarantee resource safety.
- **WS-Security:** XML signatures, encryption, timestamps, and tokens operate at SOAP message level. Changing element structures can invalidate signature references or canonicalization.
- **Certificates and HTTPS:** configure keystores, truststores, certificate verification, expiration, and rotation. TLS secures transport, while WS-Security secures message payloads per policy.
- **Client interoperability:** test with an independent client like JAX-WS/CXF or .NET to verify exact XML, SOAP Faults, and WS-SecurityPolicy required by partners.

Example: a server modifies a base response type to add a required field in the SOAP Body. Even if both server and client use JAXB, new responses can fail old-schema validation or break XML signature verification. Never treat it as "just a Java class change."

## 13. Process for Choosing Extension, Restriction, or Composition

1. **Lock down the XML contract first:** define global elements, QNames, ordering, required/optional fields, SOAP version, and WSDL.
2. **Identify the business relationship:** if the new type is truly a variant of a stable base, consider extension; if you only want to reuse metadata, consider composition.
3. **Constrain value domains with facets:** prefer simple type restriction for patterns, enums, and numeric ranges; use complex content restriction only when truly needed and verified across tooling.
4. **Compile as XSD 1.0:** validate the schema and all imports/includes; never guess when using choice, wildcards, groups, or mixed content.
5. **Test XML instances:** create valid/invalid samples covering missing fields, min/max bounds, sequence order, enums, `xsi:type`, and attribute namespaces.
6. **Generate Java bindings:** inspect JAXB classes, `JAXBElement`, marshaling/unmarshaling, `javax.*`/`jakarta.*` compatibility, and Spring-WS/CXF runtime behavior.
7. **Run integration tests:** test with independent clients, SOAP faults, WS-Security, TLS, certificates, endpoint URIs, and live schema validation.
8. **Plan versioning:** evaluate every operation and partner using the base/shared type before altering the contract.

| Problem | Design to Consider |
|---|---|
| A specialized request adds `orderId` after `requestId` | `complexContent/extension` |
| Order ID must match a pattern/length | `simpleType/restriction` |
| A specialized request requires `pageSize` present and ≤100 | `complexContent/restriction` with a restricted numeric type |
| Multiple services share metadata without a subtype relationship | Composition with `RequestMetadataType` |
| Partner already published official WSDL/XSD | Preserve the existing contract instead of rewriting the hierarchy |
| Need to add new business statuses beyond an existing enum | Evaluate client compatibility and versioning; do not use restriction to expand a value set |

## 14. Practice Exercises with Answers

### Exercise 1 — Element Ordering

A base type contains `requestId`; a derived extension adds `customerId` then `orderId` in `xs:sequence`. A client sends `orderId`, `requestId`, `customerId`. Is the request valid?

**Answer:** No. The derived structure consists of the base sequence first, followed by the extension sequence, so the required order is `requestId`, `customerId`, `orderId`.

### Exercise 2 — Numeric Restriction

The base type allows optional `pageSize` as `xs:positiveInteger`. The derived type requires it to be mandatory and ≤100. Which approach fits?

**Answer:** Complex content restriction can tighten `minOccurs` from 0 to 1 and narrow the type to a simple type derived from `xs:positiveInteger` with `maxInclusive="100"`. Redeclare particles accurately and verify with a schema validator.

### Exercise 3 — JAXB and Facets

A Java setter accepts `pageSize=200` even though the XSD caps it at 100. Does that prove the XSD is broken?

**Answer:** No. Setters do not enforce facet validation. Run XSD validation on incoming/outgoing XML and add separate business validation.

### Exercise 4 — Two-Way Compatibility

Schema v2 adds an optional `tenantId` to the base type. Client v1 can still send requests to server v2. Can you declare full compatibility?

**Answer:** Not yet. Client v1 may reject v2 responses carrying the unknown field, or fail on new derived types/`xsi:type`. Test wire formats, old/new schemas, SOAP Faults, and WS-Security.

### Exercise 5 — Avoiding Unnecessary Inheritance

Three SOAP services—payments, CRM, and inventory—all include `traceId` but represent unrelated business concepts. Must you create `EnterpriseBaseRequest`?

**Answer:** No. Composition via `RequestMetadataType` expresses "has-a" more cleanly and keeps XML structure intuitive, though changing the shared type still requires versioning discipline.

## 15. Pre-Release Checklist for XSD/WSDL

- [ ] Global elements and named types have clear QNames and namespaces; `wsdl:part` points to the right payload element.
- [ ] Extensions preserve inherited structure, `xs:sequence` order, and attribute namespaces.
- [ ] Restrictions tighten constraints validly without adding content outside what the base permits.
- [ ] XSD validator accepts valid samples and rejects violations of enum, facet, occurrence, and order.
- [ ] All schema imports/includes resolve cleanly, especially across multi-file contracts.
- [ ] JAXB models and SOAP clients are generated from the exact schema version and marshal/unmarshal valid XML.
- [ ] Spring-WS endpoint dispatches on payload root QName, with validation and SOAP Fault handling verified.
- [ ] Every derived type was checked when base types changed, with a migration/versioning plan for breaking edits.
- [ ] Integration tested with independent clients, WS-SecurityPolicy, certificates, TLS, and XML parser limits.
- [ ] Schema validation is never confused with business authorization or domain checks.

**Key takeaway:** `xs:extension` adds structure to a base type; `xs:restriction` tightens the set of valid XML instances. In Spring Web Services, the primary goal of XSD design is not reducing Java boilerplate, but preserving a **clear, verifiable, and client-compatible SOAP contract** across releases.
