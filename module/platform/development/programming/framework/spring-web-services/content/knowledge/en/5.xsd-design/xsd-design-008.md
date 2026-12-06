# Numeric, Decimal, Date/Time, Timezone Types, and Proper Mapping

## 1. Why Is Choosing an XSD Data Type a Contract Decision?

Suppose a partner sends a payment-recording request to a SOAP service. The message contains amount `149.50`, quantity `2`, and timestamp `2026-11-27T09:00:00+07:00`. If the server reads money as `double`, the application can accumulate rounding drift in calculations. If one party treats the timestamp as UTC while the other treats it as local time, the two systems may record the transaction on different dates. If the schema bounds quantity with `xs:int` while business code permits negative values, the contract and business rules are out of sync.

In **Spring Web Services (Spring-WS)**, two systems do not exchange Java `BigDecimal` or `Instant` objects directly. They exchange XML governed by an **XSD/WSDL contract**. Therefore, choosing each XML element's type must be driven by **business semantics, value range, precision, units, and time rules**, and only then mapped to Java via JAXB.

This lesson sits in the **XSD Design** chapter of the **SPRING_WEB_SERVICES** module: designing contract-first SOAP services, writing stable XSD/WSDL, using JAXB in endpoints and SOAP clients, and handling data accurately across validation, SOAP Faults, security, and partner interoperability testing.

**Learning goals:**

- Choose the right integer, decimal, and floating-point types in XSD; use facets to constrain value ranges.
- Explain why money requires `xs:decimal`/`BigDecimal` and explicit rounding policies.
- Distinguish `xs:date`, `xs:time`, `xs:dateTime`, absolute instants, local times, and timezones.
- Design time contracts with explicit offsets and map JAXB to `java.time` without guessing timezones.
- Assess compatibility impacts when changing data types, precision, ranges, or timestamp rules.

## 2. Start from Business Semantics, Not Java Types

Before writing the schema, answer these questions for each field:

| Question | Example | Impact on XSD |
|---|---|---|
| Is this a **quantity**, **money**, **rate**, **measurement**, or **identifier**? | `quantity=2`, `amount=149.50`, `orderId=000123` | Quantities use integer types; money uses decimal; identifiers usually stay strings to preserve leading zeros. |
| Can it be negative, zero, or strictly positive? | Purchase quantity must be greater than 0 | `xs:positiveInteger` or appropriate `minInclusive`. |
| What is the maximum value? | Total records may exceed 2 billion | Check `xs:int`/`xs:long`/`xs:integer` bounds. |
| How many digits of precision are required? | Currency amount has two decimal places | `xs:decimal` and business precision/scale rules. |
| Does time represent a **calendar date** or an **instant**? | Accounting date differs from payment timestamp | `xs:date` vs. `xs:dateTime`. |
| What do offsets/timezones mean? | Event occurred in Hanoi; delivery schedule is local time | Decide whether `Z`/`+07:00` is required and whether a zone ID like `Asia/Ho_Chi_Minh` is needed. |
| Does an omitted field differ from zero or empty? | Settlement amount not yet determined | Check `minOccurs`, `nillable`, and state rules. |

**Typical mistake:** declaring every field as `xs:string` and parsing ad hoc in application code. That sacrifices automatic XSD checks, makes contracts vague, and increases the chance of mismatched interpretations across systems.

## 3. Integer Types in XML Schema

### 3.1. Common Types

XML Schema supports integer types of different widths and signedness:

| XSD Type | Value Range / Properties | Example Usage | Typical JAXB/Java Mapping |
|---|---|---|---|
| `xs:byte` | −128 to 127 | Small numeric level code if truly numeric | `byte`/`Byte` |
| `xs:short` | −32,768 to 32,767 | Bounded small counters | `short`/`Short` |
| `xs:int` | −2,147,483,648 to 2,147,483,647 | Sequence numbers, bounded quantities | `int`/`Integer` |
| `xs:long` | −2⁶³ to 2⁶³−1 | Large counters, truly numeric IDs | `long`/`Long` |
| `xs:integer` | Exact arbitrary-precision integer (not fixed 32/64-bit) | Values that may exceed `long` | `BigInteger` |
| `xs:nonNegativeInteger` | Integer ≥ 0 | Failed row count, processed count | Usually `BigInteger` |
| `xs:positiveInteger` | Integer > 0 | Order quantity | Usually `BigInteger` |
| `xs:unsignedInt` | 0 to 4,294,967,295 | 32-bit unsigned non-negative integer | Usually `long`/`Long` |
| `xs:unsignedLong` | 0 to 2⁶⁴−1 | Very large unsigned counter | Usually `BigInteger` |

These Java types are **common** mappings, not guarantees for every XJC/JAXB generator. Depending on binding customization, `minOccurs`, `nillable`, `JAXBElement`, and the generator tool, a property may be a primitive, wrapper, or other type.

If an `orderId` looks like `"000123"`, it is an **identifier**, not a number for arithmetic. Use `xs:string` with suitable pattern/length rules, because parsing it as an integer strips leading zeros.

### 3.2. Constraining with Facets

Instead of leaving values unbounded from 1 to infinity, express business-approved limits:

```xml
<xs:simpleType name="OrderQuantity">
  <xs:restriction base="xs:positiveInteger">
    <xs:maxInclusive value="1000000"/>
  </xs:restriction>
</xs:simpleType>
```

