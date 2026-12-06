# Designing Schemas for Cross-Platform Interoperability

## 1. Context and Goals

A SOAP service built with Spring Web Services (Spring-WS) frequently exchanges messages with systems running Java/JAXB, .NET, Python, PHP, or ESB platforms. In **contract-first** development, XSD/WSDL is the shared contract, while each platform uses its own XML libraries and code generators. **A valid schema does not automatically guarantee that every platform generates and interprets the exact same XML message.**

For example, an optional element may map to `JAXBElement` in JAXB, while a .NET client generates a property paired with a `Specified` flag. Two objects look different yet still produce the same XML. Conversely, two objects both holding `null` can emit two different XML shapes: either an omitted element or an element with `xsi:nil="true"`. Without explicit contract semantics, clients diverge.

This lesson belongs to the **XSD Design** chapter of module `SPRING_WEB_SERVICES`, focusing on contract-first SOAP services, designing schemas for WSDL/JAXB, Spring-WS endpoints and SOAP clients, while accounting for SOAP Faults, interceptors, XML security, WS-Security, certificates, and cross-platform compatibility testing.

Goals:

1. Distinguish well-formed XML, XSD validity, WSDL/SOAP binding compliance, and practical interoperability.
2. Design QNames, namespaces, data types, constraints, and occurrences that map cleanly across languages.
3. Reduce risks tied to `minOccurs`, `nillable`, date/times, decimals, enums, collections, and codegen.
4. Build document/literal XSD/WSDL contracts exchangeable across Spring-WS and heterogeneous clients.
5. Establish real-XML test matrices, contract versioning, and security policies.

## 2. Interoperability Has Multiple Levels

| Level | Criterion | Example Failure |
| --- | --- | --- |
| Well-formed XML | Document has valid XML syntax. | Unclosed tag or unescaped special character. |
| XSD-valid | Elements match QNames, order, types, cardinality. | Child element missing namespace or wrong `xs:sequence` order. |
| WSDL-valid | Messages/operations/bindings match the contract. | Calling a SOAP 1.1 endpoint with SOAP 1.2. |
| Tooling-compatible | Clients can run codegen, marshal, and unmarshal. | Code generator fails on complex `xs:choice` constructs. |
| Semantic-compatible | Both parties agree on business meaning. | DateTime lacks timezone; currency unit is ambiguous. |
| Security-compatible | TLS/WS-Security policies align across sides. | XML signature breaks after middleware alters message formatting. |

Crucially, **never treat successful code generation as sufficient proof**. Clients must also send real XML to the endpoint, handle responses/Faults, decode boundary values, and handle failure scenarios properly.

### 2.1. Contract-First Mindset

With contract-first:

- XSD publishes XML data structures; WSDL publishes operations, messages, and SOAP bindings.
- JAXB Java classes, C# proxies, or Python data models are merely technical projections of the contract.
- Refactoring internal classes or databases does not require changing public XML.
- Modifying namespaces, QNames, or XML types requires impact analysis across all clients even if Java code still compiles.

Therefore, **XML element identities and data semantics** must be managed as a long-lived versioned interface.

## 3. Profiling Target Platforms

Before designing the schema, align on these constraints:

| Topic | What to Determine |
| --- | --- |
| SOAP | SOAP 1.1/1.2, HTTP binding, media types, and SOAPAction/Action. |
| WSDL | WSDL 1.1, document/literal or partner-specific bindings. |
| XSD | Supported XML Schema feature set; XSD 1.0 usually provides the broadest coverage. |
| Toolchain | JAXB/XJC or CXF on Java; Connected Services/`dotnet-svcutil` on .NET; other platform SOAP/XML libraries. |
| Data | Precision/scale, timezones, null, empty string, empty list, enums, and error codes. |
| Security | HTTPS/mTLS, WS-Security, XML signatures, encryption, certificates, and truststores. |
| Operations | Timeouts, max payload, retries, SOAP Faults, compatibility tests, and version lifecycle. |

