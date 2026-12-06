# Lists, Enumerations, Numeric Types, and Date/Time Data in Generated JAXB Classes

## 1. Context in the Contract-First SOAP Workflow

In **Spring Web Services (Spring-WS)**, a **contract-first** SOAP service typically follows the flow **XSD/WSDL → generate Java classes with JAXB/XJC → implement `@Endpoint` or SOAP client → marshal/unmarshal XML**. The data types chosen in the XSD directly affect the generated Java API and the ability to exchange data accurately with partner systems.

A simple field such as `quantity` can generate as `int` or `BigInteger` depending on the XSD type. A repeating element `line` can become `List<InvoiceLineType>`, a `status` value set can become an `enum`, and `xs:dateTime` normally becomes `XMLGregorianCalendar` instead of `LocalDateTime`. Without understanding these rules, developers easily run into monetary rounding errors, timezone shifts, lost absent-element semantics, or malformed XML lists.

This lesson belongs to the **JAXB Code Generation** chapter and focuses on four groups common in enterprise contracts:

- **Lists**: `minOccurs`, `maxOccurs`, and working with `List` getters.
- **Enumerations**: `xs:enumeration`, Java enums, and compatibility when adding statuses.
- **Numeric types**: integer and decimal mappings, precision, and value bounds.
- **Dates and times**: `xs:date`, `xs:time`, `xs:dateTime`, timezones, and converting to the Java Time API.

At the end, we tie those data types to **JAXB marshalling, Spring-WS endpoints, and XSD/WSDL testing**. The XJC-generated class and method names in the examples are **illustrations of common JAXB mappings**; exact code must be verified against the output of your toolchain, JAXB version, and binding customizations.

## 2. Sample XSD: Invoice Creation Request

Suppose a SOAP contract requires sending an invoice ID, status, issue timestamp, due date, multiple line items, and a total amount. We define:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:tns="urn:example:invoice:v1"
    targetNamespace="urn:example:invoice:v1"
    elementFormDefault="qualified">

    <xs:simpleType name="InvoiceStatusType">
        <xs:restriction base="xs:string">
            <xs:enumeration value="DRAFT"/>
            <xs:enumeration value="SUBMITTED"/>
            <xs:enumeration value="PAID"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:simpleType name="MoneyType">
        <xs:restriction base="xs:decimal">
            <xs:totalDigits value="15"/>
            <xs:fractionDigits value="2"/>
            <xs:minInclusive value="0"/>
        </xs:restriction>
    </xs:simpleType>

    <xs:complexType name="InvoiceLineType">
        <xs:sequence>
            <xs:element name="sku" type="xs:string"/>
            <xs:element name="quantity" type="xs:positiveInteger"/>
            <xs:element name="unitPrice" type="tns:MoneyType"/>
        </xs:sequence>
    </xs:complexType>

    <xs:element name="CreateInvoiceRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="invoiceId" type="xs:string"/>
                <xs:element name="status" type="tns:InvoiceStatusType"/>
                <xs:element name="issuedAt" type="xs:dateTime"/>
                <xs:element name="dueDate" type="xs:date"
                            minOccurs="0"/>
                <xs:element name="line" type="tns:InvoiceLineType"
                            minOccurs="1" maxOccurs="unbounded"/>
                <xs:element name="totalAmount" type="tns:MoneyType"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Read each constraint before generating code:

| XSD Field | Contract Meaning | Typically Generated Java |
| --- | --- | --- |
| `invoiceId: xs:string` | One required invoice ID | `String` |
| `status: InvoiceStatusType` | One of three statuses | `InvoiceStatusType` enum |
| `issuedAt: xs:dateTime` | Issue date and time | `XMLGregorianCalendar` |
| `dueDate: xs:date, minOccurs=0` | Optional due date | Nullable `XMLGregorianCalendar` |
| `line: InvoiceLineType, maxOccurs=unbounded` | One or more line items | `List<InvoiceLineType>` |
| `quantity: xs:positiveInteger` | Positive integer unbounded by 32 bits per XSD | `BigInteger` |
| `unitPrice / totalAmount: MoneyType` | Decimal with digit limits | `BigDecimal` |

Structurally and data-valid XML example:

~~~xml
<inv:CreateInvoiceRequest
    xmlns:inv="urn:example:invoice:v1">
    <inv:invoiceId>INV-1001</inv:invoiceId>
    <inv:status>SUBMITTED</inv:status>
    <inv:issuedAt>2026-11-27T09:30:00+07:00</inv:issuedAt>
    <inv:dueDate>2026-12-27</inv:dueDate>
    <inv:line>
        <inv:sku>SKU-001</inv:sku>
        <inv:quantity>2</inv:quantity>
        <inv:unitPrice>159.90</inv:unitPrice>
    </inv:line>
    <inv:line>
        <inv:sku>SKU-002</inv:sku>
        <inv:quantity>1</inv:quantity>
        <inv:unitPrice>80.00</inv:unitPrice>
    </inv:line>
    <inv:totalAmount>399.80</inv:totalAmount>
