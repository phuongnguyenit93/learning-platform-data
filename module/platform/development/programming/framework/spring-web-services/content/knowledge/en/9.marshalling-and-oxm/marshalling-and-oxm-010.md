# Bidirectional Conversion Testing with Contract Boundary Datasets

## 1. Goal: Proving Data Preserves Its Meaning After Every Conversion

In Spring Web Services (Spring-WS), **marshalling** converts a Java object into XML, and **unmarshalling** converts XML into a Java object. With **contract-first** SOAP, we typically use XSD/WSDL as the authoritative contract source, JAXB as the mapping engine, and Spring OXM's `Jaxb2Marshaller` as the bridge to endpoints and SOAP clients.

An easy mistake is assuming **successful marshalling means XSD-valid XML**, and **successful unmarshalling means all message semantics are preserved**. A `BigDecimal` can get the wrong scale; an "absent element" state can collapse into `xsi:nil`; an offset timestamp can silently lose its timezone; a Java list can be empty even though the XSD requires at least one element.

Therefore, beyond testing that "a simple object converts back and forth," you must build **boundary datasets grounded in the XSD** and test in both directions.

This lesson belongs to the **Marshalling and OXM** chapter in the **SPRING_WEB_SERVICES** module. It focuses on JAXB, `Jaxb2Marshaller`, XML Schema validation, endpoints/clients, and compatibility testing for reliable enterprise SOAP integration.

After this lesson, you will be able to:

- Distinguish **Java → XML → Java** from **XML → Java → XML** testing, along with the limitations of each direction.
- Derive boundary cases from an XSD: `minOccurs`, `maxOccurs`, `nillable`, `default`, `fixed`, `enumeration`, `pattern`, `fractionDigits`, `totalDigits`, dates/times, and namespaces.
- Write tests using XSD-generated JAXB bindings and Spring OXM that verify both **values and QNames**.
- Verify that **invalid** data is rejected, including in the Java → XML direction.
- Distinguish valid XML representational differences from **semantic loss**.
- Extend tests up to the SOAP layer, SOAP Faults, and non-Java clients.

## 2. Both Round-Trip Directions Test Different Things

### 2.1. Direction A: Java → XML → Java

Instantiate a JAXB object, marshal it to XML, then unmarshal that XML back into Java.

~~~mermaid
flowchart LR
    A["JAXB object J"] --> B["marshal"]
    B --> C["XML X"]
    C --> D["Validate XSD and QName"]
    D --> E["unmarshal"]
    E --> F["JAXB object J'"]
    F --> G["Compare values and semantics"]
~~~

The desired invariant is:

~~~text
unmarshal(marshal(J)) ≈ J
~~~

Here `≈` means **equivalence under contract semantics**: meaningful fields must be preserved, including root QNames, lists, monetary values, optional/nil fields, and critical date/time information.

This direction catches errors like marshalling the wrong root element, dropping elements, using imprecise numeric types, or asymmetric date/time conversions.

However, **testing only with Java-constructed objects is not enough**: Java objects may be unable to produce special XML states or fail to reflect how external clients actually format XML.

### 2.2. Direction B: XML → Java → XML

Take an XML fixture crafted **independently from the XSD**, unmarshal it to Java, and marshal it back to XML.

~~~mermaid
flowchart LR
    A["XML fixture X"] --> B["Validate XSD"]
    B --> C["unmarshal"]
    C --> D["JAXB object J"]
    D --> E["marshal"]
    E --> F["XML X'"]
    F --> G["Validate XSD + compare XML semantics"]
~~~

The desired invariant is:

~~~text
marshal(unmarshal(X)) ≈ X
~~~

In this direction, **never require byte-for-byte identical XML after round-tripping**. Namespace prefixes, attribute quotes, attribute order, indentation, CDATA, and numeric/date-time formatting can legitimately vary.

The true goals are verifying:

1. Root QName and child QNames are preserved accurately.
2. Data values retain identical meaning per the XSD/application.
3. No elements/attributes required by the contract are lost.
4. Element ordering still obeys `xs:sequence`.
5. The emitted XML remains valid against the XSD.
6. Business-distinct states such as **absent/nil/empty** are not unintentionally collapsed.

### 2.3. The Third Dimension: Invalid Data Must Be Blocked

Beyond the two successful round-trips, test both failure paths:

| Invalid Data | Required Test |
|---|---|
| Partner XML violating the XSD | Unmarshalling with schema validation enabled must reject it or raise a handled error |
| Java object missing a required field or violating a facet | Marshalling with schema validation enabled must reject it, or the pre/post-marshal pipeline must catch it |
| SOAP Body with wrong QName/namespace | SOAP endpoint must never silently process it as a valid request |
| XSD-valid message carrying business-invalid data | Domain validation catches it and returns a contract-compliant business SOAP Fault |

**Key takeaway:** JAXB is a binding tool. Without schema validation configured, JAXB can read or write XML that violates XSD constraints.

## 3. Creating an XSD Contract as the Basis for Boundary Datasets

Let us build a simple `SubmitOrder` service. Its request has constraints that make boundary testing essential:

- `customerId` is a required string.
- `amount` is a monetary decimal with min/max bounds and two fractional digits.
- `currency` accepts only `VND` or `USD`.
- `requestedAt` is an `xs:dateTime`.
- `note` is optional and nillable, capped at 80 characters.
- `item` appears at least once and at most three times.
- `correlationId` is a required attribute.

