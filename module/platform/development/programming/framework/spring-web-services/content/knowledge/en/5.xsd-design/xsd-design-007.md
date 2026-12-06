# Constraining Types with Enumeration, Pattern, Length, and Value Ranges

When designing SOAP services **contract-first** with **Spring Web Services (Spring-WS)**, the XSD (XML Schema Definition) describes the structure and data rules that both client and server must follow. If you use bare `xs:string` for every code, status, and amount, XML can be syntactically valid yet carry meaningless business values. XSD lets you **restrict a simple type** using `xs:restriction` and *facets* such as `xs:enumeration`, `xs:pattern`, `xs:length`, `xs:minLength`, `xs:maxLength`, `xs:minInclusive`, `xs:maxExclusive`, `xs:totalDigits`, and `xs:fractionDigits`.

This lesson belongs to the **XSD Design** chapter and focuses on picking suitable facets, combining them into a clean XML contract, testing valid and invalid values, and understanding the impact when the contract maps to JAXB, endpoints, SOAP clients, SOAP Faults, and interceptors. Examples primarily use **XSD 1.0** to match common enterprise Java/SOAP stacks.

## 1. Why Constrain Data Directly in the XSD?

Suppose an order-creation service receives a request:

```xml
<ord:CreateOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
  <ord:quantity>2</ord:quantity>
  <ord:unitPrice>1250000.00</ord:unitPrice>
  <ord:currency>VND</ord:currency>
</ord:CreateOrderRequest>
```

If all fields were `xs:string`, a request with `quantity=abc`, `currency=XYZ`, or `unitPrice=-100` would pass an overly loose XSD structure. Developers would have to re-validate every rule in the endpoint, clients would struggle to know which values are accepted, and integration bugs would surface only at runtime.

Thoughtful constraint design brings these benefits:

- **Machine-checkable contract:** partners can validate messages before sending; the server can block bad payloads at the XSD layer.
- **Less ambiguity across languages:** Java, .NET, and other SOAP clients see the exact same value domains and formats.
- **Cleaner JAXB codegen:** type names, datatypes, and some enumerations can map into dedicated classes or enums during code generation.
- **Early failure reporting:** malformed order IDs, out-of-range quantities, or unsupported statuses are caught before touching data stores.
- **Foundation for compatibility testing:** modifying facets can invalidate old requests, requiring explicit versioning plans.

However, **XSD does not replace all business validation**. An amount matching `xs:decimal` within XSD bounds can still exceed a customer's credit limit, or a structurally valid order can duplicate an ID already in the database.

## 2. Mechanism of `xs:simpleType` and `xs:restriction`

A *simple type* describes a single atomic value such as a string, number, date, or list/union type. A **restricted type** builds on a base type with facets that narrow the accepted value set:

```xml
<xs:simpleType name="QuantityType">
  <xs:restriction base="xs:integer">
    <xs:minInclusive value="1"/>
    <xs:maxInclusive value="500"/>
  </xs:restriction>
</xs:simpleType>
```

Here:

- `QuantityType` is the type name defined in the current schema.
- `base="xs:integer"` states that the value must be an integer per XSD rules before checking range bounds.
- `minInclusive=1` accepts **1**; `maxInclusive=500` accepts **500**.
- `0`, `501`, and `2.5` are invalid for `QuantityType`.

To use the type, declare `<xs:element name="quantity" type="ord:QuantityType"/>` in a schema where `xmlns:ord` points to `targetNamespace`. A named top-level type can be reused across multiple elements; an *anonymous* inline type inside an element applies only to that site.

```mermaid
flowchart TD
    A["Base type: xs:integer"] --> B["xs:restriction"]
    B --> C["minInclusive = 1"]
    B --> D["maxInclusive = 500"]
    C --> E["QuantityType"]
    D --> E
    E --> F["Valid: 1, 2, 500"]
    E --> G["Invalid: 0, 501, 2.5"]
```

**Distinguish two concepts:** an XML document can be *well-formed* because its tags open and close cleanly, yet *XSD-invalid* because `quantity` falls outside the allowed range. XSD validation is a separate step after XML parsing.