This type allows integers from 1 through 1,000,000, while rejecting 0, −1, or fractional numbers.

Key facets:

| Facet | Meaning |
|---|---|
| `minInclusive` / `maxInclusive` | Bounds including endpoints |
| `minExclusive` / `maxExclusive` | Bounds excluding endpoints |
| `totalDigits` | Caps total significant digits for decimal/integer derivatives |
| `fractionDigits` | Caps fractional digits by **numeric value**, not fixed display formatting |
| `enumeration` | Restricts to an explicit set of allowed values |
| `pattern` | Restricts lexical string representation using XSD regex syntax |

Schema bounds do not replace every business invariant. For instance, `OrderQuantity` may be within range yet exceed current stock. Also check whether raising `maxInclusive` impacts existing clients, especially if clients bind to smaller Java types or run their own validation.

### 3.3. Choosing `BigInteger` vs. `int` in Java

If XJC generates `BigInteger` for `xs:positiveInteger`, never truncate it blindly to `int`:

```java
import java.math.BigInteger;

BigInteger quantity = request.getQuantity();
if (quantity == null) {
    throw new IllegalArgumentException("quantity is required");
}

// Throws ArithmeticException if value exceeds int range.
int quantityForDomain = quantity.intValueExact();
```

This example occurs after JAXB has unmarshaled the request and the application knows its target domain type. When narrowing from a larger numeric type to a smaller one, use explicit range checks rather than silently discarding high bits.

## 4. How Do `xs:decimal`, `xs:float`, and `xs:double` Differ?

### 4.1. `xs:decimal` Represents Exact Decimal Numbers

`xs:decimal` models base-10 decimal numbers like `149.50`, `0.125`, and `-12.75`. It **avoids binary floating-point approximation** such as IEEE 754. In JAXB, it normally maps to `java.math.BigDecimal`.

Note XML Schema 1.0 syntax: `149.50` and `-0.25` are valid; scientific notation like `1.2E3` is **not a valid lexical form of `xs:decimal`**. If a contract must transmit scientific exponents or `NaN`/`INF`, choose another type and document its semantics.

### 4.2. `xs:float`/`xs:double` Represent Binary Floating-Point Numbers

`xs:float` and `xs:double` follow IEEE 754, suiting scientific measurements, statistics, or data where approximation error is acceptable. They support special values `INF`, `-INF`, and `NaN` per XML Schema rules.

However, decimals like `0.1` usually cannot be represented exactly in binary floating point. In Java:

```java
System.out.println(0.1 + 0.2); // May print 0.30000000000000004
```

Therefore:

| Data | XSD Type to Consider | Java Domain Type |
|---|---|---|
| Price, paid monetary amount | `xs:decimal` | `BigDecimal` |
| Tax rate needing exact decimal representation | `xs:decimal` | `BigDecimal` |
| Scientific weight/tolerance allowing floating point | `xs:float` or `xs:double` | `float`/`double` |
| Whole-number quantity | `xs:positiveInteger`, `xs:int`, etc. | `BigInteger`/`int`/`long` per range |
| Invoice code with leading zeros | `xs:string` | `String` |

Never pick `xs:double` for money just because arithmetic operators are convenient. Even when the XSD uses `xs:decimal`, Java code can still lose precision if converted through `double` mid-pipeline.

## 5. Designing Decimal for Money: Precision, Scale, and Rounding Policies

### 5.1. Example XSD for a Two-Decimal Payment Contract

Suppose an illustrative contract **supports only USD and EUR** and stores amounts to at most two decimal places:

```xml
<xs:simpleType name="MoneyAmount">
  <xs:restriction base="xs:decimal">
    <xs:totalDigits value="16"/>
    <xs:fractionDigits value="2"/>
    <xs:minInclusive value="0"/>
  </xs:restriction>
</xs:simpleType>

<xs:simpleType name="CurrencyCode">
  <xs:restriction base="xs:string">
    <xs:enumeration value="USD"/>
    <xs:enumeration value="EUR"/>
  </xs:restriction>
</xs:simpleType>
```

Meaning:

- `totalDigits=16` limits total significant digits in the value; it does not mean the XML string must be 16 characters long.
- `fractionDigits=2` caps the **value's fractional precision**. Do not rely on this facet to force XML to always print two digits after the decimal point: `149.5` and `149.50` share the same decimal value and both are exact to two decimal places.
- `minInclusive=0` forbids negative numbers. If the system handles refunds or negative adjustments, model them explicitly or intentionally permit negative values.
- `CurrencyCode` limits this example to two currencies; adding more currencies later requires managing compatibility with clients using schema-generated enums.

**Do not default to `fractionDigits=2` for every currency.** Currencies and financial calculations vary in minor units, internal precision, and rounding rules. Fee or FX rate calculations often require more fractional digits than settlement amounts. If a contract supports multiple currencies, document scale policies **by currency and amount role**, and decide whether to enforce them in XSD or business logic.

### 5.2. How to Use `BigDecimal` Safely

`BigDecimal` stores an exact unscaled integer and scale, avoiding binary floating-point representation for values constructed from decimal strings.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal correct = new BigDecimal("149.50");
BigDecimal alsoCorrect = BigDecimal.valueOf(149.50);