Illustrative XSD saved at `src/main/resources/xsd/orders-v1.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:ord="urn:example:orders:v1"
    targetNamespace="urn:example:orders:v1"
    elementFormDefault="qualified"
    attributeFormDefault="unqualified">

    <xs:simpleType name="AmountType">
        <xs:restriction base="xs:decimal">
            <xs:totalDigits value="12"/>
            <xs:fractionDigits value="2"/>
            <xs:minInclusive value="0.01"/>
            <xs:maxInclusive value="9999999999.99"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="CurrencyType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="VND"/>
            <xs:enumeration value="USD"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="NoteType">
        <xs:restriction base="xs:string">
            <xs:maxLength value="80"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="QuantityType">
        <xs:restriction base="xs:positiveInteger">
            <xs:maxInclusive value="50"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="OrderItemType">
        <xs:sequence>
            <xs:element name="sku" type="xs:string"/>
            <xs:element name="quantity" type="ord:QuantityType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:complexType name="SubmitOrderRequestType">
        <xs:sequence>
            <xs:element name="customerId" type="xs:string"/>
            <xs:element name="amount" type="ord:AmountType"/>
            <xs:element name="currency" type="ord:CurrencyType"/>
            <xs:element name="requestedAt" type="xs:dateTime"/>
            <xs:element name="note"
                        type="ord:NoteType"
                        minOccurs="0"
                        nillable="true"/>
            <xs:element name="item"
                        type="ord:OrderItemType"
                        minOccurs="1"
                        maxOccurs="3"/>
        </xs:sequence>
        <xs:attribute name="correlationId"
                      type="xs:string"
                      use="required"/>
    </xs:complexType>

    <xs:element name="SubmitOrderRequest"
                type="ord:SubmitOrderRequestType"/>
</xs:schema>
~~~

This contract intentionally keeps constraints straightforward to verify. In production systems, add business checks such as ordering permissions, valid SKUs, supported currencies, or transaction limits.

### 3.1. Valid Baseline XML Case

~~~xml
<ord:SubmitOrderRequest
    xmlns:ord="urn:example:orders:v1"
    correlationId="REQ-001">
    <ord:customerId>C-1001</ord:customerId>
    <ord:amount>125000.50</ord:amount>
    <ord:currency>VND</ord:currency>
    <ord:requestedAt>2026-11-27T09:30:00+07:00</ord:requestedAt>
    <ord:note>Deliver before 17:00 — Đà Nẵng</ord:note>
    <ord:item>
        <ord:sku>BOOK-01</ord:sku>
        <ord:quantity>2</ord:quantity>
    </ord:item>
</ord:SubmitOrderRequest>
~~~

Properties to assert:

| Field | Expectation |
|---|---|
| Root QName | `{urn:example:orders:v1}SubmitOrderRequest` |
| `correlationId` | Unqualified attribute with value `REQ-001` |
| `amount` | Decimal value `125000.50` |
| `currency` | `VND` |
| `requestedAt` | Includes `+07:00` offset |
| `note` | Unicode string with diacritics |
| `item` | Single item with quantity equal to 2 |

**Note:** Unicode characters must be handled consistently in UTF-8. Do not compare raw XML bytes if a marshaller changes entity escaping—such as `&amp;` vs. `&` for the same parsed string value.

## 4. Generating Boundary Datasets Directly from Each Constraint

A thorough test suite does not only try typical mid-range values. For every constraint, include a case **on the valid boundary**, a case **just outside the boundary**, and a case **missing or unexpectedly present**.

### 4.1. Required Fields and Namespace Matrix

| Case | Data | Schema Expectation |
|---|---|---|
| All required fields present | `customerId`, `amount`, `currency`, `requestedAt`, at least one `item` | Valid |
| Missing `customerId` | Omit element | Invalid |
| Missing `correlationId` | Omit attribute | Invalid |
| Empty `customerId` | `<customerId/>` with unconstrained `xs:string` | Valid **per the sample XSD**, though possibly business-invalid |
| Wrong root namespace | `urn:example:orders:v2` | Does not match v1 global element |
| Changed prefix with same URI | `a:SubmitOrderRequest` with same namespace | Valid |
| Wrong `xs:sequence` order | `currency` before `amount` | Invalid |
| `amount xsi:nil="true"` | Element not declared `nillable` | Invalid |

Do not write tests assuming `customerId=""` is always invalid if the XSD only declares `xs:string`. To forbid empty strings, add `xs:minLength` or enforce a matching business rule.

### 4.2. Amount, Precision, and Scale Matrix

The XSD uses `xs:decimal` with `minInclusive=0.01`, `maxInclusive=9999999999.99`, `totalDigits=12`, and `fractionDigits=2`.

| Case | `amount` Value | Expectation |
|---|---:|---|
| M1 | `0.01` | Valid, at minimum |
| M2 | `0.02` | Valid |
| M3 | `125000.50` | Valid |
| M4 | `9999999999.99` | Valid, at maximum |
| M5 | `0` | Invalid, below minimum |
| M6 | `-1.00` | Invalid, below minimum |
| M7 | `10000000000.00` | Invalid, above maximum |
| M8 | `1.231` | Invalid, exceeds two fractional digits |
| M9 | `abc` | Not a valid lexical form for `xs:decimal` |

In Java, prefer `BigDecimal` for currency; avoid `double` when decimal precision is required.

~~~java
BigDecimal exact = new BigDecimal("125000.50");

// Never construct decimal currency with new BigDecimal(0.1):
BigDecimal fromBinary = new BigDecimal(0.1);
~~~

`new BigDecimal(0.1)` captures the binary floating-point approximation of `double`, not exact decimal `0.1`. In tests, use string constructors or `BigDecimal.valueOf(...)` appropriately.

**Crucial detail:** `BigDecimal.equals()` compares `scale` too; `new BigDecimal("1.0")` and `new BigDecimal("1.00")` have equal numeric value (`compareTo() == 0`), yet `equals()` returns false. Decide whether the contract requires **preserving numeric value** or **preserving internal scale conventions**. XSD `fractionDigits` constrains fractional digits in the value space and does not guarantee exact lexical formatting survives a JAXB round-trip.

### 4.3. List and Occurrence Matrix

With `item minOccurs="1" maxOccurs="3"`:

| Case | `item` Count | Expectation |
|---|---:|---|
| L1 | 0 | Invalid |
| L2 | 1 | Valid, lower boundary |
| L3 | 2 | Valid |
| L4 | 3 | Valid, upper boundary |
| L5 | 4 | Invalid |

With `quantity` typed as `positiveInteger` and `maxInclusive=50`, also test:

| Case | `quantity` | Expectation |
|---|---:|---|
| Q1 | 1 | Valid, lower boundary |
| Q2 | 50 | Valid, upper boundary |
| Q3 | 0 | Invalid |
| Q4 | -1 | Invalid |
| Q5 | 51 | Invalid |

XJC typically generates a **live list** for `maxOccurs > 1`:

~~~java
request.getItem().add(orderItem);
~~~

The Java `List` itself does not forbid 0 or 4 items. Without schema validation enabled on marshalling, the marshaller can still emit XML that violates cardinality.

### 4.4. Optional, Nil, Empty, and Populated

The `note` element is declared as:

~~~xml
<xs:element name="note"
            type="ord:NoteType"
            minOccurs="0"
            nillable="true"/>
~~~

Four distinct fixtures:

**`note` omitted:**

~~~xml
<!-- No note element appears inside SubmitOrderRequest -->
~~~

**`note` marked nil:**

~~~xml
<ord:note
    xmlns:ord="urn:example:orders:v1"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

**`note` empty:**

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1"/>
~~~

**`note` with Unicode text:**

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1">Deliver before 17:00 — Đà Nẵng</ord:note>
~~~

With `NoteType` only constraining `maxLength=80`, all four states are XSD-valid. They **can carry distinct business meanings** if the contract defines absent = leave unchanged, nil = clear, empty = set empty string.

When reading XML, a nullable `String` binding can collapse some states into `null`. XJC may generate `JAXBElement<String>` or another wrapper to retain presence and nil state depending on the schema and binding config.

Never assume `getNote() == null` tells you whether the source element was absent or nil. Inspect the actual generated object and, if preserving the distinction matters, write tests that parse XML and assert state both right after JAXB and after the business mapper.

### 4.5. Enumerations and Unknown Values

With `CurrencyType` restricted to two values:

| Input | XSD |
|---|---|
| `VND` | Valid |
| `USD` | Valid |
| `vnd` | Invalid because enums are case-sensitive |
| `EUR` | Invalid under current contract |
| `currency` element absent | Invalid |

When JAXB generates a Java enum, constructing an enum constant outside the Java enum is impossible through normal Java calls. Therefore, to test unknown values like `EUR`, you must use **external XML fixtures**, not just Java objects built from generated classes.

When adding a new currency code to the XSD, compatibility testing must check older clients: they may fail to decode the new enum value in a response even though the new server accepts it.

### 4.6. Dates, Times, and Timezones

The XSD uses `xs:dateTime`, which may include an offset or omit a timezone depending on the value:

~~~xml
<ord:requestedAt>2026-11-27T09:30:00+07:00</ord:requestedAt>
<ord:requestedAt>2026-11-27T02:30:00Z</ord:requestedAt>
<ord:requestedAt>2026-11-27T09:30:00</ord:requestedAt>
~~~

The first two values represent **the exact same absolute instant**. The third value provides no timezone and **must not be assumed to be UTC**.

JAXB generated from `xs:dateTime` typically uses `XMLGregorianCalendar`; some projects add an `XmlAdapter` converting to `OffsetDateTime`, `Instant`, or `LocalDateTime`. Adapters must define explicit policies on timezones and sub-second precision.

Test cases to include:

- Timestamps with positive and negative offsets.
- Midnight/date-rollover boundaries when normalized to UTC.
- Timestamps ending in `Z`.
- Timestamps without a timezone, if permitted by the contract.
- Fractional seconds.
- Invalid lexical forms, such as month 13.

Do not compare two `xs:dateTime` values as strings when verifying they denote the same instant. Conversely, **do not use `Instant` to absorb timezone-less values** unless a business rule explicitly governs that case.

### 4.7. Unicode Strings, Whitespace, and XML Characters

String tests should cover:

- Diacritics and non-ASCII text, e.g. `Delivery in Đà Nẵng`.
- Characters requiring escaping, such as `&` and `<`.
- Whitespace-only strings.
- Empty strings.
- Strings of exact length 80 and 81 characters.
- Non-BMP Unicode characters, if relevant to the contract, to verify code-point length measurement versus Java `String.length()` surrogate pairs.

XML example:

~~~xml
<ord:note xmlns:ord="urn:example:orders:v1">
    Delivery &amp; send e-invoice
</ord:note>
~~~

The unmarshaller returns a string containing the literal `&` character rather than keeping the `&amp;` entity text. Compare **parsed values**. With `xs:maxLength`, XML Schema character counts do not always match Java's `String.length()` for characters represented as surrogate pairs. If such characters matter, align length checks and tests accordingly.

## 5. Organizing Fixtures for Repeatable Tests

A fixture suite should mirror the published XSD, not only objects convenient to construct in Java.

Sample layout:

~~~text
src/test/resources/contract/orders-v1/
├── valid/
│   ├── basic.xml
│   ├── amount-min.xml
│   ├── amount-max.xml
│   ├── items-min.xml
│   ├── items-max.xml
│   ├── note-absent.xml
│   ├── note-nil.xml
│   ├── note-empty.xml
│   ├── unicode.xml
│   └── datetime-offset.xml
└── invalid/
    ├── amount-below-min.xml
    ├── amount-fraction-overflow.xml
    ├── quantity-zero.xml
    ├── items-zero.xml
    ├── items-four.xml
    ├── currency-unknown.xml
    ├── missing-correlation-id.xml
    ├── wrong-namespace.xml
    ├── wrong-sequence.xml
    └── nil-required-field.xml
~~~

This is a **recommended project structure**, not files created by this lesson. Each fixture should carry explicit expectations: valid vs. invalid, and which fields must survive a round-trip.

### 5.1. Avoid Generating Fixtures Solely from JAXB to Test JAXB

If every XML fixture is produced by the very marshaller under test, a QName or adapter bug can appear identically in both directions and leave tests green.

Maintain a set of XML fixtures **authored independently from the XSD/WSDL contract** in version control. For published SOAP services, capture representative partner payloads (scrubbed of sensitive data) and freeze them as regression fixtures.

### 5.2. Test Matrix Instead of Cartesian Explosion

A schema with dozens of fields, each having several boundary states, yields too many combinations if you take the full Cartesian product.

Practical approach:

1. Pick a **valid baseline** fixture.
2. Vary one boundary property at a time for crisp isolation.
3. Add a handful of high-risk combinations, e.g. nil `note` + max `item` count + max `amount`.
4. Use pairwise or property-based testing when many rules interact.
5. Prioritize cases involving money, dates/times, nilability, XML structure, and partner data conversions.

## 6. Configuring Spring OXM with JAXB and Schema Validation

Spring OXM provides `Marshaller` and `Unmarshaller` abstractions; `Jaxb2Marshaller` is the standard JAXB implementation.

Java configuration example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

@Configuration
public class OrderXmlBindingConfig {

    @Bean
    public Jaxb2Marshaller orderMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();

        marshaller.setContextPath(
            "com.example.contract.orders.v1"
        );

        marshaller.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );

        return marshaller;
    }
}
~~~

This assumes XJC generated `SubmitOrderRequestType`, `ObjectFactory`, and related enums into package `com.example.contract.orders.v1`. Imports match Jakarta JAXB; legacy Java EE projects use `javax.xml.bind` and the matching Spring version.

Role of each setting:

- `setContextPath(...)`: initializes `JAXBContext` for the binding package, including element declarations from `ObjectFactory`.
- `setSchema(...)`: supplies the XSD for validation during JAXB marshalling/unmarshalling as supported by the implementation.
- When schemas use `xs:import`/`xs:include`, configure additional schema resources or a schema resolver so the schema compiler locates all dependencies.

**Important:** `Jaxb2Marshaller` does not generate JAXB classes from XSDs at runtime. XJC is a **build-time codegen step**. `Jaxb2Marshaller` converts using existing compiled classes and metadata.

### 6.1. Do Not Confuse OXM Validation with Endpoint Validation

In Spring-WS, `PayloadValidatingInterceptor` validates XML at the SOAP boundary, while `Jaxb2Marshaller#setSchema` provides validation during direct marshalling/unmarshalling.