### 2.1. The Base Type Determines Which Facets Make Sense

| Base Type | Commonly Used Facets | Purpose |
| --- | --- | --- |
| `xs:string`, `xs:normalizedString`, `xs:token` | `length`, `minLength`, `maxLength`, `pattern`, `enumeration` | Codes, names, formatted strings, finite value sets. |
| `xs:integer`, `xs:decimal` | `minInclusive`, `maxInclusive`, `minExclusive`, `maxExclusive`, `enumeration`; decimals also support `totalDigits`, `fractionDigits` | Quantities, limits, prices, rates. |
| `xs:date`, `xs:dateTime` | `min*`, `max*` bounds, `enumeration`, `pattern` where appropriate | Valid contract date/time windows. |
| `xs:token` | `enumeration`, `pattern`, length facets | Statuses or codes that do not need extra whitespace preserved. |

Not every facet works with every type. For instance, `maxLength` is not the right way to bound `xs:integer` values; use `maxInclusive`/`maxExclusive`. Conversely, `minInclusive` is not used to require a customer name to be at least two characters; use `minLength`.

## 3. `xs:enumeration` — Permitted Value Lists

An **enumeration** defines a finite, explicit list of values. It is the natural choice for order statuses, transaction types, currency codes, or supported action codes.

```xml
<xs:simpleType name="CurrencyCodeType">
  <xs:restriction base="xs:token">
    <xs:enumeration value="VND"/>
    <xs:enumeration value="USD"/>
  </xs:restriction>
</xs:simpleType>
```

| Received Value | Result | Reason |
| --- | --- | --- |
| `VND` | Valid | Present in the list. |
| `USD` | Valid | Present in the list. |
| `EUR` | Invalid | Not listed in this enumeration, even though it is a real currency code. |
| `vnd` | Invalid | Case mismatch against `VND`. |
| ` VND ` | Can be valid with base `xs:token` | `xs:token` normalizes whitespace via `whiteSpace=collapse` before value evaluation. |

Why choose `xs:token` for codes? It trims leading/trailing whitespace and collapses internal whitespace runs per XSD rules. If a contract requires **rejecting extra whitespace even in raw XML**, `xs:token` may be too permissive; select a base type and validation policy aligned with `whiteSpace`.

Another status type:

```xml
<xs:simpleType name="OrderStatusType">
  <xs:restriction base="xs:token">
    <xs:enumeration value="NEW"/>
    <xs:enumeration value="ACCEPTED"/>
    <xs:enumeration value="REJECTED"/>
  </xs:restriction>
</xs:simpleType>
```

If the system later adds `PENDING_REVIEW`, that is a **contract change**: an older client generated with a static JAXB enum or .NET code from the previous XSD may fail to handle the new value in a response. Never assume adding an enumeration entry is completely backward-compatible.

**Note on numeric types:** enumerations operate on the base type's value space, not purely raw text. For example, decimal forms `1.0` and `1.00` represent the same `xs:decimal` value; if you need to mandate exact decimal digits in XML text, distinguish lexical formatting from numeric value.

## 4. `xs:pattern` — String Formatting Rules

Patterns are commonly used for order IDs, customer codes, business reference numbers, or structured strings. For example, an ID formatted like `WEB-20261127-0042`: three uppercase ASCII letters, hyphen, eight digits, hyphen, four digits.

```xml
<xs:simpleType name="ClientOrderIdType">
  <xs:restriction base="xs:token">
    <xs:length value="17"/>
    <xs:pattern value="[A-Z]{3}-[0-9]{8}-[0-9]{4}"/>
  </xs:restriction>
</xs:simpleType>
```

Length is calculated as: `3 + 1 + 8 + 1 + 4 = 17` characters. Valid examples: `WEB-20261127-0042`, `APP-20261015-0001`. Invalid examples: `web-20261127-0042`, `WEB-20261127-042`, `WEB_20261127_0042`.

### 4.1. XSD Patterns Differ from Java/JavaScript Regex