// Avoid BigDecimal(double) directly when handling monetary values:
BigDecimal risky = new BigDecimal(0.1);

// Accept only values exactly representable with 2 decimal places.
BigDecimal amountForSettlement =
        correct.setScale(2, RoundingMode.UNNECESSARY);

// Illustrative rounding policy; must be approved by business rules:
BigDecimal tax = correct.multiply(new BigDecimal("0.075"))
        .setScale(2, RoundingMode.HALF_EVEN);
```

`BigDecimal.valueOf(double)` is generally safer than `new BigDecimal(double)` when you already have a `double` because it uses its canonical string form, yet **it cannot recover precision already lost earlier**. For incoming money data, parse decimal strings directly or preserve the `BigDecimal` produced by JAXB.

Two pitfalls when working with `BigDecimal`:

1. `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` returns `false` because their scales differ; `compareTo(...) == 0` compares numeric values. Contracts must decide whether canonical scale formatting is required.
2. Division can yield non-terminating decimals. Use `divide(..., scale, roundingMode)` or `MathContext` per business policy; never rely on vague defaults.

### 5.3. Checking Edge Cases

| XML Value | `xs:decimal` + `fractionDigits=2` | Notes |
|---|---|---|
| `149.50` | Valid | Sample money representation. |
| `149.5` | Valid | No fixed two-digit display rule. |
| `149.5000` | Can be valid because trailing zeros do not increase value precision | Facet checks **numeric value**, not raw character count like regex. |
| `149.501` | Invalid | Significant fractional digits exceed 2. |
| `-1.00` | Invalid | Violates `minInclusive=0`. |
| `1E2` | Invalid for `xs:decimal` | Exponents are outside decimal's lexical space. |
| `NaN` | Invalid for `xs:decimal` | Special float/double literal, not a money decimal. |

If a partner mandates **exactly two digits after the decimal point in XML**, that is a lexical formatting rule; specify it explicitly and enforce it via pattern or canonical serialization. Never conflate arithmetic value with string presentation.

## 6. Date and Time Types in XSD

XML Schema provides several temporal types, each serving a distinct purpose:

| XSD Type | Representation | When to Use |
|---|---|---|
| `xs:date` | Calendar date, e.g., `2026-11-27` | Accounting date, delivery date by local calendar rules. |
| `xs:time` | Time of day, e.g., `09:30:00` | Opening hours or daily window, with timezone defined separately. |
| `xs:dateTime` | Date + time, e.g., `2026-11-27T09:30:00+07:00` | Event processing/recording timestamp with offset. |
| `xs:gYearMonth` | Month/year, e.g., `2026-11` | Accounting period, billing cycle. |
| `xs:duration` | Time span, e.g., `P1M` or `PT30M` | Duration; distinguish "one calendar month" from "30 days." |

`xs:dateTime` in XML Schema 1.0 **allows omitting the timezone**. For example, `2026-11-27T09:30:00` is valid against bare `xs:dateTime` yet **cannot identify an absolute instant** without a timezone convention.

### 6.1. Calendar Dates vs. Absolute Instants

Distinguish these carefully:

**Business date:** "Order belongs to accounting date 2026-11-27." This is a calendar concept, typically modeled with `xs:date`/`LocalDate`. Converting it to midnight UTC can shift the business date.

**Event instant:** "Payment recorded at 09:00 on 2026-11-27 in UTC+07:00." This is a definite point on the timeline, so use `xs:dateTime` **with an offset or Z**.

**Local wall-clock schedule:** "Warehouse opens at 09:00 daily in a region." `09:00` alone cannot identify an instant without a date and regional timezone. This is typically `LocalTime` + `ZoneId` + effective date—do not force it into `Instant`.

Three corresponding Java domain types:

- `LocalDate`: calendar date without time or offset.
- `Instant`: point on the UTC timeline, suited for auditing, correlation, and event ordering.
- `LocalTime` with `ZoneId` (and date when needed): operating schedules tied to a geographic region.

## 7. An Offset Is Not a Regional Timezone

Compare three timestamps:

```text
2026-11-27T09:00:00+07:00
2026-11-27T02:00:00Z
2026-11-27T09:00:00
```

The first two represent the **exact same instant**. The third lacks an offset; never assume it means Hanoi time, UTC, or the JVM's local timezone.

In `xs:dateTime`, `Z` or `+07:00` specifies **the offset from UTC at that instant**. It **does not identify a full regional timezone** such as `Asia/Ho_Chi_Minh` or `Europe/Paris`. A zone ID encodes historical transitions and daylight saving rules that a single numeric offset cannot express.

| Data Exchanged | Recommended Representation | Why |
|---|---|---|
| Invoice issuance timestamp | `xs:dateTime` requiring offset/`Z` | Client and server normalize unambiguously to one `Instant`. |
| Vietnam accounting book date | `xs:date` + business region rule in docs | Prevents date shifts caused by timezone conversion. |
| Appointment "09:00 on Apr 15 in Paris" | Local date + local time + IANA zone ID | Lets systems resolve the proper regional offset on that date. |
| 45-minute duration | `xs:duration` (`PT45M`) or explicit seconds | Not a timestamp and requires no offset. |

**Especially for future schedules:** never replace `Europe/Paris` with a fixed offset like `+01:00` if daylight saving rules apply on the target date. For a past instant, an offset suffices to pinpoint the moment; for regional schedules, retain the zone ID.

### 7.1. How to Require a Timezone in the Contract

In XSD 1.0 `xs:dateTime`, the timezone is optional. You can derive a type with a pattern requiring an offset or `Z` suffix:

```xml
<xs:simpleType name="OffsetDateTime">
  <xs:restriction base="xs:dateTime">
    <xs:pattern value=".+(Z|[+-][0-9]{2}:[0-9]{2})"/>
  </xs:restriction>