The two operate at different places. If a test verifies **the marshaller never emits invalid XML**, configure the schema on the marshaller or validate emitted XML with an independent schema validator. If a test verifies **invalid HTTP SOAP requests never enter business logic**, write an integration test covering the interceptor and endpoint.

Never conclude the server enforces schema validation simply because a client-side `Jaxb2Marshaller` has validation enabled.

## 7. Writing XML → JAXB → XML Tests with JUnit 5

Assuming the generated JAXB package contains `ObjectFactory`, `SubmitOrderRequestType`, and accessors matching the XSD.

Example test invoking `Jaxb2Marshaller` directly:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.StringReader;
import java.io.StringWriter;
import java.math.BigDecimal;

import javax.xml.namespace.QName;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;

import jakarta.xml.bind.JAXBElement;

import com.example.contract.orders.v1.SubmitOrderRequestType;

class OrderBindingRoundTripTest {

    private static final String NS = "urn:example:orders:v1";

    private static Jaxb2Marshaller oxm;

    private static final String VALID_XML = """
        <ord:SubmitOrderRequest
            xmlns:ord="urn:example:orders:v1"
            correlationId="REQ-001">
            <ord:customerId>C-1001</ord:customerId>
            <ord:amount>125000.50</ord:amount>
            <ord:currency>VND</ord:currency>
            <ord:requestedAt>2026-11-27T09:30:00+07:00</ord:requestedAt>
            <ord:note>Deliver before 17:00</ord:note>
            <ord:item>
                <ord:sku>BOOK-01</ord:sku>
                <ord:quantity>2</ord:quantity>
            </ord:item>
        </ord:SubmitOrderRequest>
        """;