**Avoid assuming every platform supports XSD 1.1.** Features like `xs:assert` and `xs:alternative` may lack support in common client generators or validators. For broad interoperability, start with a clean XSD 1.0 subset and move complex business rules into tested application validation.

If a partner requires WS-I Basic Profile compliance, confirm the exact **version, profile, and scope**. General XML or SOAP syntax compliance alone does not prove adherence to their integration profile.

## 4. Namespaces and QNames Determine Which Element Is Read

An element's QName combines **namespace URI + local name**. Prefixes are just aliases.

These two elements have equivalent QNames:

```xml
<inv:invoiceId xmlns:inv="urn:example:invoice:v1">INV-0042</inv:invoiceId>
<m:invoiceId xmlns:m="urn:example:invoice:v1">INV-0042</m:invoiceId>
```

The following element is not equivalent without a default namespace:

```xml
<invoiceId>INV-0042</invoiceId>
```

Therefore:

1. Publish a stable `targetNamespace`, e.g., `urn:example:invoice:v1`.
2. Pick a consistent `elementFormDefault` policy; with `qualified`, all local child elements in the example require the matching namespace.
3. Match elements by QName, never by prefix strings `inv` or `m`.
4. Never change namespaces just because endpoint URLs differ across development, staging, and production.
5. When splitting across multiple XSDs, use `xs:include` for same-namespace schemas and `xs:import` for cross-namespace schemas per XML Schema rules.
6. Never treat a namespace URI as a mandatory downloadable URL; `schemaLocation`/WSDL imports and artifact distribution are separate concerns.

**Typical mistake:** A Java endpoint `@PayloadRoot(namespace="urn:example:invoice:v1", localPart="GetInvoiceStatusRequest")` will reject a root element with the same local name yet an empty namespace. That is a contract bug, not a Java method-lookup failure.

## 5. Choosing Data Types That Map Cleanly

| XSD | Typical Java/JAXB | Typical .NET | Cross-Platform Notes |
| --- | --- | --- | --- |
| `xs:string` | `String` | `string` | Specify Unicode, whitespace, and length rules if needed. |
| `xs:boolean` | `boolean`/`Boolean` | `bool`/`bool?` | Valid lexical forms are `true`, `false`, `1`, `0`; never send `yes/no`. |
| `xs:int` | `int`/`Integer` | `int` | 32-bit range; identifiers normally belong in strings. |
| `xs:long` | `long`/`Long` | `long` | 64-bit range; JavaScript stacks must watch integer precision. |
| `xs:decimal` | `BigDecimal` | `decimal` | Ideal for money, avoiding floating-point drift; agree on scale/currency. |
| `xs:double` | `Double` | `double` | Binary rounding error; avoid by default for money. |
| `xs:dateTime` | Usually `XMLGregorianCalendar` | DateTime type per tooling | Must define timezone/offset rules; XSD 1.0 permits omitting timezone. |
| `xs:base64Binary` | `byte[]` or attachment mapping | `byte[]` | Consider MTOM for large binary payloads when both sides support it. |

These mappings are illustrative, **not guarantees on generated classes**. Exact output depends on tool versions, bindings, optional/nillable flags, and WSDL definitions.

### 5.1. Money and Decimals

For monetary amounts, `xs:decimal` is standard:

```xml
<xs:simpleType name="MoneyAmountType">
  <xs:restriction base="xs:decimal">
    <xs:totalDigits value="14"/>
    <xs:fractionDigits value="2"/>
    <xs:minInclusive value="0"/>
  </xs:restriction>
</xs:simpleType>
```

Valid numeric lexical data is `1200.50`, not locale-formatted display strings like `1.200,50`. `1200.5` and `1200.50` represent the same decimal value, so if business rules demand a fixed number of trailing fractional digits in text, specify that formatting rule separately.

Schemas do not automatically resolve currency, rounding rules, tax calculation, or payment limits. Those belong in business contracts and tests.

### 5.2. Date/Times and Timezones

XSD 1.0 `xs:dateTime` permits both representations:

```xml
<updatedAt>2026-11-27T09:00:00</updatedAt>
<updatedAt>2026-11-27T09:00:00+07:00</updatedAt>
```

The first lacks a timezone; never assume it is UTC or server time. For timestamps denoting absolute instants, agree to always require offsets and prefer UTC:

```xml
<updatedAt>2026-11-27T02:00:00Z</updatedAt>
```

Do not claim bare `xs:dateTime` in XSD 1.0 enforces offsets. Add business validation and joint tests, or a lexical constraint accepted across all platforms.

### 5.3. Identifiers Are Not Arithmetic Numbers

Invoice code `000042` or customer codes can carry leading zeros, hyphens, and letters in future formats. `xs:string` with `minLength`/`maxLength`/`pattern` is usually better than `xs:int`. Never make a business ID numeric merely because current examples happen to be all digits.

## 6. Distinguishing Absent, Nil, and Empty

For an element:

```xml
<xs:element name="note"
            type="xs:string"
            minOccurs="0"
            nillable="true"/>
```

at least three distinct representations must be defined:

```xml
<!-- 1. note element omitted: no data supplied. -->

<!-- 2. Element present with null value. -->
<inv:note xmlns:inv="urn:example:invoice:v1"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:nil="true"/>

<!-- 3. Element present with empty string. -->
<inv:note xmlns:inv="urn:example:invoice:v1"/>
```

| Configuration | Omitted | `xsi:nil="true"` | Meaning |
| --- | --- | --- | --- |
| `minOccurs="1", nillable="false"` | Invalid XSD | Invalid XSD | Must appear with a valid value. |
| `minOccurs="0", nillable="false"` | Valid | Invalid XSD | Element present or absent. |
| `minOccurs="1", nillable="true"` | Invalid XSD | Valid | Element required, may be nil. |
| `minOccurs="0", nillable="true"` | Valid | Valid | Must explicitly define difference between omitted and nil. |

You do not always need both absent and nil; when business logic only needs "present or absent," `minOccurs=0, nillable=false` is simpler to handle.

For update APIs, you might define **omitted = keep unchanged**, **nil = clear value**, **present = update**. Even then, verify whether Java/JAXB and .NET clients preserve all three states after serialization. A `null` in a Java/C# object is **not enough** to infer what XML gets emitted.

## 7. Lists, Ordering, and Element Multiplicity

Example:

```xml
<xs:element name="lines" minOccurs="0">
  <xs:complexType>
    <xs:sequence>
      <xs:element name="line" type="tns:InvoiceLineType"
                  minOccurs="1" maxOccurs="unbounded"/>
    </xs:sequence>
  </xs:complexType>
</xs:element>
```

When `lines` appears, this structure requires at least one `line`; an empty container `<lines/>` is invalid. To accept empty containers, consider `minOccurs="0"` on `line` and document how an absent container differs from an empty list.

Other pitfalls:

- `xs:sequence` demands **exact element order**, unlike JSON objects whose keys are typically unordered.
- `xs:choice` enforces selecting one branch, yet multi-level nested choices can yield awkward generated APIs; use when that constraint is needed and verified.
- `xs:all` has different semantics from sequence and strict XSD 1.0 limits; do not pick it merely to avoid ordering without checking tooling support.
- `maxOccurs="unbounded"` does not replace operational size limits; defend against oversized payloads.
- Absent container, 0 items, 1 item, and many items must all have consistent interpretations.

## 8. XSD Features to Weigh Carefully Before Publishing