| Topic | XML Schema Regex | Notes for Contract Authors |
| --- | --- | --- |
| Full-value match | XSD patterns constrain the **entire string** to match. | Do not add anchors `^` and `$` as in other regex engines; those symbols do not carry anchor semantics in XSD regex. |
| Quantifiers | `?`, `*`, `+`, `{n}`, `{m,n}` | Useful for optional segments and repetition counts. |
| Character classes | `[A-Z]`, `[0-9]`, supported Unicode classes | Use `[0-9]` if you strictly want ASCII digits; do not assume shorthands like `\d` match only ASCII. |
| Advanced regex features | Syntax is not identical to Java `Pattern`/PCRE. | Avoid lookahead, lookbehind, or Java-style non-capturing groups unsupported in XSD. |
| XML escaping | Patterns sit inside XML attribute values. | `&` must be written `&amp;`, and `<` must be written `&lt;` if present in the attribute. |
| Whitespace | The base type defines its `whiteSpace` facet. | Pattern checks the value after corresponding normalization steps. |

Example pattern matching priority codes `PRIO-001` through `PRIO-999` **syntactically**:

```xml
<xs:pattern value="PRIO-[0-9]{3}"/>
```

This pattern also matches `PRIO-000`, so if business rules forbid zero, adjust the regex expression or validate at another layer. A complex-looking pattern does not guarantee every business rule is captured.

### 4.2. Be Careful When Combining Multiple Patterns

Within **a single `xs:restriction` step**, multiple `xs:pattern` elements combine with **OR** (matching any one of the expressions), not always AND:

```xml
<xs:simpleType name="ExternalCodeType">
  <xs:restriction base="xs:token">
    <xs:pattern value="WEB-[0-9]{4}"/>
    <xs:pattern value="POS-[0-9]{4}"/>
  </xs:restriction>
</xs:simpleType>
```

This type accepts `WEB-1234` **or** `POS-1234`. If you derive another type from `ExternalCodeType` and add a new pattern, pattern constraints from **different restriction steps** must all be satisfied simultaneously. Use clear type names and sample test fixtures to avoid confusion when extending schemas.

**Limitation of patterns:** A pattern can enforce the shape of `20261127` as eight digits, yet cannot ensure it is a real calendar date (such as rejecting February 31). When calendar semantics are needed, consider `xs:date` or additional business validation.

## 5. `xs:length`, `minLength`, `maxLength` — Controlling Length

The three facets have distinct meanings:

| Facet | Condition | Example |
| --- | --- | --- |
| `xs:length value="17"` | Length **equals** 17 | Fixed-format client order ID. |
| `xs:minLength value="2"` | At least 2 characters | Recipient name. |
| `xs:maxLength value="80"` | At most 80 characters | Contract cap on name field. |

Example for recipient name:

```xml
<xs:simpleType name="CustomerNameType">
  <xs:restriction base="xs:normalizedString">
    <xs:minLength value="2"/>
    <xs:maxLength value="80"/>
  </xs:restriction>
</xs:simpleType>
```

`xs:normalizedString` replaces TAB, CR, and LF with spaces per `whiteSpace=replace`; unlike `xs:token`, it **does not collapse** consecutive spaces or trim leading/trailing spaces. Thus `minLength=2` only guarantees post-normalization length, **not that real letters exist**. Two spaces pass the length check yet are not a valid name; add appropriate supplementary rules.

### 5.1. Do Not Measure Length in UTF-8 Bytes or `String.length()`

In XSD string types, `length` counts XML characters, not UTF-8 byte count. For instance, `Hà` has two Unicode characters yet typically takes more than two UTF-8 bytes. A non-BMP emoji takes four UTF-8 bytes and two Java `char`s (`String.length() == 2` for that single emoji), whereas the schema does not count it as two XML characters.

Also distinguish *Unicode characters* from *user-perceived characters*: a single letter can be represented using combining code points. If business rules count grapheme clusters (visible characters), XSD facets may diverge from UI rules; specify additional application checks where needed.

### 5.2. Length and Pattern Control Orthogonal Dimensions