    @BeforeAll
    static void setUp() throws Exception {
        oxm = new Jaxb2Marshaller();
        oxm.setContextPath("com.example.contract.orders.v1");
        oxm.setSchema(
            new ClassPathResource("xsd/orders-v1.xsd")
        );
        oxm.afterPropertiesSet();
    }

    private static Object unmarshal(String xml) {
        return oxm.unmarshal(
            new StreamSource(new StringReader(xml))
        );
    }

    private static String marshal(Object value) {
        StringWriter out = new StringWriter();
        oxm.marshal(value, new StreamResult(out));
        return out.toString();
    }

    @Test
    void xmlRoundTripPreservesContractMeaning() {
        Object decoded = unmarshal(VALID_XML);

        assertInstanceOf(JAXBElement.class, decoded);

        JAXBElement<?> root = (JAXBElement<?>) decoded;
        assertEquals(
            new QName(NS, "SubmitOrderRequest"),
            root.getName()
        );

        assertInstanceOf(
            SubmitOrderRequestType.class,
            root.getValue()
        );

        SubmitOrderRequestType first =
            (SubmitOrderRequestType) root.getValue();

        assertEquals("C-1001", first.getCustomerId());
        assertEquals("REQ-001", first.getCorrelationId());
        assertEquals(1, first.getItem().size());

        // Compare monetary value without forcing identical BigDecimal scale.
        assertEquals(
            0,
            new BigDecimal("125000.50")
                .compareTo(first.getAmount())
        );

        String xmlAgain = marshal(root);

        Object decodedAgain = unmarshal(xmlAgain);
        JAXBElement<?> rootAgain =
            (JAXBElement<?>) decodedAgain;

        assertEquals(root.getName(), rootAgain.getName());

        SubmitOrderRequestType second =
            (SubmitOrderRequestType) rootAgain.getValue();

        assertEquals(first.getCustomerId(), second.getCustomerId());
        assertEquals(first.getCorrelationId(), second.getCorrelationId());
        assertEquals(first.getItem().size(), second.getItem().size());
        assertEquals(
            0,
            first.getAmount().compareTo(second.getAmount())
        );
    }
}
~~~