</inv:CreateInvoiceRequest>
~~~

Element order must follow `xs:sequence`; `line` may repeat, while `totalAmount` must follow all line items. The XML above is the **SOAP Body payload**, excluding the SOAP Envelope wrapper. Only when wrapped according to the right SOAP version and sent to a valid endpoint does it become a complete SOAP request.

## 3. From XSD to Java Structure: What Is Convention vs. Contract?

JAXB is the XML ↔ Java mapping mechanism. **XJC** or an XJC-backed plugin reads the schema to generate classes, enums, `ObjectFactory`, and annotations. Spring-WS can consume those classes in `@RequestPayload`, `@ResponsePayload`, or via `Jaxb2Marshaller` and `WebServiceTemplate`.

~~~mermaid
flowchart TD
    A["XSD: maxOccurs / enumeration / decimal / dateTime"] --> B["XJC or JAXB code generation"]
    B --> C["Java: List / enum / BigDecimal / XMLGregorianCalendar"]
    C --> D["JAXB marshaller / unmarshaller"]
    D <--> E["SOAP Body XML"]
    E <--> F["Spring-WS endpoint / SOAP client"]
    A --> G["XSD validation"]
    G --> E
~~~

Distinguish clearly:

- **XSD** defines valid data on the wire; partners do not need to know your internal Java classes.
- **JAXB code generation** chooses how the contract is represented in Java. Some details vary by version, compiler flags, and binding files.
- **JAXB marshalling/unmarshalling** converts XML ↔ objects. It **does not automatically enforce all XSD facets** unless schema validation is enabled.
- **Spring-WS** receives/sends SOAP messages and selects endpoints; it does not make a business-invalid `BigDecimal` valid.

In modern Spring projects, you typically see `jakarta.xml.bind.annotation.*` annotations; legacy projects may use `javax.xml.bind.annotation.*`. However, `BigDecimal` and `BigInteger` always reside in `java.math`, while `XMLGregorianCalendar` resides in **`javax.xml.datatype`**, even when JAXB annotations use `jakarta.xml.bind.*`.

## 4. Repeating Elements with `maxOccurs` Generate `List<T>`

Here is the key declaration in the sample XSD:

~~~xml
<xs:element name="line" type="tns:InvoiceLineType"
            minOccurs="1" maxOccurs="unbounded"/>
~~~

`maxOccurs="unbounded"` allows multiple consecutive `line` elements. Under standard default bindings, XJC generates a list-typed property:

~~~java
@XmlElement(name = "line", required = true)
protected List<InvoiceLineType> line;

public List<InvoiceLineType> getLine() {
    if (line == null) {
        line = new ArrayList<>();
    }
    return this.line;
}
~~~

This snippet illustrates the auto-generated getter shape; exact imports, annotations, and property names may vary. **Many generated JAXB classes expose only a getter for lists, with no `setLine(List<...>)` setter.** The getter returns a **live list**: adding or removing elements on that list mutates the object to be marshalled.

### 4.1. Adding Elements Properly

~~~java
CreateInvoiceRequest request = new CreateInvoiceRequest();

InvoiceLineType first = new InvoiceLineType();
first.setSku("SKU-001");
first.setQuantity(new BigInteger("2"));
first.setUnitPrice(new BigDecimal("159.90"));

InvoiceLineType second = new InvoiceLineType();
second.setSku("SKU-002");
second.setQuantity(BigInteger.ONE);
second.setUnitPrice(new BigDecimal("80.00"));

request.getLine().add(first);
request.getLine().add(second);
~~~

Two `add` calls normally marshal into two elements with the same name in XML:

~~~xml
<inv:line>
    <inv:sku>SKU-001</inv:sku>
    <inv:quantity>2</inv:quantity>
    <inv:unitPrice>159.90</inv:unitPrice>
</inv:line>
<inv:line>
    <inv:sku>SKU-002</inv:sku>
    <inv:quantity>1</inv:quantity>
    <inv:unitPrice>80.00</inv:unitPrice>
</inv:line>
~~~

This XML excerpt comes from inside `CreateInvoiceRequest`, so the `inv` prefix declaration sits on the parent element as shown in Section 2.

**Do not write `request.setLine(lines)` if the generated class has no setter.** To replace the entire list contents, use `request.getLine().clear()` followed by `addAll(newLines)`, mutating the object state directly.

### 4.2. An Empty List Differs from a List Requiring at Least One Element

In the sample XSD, `minOccurs="1"` means **at least one `line` must appear**. Yet the Java getter can still return an empty `ArrayList`:

~~~java
List<InvoiceLineType> lines = request.getLine();
System.out.println(lines.isEmpty()); // true before any line is added
~~~