| Feature | Potential Issue | Recommendation |
| --- | --- | --- |
| `xs:anyType` | Codegen may produce untyped `Object`/DOM nodes. | Use concrete complex types whenever possible. |
| `xs:any` | Wildcards lead to inconsistent extension handling across clients. | Use only with clear extension policy, namespaces, and `processContents`. |
| Complex `xs:choice` | Java/C# may generate awkward polymorphic models. | Keep choices shallow or split operations where appropriate. |
| `xs:union`, `xs:list` | Mapping varies across tools. | Test codegen or prefer simpler types. |
| `xsi:type`, substitution groups | Clients must know all subtypes and inheritance mappings. | Limit public polymorphism unless required. |
| Recursive types | Risk oversized payloads and divergent object-graph traversal. | Bound nesting depth and test thoroughly. |
| `mixed="true"` | Interleaved text and elements map poorly to business DTOs. | Avoid when exchanging structured data. |
| XSD 1.1 assertions/alternatives | Uneven tooling support. | Prefer an XSD 1.0 subset for diverse partner ecosystems. |
| External network XSD imports | Codegen/builds depend on DNS, TLS, and remote uptime. | Package schemas locally, use relative imports/catalogs, and version clearly. |

These constructs are **not invalid per spec**. Acceptance depends on requirements and test evidence across real target stacks.

## 9. End-to-End Example: Invoice Status Lookup

Suppose an enterprise exposes `GetInvoiceStatus` to three clients: Java/JAXB, .NET, and Python. The contract uses SOAP 1.1, WSDL 1.1, document/literal, and XSD 1.0.

- Namespace: `urn:example:invoice:v1`.
- Request contains `invoiceId`.
- Response contains `invoiceId`, `state`, optional `paidAmount`, optional `updatedAt`, and optional `note`.
- `state` uses string with documented codes such as `PENDING`, `PAID`; clients include a fallback for unrecognized future codes.
- Operation failures can return a SOAP Fault with a typed `detail`.

### 9.1. Complete XSD

Sample artifact `invoice-v1.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoice:v1"
    targetNamespace="urn:example:invoice:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

  <xs:simpleType name="InvoiceIdType">
    <xs:restriction base="xs:string">
      <xs:minLength value="1"/>
      <xs:maxLength value="40"/>
      <xs:pattern value="[A-Z0-9-]+"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="MoneyAmountType">
    <xs:restriction base="xs:decimal">
      <xs:totalDigits value="14"/>
      <xs:fractionDigits value="2"/>
      <xs:minInclusive value="0"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:complexType name="ServiceFaultType">
    <xs:sequence>
      <xs:element name="code" type="xs:string"/>
      <xs:element name="message" type="xs:string"/>
      <xs:element name="correlationId"
                  type="xs:string" minOccurs="0"/>
    </xs:sequence>
  </xs:complexType>

  <xs:element name="GetInvoiceStatusRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="invoiceId"
                    type="tns:InvoiceIdType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetInvoiceStatusResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="invoiceId"
                    type="tns:InvoiceIdType"/>
        <xs:element name="state"
                    type="xs:string"/>
        <xs:element name="paidAmount"
                    type="tns:MoneyAmountType"
                    minOccurs="0"/>
        <xs:element name="updatedAt"
                    type="xs:dateTime"
                    minOccurs="0"/>
        <xs:element name="note"
                    type="xs:string"
                    minOccurs="0"
                    nillable="true"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="InvoiceServiceFault"
              type="tns:ServiceFaultType"/>
</xs:schema>
```

This design uses **global elements** for WSDL messages, keeps XML ordering clean, uses strings for IDs and extensible status, and decimal for money. `updatedAt` needs an explicit UTC policy because XSD 1.0 does not enforce timezones natively. `note` intentionally illustrates absent/nil/empty for interoperability; if unnecessary for business logic, omit `nillable`.

### 9.2. Contract-Compliant SOAP Request/Response

SOAP 1.1 over HTTP request (URL and SOAPAction are illustrative):

```http
POST /soap/invoice/v1 HTTP/1.1
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:invoice:v1/GetInvoiceStatus"
```

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1">
  <soapenv:Body>
    <inv:GetInvoiceStatusRequest>
      <inv:invoiceId>INV-0042</inv:invoiceId>
    </inv:GetInvoiceStatusRequest>
  </soapenv:Body>