This test illustrates invoking the OXM API. In a real project, wire the exact generated package, Spring OXM/JUnit dependencies, and verify accessor names produced by XJC. With XSDs using named complex types for global roots, `JAXBElement<SubmitOrderRequestType>` mapping is typical, though exact output depends on binding customizations.

**Improvements needed before using as a full regression test:** assert `currency`, `requestedAt`, `note`, every `item`, and nil/presence states as well, and validate emitted XML against the XSD as shown next. Comparing only `customerId` and `amount` does not prove the entire contract is preserved.

### 7.1. Why Not Assert Exact XML String Equality?

Input XML may use prefix `ord` while marshalled XML uses `ns2`. Both conform to the contract if the namespace URI matches.

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1"/>
~~~

~~~xml
<ns2:SubmitOrderRequest xmlns:ns2="urn:example:orders:v1"/>
~~~

Never write:

~~~java
assertEquals(originalXml, marshalledXml);
~~~

to judge whether an XML contract passes or fails. Parse the XML, assert QNames, element paths, and values, and validate against the XSD. Use XMLUnit or namespace-aware DOM comparisons for structural equivalence as required by your tests.

### 7.2. Testing a Standalone Root QName

When XJC represents a global element via `JAXBElement`, the factory attaches the element name:

~~~java
ObjectFactory factory = new ObjectFactory();

SubmitOrderRequestType request =
    factory.createSubmitOrderRequestType();

JAXBElement<SubmitOrderRequestType> root =
    factory.createSubmitOrderRequest(request);
~~~

This snippet only instantiates the type and wrapper—**it does not yet produce an XSD-valid object** because required fields remain empty. When testing Java → XML, populate all required fields before marshalling.

If you marshal `SubmitOrderRequestType` directly and the class lacks `@XmlRootElement`, JAXB will report missing root mapping. That is an element QName metadata error, distinct from an XSD facet failure.

## 8. Writing Java → XML → Java Tests from Boundary Data

You must test Java-constructed objects, not only objects unmarshalled from fixtures.

Example building a request at valid boundary values:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;

import javax.xml.datatype.DatatypeFactory;
import jakarta.xml.bind.JAXBElement;

import com.example.contract.orders.v1.ObjectFactory;
import com.example.contract.orders.v1.OrderItemType;
import com.example.contract.orders.v1.SubmitOrderRequestType;
import com.example.contract.orders.v1.CurrencyType;

ObjectFactory f = new ObjectFactory();

SubmitOrderRequestType order = f.createSubmitOrderRequestType();

order.setCustomerId("C-EDGE");
order.setAmount(new BigDecimal("0.01"));
order.setCurrency(CurrencyType.VND);
order.setRequestedAt(
    DatatypeFactory.newInstance().newXMLGregorianCalendar(
        "2026-11-27T09:30:00+07:00"
    )
);
order.setCorrelationId("REQ-EDGE");

OrderItemType line = f.createOrderItemType();
line.setSku("SKU-1");
line.setQuantity(BigInteger.ONE);

order.getItem().add(line);

JAXBElement<SubmitOrderRequestType> root =
    f.createSubmitOrderRequest(order);
~~~

This assumes XJC generated `CurrencyType`, getters/setters, and factory methods as illustrated. `xs:positiveInteger` typically maps to `BigInteger` and `xs:dateTime` to `XMLGregorianCalendar` without customizations. Projects using `XmlAdapter` will have different method signatures.

Continuing:

~~~java
String xml = marshal(root);
Object decoded = unmarshal(xml);

assertInstanceOf(JAXBElement.class, decoded);

JAXBElement<?> resultRoot = (JAXBElement<?>) decoded;
assertEquals(
    new QName("urn:example:orders:v1", "SubmitOrderRequest"),
    resultRoot.getName()
);

SubmitOrderRequestType result =
    (SubmitOrderRequestType) resultRoot.getValue();

assertEquals(
    0,
    new BigDecimal("0.01").compareTo(result.getAmount())
);
assertEquals(1, result.getItem().size());
assertEquals(
    BigInteger.ONE,
    result.getItem().get(0).getQuantity()
);
~~~

This exercises the Java → XML → Java direction using **minimum amount, minimum quantity, and minimum item count**.

### 8.1. Never Confuse "Marshalled Without Error" with "Valid Object"

An object configured as:

~~~java
order.setAmount(new BigDecimal("0.001"));
order.getItem().clear();
~~~