That **does not mean the object is valid against the XSD**. If you marshal the object without validation enabled, JAXB can emit XML missing `line`; a schema validator will reject that XML. Thus `minOccurs`/`maxOccurs` constraints must be verified at the XML validation layer or via consistent business validation.

With `maxOccurs="3"`, the schema permits at most three lines; a standard `List<T>` mapping **does not enforce size limits when calling `add`**. Use an XSD validator to catch a fourth element, or validate before sending.

### 4.3. Absent Elements vs. Empty Lists

With `minOccurs="0"`, a payload may contain zero `line` elements. In default generated JAXB objects, the backing list field may start as `null`, though the getter allocates an empty list; after unmarshalling, you also normally observe an empty list.

If the contract needs to distinguish **omitting the list** from **sending an empty list container element**, you must model a different structure, such as an optional or nillable wrapper element. A bare live list alone does not carry absent/empty/nil three-state semantics.

## 5. `maxOccurs="unbounded"` Differs from `xs:list`

XSD has **two similar-sounding concepts** that produce very different XML:

### 5.1. Multiple Elements with the Same Name

~~~xml
<xs:element name="code" type="xs:string"
            minOccurs="0" maxOccurs="unbounded"/>
~~~

Corresponding XML:

~~~xml
<inv:code>A</inv:code>
<inv:code>B</inv:code>
<inv:code>C</inv:code>
~~~

These are **three element nodes**; JAXB typically generates `List<String>`.

### 5.2. A Single Element of Type `xs:list`

~~~xml
<xs:simpleType name="CodeListType">
    <xs:list itemType="xs:string"/>
</xs:simpleType>

<xs:element name="codes" type="tns:CodeListType"/>
~~~

The XML looks like:

~~~xml
<inv:codes>A B C</inv:codes>
~~~

This is **one single element node**, whose lexical text contains whitespace-separated items per XSD list rules. JAXB may also map this to `List<String>`, usually paired with `@XmlList` and a **different XML representation**. Never swap `xs:list` and `maxOccurs="unbounded"` just because both look like `List` in Java.

| Aspect | Repeating Element (`maxOccurs`) | Simple Type (`xs:list`) |
| --- | --- | --- |
| XML | Multiple elements with the same name | One element containing a lexical list |
| Typical Java | `List<T>` | `List<T>` with list-value mapping |
| Can contain complex types as items? | Yes | No, the item type of `xs:list` must be a simple type |
| Ordering | Order of element nodes | Order of whitespace-delimited tokens |
| Validation | Element count and each element's type | Item count, lexical type per item, and facets |

In enterprise SOAP contracts, object lists normally use **repeating elements** or a wrapper element holding repeating elements for structural clarity.

## 6. Enumerations: `xs:enumeration` to Java `enum`

The sample XSD defines:

~~~xml
<xs:simpleType name="InvoiceStatusType">
    <xs:restriction base="xs:string">
        <xs:enumeration value="DRAFT"/>
        <xs:enumeration value="SUBMITTED"/>
        <xs:enumeration value="PAID"/>
    </xs:restriction>
</xs:simpleType>
~~~

This lists **allowed lexical values on XML**, not Java source code. A JAXB mapping typically generates an enum resembling:

~~~java
@XmlType(name = "InvoiceStatusType")
@XmlEnum
public enum InvoiceStatusType {
    @XmlEnumValue("DRAFT")
    DRAFT("DRAFT"),

    @XmlEnumValue("SUBMITTED")
    SUBMITTED("SUBMITTED"),

    @XmlEnumValue("PAID")
    PAID("PAID");

    private final String value;

    InvoiceStatusType(String value) {
        this.value = value;
    }

    public String value() {
        return value;
    }

    public static InvoiceStatusType fromValue(String value) {
        for (InvoiceStatusType item : values()) {
            if (item.value.equals(value)) {
                return item;
            }
        }
        throw new IllegalArgumentException(value);
    }
}
~~~

This is an **illustrative pattern**; XJC may emit different annotations, constant names, and helpers. Never edit generated enums directly when the project regenerates code during builds, as manual edits will be overwritten.

### 6.1. Using Enums Instead of Free-Form Strings

~~~java
CreateInvoiceRequest request = new CreateInvoiceRequest();
request.setStatus(InvoiceStatusType.SUBMITTED);
~~~

When marshalled, the status serializes to its defined XML value:

~~~xml
<inv:status>SUBMITTED</inv:status>
~~~

If an XML value contains hyphens, spaces, or characters invalid in Java identifiers, the compiler may generate a different Java constant name and use `@XmlEnumValue` to preserve the XML lexical value. **Never assume Java constant names always equal the XML values.**

### 6.2. Adding New Enum Values Can Break Legacy Clients

Suppose the server adds `CANCELLED` to the schema and returns:

~~~xml
<inv:status>CANCELLED</inv:status>
~~~