`xs:length` does not restrict which characters appear; `xs:pattern` does not always replace length limits. Combine them when warranted:

```xml
<xs:restriction base="xs:token">
  <xs:length value="17"/>
  <xs:pattern value="[A-Z]{3}-[0-9]{8}-[0-9]{4}"/>
</xs:restriction>
```

With this pattern, exact length 17 is already implied by the fixed quantifiers. The `length` facet makes the contract explicit and illustrates combining facets; if the pattern changes later, verify both constraints remain consistent.

## 6. `minInclusive`, `maxInclusive`, `minExclusive`, `maxExclusive` — Value Ranges

Range facets operate on the **value ordering** of the base type, not string length.

```xml
<xs:simpleType name="QuantityType">
  <xs:restriction base="xs:integer">
    <xs:minInclusive value="1"/>
    <xs:maxInclusive value="500"/>
  </xs:restriction>
</xs:simpleType>

<xs:simpleType name="UnitPriceType">
  <xs:restriction base="xs:decimal">
    <xs:minExclusive value="0.00"/>
    <xs:maxInclusive value="999999999.99"/>
    <xs:totalDigits value="11"/>
    <xs:fractionDigits value="2"/>
  </xs:restriction>
</xs:simpleType>
```

| Facet | Interpretation | Boundary Check |
| --- | --- | --- |
| `minInclusive=1` | Value ≥ 1 | `1` valid, `0` invalid. |
| `maxInclusive=500` | Value ≤ 500 | `500` valid, `501` invalid. |
| `minExclusive=0.00` | Value > 0 | `0` invalid, `0.01` valid if other facets pass. |
| `maxExclusive=100` | Value < 100 | `99` valid, `100` invalid. |

When designing value ranges, decide explicitly whether endpoints are included. For instance, an amount that must be **strictly greater than 0** should use `minExclusive=0`; quantities from **1 to 500** use `minInclusive=1` and `maxInclusive=500`.

Never specify contradictory bounds leaving no valid values. When deriving by restriction from an already-constrained simpleType, new facets must **narrow** the contract per XSD rules; you cannot widen a base type's bounds via restriction.

### 6.1. Decimals: `totalDigits` and `fractionDigits`

Two facets distinct from min/max:

- `xs:totalDigits` caps the total number of significant digits in an `xs:decimal` value.
- `xs:fractionDigits` caps the maximum number of significant fractional digits per decimal value rules.

With `UnitPriceType` above, `1250000.00` is valid (provided it also satisfies min/max); `12.345` is invalid for having three significant fractional digits; `0` is invalid for violating `minExclusive`; `1000000000` is invalid for exceeding `maxInclusive`.

**Important warning:** `fractionDigits=2` means **at most two decimal places**, not "always print exactly two digits after the decimal point on the wire." `1`, `1.5`, and `1.50` represent valid numeric values in the value space. If a system requires display formatting like `1.50`, presentation formatting is separate from decimal value validity.

For money, prefer `xs:decimal` over `xs:float`/`xs:double` whenever exact decimal arithmetic is needed. Java clients usually map this to `BigDecimal` when generated or configured appropriately. When comparing monetary values, always factor in `currency` and business rounding rules.

## 7. Complete Contract-First XSD Combining Constraints