violates both `fractionDigits=2` and `minOccurs=1`. Standard JAXB binding classes allow setting these values freely. Without a `Schema` attached to `Jaxb2Marshaller`, marshalling can still succeed and emit XML.

Once `setSchema(...)` is configured, write a test asserting that marshalling rejects it or raises a validation error. In production, pair schema validation with domain validation before constructing responses.

## 9. Testing Invalid XML with a Negative-Case Matrix

In Java, use standalone XML fixtures to supply values impossible or awkward to construct with generated enums/classes.

Three invalid XML fragments, each placed inside a complete `SubmitOrderRequest` with all other fields valid:

~~~xml
<!-- Violates minInclusive -->
<ord:amount xmlns:ord="urn:example:orders:v1">0</ord:amount>
~~~

~~~xml
<!-- Violates fractionDigits -->
<ord:amount xmlns:ord="urn:example:orders:v1">1.231</ord:amount>
~~~

~~~xml
<!-- Violates enumeration -->
<ord:currency xmlns:ord="urn:example:orders:v1">EUR</ord:currency>
~~~

JUnit 5 can use parameterized tests when testing multiple fixtures:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.oxm.XmlMappingException;

class InvalidContractXmlTest {

    // Reuses the XML reader helper and schema-configured
    // Jaxb2Marshaller from the test setup above.

    @ParameterizedTest
    @ValueSource(strings = {
        "invalid/amount-below-min.xml",
        "invalid/amount-fraction-overflow.xml",
        "invalid/currency-unknown.xml",
        "invalid/items-four.xml",
        "invalid/wrong-namespace.xml"
    })
    void rejectsXmlOutsideContract(String fixtureName) {
        String xml = readFixture(fixtureName);

        assertThrows(
            XmlMappingException.class,
            () -> unmarshal(xml)
        );
    }
}
~~~

**The code above is an illustrative skeleton**, assuming the test class provides shared `readFixture(...)` and `unmarshal(...)` helpers and catches Spring OXM's `XmlMappingException`. It is not a standalone runnable class as-is. In a real project, wire the fixture loader and verify exact exception types for your Spring/JAXB version. When errors trigger before the OXM layer (such as in the XML parser), the exception type may differ; integration tests should assert the exception at the exact layer your application guarantees.

Do not merely assert "any exception was thrown": once the framework setup is stable, verify the failure actually stems from **the targeted XSD violation**, not a missing file, broken classpath, or misconfigured JAXB context.

### 9.1. Testing Invalid Java Objects on Marshalling

Beyond negative XML tests, test Java objects that cannot validly appear in contract payloads.

Example:

~~~java
SubmitOrderRequestType invalid =
    factory.createSubmitOrderRequestType();

invalid.setCustomerId("C-1001");
invalid.setAmount(new BigDecimal("0.001")); // Violates fractionDigits
invalid.setCurrency(CurrencyType.VND);
// Assumes requestedAt/correlationId are set validly
// while the item list remains empty.

JAXBElement<SubmitOrderRequestType> root =
    factory.createSubmitOrderRequest(invalid);
~~~

When outbound schema validation is enabled, a test should require rejection. Keep all other fields valid when **isolating** `fractionDigits` specifically; making multiple fields invalid at once works for coarse integration checks, yet obscures which constraint actually rejected the payload first.

### 9.2. Verifying Exact Element Order

With `xs:sequence`, incoming XML must follow the declared element order. Without schema validation, an application can read and construct objects without noticing swapped elements in certain binding setups.

When contract-testing:

- Pass an XML fixture in the right order and assert valid.
- Pass an XML fixture swapping `currency` and `amount` and assert invalid.
- Marshal a populated object and assert the emitted XML obeys `xs:sequence`.
- When using custom adapters or handwritten JAXB classes, verify `@XmlType(propOrder=...)` accordingly.

## 10. Semantic Comparison Instead of Byte-Level Comparison

The goal of a round-trip test suite is catching **genuine data loss**. Depending on the data type, the right comparison differs.

| Data Type | What to Assert | Assumption to Avoid |
|---|---|---|
| QName | Namespace URI + local name | Requiring identical prefixes |
| `xs:decimal` | Numeric equality `BigDecimal.compareTo()==0` | Requiring `equals()` when scale differs |
| DateTime with offset | Instant or offset per contract policy | Requiring identical format strings |
| DateTime without timezone | Date/time components and absent-timezone state | Silently assuming UTC |
| `xs:sequence` | Element order matches schema | Assuming Java field declaration order matches automatically |
| Lists | Item count, order, and each item's fields | Replacing List with Set/Map that loses duplicates or order |
| `minOccurs=0` | Absent state if business logic distinguishes it | Assuming `null` always means absent |
| `nillable=true` | Nil state if business logic distinguishes it | Treating nil identically to empty string |
| String | Parsed Unicode string | Requiring identical entity escaping/CDATA |
| Attributes | QName and attribute value | Requiring preserved attribute order |
| Namespaces | Correct URI for root and child elements | Expecting all children to share the exact same prefix |

### 10.1. Structural XML Comparison

One option is using XMLUnit with namespace-aware comparison. Still, explicitly define what may be ignored: inter-element whitespace can usually be ignored outside mixed content, whereas **meaningful whitespace inside text nodes** must not be stripped carelessly.

For example, two XML documents equivalent by QName:

~~~xml
<ord:SubmitOrderRequest xmlns:ord="urn:example:orders:v1" correlationId="REQ-1">
    <!-- Child element content -->
</ord:SubmitOrderRequest>
~~~

~~~xml
<r:SubmitOrderRequest xmlns:r="urn:example:orders:v1" correlationId="REQ-1">
    <!-- Child element content -->
</r:SubmitOrderRequest>
~~~