</xs:simpleType>
```

Here base `xs:dateTime` still validates syntax and calendar bounds, while the pattern requires a timezone suffix. This is an example constraint for XSD 1.0 stacks; verify it with real validators on both sides and agree whether UTC or arbitrary offsets are accepted.

XSD 1.1 introduces `explicitTimezone` and `xs:dateTimeStamp` requiring timezones, yet **never assume Spring-WS, XJC/JAXB, and all SOAP clients support XSD 1.1**. On XSD 1.0 ecosystems, use an appropriate restriction and enforce checks at the application boundary.

For systems requiring normalization, adopt a clear policy:

> Every event timestamp must carry a valid offset; the server converts it to UTC for storage/comparison, and never guesses a timezone from the host machine for timestamps missing an offset.

If only `Z` is permitted, publish that lexical requirement explicitly and enforce it during unmarshaling/validation. Requiring an explicit offset **does not automatically mean** every producer must format with `Z` unless specified.

## 8. Complete XSD Design for a Payment Request

Suppose `RecordPayment` records a payment in USD or EUR, with reference quantity, business date, and occurrence timestamp. We agree:

1. `quantity` is a positive integer up to one million.
2. `amount` is a non-negative decimal with up to 16 significant digits and up to 2 fractional digits.
3. `currency` accepts only `USD` or `EUR` in this contract version.
4. `occurredAt` must include a timezone to map unambiguously to an instant.
5. `businessDate` is a **calendar date**, never converted to `00:00 UTC`.

Illustrative `payment.xsd`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:example:payment:v1"
           targetNamespace="urn:example:payment:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="Quantity">
    <xs:restriction base="xs:positiveInteger">
      <xs:maxInclusive value="1000000"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="MoneyAmount">
    <xs:restriction base="xs:decimal">
      <xs:totalDigits value="16"/>
      <xs:fractionDigits value="2"/>
      <xs:minInclusive value="0"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyCode">
    <xs:restriction base="xs:string">
      <xs:enumeration value="USD"/>
      <xs:enumeration value="EUR"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="OffsetDateTime">
    <xs:restriction base="xs:dateTime">
      <xs:pattern value=".+(Z|[+-][0-9]{2}:[0-9]{2})"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="RecordPaymentRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="clientRequestId" type="xs:string"/>
        <xs:element name="quantity" type="tns:Quantity"/>
        <xs:element name="amount" type="tns:MoneyAmount"/>
        <xs:element name="currency" type="tns:CurrencyCode"/>
        <xs:element name="occurredAt" type="tns:OffsetDateTime"/>
        <xs:element name="businessDate" type="xs:date"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="RecordPaymentResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="paymentId" type="xs:string"/>
        <xs:element name="acceptedAt" type="tns:OffsetDateTime"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
```

Named `simpleType`s and global elements allow generating WSDLs or maintaining static WSDLs. In Spring-WS, `DefaultWsdl11Definition` can infer a `RecordPayment` operation from the `Request` and `Response` suffixes; if enterprise contracts mandate custom bindings, `SOAPAction`, or custom faults, review the generated WSDL or publish an agreed static WSDL.

### 8.1. Sample SOAP Request

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:p="urn:example:payment:v1">
  <soap:Header/>
  <soap:Body>
    <p:RecordPaymentRequest>
      <p:clientRequestId>REQ-2026-001</p:clientRequestId>
      <p:quantity>2</p:quantity>
      <p:amount>149.50</p:amount>
      <p:currency>USD</p:currency>
      <p:occurredAt>2026-11-27T09:00:00+07:00</p:occurredAt>
      <p:businessDate>2026-11-27</p:businessDate>
    </p:RecordPaymentRequest>
  </soap:Body>
</soap:Envelope>
```

Sample response:

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:p="urn:example:payment:v1">
  <soap:Body>
    <p:RecordPaymentResponse>
      <p:paymentId>PAY-1001</p:paymentId>
      <p:acceptedAt>2026-11-27T02:00:01Z</p:acceptedAt>
    </p:RecordPaymentResponse>
  </soap:Body>
</soap:Envelope>
```

Here `occurredAt` is the business event time declared by the sender, while `acceptedAt` is the timestamp when the server accepted the request. They are distinct concepts despite sharing `xs:dateTime`.

**XSD boundaries:** this schema does not verify whether the caller is authorized to record payments, whether `clientRequestId` is duplicated, whether the accounting period is open, whether exchange rates are valid, or whether the amount matches supporting documents. Those belong in the application service, interceptors, and business logic.

## 9. JAXB Mapping: From XML Schema to Java

In contract-first Spring Web Services, the XSD feeds JAXB/XJC class generation. Output depends on the JAXB version and binding customizations, but common mappings are:

| XSD | Common Default JAXB | Java Domain Type to Consider |
|---|---|---|
| `xs:string` | `String` | `String` or identifier value object |
| `xs:int`, `xs:long` | `int`/`long` or wrappers | `int`/`long` matching business bounds |
| `xs:integer`, `xs:positiveInteger` | `BigInteger` | `BigInteger` or smaller integer with range checks |
| `xs:decimal` | `BigDecimal` | `BigDecimal`, `Money`/`Amount` value object |
| `xs:float`/`xs:double` | `float`/`double` | Only when binary approximation is acceptable |
| `xs:date` | `XMLGregorianCalendar` | `LocalDate` for calendar dates |
| `xs:time` | `XMLGregorianCalendar` | `LocalTime`/`OffsetTime` per semantics |
| `xs:dateTime` | `XMLGregorianCalendar` | `Instant` if offset required; `OffsetDateTime` if offset must be retained |
| `xs:duration` | `javax.xml.datatype.Duration` in many bindings | `Duration` for fixed time amounts, `Period` for calendar periods if appropriate |

**Package note:** modern Jakarta JAXB stacks use `jakarta.xml.bind.*`, while `XMLGregorianCalendar` and `DatatypeFactory` remain in the JDK's `javax.xml.datatype.*` package. This does not indicate legacy JAXB. When using Spring Boot 3+/Spring-WS, avoid mixing legacy `javax.xml.bind.*` dependencies into a Jakarta runtime.

### 9.1. Code Generation Does Not Replace the Domain Model

A JAXB `RecordPaymentRequest` class exists to reflect the published XML contract. Business services can use a dedicated command:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

public record RecordPaymentCommand(
        String clientRequestId,
        int quantity,
        BigDecimal amount,
        String currency,
        Instant occurredAt,
        LocalDate businessDate) {
}
```

Separating **JAXB contract objects** from **domain/application commands** helps:

- Keep XSD/WSDL stable as the domain model evolves.
- Enforce additional business invariants after schema validation.
- Use idiomatic Java types: `Instant` for events, `LocalDate` for accounting dates.
- Limit blast radius if JAXB codegen changes property types or packages.

## 10. Safely Converting `XMLGregorianCalendar` to `java.time`

Suppose JAXB generated `getOccurredAt()`, `getBusinessDate()`, `getAmount()`, and `getQuantity()`. The mapper below highlights key checks during conversion. It does **not** replace full validation or authorization:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import javax.xml.datatype.DatatypeConstants;
import javax.xml.datatype.DatatypeConfigurationException;
import javax.xml.datatype.DatatypeFactory;
import javax.xml.datatype.XMLGregorianCalendar;

public final class XmlValueMapper {
    private XmlValueMapper() {}

    public static int toQuantity(BigInteger source) {
        if (source == null || source.signum() <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return source.intValueExact();
    }

    public static BigDecimal toSettlementAmount(BigDecimal source) {
        if (source == null || source.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        // Do not silently round sender data if the contract requires exact precision.
        return source.setScale(2, RoundingMode.UNNECESSARY);
    }

    public static Instant toInstant(XMLGregorianCalendar source) {
        if (source == null
                || source.getTimezone() == DatatypeConstants.FIELD_UNDEFINED) {
            throw new IllegalArgumentException("occurredAt needs a timezone");
        }

        // Example for standard business timestamps, positive years, and
        // up to nanosecond precision supported by java.time.
        return OffsetDateTime.parse(source.toXMLFormat()).toInstant();
    }

    public static LocalDate toBusinessDate(XMLGregorianCalendar source) {
        if (source == null) {
            throw new IllegalArgumentException("businessDate is required");
        }
        // Read calendar date directly; never convert to UTC.
        return LocalDate.of(
                source.getYear(), source.getMonth(), source.getDay());
    }

    public static XMLGregorianCalendar fromInstant(Instant value)
            throws DatatypeConfigurationException {
        // Instant.toString() uses Z, independent of machine timezone.
        return DatatypeFactory.newInstance()
                .newXMLGregorianCalendar(value.toString());
    }
}
```

Analysis:

1. `toQuantity` uses `intValueExact()` to detect overflow when the domain restricts to `int`; plain `intValue()` silently truncates.
2. `toSettlementAmount` uses `UNNECESSARY` to reject fractional digits that cannot be represented exactly at scale 2. This business rule illustrates the USD/EUR contract above, not a universal policy for all currencies.
3. `toInstant` **refuses to guess a timezone** when XML lacks an offset. It converts an `OffsetDateTime` into a UTC instant.
4. `toBusinessDate` preserves year/month/day directly; turning an `xs:date` into an instant can shift dates across timezones.
5. `fromInstant` serializes an instant as a UTC string ending in `Z` on responses.

**Important limitation:** XML Schema and `java.time` date/time domains and lexical rules do not match identically at every extreme edge case (e.g., extreme out-of-range years, leap seconds, or sub-nanosecond fractions). For typical business systems, specify acceptable year ranges and timestamp precision explicitly and test boundary values. Never assume every XSD-valid lexical form maps cleanly to every `java.time` type.

### 10.1. Why Not Convert Times Using the JVM Default Timezone?

The following pattern is prone to bugs:

```java
// Contract-invalid if source lacks a timezone:
// assumes the host machine default is the business timezone.
// LocalDateTime.parse("2026-11-27T09:00:00")
//              .atZone(ZoneId.systemDefault()).toInstant();
```