Below is a **self-contained XSD 1.0 document** for order-creation request/response. Save this schema as `orders.xsd` while practicing:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:ord="urn:example:orders:v1"
           targetNamespace="urn:example:orders:v1"
           elementFormDefault="qualified">

  <!-- Client order ID: e.g. WEB-20261127-0042 -->
  <xs:simpleType name="ClientOrderIdType">
    <xs:restriction base="xs:token">
      <xs:length value="17"/>
      <xs:pattern value="[A-Z]{3}-[0-9]{8}-[0-9]{4}"/>
    </xs:restriction>
  </xs:simpleType>

  <!-- Server-assigned order ID: e.g. ORD-000184 -->
  <xs:simpleType name="OrderIdType">
    <xs:restriction base="xs:token">
      <xs:pattern value="ORD-[0-9]{6}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CustomerNameType">
    <xs:restriction base="xs:normalizedString">
      <xs:minLength value="2"/>
      <xs:maxLength value="80"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="QuantityType">
    <xs:restriction base="xs:integer">
      <xs:minInclusive value="1"/>
      <xs:maxInclusive value="500"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="UnitPriceType">
    <xs:restriction base="xs:decimal">
      <xs:minExclusive value="0.00"/>
      <xs:maxInclusive value="999999999.99"/>
      <xs:totalDigits value="11"/>
      <xs:fractionDigits value="2"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyCodeType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="VND"/>
      <xs:enumeration value="USD"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="PriorityType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="STANDARD"/>
      <xs:enumeration value="EXPRESS"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="OrderStatusType">
    <xs:restriction base="xs:token">
      <xs:enumeration value="NEW"/>
      <xs:enumeration value="ACCEPTED"/>
      <xs:enumeration value="REJECTED"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="CreateOrderRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientOrderId"
                    type="ord:ClientOrderIdType"/>
        <xs:element name="customerName"
                    type="ord:CustomerNameType"/>
        <xs:element name="quantity"
                    type="ord:QuantityType"/>
        <xs:element name="unitPrice"
                    type="ord:UnitPriceType"/>
        <xs:element name="currency"
                    type="ord:CurrencyCodeType"/>
        <xs:element name="priority"
                    type="ord:PriorityType"
                    minOccurs="0"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="CreateOrderResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="orderId"
                    type="ord:OrderIdType"/>
        <xs:element name="status"
                    type="ord:OrderStatusType"/>
        <xs:element name="acceptedTotal"
                    type="ord:UnitPriceType"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

**How to read this:** Every child element in `CreateOrderRequest` and `CreateOrderResponse` belongs to namespace `urn:example:orders:v1` because of `elementFormDefault="qualified"`. Each `xs:element` references a named type so types can be reused and models generated from the same contract.

### 7.1. Valid XML Request Against the Example Schema

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:CreateOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:clientOrderId>WEB-20261127-0042</ord:clientOrderId>
  <ord:customerName>Nguyễn Thị Hà</ord:customerName>
  <ord:quantity>2</ord:quantity>
  <ord:unitPrice>1250000.00</ord:unitPrice>
  <ord:currency>VND</ord:currency>
  <ord:priority>STANDARD</ord:priority>
</ord:CreateOrderRequest>
```

Checking item by item: the order ID is 17 characters matching the pattern, the name satisfies length bounds, quantity lies in [1, 500], unit price is positive within numeric bounds, currency is in the enum, priority is `STANDARD`, and all elements follow `xs:sequence` order.

Valid response example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:CreateOrderResponse xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-000184</ord:orderId>
  <ord:status>ACCEPTED</ord:status>
  <ord:acceptedTotal>2500000.00</ord:acceptedTotal>
</ord:CreateOrderResponse>
```

In practice, these request/response elements are **payloads inside `soap:Body`** of a SOAP Envelope; WSDL uses `document/literal` binding to describe the exchange. When running a validator directly against `orders.xsd` as in Section 9's Java snippet, validate the **standalone payload XML**, rather than passing an entire `soap:Envelope` into a validator that knows only the business namespace.

### 7.2. Rejected Requests

The table below modifies **one field at a time** in the valid request above while leaving everything else unchanged:

| Test Modification | Violated Facet or Rule | Expected Outcome |
| --- | --- | --- |
| `clientOrderId=web-20261127-0042` | `pattern` requires `[A-Z]` | Invalid due to lowercase letters. |
| `clientOrderId=WEB-20261127-042` | `length=17` and `pattern` | Invalid due to missing a digit. |
| `customerName=A` | `minLength=2` | Invalid because too short. |
| `quantity=0` | `minInclusive=1` | Invalid at lower boundary. |
| `quantity=501` | `maxInclusive=500` | Invalid at upper boundary. |
| `quantity=2.5` | Base type `xs:integer` | Invalid even though numerically between 1 and 500. |
| `unitPrice=0` | `minExclusive=0` | Invalid because 0 is excluded. |
| `unitPrice=12.345` | `fractionDigits=2` | Invalid because fractional digits exceed limit. |
| `unitPrice=1000000000` | `maxInclusive=999999999.99` | Invalid for exceeding ceiling. |
| `currency=EUR` | `enumeration` allows only VND/USD | Invalid against example contract. |
| `priority=OVERNIGHT` | `enumeration` allows only STANDARD/EXPRESS | Invalid. |
| Swap `currency` and `unitPrice` order | `xs:sequence` | Invalid even though individual values are valid. |
| Change `xmlns:ord` to another URI | Global element namespace | Matching element not found in schema. |