</soapenv:Envelope>
```

Response:

```xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:inv="urn:example:invoice:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <soapenv:Body>
    <inv:GetInvoiceStatusResponse>
      <inv:invoiceId>INV-0042</inv:invoiceId>
      <inv:state>PAID</inv:state>
      <inv:paidAmount>1200.50</inv:paidAmount>
      <inv:updatedAt>2026-11-27T02:00:00Z</inv:updatedAt>
      <inv:note xsi:nil="true"/>
    </inv:GetInvoiceStatusResponse>
  </soapenv:Body>
</soapenv:Envelope>
```

Prefix `inv` can be swapped for any prefix bound to the same URI; element sequence `invoiceId`, `state`, `paidAmount`, `updatedAt`, `note` must obey `xs:sequence`.

### 9.3. Two XSD Errors Clients Should Catch

**Wrong child element namespace:**

```xml
<inv:GetInvoiceStatusRequest xmlns:inv="urn:example:invoice:v1">
  <invoiceId>INV-0042</invoiceId>
</inv:GetInvoiceStatusRequest>
```

**Wrong `xs:sequence` order:**

```xml
<inv:GetInvoiceStatusResponse xmlns:inv="urn:example:invoice:v1">
  <inv:invoiceId>INV-0042</inv:invoiceId>
  <inv:updatedAt>2026-11-27T02:00:00Z</inv:updatedAt>
  <inv:state>PAID</inv:state>
</inv:GetInvoiceStatusResponse>
```

The XML is syntactically well-formed yet schema-invalid. If a client skips XSD validation, two systems may behave inconsistently; enable validation and test real messages.

## 10. Document/Literal WSDL with Global Elements

WSDL 1.1 exposes operations, messages, bindings, and endpoints. For wide interoperability, SOAP document/literal using a global element as the body wrapper is usually far cleaner than legacy SOAP RPC/encoded.

The illustrative WSDL below references `invoice-v1.xsd`. `example.invalid` is a placeholder, not a real server.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<wsdl:definitions
    xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
    xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoice:v1"
    targetNamespace="urn:example:invoice:v1"
    name="InvoiceService">

  <wsdl:types>
    <xs:schema>
      <xs:import namespace="urn:example:invoice:v1"
                 schemaLocation="invoice-v1.xsd"/>
    </xs:schema>
  </wsdl:types>

  <wsdl:message name="GetInvoiceStatusInput">
    <wsdl:part name="parameters"
               element="tns:GetInvoiceStatusRequest"/>
  </wsdl:message>
  <wsdl:message name="GetInvoiceStatusOutput">
    <wsdl:part name="parameters"
               element="tns:GetInvoiceStatusResponse"/>
  </wsdl:message>
  <wsdl:message name="InvoiceFaultMessage">
    <wsdl:part name="fault"
               element="tns:InvoiceServiceFault"/>
  </wsdl:message>

  <wsdl:portType name="InvoicePortType">
    <wsdl:operation name="GetInvoiceStatus">
      <wsdl:input message="tns:GetInvoiceStatusInput"/>
      <wsdl:output message="tns:GetInvoiceStatusOutput"/>
      <wsdl:fault name="InvoiceFault"
                  message="tns:InvoiceFaultMessage"/>
    </wsdl:operation>
  </wsdl:portType>

  <wsdl:binding name="InvoiceSoap11Binding"
                type="tns:InvoicePortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <wsdl:operation name="GetInvoiceStatus">
      <soap:operation
          soapAction="urn:example:invoice:v1/GetInvoiceStatus"/>
      <wsdl:input><soap:body use="literal"/></wsdl:input>
      <wsdl:output><soap:body use="literal"/></wsdl:output>
      <wsdl:fault name="InvoiceFault">
        <soap:fault name="InvoiceFault" use="literal"/>
      </wsdl:fault>
    </wsdl:operation>
  </wsdl:binding>

  <wsdl:service name="InvoiceService">
    <wsdl:port name="InvoiceSoap11Port"
               binding="tns:InvoiceSoap11Binding">
      <soap:address
          location="https://soap.example.invalid/invoice/v1"/>
    </wsdl:port>
  </wsdl:service>
</wsdl:definitions>
```

Items to verify:

- `wsdl:part` references global XSD elements via `element`, never inferred from Java classes.
- Binding sets `style="document"`, `use="literal"`, and `SOAPAction` aligned with clients.
- Request/Response wrappers following document/literal wrapped conventions help many toolkits, yet **do not guarantee** every client generates identical method signatures.
- `wsdl:fault` declares typed faults; the server must still produce SOAP Faults whose `detail` matches the QName and structure.
- XSD/WSDL bundles must be packaged so importing `invoice-v1.xsd` resolves during client builds even without internet access in CI.
- SOAP 1.2 uses a different Envelope namespace, Fault structure, and media type from SOAP 1.1; never change bindings without updating SOAP requests accordingly.

## 11. Spring-WS and JAXB Mapping

Spring-WS routes payloads by QName. Illustrative endpoint structure:

```java
@Endpoint
public class InvoiceEndpoint {
    private static final String NS = "urn:example:invoice:v1";

    private final InvoiceService invoiceService;
    private final InvoiceContractMapper mapper;

    public InvoiceEndpoint(InvoiceService invoiceService,
                           InvoiceContractMapper mapper) {
        this.invoiceService = invoiceService;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS,
                 localPart = "GetInvoiceStatusRequest")
    @ResponsePayload
    public GetInvoiceStatusResponse getInvoiceStatus(
            @RequestPayload GetInvoiceStatusRequest request) {
        InvoiceStatus result =
                invoiceService.findStatus(request.getInvoiceId());
        return mapper.toResponse(result);
    }
}
```

`InvoiceService` and `InvoiceContractMapper` are hypothetical application classes. `GetInvoiceStatusRequest` and `GetInvoiceStatusResponse` represent JAXB classes generated from the XSD; actual signatures may require `JAXBElement<T>` depending on tooling. This is an architectural illustration, not standalone runnable code.

Core guidelines:

- Separate JAXB DTOs from domain models so backend refactoring never alters public contracts.
- Never infer full XSD constraints from Java types alone: `BigDecimal` does not reveal `totalDigits`, `nillable`, or `minOccurs`.
- Enable and test schema validation appropriately, such as Spring-WS validation interceptors; using JAXB does not mean every XSD facet is validated at runtime.
- Distinguish parse errors, schema errors, business errors, security errors, SOAP Faults, and timeouts with no SOAP response.
- When defining typed SOAP Faults, configure an appropriate exception resolver; WSDL `fault` does not generate fault details automatically.
- `WebServiceTemplate` requires marshaler/unmarshaler and `SOAPAction` if mandated by the binding; fault handling depends on `FaultMessageResolver` configuration.

Spring-WS can generate WSDL via `DefaultWsdl11Definition` from XSD in some setups. Though convenient, review the emitted WSDL thoroughly: operations, bindings, imports, Faults, `SOAPAction`, and addresses. When partners demand an exact signed-off contract, publish a version-controlled static WSDL.

## 12. Common Cross-Platform Issues

### 12.1. JAXB and .NET Generate Different Classes

Differences in `JAXBElement`, nullable properties, or `Specified` flags are not necessarily bugs. Compare **actual marshaled XML** before altering the XSD just to make generated classes look similar.

### 12.2. Hard-Generated Enums

When using:

```xml
<xs:simpleType name="InvoiceStateType">
  <xs:restriction base="xs:string">
    <xs:enumeration value="PENDING"/>
    <xs:enumeration value="PAID"/>
  </xs:restriction>
</xs:simpleType>
```

a server adding `PARTIALLY_PAID` can prevent legacy clients from unmarshaling. If statuses evolve frequently, `xs:string` plus a documented code registry and safe fallback may fit better. For closed sets needing strict validation, enums remain useful under disciplined versioning.

### 12.3. Timestamps Dropping Timezones

Client A may send `2026-11-27T02:00:00Z`, while Client B sends `2026-11-27T09:00:00` assuming they match. The receiver cannot infer a timezone from the second value. Enforce UTC/offset policies and test boundary conditions.

### 12.4. Prefixes, Whitespace, and Attribute Order