Deploying the exact same code on a UTC server, a UTC+07 server, and a server in a daylight-saving timezone produces different results. **Timezones must come from the contract or documented business rules**, not accidental server configuration.

### 10.2. When Should You Preserve `OffsetDateTime`?

If consumers need to display the exact offset sent by the partner, the value object can hold `OffsetDateTime` or store offset metadata separately. If you only need timeline ordering and absolute instants, `Instant` is usually enough. Two timestamps with different offsets can still represent the same instant:

```java
import java.time.OffsetDateTime;

var a = OffsetDateTime.parse("2026-11-27T09:00:00+07:00");
var b = OffsetDateTime.parse("2026-11-27T02:00:00Z");

System.out.println(a.toInstant().equals(b.toInstant())); // true
System.out.println(a.equals(b));                         // false
```

`OffsetDateTime.equals` compares both local date-time and offset. To compare **the same instant in time**, convert to `Instant` or use timeline-aware comparisons.

### 10.3. What If You Want `java.time` Directly in JAXB?

You can configure binding customizations or an `XmlAdapter` to map generated JAXB fields directly to `java.time` types. However:

- The XSD remains the source of truth; never let a binding quietly turn `xs:dateTime` into `xs:string` in the contract.
- Adapters must explicitly define timezone behavior when unmarshaling and formatting when marshaling.
- Never share a single `Instant` adapter across both `xs:date` and `xs:dateTime` because their semantics differ.
- Before adopting adapters, verify support in your JAXB provider and inspect the actual generated code.

While learning contract-first design, keeping generated classes aligned with XSD and converting them via an explicit mapper is simpler and easier to control.

## 11. Absent Data, `nil`, and Zero Are Not the Same

Suppose an invoice is not yet settled, so `settledAmount` does not yet have a value.

Three states to distinguish:

| XML State | Possible Meaning |
|---|---|
| `settledAmount` element omitted | Optional field not provided (`minOccurs=0`). |
| `<settledAmount xsi:nil="true"/>` | Element present and explicitly marked nil; requires `nillable="true"` and clear business rules. |
| `<settledAmount>0.00</settledAmount>` | Known value of zero. |

Example:

```xml
<xs:element name="settledAmount"
            type="tns:MoneyAmount"
            minOccurs="0"
            nillable="true"/>
```

Allowing both "absent" and "nil" complicates contracts. Only enable both when the two states truly carry distinct business meanings. JAXB may generate `JAXBElement`, wrappers, or `null` depending on bindings; test how incoming states are distinguished. Never treat an omitted field as `0.00` unless that is an explicit, published business rule.

Likewise, an omitted `xs:dateTime` differs from an ambiguous "current time" fallback. The server should not quietly substitute `Instant.now()` for a missing client-originated timestamp if the contract requires the sender's event time; use a separate server-assigned field such as `receivedAt`.

## 12. Validation: XSD, Application Logic, and SOAP Faults

Contract design should separate three validation layers:

| Layer | Validation Examples | Where Enforced |
|---|---|---|
| **XML/XSD** | `quantity > 0`, valid decimal `amount`, `currency` in enum, `occurredAt` has offset | XML parser/schema validator, interceptor, or configured JAXB validator |
| **Java Mapping** | `BigInteger` fits `int` without overflow; timestamp converts to `Instant`; domain preserves scale | Mapper between JAXB and application service |
| **Business/Security** | Caller authorized to record payments; non-duplicate request ID; open business date; amount matches records | Application service, authorization, and security policy |

Example SOAP contract errors:

- `<amount>1E3</amount>`: invalid lexical form for `xs:decimal`.
- `<amount>1.234</amount>`: exceeds `fractionDigits=2`.
- `<occurredAt>2026-11-27T09:00:00</occurredAt>`: base `xs:dateTime` allows missing timezone, but the example's `OffsetDateTime` type rejects it.
- `<businessDate>2026-02-30</businessDate>`: not a valid calendar date.
- `<currency>JPY</currency>`: unsupported in this illustrative contract version.
- Schema-valid XML from an unauthorized caller: business/authorization failure, not a schema error.

In Spring-WS, `PayloadValidatingInterceptor` validates payloads against XSD; exceptions can be mapped to SOAP Faults using mechanisms such as `SoapFaultMappingExceptionResolver` or a custom exception resolver. **Never assume JAXB automatically validates XSD just because classes were generated from the schema**: configure an explicit validator/`Schema` in the pipeline.

SOAP Faults must expose stable fault codes and messages without leaking stack traces or internal details. SOAP 1.1 and SOAP 1.2 use different fault syntax and codes; clients must receive the exact version agreed in WSDL/bindings.

## 13. XML Security and WS-Security with Numeric/Temporal Data

XML parsers and JAXB marshalers must be configured to restrict **external entities, DTDs, schema sources**, document size, and nesting depth. XML carrying only numbers and timestamps can still embed DTD or entity expansion attack payloads; `fractionDigits` does not substitute for XML security.

For enterprise systems requiring WS-Security, keep these distinct:

- **Business timestamp:** e.g., `occurredAt` declared by the partner in the SOAP Body, used for calculations and reconciliation.
- **WS-Security Timestamp:** normally inside the SOAP Header, used for message validity windows and replay protection per security policy.
- **Server receipt time:** `acceptedAt`/audit timestamp recorded by the server.