These cases verify contract constraints—they **do not predict one single SOAP Fault shape**. Exact HTTP status, Fault code, and error text depend on the SOAP stack, interceptors, handlers, and exception resolvers.

## 8. Combining Facets: Evaluation Order and Common Misconceptions

A restriction can combine multiple facets. Values must be valid against the **base type** and simultaneously satisfy **all applicable constraint facets**. For example, `UnitPriceType` must be an `xs:decimal`, strictly greater than 0, at most 999999999.99, and meet digit constraints.

However, several subtleties are easily overlooked:

1. **Whitespace is part of the type system:** `xs:string` preserves whitespace, `xs:normalizedString` replaces TAB/LF/CR with spaces, and `xs:token` collapses whitespace. Raw XML text may therefore be normalized before checking enumeration, pattern, or length.
2. **Patterns use XSD regex semantics:** never blindly copy Java regex `^...$` anchors or lookaheads into `xs:pattern`.
3. **Multiple patterns in one restriction step are ORed:** to impose simultaneous conditions, understand facet/derivation rules rather than listing multiple patterns assuming AND.
4. **Value space differs from lexical form:** for `xs:decimal`, numeric value and lexical string need not match one-to-one; `fractionDigits` does not force serializers to always print two decimal places.
5. **Single-field constraints vs. cross-field constraints:** XSD 1.0 facets cannot directly enforce `quantity * unitPrice <= creditLimit`, database existence of `clientOrderId`, or state-transition rules.
6. **You can accidentally define an unsatisfiable type:** writing a pattern that excludes all enumeration values or setting min above max leaves no valid instance, even if tools flag it at different stages.

XSD 1.1 adds features like `xs:assert` and `xs:alternative` for richer conditions, yet **not every XML Schema validator in Java/Spring-WS stacks supports XSD 1.1 by default**. For enterprise integrations, agree explicitly on the XSD version in the contract; many teams pick XSD 1.0 for interoperability and enforce cross-field checks in the business layer.

## 9. Standalone Java XSD Validation and Spring-WS Integration

### 9.1. Validating an XML Payload with JAXP

Place `orders.xsd` and `request.xml` (from Sections 7 and 7.1) in a test directory. The JAXP snippet below reads a **standalone payload XML file**, not an entire SOAP Envelope:

```java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

public class ValidateOrderXml {
    public static void main(String[] args) throws Exception {
        SchemaFactory factory =
                SchemaFactory.newInstance(
                        XMLConstants.W3C_XML_SCHEMA_NS_URI);

        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        Schema schema = factory.newSchema(new File("orders.xsd"));
        Validator validator = schema.newValidator();

        validator.validate(new StreamSource(new File("request.xml")));
        System.out.println("XML payload is valid against orders.xsd");
    }
}
```

If the request violates a facet or structure, `validate` throws a validation exception—typically `SAXParseException` with line/column info and description. Run this in a compatible Java/JAXP environment. When contracts use `xs:include`/`xs:import` referencing trusted schemas, define external schema policy and resolvers explicitly rather than opening arbitrary network access.

For untrusted inputs, restrict DTD/external entities and external resources, enforce size/depth limits, and verify specific parser settings. XSD validation alone does not replace full **XML security** hardening.

### 9.2. Placing XSD Validation Properly in Spring-WS

In Spring Web Services, you can use **`PayloadValidatingInterceptor`** to validate payloads against an XSD before or after endpoint handling, depending on configuration. Example interceptor setup:

```java
import org.springframework.core.io.ClassPathResource;
import org.springframework.ws.soap.server.endpoint.interceptor.PayloadValidatingInterceptor;

// Illustrative config snippet; register the interceptor
// with Spring-WS via WsConfigurer#addInterceptors.
PayloadValidatingInterceptor interceptor =
        new PayloadValidatingInterceptor();

interceptor.setXsdSchema(new ClassPathResource("xsd/orders.xsd"));
interceptor.setValidateRequest(true);
interceptor.setValidateResponse(true);
```

Register it in Spring-WS's interceptor chain according to your application version/configuration. `setValidateRequest(true)` blocks non-conforming incoming payloads; `setValidateResponse(true)` helps catch schema-invalid server responses during testing. In production, weigh performance overhead and error-response handling. Exact ordering relative to security interceptors, payload mapping, and exception resolvers depends on your configuration.

When the interceptor rejects a payload, the stack produces a SOAP Fault per its rules; inspect SOAP version, HTTP status, Fault structure, and logs to distinguish **schema errors** from business errors. Never assume every `SAXParseException` or validation failure yields the identical `faultcode`/`faultstring` across all Spring-WS versions.

### 9.3. JAXB and Validation Are Two Separate Concerns

When generating code from XSD, enumerations may map to Java enums, `xs:integer` to `BigInteger` or an appropriate integer type, and `xs:decimal` typically to `BigDecimal`. Exact Java types depend on declarations and JAXB bindings.

Crucially, **JAXB marshaling/unmarshaling does not automatically validate all XSD facets**. Never rely on successful JAXB deserialization as proof that `minLength`, `pattern`, or range bounds were honored. To enforce the contract, configure validation explicitly in the Spring-WS pipeline, on the `Unmarshaller`/`Marshaller` with a `Schema` where appropriate, or via a dedicated validation step.

Bean Validation annotations like `@NotBlank`, `@Size`, and `@Pattern` in Java are helpful in the application layer, yet do not guarantee semantic equivalence with XSD facets. For instance, Java `@Pattern` uses a different regex dialect than XSD, and `String.length()` vs. schema length definitions can diverge. Maintain **a shared test suite** to catch discrepancies between XSD and Java.

## 10. How Do Constraint Changes Affect Contract Compatibility?

A contract-first SOAP service typically serves multiple partners generating clients from the WSDL/XSD. Changing facets can break compatibility even when namespaces and element names stay unchanged.

| XSD Change | Common Impact | Recommended Action |
| --- | --- | --- |
| Remove an old `xs:enumeration` value (or restrict further) | Previously valid requests may be rejected. | Treat as a tightening breaking change; assess active clients. |
| Add a new enum value to a response | Older clients with statically generated enums may fail to parse responses. | Plan versioning and agree on extensibility rules. |
| Increase `minLength` from 2 to 5 | Short strings that used to pass now fail. | Audit historical data and partner agreements. |
| Decrease `maxLength` from 80 to 40 | Longer payloads already in production get rejected. | Assess real traffic and XSD versioning. |
| Decrease `maxInclusive` from 500 to 200 | Values 201–500 become invalid. | Check boundaries committed in WSDL/XSD. |
| Change code pattern from `[A-Z]` to `[A-Z0-9]` | Widens permitted input; may affect client code/validation. | Verify business rules and handling across all components. |
| Change type from `xs:string` to `xs:integer` | Changes type and JAXB mapping, heavily breaking compatibility. | Plan a new schema version and migration path. |
| Add a required element `minOccurs=1` | Old requests omitting it become invalid. | Consider making it optional or releasing a new version. |

Compatibility can be **asymmetric**: a newer server accepting an extra value does not ensure older clients understand a new response; a client built from a newer schema may also send inputs outside an older server's bounds.

When updating a contract, build **contract tests** from sanitized production-like samples covering both old and new client/server pairs. For incompatible changes, consider versioning the WSDL/namespace and running parallel deployments rather than silently tightening restrictions in production without notifying partners.

## 11. XSD Constraints in a Secure SOAP Pipeline