An older client whose enum knows only `DRAFT`/`SUBMITTED`/`PAID` may fail to handle it. Under schema validation, the new value is rejected by the old XSD. Without validation, JAXB unmarshalling behavior depends on the implementation and generated code; do not expect an automatic `UNKNOWN` fallback constant.

In contract design:

- Discuss enum evolution with partners upfront.
- If the status set is genuinely open, consider `xs:string` with documented code values or an extensible structure rather than a closed `xs:enumeration`.
- When a closed enum must change, evaluate versioning, client JAXB regeneration, and compatibility testing.
- Never map an unrecognized status to `PAID` or `SUCCESS` to swallow errors; that corrupts business semantics.

## 7. Numeric Types in XSD and Java

Especially in payments, accounting, and measurement data, never pick a Java type merely because it looks "big enough" for a few examples. XSD types define the range of values partners are permitted to send.

### 7.1. Common Mappings

| XSD Type | Common Java Type | Notes |
| --- | --- | --- |
| `xs:byte` | `byte` / `Byte` | 8-bit signed integer |
| `xs:short` | `short` / `Short` | 16-bit signed integer |
| `xs:int` | `int` / `Integer` | 32-bit signed integer |
| `xs:long` | `long` / `Long` | 64-bit signed integer |
| `xs:integer` | `BigInteger` | Arbitrary-precision integer not bounded by fixed Java primitives |
| `xs:positiveInteger`, `xs:nonNegativeInteger` | `BigInteger` | Sign-constrained by XSD |
| `xs:decimal` | `BigDecimal` | Exact decimal, commonly used for money |
| `xs:float` | `float` / `Float` | Single-precision floating point |
| `xs:double` | `double` / `Double` | Double-precision floating point |
| `xs:unsignedInt` | `long` / `Long` | Requires wider range than signed 32-bit `int` |

Whether primitives or wrapper types are used depends on **`minOccurs`, `nillable`, bindings, and compiler**. For required fields, tools may use primitives; for optional fields, wrappers are typically needed to represent absence. This table shows common mappings, **not a guarantee that every plugin generates one fixed Java type**.

### 7.2. Why Should Money Use `BigDecimal`?

Schema:

~~~xml
<xs:simpleType name="MoneyType">
    <xs:restriction base="xs:decimal">
        <xs:totalDigits value="15"/>
        <xs:fractionDigits value="2"/>
        <xs:minInclusive value="0"/>
    </xs:restriction>
</xs:simpleType>
~~~

Under typical default mappings, Java generates:

~~~java
protected BigDecimal totalAmount;

public BigDecimal getTotalAmount() {
    return totalAmount;
}
~~~

`BigDecimal` represents decimal values exactly, whereas `double` is a binary floating-point approximation. Example:

~~~java
BigDecimal unitPrice = new BigDecimal("159.90");
BigInteger quantity = new BigInteger("2");

BigDecimal lineAmount = unitPrice.multiply(
        new BigDecimal(quantity));

System.out.println(lineAmount); // 319.80
~~~

**Construct monetary values from decimal strings or exact value sources**, never via `new BigDecimal(0.1)` when representing exact `0.1`. When division is needed, specify an explicit rounding rule to prevent `ArithmeticException` on non-terminating decimals:

~~~java
BigDecimal average = new BigDecimal("10.00")
        .divide(new BigDecimal("3"), 2, RoundingMode.HALF_UP);
// 3.33 — rounding rule is illustrative only.
~~~

The `HALF_UP` rule in the example is **not a universal default for all business domains**. Financial systems must apply the scale, precision, and rounding rules specified by the contract and business requirements.

### 7.3. `BigDecimal` `equals` vs. `compareTo`

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));    // false
System.out.println(a.compareTo(b)); // 0
~~~

`equals` compares both value and scale; `compareTo` compares numeric value. When comparing monetary values numerically, prefer `compareTo`. If the system must preserve an exact number of trailing decimal places, define explicit scale and serialization rules.

### 7.4. XSD Facets Do Not Automatically Become Java Validation

For `MoneyType`, `totalDigits="15"`, `fractionDigits="2"`, and `minInclusive="0"` take effect during **XML schema validation**.

~~~java
request.setTotalAmount(new BigDecimal("-1.234"));
~~~

This Java object can still be instantiated even though it violates XSD constraints. **Default JAXB marshalling does not guarantee all facets are checked**, so enable schema validation on client/server or validate in business logic before sending.

XML `xs:decimal` uses a period as the decimal separator, e.g., `159.90`; never use thousands separators or locale formats like `1.599,90`. Scientific notation such as `1E2` is not valid lexical representation for `xs:decimal`; exponents belong to floating-point types.

### 7.5. Large Integers, Negatives, Zero, and Overflow