When testing `xsi:nil`, never strip the `xsi:nil` attribute from comparisons if it carries business meaning. When testing XML signatures/WS-Security, use proper canonicalization and signature verification rules rather than ordinary semantic XML diffing.

### 10.2. Watch Out for `default`/`fixed` Changing Observed Values

In XSD, `default` and `fixed` affect effective post-validation infoset (PSVI) values under schema-aware processing. An **absent** optional element **is not automatically inserted into XML** merely because it has a `default`. A present-but-empty element can receive its default value; for an optional attribute with `default`, the effective value can be supplied when the attribute is omitted.

Therefore, in round-trip tests clarify:

- Do you want to preserve **XML occurrence** or only the **effective value**?
- Does schema validation feed PSVI into JAXB?
- Do generated bindings and adapters materialize defaults in Java?

Never assume enabling `Jaxb2Marshaller#setSchema` populates every `default`/`fixed` value into Java objects identically across all runtimes. Write dedicated fixtures for absent fields versus present-but-empty fields.

## 11. When to Test at the SOAP Layer

Direct OXM tests exercise XML payloads or JAXB objects. They do not verify the full SOAP Envelope, HTTP `Content-Type`, `SOAPAction`, interceptors, SOAP Faults, or WS-Security.

At the Spring-WS endpoint layer, the full flow is typically:

~~~mermaid
flowchart TD
    A["SOAP client sends XML"] --> B["MessageDispatcherServlet"]
    B --> C["Envelope / Header / QName"]
    C --> D["PayloadValidatingInterceptor"]
    D --> E["JAXB unmarshal"]
    E --> F["Spring-WS @Endpoint"]
    F --> G["Domain validation"]
    G --> H["JAXB marshal response"]
    H --> I["SOAP Envelope / HTTP response"]
~~~

For a valid request:

1. Envelope SOAP version must match configuration.
2. Payload root QName must match `@PayloadRoot`.
3. XML payload must pass XSD validation.
4. JAXB must preserve key values.
5. Business logic returns the expected data.
6. Response marshals into XML matching QName/XSD and SOAP binding.

For invalid requests, verify the **SOAP Fault** aligns with the SOAP version and exception resolver/interceptor setup. For instance, SOAP 1.1 uses `faultcode`/`faultstring`; SOAP 1.2 uses `Code`/`Reason`. Never surface raw Java exceptions exposing stack traces or secrets inside Faults.

### 11.1. One Test Must Prove Business Logic Never Runs on Schema-Invalid Requests

If using `PayloadValidatingInterceptor`, an important acceptance test sends a request missing a required element and asserts:

- An appropriate SOAP/schema Fault is returned.
- The endpoint does not execute the invalid command.
- The service neither persists an order nor triggers side effects.
- No misleading success response is sent back to the client.

This provides guarantees beyond marshaller unit tests that merely assert an exception.

### 11.2. Testing with an Independent Client

When both client and server share **the exact same generated JAXB classes**, both sides can share the same mapping bug and still pass round-trips.

To avoid false confidence:

- Maintain XML fixtures authored from the published XSD/WSDL contract.
- Use a .NET client, standalone JAX-WS client, or non-Java SOAP tool to send requests and parse responses.
- Verify namespaces, nil handling, lists, enums, amounts, and dates/times on both sides.
- Test backward compatibility with older clients hitting the newer server.
- With WS-Security, verify signatures/certificates and XML canonicalization after any binding change.

## 12. How Should the Test Suite Be Layered?

A balanced strategy for a Spring-WS project:

| Layer | Tests | Objective |
|---|---|---|
| XSD | Compile schemas and validate fixtures | Self-consistent contract; accepts valid and rejects invalid |
| JAXB/OXM | Java → XML → Java | Preserves fields, QNames, precision, lists, and nil |
| JAXB/OXM | XML → Java → XML | Preserves external XML semantics and XSD validity |
| Mapper/domain | JAXB binding ↔ domain command | Preserves business intent, especially absent/nil/empty |
| Spring-WS endpoint | SOAP XML via dispatcher/interceptors | Routing, validation, Faults, contract-compliant responses |
| SOAP client | `WebServiceTemplate` + transport | Media types, action, timeouts, XML responses, faults |
| Interoperability | Non-Java / independent stack client | Avoids JAXB-specific assumptions or single-implementation blind spots |

You do not need to run every single test over live HTTP. Unit/integration tests at the OXM layer execute fast and cover extensive boundary cases. A smaller suite of SOAP endpoint smoke/integration tests catches binding, interceptor, and WSDL issues invisible to OXM tests.

## 13. When Tests Fail, Diagnose at the Right Layer

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| Missing `@XmlRootElement` | Marshalling a named type without a root QName | Use `ObjectFactory` to build `JAXBElement` or a proper root class |
| Unexpected element | Wrong root namespace/local name | Compare QNames, `JAXBContext`, and XSD version |
| Unmarshal succeeds, but `amount` is wrong | Adapter uses `double`, scale/rounding mismatch | Inspect generated types; compare with `BigDecimal` |
| Absent/nil `note` collapsed | Binding does not track presence | Inspect XJC output, `JAXBElement`, and mapper |
| Empty `item` list still marshals | Validation disabled or XSD not loaded | Verify `setSchema` and validate emitted output |
| Prefix change breaks test | Test performs raw XML string comparison | Compare QNames and XML semantics |
| DateTime shifts by a day | Wrong offset/UTC conversion | Check instant, offset, and timezone policy |
| Schema reports undefined type | Unresolved import/include | Verify XSD files and schema resolver |
| Client sends new enum, server fails to read | Client/server XSD or bindings out of sync | Align WSDL/XSD versions and migration plan |
| JAXB tests pass, SOAP still fails | SOAP Envelope/`Content-Type`/Action/Fault mismatch | Test through `MessageDispatcherServlet` and transport |
| XSD-valid XML fails authorization | XSD does not enforce business or security rules | Check domain validation and WS-Security |