Never compare XML as raw byte strings when comparing **XML meaning**. Different prefixes can represent the same QName; attribute order carries no meaning in plain XML. However, with XML Digital Signatures/WS-Security, canonicalization and signed elements matter critically: never arbitrarily reserialize signed messages.

### 12.5. WSDL Import Failures

A WSDL works on a developer's laptop yet fails in CI client generators because `schemaLocation` depends on network access, TLS, or local machine paths. Package artifacts together, pin versions, and use relative paths or a reliable XML catalog.

## 13. Versioning and Two-Way Compatibility

Even a "seemingly small" edit can break legacy clients:

| Change | Risk |
| --- | --- |
| Rename `targetNamespace` or global element | Breaks QNames and payload routing. |
| Reorder elements in `xs:sequence` | Fails schema validation. |
| Add a required field | Legacy clients omit the field. |
| Add an optional field | Old client schemas may reject responses containing the new element. |
| Add an `xs:enumeration` value | Old clients with generated enums reject the new code. |
| Change `minOccurs`, `nillable`, default | Alters absent/nil/value semantics. |
| Tighten numeric/length bounds | Previously valid data gets rejected. |
| Change SOAP version or security policy | Legacy clients lack matching bindings/certificates. |

**Backward compatibility** means older clients continue working against the new server as expected. **Forward compatibility** means newer clients work with older servers or safely tolerate designed extensions. Test both directions separately.

Common strategies:

1. Store versioned XSDs/WSDLs in source control and artifact repositories.
2. Use versioned namespaces such as `urn:example:invoice:v1`; for clear breaking changes, release `v2` with a migration plan.
3. Run old endpoints/contracts in parallel when partners upgrade on different schedules.
4. Define how clients handle unrecognized status or error codes.
5. Never silently overwrite a WSDL file at an existing URL without notifying partners and assessing impact.
6. Coordinate certificate and cryptographic algorithm policies across upgrade phases.

`minOccurs="0"` does not guarantee adding an optional element is safe for old clients; an old client's strict schema still knows nothing about the new element.

## 14. Interoperability Test Matrix

```mermaid
flowchart TD
    A[Freeze versioned XSD/WSDL] --> B[Validate sample XMLs]
    B --> C[Generate Java/JAXB client]
    B --> D[Generate .NET client]
    B --> E[Build third-platform client]
    C --> F[Send SOAP requests]
    D --> F
    E --> F
    F --> G[Spring-WS endpoint]
    G --> H[Verify responses, Faults, and policies]
    H --> I[Test security and certificates]
    I --> J[Lock down regression fixtures]
```

| Test Case | Java/JAXB | .NET | Other Client |
| --- | --- | --- | --- |
| Read WSDL/XSD and resolve imports | Pass | Pass | Pass |
| Marshal matching QNames/namespaces | Pass | Pass | Pass |
| Parse decimal and dateTime offsets accurately | Pass | Pass | Pass |
| Distinguish omitted/nil/empty per contract | Pass | Pass | Pass |
| `xs:sequence` order and list cardinality | Pass | Pass | Pass |
| Fallback for new status codes | Pass | Pass | Pass |
| SOAP Fault with typed `detail` | Pass | Pass | Pass |
| Reject bad schemas or SOAP bindings | Pass | Pass | Pass |
| WS-Security/certificates where applicable | Pass | Pass | Pass |

Example toolchains: JAXB/XJC, Apache CXF on Java; Connected Services or `dotnet-svcutil` on .NET; Python SOAP clients like Zeep. Document tool versions and codegen customizations; never assume different tools emit identical data types.

### 14.1. Boundary Test Data

- IDs with leading zeros, strings near `maxLength`, pattern-violating characters.
- Valid/invalid decimal precision, zero, negatives, locale-formatted strings.
- DateTimes with `Z`, numeric offsets, and missing offsets to verify policy enforcement.
- Optional fields tested across absent, nil, empty string, and populated states.
- Empty list, single-item list, multi-item list, payloads exceeding operational caps.
- Correct namespace with alternate prefix, wrong namespace, wrong element order, unknown elements.
- New status codes, SOAP Faults with typed details, connection failures with no SOAP response.
- Unicode data, escaped XML characters, digital signatures, and large payloads where relevant.