These three are not interchangeable. A SOAP Body with a valid `occurredAt` but an invalid WS-Security signature or timestamp must still be rejected per security policy. Conversely, a valid XML signature does not guarantee valid amounts, quantities, or business dates.

When using `Wss4jSecurityInterceptor`, TLS/mTLS, XML signatures, or X.509 certificates, agree on signed parts, trusted certificates, clock skew tolerance, and certificate rotation policies. Never pull a business timestamp from the Body to replace WS-Security timestamp verification without an explicit security design.

## 14. XSD/WSDL Compatibility When Changing Numeric or Time Types

Data type changes can break clients compiled against an older schema, even when new messages still "look like XML."

| Change | Risk | How to Manage |
|---|---|---|
| `xs:int` → `xs:long` | Old clients generated with `int` cannot handle >32-bit values | Assess real ranges, legacy consumers, and versioning plans |
| `xs:decimal` → `xs:double` | Changes precision, lexical forms, and Java mapping | Avoid changing types merely for coding convenience |
| `fractionDigits=2` → `fractionDigits=4` | Older clients may reject values with >2 decimal digits | Version or test compatibility before rollout |
| `minInclusive=0` → allow negatives | Widens domain, yet may break legacy client assumptions | Document refund/adjustment semantics explicitly |
| `xs:date` → `xs:dateTime` | Changes calendar date to timestamp, risking date shifts | Introduce a new field/operation if semantics differ |
| Optional offset `xs:dateTime` → required offset | Old requests missing timezone get rejected | Agree on deprecation, new contract, or migration timeline |
| Start returning `nil` | Consumers using primitives or non-null logic may crash | Verify bindings and golden XML fixtures |
| Change namespace or element QName | Spring-WS/JAXB endpoints no longer route payloads | Version XSD/WSDL properly; never change silently |

**Evaluate compatibility along actual data paths:** when widening `amount` or `quantity` ranges, ask not only whether the new server accepts old requests, but also whether **old clients can read new responses**. Keep golden request/response fixtures per partner to test both directions.

## 15. Contract Testing with Edge-Case Data

A useful test suite for `RecordPayment` includes:

| Category | Input or Scenario | Expectation |
|---|---|---|
| Happy path | `149.50 USD`, `2026-11-27T09:00:00+07:00` | XSD valid; Java receives exact `BigDecimal` and `Instant`. |
| Decimal lexical | `1E2` | Invalid for `xs:decimal`. |
| Decimal precision | `149.501` | Invalid against `fractionDigits=2`. |
| Decimal scale | `149.5` and `149.50` | Both valid; mapper standardizes settlement scale. |
| Boundary | `quantity=1`, `quantity=1000000` | Valid if other constraints pass. |
| Out of range | `quantity=0`, `quantity=1000001` | Rejected by validation. |
| Timezone equivalence | `09:00+07:00` and `02:00Z` on the same day | Resolve to the exact same `Instant`. |
| Missing timezone | `2026-11-27T09:00:00` | Rejected by `OffsetDateTime` type or application rule. |
| Business date | `2026-11-27` | Preserved as `LocalDate`, never converted to UTC. |
| Invalid date | `2026-02-30` | XSD validation fails. |
| Unsupported currency | `JPY` | Invalid in this illustrative version. |
| SOAP integration | Request with wrong namespace or wrong element order | Rejected by endpoint/validator per contract. |
| Security | XML attempting external entity or invalid WS-Security timestamp | Handled safely with no side effects. |

### 15.1. Example Verifying Two Timestamps Equal the Same Instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;

Instant first = OffsetDateTime.parse(
        "2026-11-27T09:00:00+07:00").toInstant();
Instant second = OffsetDateTime.parse(
        "2026-11-27T02:00:00Z").toInstant();