### 13.1. The Failure May Be Bad Data, Not the Marshaller

If a request sends `currency=EUR` when the XSD allows only `VND`/`USD`, unmarshalling failure with validation enabled is the **expected behavior**. Never disable schema validation just to make a test pass unless the contract itself officially changed and is properly versioned.

### 13.2. The Failure May Be an Overly Brittle Test

If marshalled XML swaps prefix `ord` for `ns2` while preserving the exact QName, a failing byte-comparison test is a bug in the **test assertion**. Tests should assert contract semantics and XML Schema validity, not force implementations to retain arbitrary formatting.

### 13.3. The Failure May Be an Overly Permissive Test

If you merely assert `unmarshal(marshal(object))` throws no exception, an object with an empty `item` list or invalid `amount` scale can pass when XSD validation is off.

Adding field-by-field value assertions, QName checks, and negative cases separates "the binding runs" from "the binding honors the contract."

## 14. Operationalizing Tests in the Release Pipeline

Run the contract regression suite whenever:

- XSD/WSDL files are edited.
- XJC/JAXB runtime or Spring-WS versions change.
- Mappers, `XmlAdapter`s, validation interceptors, or `ObjectFactory`/binding customizations change.
- SOAP clients upgrade or switch integration tooling.
- Handling of currency, timezones, nil/optional fields, or enums changes.

In CI checks:

1. Verify XSDs compile cleanly with zero missing imports.
2. Run all valid and invalid fixtures.
3. Run bidirectional round-trips with semantic comparisons.
4. Run SOAP endpoint/response/Fault tests.
5. Run a representative interoperability test suite whenever protocols or bindings change.
6. If a breaking change surfaces, manage namespace/WSDL versioning and migration rather than weakening tests to pass.

Archive **published WSDLs/XSDs** alongside fixtures to catch unintended contract drift that breaks older clients. When deriving fixtures from production traffic, anonymize customer data and never commit tokens, signatures, or private keys into fixtures.

## 15. Comprehensive Practice Exercise

For section 3's `SubmitOrderRequest` XSD, build a minimal test suite covering:

1. **Baseline:** all required fields populated, one item, `note` with Unicode text.
2. **Amount boundaries:** `0.01`, `9999999999.99`, `0`, `-1`, `1.231`.
3. **List boundaries:** 0, 1, 3, 4 items; quantities 1, 50, 0, 51.
4. **Optional/nil:** `note` absent, nil, empty, and populated.
5. **DateTime:** one `+07:00` value, one `Z` value representing the same instant, and one offset-less value if permitted by the contract.
6. **QName:** prefix swap passes; v2 target namespace fails against v1 schema.
7. **Schema structure:** omit `correlationId`, swap element order, send nil for `amount`.
8. **Bidirectional:** build Java objects at valid boundaries and marshal/unmarshal; use independent XML fixtures and unmarshal/marshal.
9. **SOAP integration:** send an XSD-invalid request through Spring-WS; verify the SOAP Fault and confirm the endpoint never runs business logic.
10. **Independent client:** use a tool that does not share the server's JAXB classes to send requests and read valid responses.

For every case, record three details: **input data**, **XSD expectation**, and **post-JAXB/domain-mapper expectation**. Define "pass" explicitly rather than merely checking that no exception was thrown.

## 16. Checklist Before Accepting an OXM Change

- [ ] Target XSD/WSDL version is compiled and pinned for testing.
- [ ] Independent XML fixtures exist from the contract, not solely generated by the marshaller itself.
- [ ] Both **Java → XML → Java** and **XML → Java → XML** directions are tested.
- [ ] Root QNames and child element namespaces are verified.
- [ ] Min/max, enums, patterns, precision/scale, and cardinality all have positive and negative cases.
- [ ] Absent/nil/empty states are preserved if business logic distinguishes them.
- [ ] Timestamps with and without offsets follow an explicit policy.
- [ ] Marshalled XML remains XSD-valid.
- [ ] XSD-violating Java objects are caught before emitting SOAP responses.
- [ ] Semantic XML comparison is used instead of byte-for-byte string matching.
- [ ] SOAP validation/Faults and at least one independent client are tested at key integration boundaries.
- [ ] Public contracts are never silently altered merely due to refactoring JAXB or Java domain models.

## 17. Key Takeaways

- **Bidirectional round-trips test data crossing the Java–XML boundary**, yet do not prove all XSD rules are enforced unless validation is active.
- **Testing from independent XML fixtures** catches bugs that Java objects easily mask—especially namespaces, unknown enums, and absent/nil/empty states.
- **Value equivalence does not require byte-for-byte identical XML.** Compare QNames, structure, data types, and contract semantics.
- **`BigDecimal`, `XMLGregorianCalendar`/adapters, `JAXBElement`, and live `List`s** require assertions tailored to their specific types and semantics.
- **Spring OXM, XSD validation, Spring-WS endpoints, and SOAP clients** are separate layers and must each be tested accordingly.
- **Contract-first** means keeping WSDL/XSD as the source of truth across integrated systems and verifying compatibility before changing JAXB bindings.

**Self-check question:** A test running `unmarshal(marshal(request))` succeeds, yet `request.getItem()` is empty even though the XSD specifies `minOccurs="1"`. Why does this test fail to prove the XML complies with the contract? What checks would you add at the JAXB, XML Schema, and Spring-WS layers to ensure invalid requests are rejected before reaching business logic?