A typical processing pipeline runs: HTTP decoding → SOAP XML parsing → SOAP header/security processing → XSD payload validation → JAXB → endpoint/business logic → response. **Actual ordering depends on message factories, interceptors, and security setup**; do not assume one fixed pipeline across all applications.

- **XML security:** parsers must defend against XXE/external entities, entity expansion, and payload size or depth abuse. A pattern or `maxLength` alone does not cap total SOAP envelope size.
- **WS-Security:** SOAP Headers may carry timestamps, tokens, digital signatures, or certificates. Signature verification and XSD validation are distinct steps; a validly signed request can still violate `xs:enumeration`.
- **XML Signature:** canonicalization affects signed bytes; modifying text, namespaces, or serialized XML after signing breaks verification.
- **Error messages:** never emit `faultstring`s containing sensitive data, certificate internals, or stack traces; provide stable business error codes and actionable messages so clients can fix bad payloads.

During integration, log the **schema/contract version, payload QName, violated facet name, and correlation ID** (scrubbed of sensitive data) to separate type errors from SOAP Faults, HTTP gateways, or signature failures.

## 12. Practice Exercises and Design Checklist

Use `orders.xsd` from Section 7 and create copies of `request.xml` starting from the valid request. In each test, keep all other fields unchanged, alter one value, run the JAXP validator, and send the SOAP request to an endpoint with the validation interceptor enabled.

| Test Case | Action | Expected XSD Outcome |
| --- | --- | --- |
| 1 | `quantity=1` then `quantity=500` | Both valid at inclusive bounds. |
| 2 | `quantity=0` and `quantity=501` | Invalid. |
| 3 | `unitPrice=0.01` and `unitPrice=999999999.99` | Valid if no other facets fail. |
| 4 | `unitPrice=0` and `unitPrice=-1` | Invalid due to `minExclusive`. |
| 5 | `unitPrice=12.345` | Invalid due to `fractionDigits`. |
| 6 | `currency=VND`, `USD`, then `EUR` | First two valid, `EUR` invalid. |
| 7 | `clientOrderId=APP-20261231-9999` | Format-valid, though existence/uniqueness requires business checks. |
| 8 | `clientOrderId=app-20261231-9999` | Invalid due to `pattern`. |
| 9 | `customerName=Hà`, then just `A` | `Hà` passes length check, `A` is too short. |
| 10 | Omit `priority` completely | Valid thanks to `minOccurs=0`. |
| 11 | Set `priority=OVERNIGHT` | Invalid due to enumeration. |
| 12 | Set `status=UNKNOWN` in response | Invalid against `OrderStatusType`. |

After observing validation results, answer:

1. If a client sends `<ord:currency> VND </ord:currency>`, how does `xs:token` behave differently from `xs:string`?
2. Why does `xs:fractionDigits=2` not guarantee XML always displays exactly two digits after the decimal point?
3. Why can adding a new response status enum break a client with a generated JAXB enum?
4. If a message has `quantity=2` and `unitPrice=1250000.00` yet the customer lacks sufficient credit limit, is that an XSD error or a business rule error?
5. If the server receives a wrong SOAP Envelope version whose inner payload conforms to the XSD, why can a SOAP Fault still occur before payload validation?
6. Is XSD `maxLength` sufficient to prevent XML parser DoS or XXE attacks? What else is required?

### Contract Design Reminders

- **`enumeration`** defines finite allowed sets; **`pattern`** enforces string formatting; **`length/minLength/maxLength`** control length; **`min/max Inclusive/Exclusive`** bound value ranges.
- Always choose the **right base type** (`xs:token` for codes, `xs:integer` for counts, `xs:decimal` for money) before adding facets.
- When combining facets, account for **whitespace normalization, XSD regex semantics, value vs. lexical form, and compatibility impact**.
- XSD design, payload validation, JAXB mapping, and business validation are related steps that **do not replace one another**.
- In contract-first Spring-WS services, test **schema + WSDL binding + SOAP request/response + interceptors/WS-Security** together to ensure consistent integration.