if (!first.equals(second)) {
    throw new AssertionError("Timestamps should represent the same instant");
}
```

### 15.2. Organizing Tests in Spring-WS

On the server side, `MockWebServiceClient` from `spring-ws-test` sends SOAP/payload XML to endpoints and verifies responses or SOAP Faults. On the client side, `MockWebServiceServer` verifies emitted XML and response parsing. Combine with:

1. Standalone **XSD validation** tests verifying facets and lexical forms.
2. **Mapper** tests confirming `BigDecimal` preserves precision and offset timestamps convert cleanly to `Instant`.
3. **End-to-end SOAP** tests checking namespaces, SOAP version, WSDL, Faults, and authentication.
4. **Interoperability** tests using a different technology client (e.g., .NET or a standalone SOAP tool).

Compare XML by QNames, values, and schema—never fail a test simply because prefix `p` differs from `ns2`. For decimals, separate numeric equality from presentation formatting: `149.5` and `149.50` share the same numeric value despite different formatting.

## 16. Common Design Mistakes and Fixes

| Symptom | Common Cause | Fix |
|---|---|---|
| Total drifts by a few cents after multiple additions | Using `double` for money or rounding in scattered places | Use `xs:decimal`/`BigDecimal`; centralize rounding policy. |
| JAXB converts `quantity` to Java and produces a wrong negative/small number | Truncating `BigInteger` to `int` without range checks | Use `intValueExact()` and XSD facets. |
| XML sends `149.50` but generated client drops trailing zero | Confusing `fractionDigits` with display formatting | Separate numeric decimal value from canonical formatting. |
| Service logs events at wrong hours after deployment | Using `ZoneId.systemDefault()` on timestamps missing offsets | Require offset/`Z` and convert explicitly to `Instant`. |
| "27th" report displays as "26th" | Converting calendar date to UTC instant and rendering in another timezone | Keep `xs:date`/`LocalDate` in the business calendar. |
| Future schedule shifts during daylight saving transitions | Storing offset instead of zone ID | Store local date + local time + IANA zone ID. |
| XSD passes yet `BigDecimal` exceeds payment system limits | Schema omits specific bounds or lacks business checks | Enforce agreed bounds and add domain validation. |
| Changing `xs:int` to `xs:long` breaks legacy clients | Overlooking generated stub/binding impact | Version the contract and test legacy consumers. |
| Numbers are valid yet schema rejects request | Wrong namespace or wrong `xs:sequence` order | Check QNames, element form, and XSD. |
| SOAP request has valid signature yet invalid payment | Equating WS-Security verification with business validation | Separate security, schema, and business checks. |

## 17. Decision Flow When Designing Numeric or Temporal Fields

```mermaid
flowchart TD
    A["Field to add to XSD"] --> B{"Numeric or temporal?"}
    B -->|Numeric| C{"Is it an identifier code?"}
    C -->|Yes| D["xs:string + length/pattern as needed"]
    C -->|No| E{"Needs exact base-10 arithmetic?"}
    E -->|Yes| F["xs:decimal + range/precision + BigDecimal"]
    E -->|No| G{"Whole integer?"}
    G -->|Yes| H["xs:int/long/integer + facets + range check"]
    G -->|No| I["xs:float/double if IEEE 754 is acceptable"]
    B -->|Temporal| J{"Calendar date or instant?"}
    J -->|Calendar date| K["xs:date → LocalDate"]
    J -->|Instant| L["xs:dateTime with offset/Z → Instant"]
    J -->|Regional wall-clock schedule| M["Local date + local time + IANA ZoneId"]
```

After picking the type, apply three common steps: (1) define absent/nil/default behavior, (2) document semantics and timezone/rounding policies, and (3) test JAXB, XSD, SOAP, and cross-platform clients.

## 18. Practice Exercises

### Exercise 1 — Designing Measurements and Money

A SOAP service accepts shipping fees, parcel weights, and package counts. Choose XSD types for:

- `shippingFee`: USD amount exact to two decimal places, non-negative.
- `weightKg`: scale weight needing three exact decimal digits for pricing calculation.
- `packageCount`: positive integer up to 10,000.
- `shipmentCode`: code `"00001234"` that must preserve leading zeros.

Explain why certain fields should use `xs:decimal` rather than `xs:double`, and which field belongs in `xs:string`.

### Exercise 2 — Timezones and Business Dates

Given the values:

```text
A = 2026-11-27T09:00:00+07:00
B = 2026-11-27T02:00:00Z
C = 2026-11-27T09:00:00
D = 2026-11-27
```

State whether A and B represent the same instant; why C is insufficient to determine an instant; and why D must not be converted automatically to midnight UTC in an accounting-date contract.

### Exercise 3 — Writing Schema and Mapper

Starting from `payment.xsd` in this lesson:

1. Generate JAXB classes matching your application's Jakarta/JAXB version.
2. Write a mapper converting `MoneyAmount`, `Quantity`, `OffsetDateTime`, and `xs:date` into Java domain types.
3. Use `BigDecimal` to compute a fee, documenting `RoundingMode` and where rounding occurs.
4. Write tests for decimal `149.501`, quantity `0`, and `occurredAt` missing an offset.
5. Test that two equivalent-instant timestamps match and that `businessDate` stays unchanged across different JVM default timezones.

### Exercise 4 — Assessing a Contract Change

A partner wants to add support for `JPY` and `quantity` values above one million. Determine:

- Which facets and enums need updates in the XSD.
- Whether scale/rounding policies must vary by currency.
- How legacy clients could break when receiving the new values.
- Whether to bump namespace/WSDL versions, allow gradual migration, or introduce a new operation.
- Which integration tests and golden XML fixtures must be added.

## 19. Core Principles to Remember

Good XSD design expresses **agreed data obligations between both parties**, rather than picking whatever type is easiest to code:

1. **Integers:** choose by value range and apply facets; numeric-looking IDs with leading zeros normally stay strings.
2. **Money:** use `xs:decimal` and `BigDecimal`; precision, scale, currency, and rounding need explicit business rules.
3. **Calendar dates:** use `xs:date`/`LocalDate`; **absolute instants:** use `xs:dateTime` with offset or `Z`, mapping to `Instant`.
4. **An offset is not a zone ID.** Future regional schedules need geographic timezone rules, especially where daylight saving applies.
5. **JAXB is a contract-mapping layer**, not a substitute for domain validation, security, XSD validation, or partner interoperability testing.

In Spring Web Services, these choices directly impact JAXB classes, SOAP endpoints/clients, Fault handling, interceptors, XML/WS-Security, and long-term WSDL compatibility. Verify boundary values, timezones, and precision during XSD review to avoid silent production bugs.