Unit testing Java objects alone is insufficient. **XML on the wire** is the real proof: Client A marshals, Spring-WS server processes, Client B unmarshals, and vice versa for bidirectional flows.

## 15. XML Security and WS-Security Are Also Interoperability Concerns

XSD never replaces secure XML parser configuration. In enterprise deployments:

- Block external entities and DTD/entity expansion, cap document size and depth, and protect schema loading from untrusted sources.
- Verify the real WS-Security profile: tokens, XML Signatures, encryption, timestamps, replay protection, algorithms, and certificate trust.
- Distinguish transport-level TLS/mTLS from message-level signatures/encryption.
- Ensure business-critical elements are actually covered by signatures and processed accurately, avoiding XML signature wrapping bugs.
- Never arbitrarily reserialize signed XML; canonicalization and signature references must be handled cleanly by the security stack.
- When certificates expire or keys/algorithms rotate, test legacy clients against the rollout schedule.
- Never expose private keys, stack traces, SQL, or internal secrets in SOAP Faults or logs.

Spring-WS integrates interceptors and WSS4J, yet using SOAP/XSD does not automatically enable security controls. Test signed messages with actual partner clients.

## 16. Pre-Publication Contract Checklist

- [ ] Namespaces, QNames, and `elementFormDefault` are consistent and prefix-independent.
- [ ] XSD uses only features verified across all target platforms.
- [ ] Document/literal WSDL clearly defines request/response global elements, `wsdl:part`, and bindings.
- [ ] ID, decimal, dateTime, and locale/timezone rules are explicitly documented.
- [ ] `minOccurs`, `nillable`, empty strings, and empty lists have unambiguous semantics.
- [ ] `xs:sequence`, `xs:choice`, and `maxOccurs` are tested with real codegen tools.
- [ ] XSD/WSDL imports resolve cleanly in CI and partner environments.
- [ ] New status/error codes have compatibility and fallback strategies.
- [ ] SOAP Faults, validation, timeouts, retries, and idempotency are clearly separated.
- [ ] XML parsers, WS-Security, and certificates are configured and tested against policy.
- [ ] Cross-platform test matrix (Java/.NET/other) passes with real XML messages.
- [ ] Every contract change is evaluated against legacy clients with a clear versioning plan.

## 17. Applied Exercises

**Exercise 1 — Analyzing XML Errors:** Based on `invoice-v1.xsd`, craft a request missing `invoiceId`, a misordered response, a response containing amount `1.200,50`, and a response containing `note xsi:nil="true"`. Predict and explain schema validation results.

**Exercise 2 — Comparing Codegen:** Generate Java/JAXB and .NET clients from the same WSDL. Serialize `note` in absent, nil, and empty states; save and compare the resulting XML. If behavior diverges from the contract, adjust bindings or simplify the schema.

**Exercise 3 — Designing a New Version:** Add status `PARTIALLY_PAID` and field `settledAt`. List affected clients, propose fallbacks, identify which edits require a new namespace version, and write the necessary contract tests.

**Exercise 4 — Security Verification:** Use a real client to test XML signatures, certificate validity windows, wrong namespaces, and invalid timestamps per agreed policy; distinguish XSD errors, SOAP binding errors, and WS-Security errors.

## 18. Conclusion

An interoperable XSD is an **accurately defined XML contract whose mapping is predictable across target platforms and proven through real SOAP testing**. Choices around namespaces, decimal types, dateTime, `xs:sequence`, `minOccurs`, and `nillable` directly govern stability across Java/JAXB, .NET, and other SOAP clients.

In Spring-WS, contract-first design decouples XSD/WSDL from endpoint implementation, enabling controlled JAXB mapping, SOAP Fault handling, interceptors, and WS-Security. Disciplined versioning, cross-platform regression tests, and security policy verification keep contracts running reliably as integrated systems evolve.