In the sample schema, `quantity` uses `xs:positiveInteger`, making `0` and negative numbers invalid per XSD. Because JAXB may map it to `BigInteger`, code writes:

~~~java
line.setQuantity(new BigInteger("2"));
~~~

Never narrow `BigInteger` to `int` via `intValue()` without bounds checking, as silent overflow/truncation can occur. When an `int` is genuinely needed, use:

~~~java
int quantity = line.getQuantity().intValueExact();
~~~

`intValueExact()` throws `ArithmeticException` if the value exceeds `int` range. When business rules impose realistic upper bounds on quantities, declare `maxInclusive` or an appropriate XSD type so both client and server can validate against the contract rather than relying on implicit Java limits.

## 8. XSD Dates, Times, and Timestamps

Common temporal types:

| XSD Type | Illustrative Valid XML | Common JAXB Java Type |
| --- | --- | --- |
| `xs:date` | `2026-12-27` or with offset per contract | `XMLGregorianCalendar` |
| `xs:time` | `09:30:00+07:00` | `XMLGregorianCalendar` |
| `xs:dateTime` | `2026-11-27T09:30:00+07:00` | `XMLGregorianCalendar` |
| `xs:gYearMonth` | `2026-11` | `XMLGregorianCalendar` |
| `xs:duration` | `P2DT3H` | `javax.xml.datatype.Duration` |

By default, JAXB commonly maps XML calendar types to **`javax.xml.datatype.XMLGregorianCalendar`**. Provided by the Java XML Datatype API, it supports XML Schema lexical components and rules, including cases **without a timezone**.

Modern business Java code usually prefers `LocalDate`, `LocalDateTime`, `OffsetDateTime`, or `Instant`. However, Java Time API types are not the required default XJC mapping for XSD date/time fields. Using them directly requires defining a **binding customization / `XmlAdapter`** and timezone conventions—not simply renaming field types.

### 8.1. `xs:dateTime` With and Without a Timezone

Two values:

~~~xml
<inv:issuedAt>2026-11-27T09:30:00+07:00</inv:issuedAt>
<inv:issuedAt>2026-11-27T02:30:00Z</inv:issuedAt>
~~~

Each example shows a **single** representation of `issuedAt`; with `maxOccurs=1`, both cannot appear together in one request.

Both represent the **exact same instant**. `+07:00` is a UTC offset; `Z` means UTC. By contrast:

~~~xml
<inv:issuedAt>2026-11-27T09:30:00</inv:issuedAt>
~~~

carries no timezone. In XML Schema 1.0/1.1, timezone-less `xs:dateTime` values are valid, so **you cannot safely assume they mean UTC or the server's local timezone**. If a contract requires absolute instants, explicitly mandate that an offset/timezone be present and enforce that rule—do not rely on bare `xs:dateTime` alone.

### 8.2. Creating `XMLGregorianCalendar` from a Lexical String

~~~java
import javax.xml.datatype.DatatypeFactory;
import javax.xml.datatype.XMLGregorianCalendar;

XMLGregorianCalendar issuedAt =
        DatatypeFactory.newInstance()
                .newXMLGregorianCalendar(
                        "2026-11-27T09:30:00+07:00");

request.setIssuedAt(issuedAt);
~~~

The passed string adheres to `xs:dateTime` lexical format with an offset. `XMLGregorianCalendar` formats back via:

~~~java
String xmlValue = issuedAt.toXMLFormat();
// 2026-11-27T09:30:00+07:00
~~~

When marshalling with JAXB, ensure schema type annotations and context are intact so `issuedAt` is written as `xs:dateTime`. Never format timestamps into UI strings like `27/11/2026 09:30`.

### 8.3. Bridging to the Java Time API

If an XML timestamp **has an offset**, you can parse its lexical string into `OffsetDateTime`:

~~~java
import java.time.OffsetDateTime;

String wireValue = issuedAt.toXMLFormat();
OffsetDateTime businessTime = OffsetDateTime.parse(wireValue);
~~~

This applies to a complete `xs:dateTime` with an offset such as `2026-11-27T09:30:00+07:00`. Do not use it for standalone `xs:date` or `xs:time`, and never assume a timezone-less `dateTime` parses as `OffsetDateTime`.

When only the absolute instant is needed:

~~~java
Instant instant = businessTime.toInstant();
~~~

To convert back from `OffsetDateTime` to `XMLGregorianCalendar`:

~~~java
String lexical = businessTime.toString();
XMLGregorianCalendar xmlDateTime =
        DatatypeFactory.newInstance()
                .newXMLGregorianCalendar(lexical);
~~~

In real applications, confirm serialization behavior for fractional seconds, timezone formatting, and contract precision. If using `LocalDateTime`, apply the agreed business timezone/offset before converting to `Instant`; `LocalDateTime` itself **carries no timezone**.

### 8.4. Calendar Dates Are Not Timestamps

An `xs:date` such as:

~~~xml
<inv:dueDate>2026-12-27</inv:dueDate>
~~~

usually denotes a **calendar date**, such as a payment due date. In business logic, `LocalDate` fits better than `Instant` when the contract has no time-of-day component. Never append `00:00:00Z` to turn it into a timestamp, as rendering in another timezone can shift the calendar date by a day.

If an `xs:date` includes a timezone offset, decide whether the offset is meaningful to business rules before discarding it into a plain `LocalDate`; dropping an offset can lose information from the original payload.

### 8.5. Temporal Edge Cases to Test

- Timestamps with `Z` and `+07:00`, verifying instant equivalence.
- Timestamps **without an offset**, ensuring they are not silently coerced to UTC or the host timezone.
- Fractional seconds, e.g., `2026-11-27T09:30:00.123+07:00`.
- Leap day Feb 29 in leap years, invalid dates, and midnight date rollovers.
- Services running on servers in a different timezone or calling UTC-based partners.
- Systems observing **DST** (Daylight Saving Time) where business rules convert between zone IDs and offsets.

In cross-region integrations, distinguish **instant**, **offset**, and **time zone region** (e.g., `Asia/Ho_Chi_Minh`). An XML `dateTime` with an offset does not carry a region ID with historical DST rules.

## 9. Complete Java Snippet Building a Request

Assuming XJC generated `CreateInvoiceRequest`, `InvoiceLineType`, and `InvoiceStatusType` matching Section 2's schema, caller code may look like:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import javax.xml.datatype.DatatypeFactory;

CreateInvoiceRequest request = new CreateInvoiceRequest();
request.setInvoiceId("INV-1001");
request.setStatus(InvoiceStatusType.SUBMITTED);
request.setIssuedAt(
        DatatypeFactory.newInstance().newXMLGregorianCalendar(
                "2026-11-27T09:30:00+07:00"));
request.setDueDate(
        DatatypeFactory.newInstance().newXMLGregorianCalendarDate(
                2026, 12, 27,
                javax.xml.datatype.DatatypeConstants.FIELD_UNDEFINED));

InvoiceLineType line1 = new InvoiceLineType();
line1.setSku("SKU-001");
line1.setQuantity(BigInteger.valueOf(2));
line1.setUnitPrice(new BigDecimal("159.90"));

InvoiceLineType line2 = new InvoiceLineType();
line2.setSku("SKU-002");
line2.setQuantity(BigInteger.ONE);
line2.setUnitPrice(new BigDecimal("80.00"));

request.getLine().add(line1);
request.getLine().add(line2);
request.setTotalAmount(new BigDecimal("399.80"));
~~~

This snippet demonstrates using the **generated classes' API**:

- `getLine().add(...)` mutates the live list.
- `InvoiceStatusType.SUBMITTED` maps to the schema's lexical enum value.
- `BigInteger` matches `xs:positiveInteger`.
- `BigDecimal` preserves decimal precision for money.
- `XMLGregorianCalendar` is constructed with an explicit timezone for `issuedAt`; `dueDate` has no arbitrary timezone attached.

Depending on global element structure and class generation, the JAXB root may be represented by `@XmlRootElement` or require a `JAXBElement<CreateInvoiceRequest>` wrapper from `ObjectFactory`. Inspect your actual XJC output rather than assuming every `CreateInvoiceRequest` class has `@XmlRootElement`.

## 10. Optional Elements, `nillable`, and Java `null`

These three XML representations can have distinct business meanings:

~~~xml
<!-- dueDate element omitted -->
~~~

~~~xml
<inv:dueDate/>
~~~

~~~xml
<inv:dueDate
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:nil="true"/>
~~~

For `xs:date`, an empty element `<inv:dueDate/>` is **datatype-invalid** (absent a special valid default mechanism). In the sample XSD, `dueDate` has `minOccurs="0"` **without** `nillable="true"`, so omitting the element is valid while sending `xsi:nil="true"` is invalid.

If the contract must distinguish "omitted" from "explicitly nil", declare:

~~~xml
<xs:element name="dueDate" type="xs:date"
            minOccurs="0" nillable="true"/>
~~~

JAXB can represent an element that is both optional and nillable via `JAXBElement<XMLGregorianCalendar>` or an equivalent binding to preserve **element presence**. A plain nullable Java property cannot distinguish absent from nil. With `List<T>`, a similar issue occurs if you must distinguish the state of a list wrapper element.

| XML State | JAXB Consideration |
| --- | --- |
| Element absent | Java property may be `null` or an empty list, depending on mapping |
| Valid value present | Java property holds the mapped value |
| `xsi:nil="true"` present | Valid only if XSD sets `nillable=true`; may require a wrapper to preserve state |
| Empty element present | Valid for `xs:string`, typically invalid for numeric/date types |

Never treat `null` as a universal catch-all without checking the XSD and actual marshalled XML.

## 11. Using Generated JAXB Classes in Spring-WS

In Spring-WS, an endpoint can receive JAXB-unmarshalled request objects once appropriate adapters/argument resolvers are configured:

~~~java
@Endpoint
public class InvoiceEndpoint {
    private static final String NS = "urn:example:invoice:v1";
    private final InvoiceService invoiceService;

    public InvoiceEndpoint(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @PayloadRoot(
        namespace = NS,
        localPart = "CreateInvoiceRequest"
    )
    @ResponsePayload
    public CreateInvoiceResponse create(
            @RequestPayload CreateInvoiceRequest request) {
        return invoiceService.createInvoice(request);
    }
}
~~~

`CreateInvoiceResponse` and `InvoiceService` are **assumed application types** in this endpoint snippet; Section 2's sample schema did not define a response, so a complete implementation must **add the response element/type to the XSD/WSDL** and regenerate classes. Furthermore, actual generated request classes may use a wrapper or different annotations, requiring matching adjustments to the endpoint signature.

On the SOAP client side, `Jaxb2Marshaller` converts objects into XML payloads for `WebServiceTemplate` to send:

~~~java
Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
marshaller.setContextPath("example.invoice.ws.schema");
marshaller.afterPropertiesSet();

WebServiceTemplate template = new WebServiceTemplate();
template.setMarshaller(marshaller);
template.setUnmarshaller(marshaller);

// request is the object built in Section 9.
Object response = template.marshalSendAndReceive(
        "https://partner.example.test/ws/invoices",
        request);
~~~

`example.invoice.ws.schema` is an **illustrative package** containing XJC-generated JAXB classes; `https://partner.example.test/ws/invoices` is a placeholder URL. A production client must also configure the right SOAP version, WSDL action, HTTP sender, timeouts, TLS, and WS-Security per the contract. If the JAXB root requires `JAXBElement`, pass the wrapper created by `ObjectFactory` instead of an unannotated bean.

**A marshaller does not replace validation.** In contract-first services, validate SOAP payloads against XSD at the client, endpoint, or both per policy. Spring-WS provides `PayloadValidatingInterceptor` for pipeline validation; never assume validation is active merely because `@Endpoint` or XSD-generated Java classes are present.

## 12. Round-Trip and XML Compatibility Testing

In enterprise integration, inspect **actual XML** rather than only asserting Java field values. A useful round-trip flow:

~~~mermaid
flowchart LR
    A["Java object"] --> B["JAXB marshal"]
    B --> C["SOAP payload XML"]
    C --> D["XSD validation"]
    D --> E["JAXB unmarshal"]
    E --> F["Semantically compare Java object"]
~~~

For Section 2's schema, include these test cases:

| Test Case | Expected Result |
| --- | --- |
| `line` with one item | Valid per `minOccurs=1` |
| `line` with two items | JAXB emits two `line` nodes in order |
| Empty `line` list | XSD validation rejects missing required element |
| Item with `quantity=0` | XSD rejects per `xs:positiveInteger` |
| `status=SUBMITTED` | JAXB reads/writes enum and lexical value accurately |
| `status=CANCELLED` against old schema | XSD rejects; client must not silently ignore unknown values |
| `unitPrice=159.90` | Read/written via `BigDecimal` with no binary float conversion |
| `totalAmount=-1` | XSD rejects per `minInclusive=0` |
| Exceeds `totalDigits` or `fractionDigits` | XSD rejects per facet |
| `issuedAt` with `Z` / `+07:00` | Preserves instant semantics after proper conversion |
| `issuedAt` without timezone | Not silently coerced to UTC before business decision |
| `dueDate` omitted | Valid per `minOccurs=0` |
| `dueDate xsi:nil=true` | Invalid under current schema |
| SOAP request with wrong root QName | Spring-WS mapping/validator catches the mismatch |
| Marshal → validate → unmarshal | No loss of elements, order, values, or contract semantics |

When comparing XML, **do not match prefixes rigidly**: `inv:line` and `ns2:line` share the same expanded name if bound to the same namespace URI. Check namespaces, local names, data types, and structure. Also avoid plain string comparisons on timestamps with different offsets when business logic compares **instants**.

### 12.1. Example Enabling Schema Validation Directly in JAXB

On a JAXB `Unmarshaller`, attach a `Schema`:

~~~java
SchemaFactory schemaFactory = SchemaFactory.newInstance(
        XMLConstants.W3C_XML_SCHEMA_NS_URI);
Schema schema = schemaFactory.newSchema(
        new File("src/main/resources/xsd/invoice.xsd"));

JAXBContext context = JAXBContext.newInstance(
        CreateInvoiceRequest.class);
Unmarshaller unmarshaller = context.createUnmarshaller();
unmarshaller.setSchema(schema);
~~~

This snippet assumes `SchemaFactory`, `Schema`, `XMLConstants`, `File`, `JAXBContext`, and `Unmarshaller` are imported; replace the XSD file path with an actual packaged resource lookup in production. `JAXBContext`/`Unmarshaller` use `jakarta.xml.bind` or `javax.xml.bind` depending on the runtime generation, while `javax.xml.validation` and `javax.xml.XMLConstants` remain standard Java XML APIs.

In JAR/WAR deployments, load XSDs from the classpath/resources rather than source file paths that exist only during development. On `SchemaFactory`, restrict external entity/schema access appropriately to prevent untrusted external resource loading.

## 13. Common Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| No `setLine(List<...>)` method | XJC generated a live-list getter | Use `getLine().add(...)` or `addAll(...)` |
| Sent empty list though XSD requires at least one item | `minOccurs=1` is not enforced during object construction | Enable XSD validation or check size before marshalling |
| XML emits a single string `A B C` instead of three `code` nodes | Schema uses `xs:list` instead of repeating element | Fix schema modeling and regenerate Java |
| Cannot parse new enum value | Client only has older enum definition | Review contract change and versioning |
| `BigDecimal.equals` returns false for equal amounts | Different scales | Use `compareTo` for numeric equality |
| Decimal precision drift after math | Intermediate conversion to `double` or `new BigDecimal(double)` | Keep `BigDecimal` throughout |
| Large number turns negative or truncates | Unsafe `BigInteger` narrowing to `int`/`long` | Use larger type or `intValueExact`/`longValueExact` |
| Timestamp shifted by hours | Arbitrary timezone added or server timezone assumed | Preserve offset; use `OffsetDateTime`/`Instant` when offset exists |
| `xs:date` shifts to previous day | Calendar date turned into instant and converted across timezones | Use `LocalDate` for calendar-date business logic |
| `XMLGregorianCalendar` appears in a Jakarta class | Mistaken belief that every `javax.*` package moves to `jakarta.*` | Keep `javax.xml.datatype`; update only JAXB API/annotations |
| Object marshals yet XSD rejects it | Invalid facet, element order, `minOccurs`, or `nillable` | Enable XSD validation and fix object or contract |
| Server fails to select endpoint | Wrong root QName despite matching Java class name | Inspect `@PayloadRoot`, namespace URI, and SOAP Body |

## 14. Guided Hands-On Exercise

Extend your invoice schema and generated code to satisfy these requirements:

1. Add a `currency` element with an enumeration of `VND`, `USD`, `EUR`; inspect the generated enum class and XML output.
2. Change `line` from `maxOccurs="unbounded"` to `maxOccurs="5"`; observe whether the Java API changes, then verify a six-line payload with schema validation.
3. Set `totalAmount=399.80` using `BigDecimal` and compare it against `399.8` using both `equals` and `compareTo`.
4. Test `quantity` with a value exceeding `Integer.MAX_VALUE`; compare `BigInteger` behavior against narrowing to `int`.
5. Build `issuedAt` with offset `+07:00` and convert it to `Instant`; verify equivalence with the `Z` representation.
6. Omit `dueDate`, then test sending `xsi:nil="true"`; explain the difference using `minOccurs` and `nillable` in the schema.
7. Marshal the request with JAXB, run the XSD validator, and unmarshal back; verify business semantics across all fields.
8. Wrap the request inside a SOAP Body and check that the root QName matches Spring-WS `@PayloadRoot`. If using a published WSDL, verify the request message references the exact global element.

**Completion criteria:** generated classes handle lists, enums, numbers, and dates/times according to the XML contract; invalid payloads are caught by schema validation; decimal arithmetic and timezone conversions preserve exact business meaning.

## 15. Key Takeaways

- `maxOccurs>1` or `unbounded` normally produces a **live `List<T>`** in JAXB; `getLine().add(...)` is the standard way to populate it. `minOccurs` still requires schema validation or explicit checks.
- **Repeating elements** differ from **`xs:list`**: one produces multiple XML nodes, while the other produces one lexical string of whitespace-separated items.
- `xs:enumeration` typically generates a **Java enum**; XML lexical values may differ from Java constant names. Adding enum values requires client compatibility analysis.
- `xs:decimal` typically maps to **`BigDecimal`**, while `xs:integer` and its large subtypes map to **`BigInteger`**. Never use `double` for exact monetary math.
- `xs:date`, `xs:time`, and `xs:dateTime` typically map to **`XMLGregorianCalendar`**. Distinguish calendar dates, offset timestamps, and timezone-less values.
- **A Java-type-valid JAXB object is not necessarily XSD-valid**. Enable validation to enforce facets, `minOccurs`/`maxOccurs`, enums, and lexical formats.
- In **contract-first Spring-WS**, keep XSD, WSDL, generated JAXB classes, SOAP Bodies, `@Endpoint`/`WebServiceTemplate`, and SOAP Fault/security policies aligned for reliable enterprise integration.
