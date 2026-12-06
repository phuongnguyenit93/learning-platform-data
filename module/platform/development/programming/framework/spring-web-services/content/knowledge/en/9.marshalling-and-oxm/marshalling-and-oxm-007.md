# Dates and Times, Decimals, Binary Data, and Custom Adapters

> **Chapter:** Marshalling and OXM  
> **Context:** SPRING_WEB_SERVICES – building **contract-first** SOAP services with Spring Web Services, designing XSD/WSDL, JAXB mapping, endpoints and SOAP clients, while controlling SOAP Faults, interceptors, XML security, WS-Security, and enterprise interoperability.

## 1. Why Are These Types Especially Critical?

**Marshalling** converts a Java object into contract-compliant XML; **unmarshalling** converts incoming XML into Java data. OXM (*Object/XML Mapping*) is how that mapping process is structured. In SOAP, "Java can read the XML" is not enough: the XML must conform to the **types, namespaces, lexical syntax, and XSD/WSDL constraints** agreed upon by both sides.

Dates/times, monetary amounts, and file attachments are the three data categories most prone to subtle distortion:

- A timestamp without a timezone can be interpreted as different instants by different machines.
- `BigDecimal` must preserve decimal precision; using `double` for money introduces binary floating-point representation errors.
- `xs:base64Binary` enlarges XML beyond the raw payload size; large documents may need **MTOM/XOP** and appropriate resource controls.
- An `XmlAdapter` can convert to a more convenient Java type, yet it can also silently alter data semantics or accept fewer values than the XSD permits.
- A successful JAXB client call does not mean the XML passed **schema validation** or complied with security policies.

The goal of this lesson is to select appropriate XSD types, understand default JAXB mappings, write controlled adapters, design size-aware binary handling, and test SOAP contracts at the integration boundary.

## 2. XSD ↔ Java/JAXB Type Map

| XSD | Wire Meaning | Common JAXB Mapping | Key Decision |
|---|---|---|---|
| `xs:date` | ISO calendar date, optionally with timezone | `XMLGregorianCalendar` | A business date should not silently shift to a UTC instant |
| `xs:time` | Time of day, timezone optional | `XMLGregorianCalendar` | Local wall time tied to a region or time with an offset? |
| `xs:dateTime` | Date + time; XML Schema 1.0 allows with or without timezone | `XMLGregorianCalendar` | Is an offset/UTC required or optional? |
| `xs:decimal` | Exact decimal number | `BigDecimal` | Precision, scale, rounding, currency |
| `xs:integer`, `xs:long` | Integers with differing value-range constraints | `BigInteger`, `Long`/`long` depending on type | Do not replace decimals with integers when the contract allows fractions |
| `xs:base64Binary` | Base64-encoded bytes as XML text | `byte[]`; optionally `DataHandler` when MIME-mapped | Payload size, MTOM, decoding limits |
| `xs:hexBinary` | Bytes encoded as pairs of hex digits | `byte[]` | Hex for hashes, keys/IDs when required by contract |
| Custom Java types | No direct 1:1 XSD primitive | `XmlAdapter<ValueType, BoundType>` | Lexical form, null handling, timezones, conversion errors |

These are **common mappings**, not a guarantee that every code generator produces identical classes and annotations. JAXB version, binding customizations, namespaces, and codegen rules can alter output. In modern Jakarta applications, JAXB uses `jakarta.xml.bind.*`; legacy Java EE APIs used `javax.xml.bind.*`. Meanwhile `javax.xml.datatype.XMLGregorianCalendar` belongs to JAXP inside the JDK and retains the `javax` package name on modern Java.

~~~mermaid
flowchart LR
  A["XSD/WSDL contract"] --> B["XML payload"]
  B --> C["Unmarshaller / JAXB"]
  C --> D["Boundary model"]
  D --> E["Map to domain model"]
  E --> F["Business service"]
  F --> G["Build response model"]
  G --> H["Marshaller / JAXB"]
  H --> I["Schema-valid SOAP response"]
~~~

A sound design practice is **keeping the boundary model aligned with the XSD** and translating to/from the domain model in an explicit layer according to business rules. Do not force database entities, `Instant`, and internal money types directly onto XML if doing so alters the contract.

## 3. Designing a Contract-First XSD for a SOAP Receipt

Suppose a SOAP operation `GetReceipt` returns a receipt: processing timestamp, posting date, cutoff time, amount, and document content.

Illustrative `receipt.xsd`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           xmlns:tns="urn:demo:receipt:v1"
           xmlns:xmime="http://www.w3.org/2005/05/xmlmime"
           targetNamespace="urn:demo:receipt:v1"
           elementFormDefault="qualified">

  <xs:simpleType name="AmountType">
    <xs:restriction base="xs:decimal">
      <xs:totalDigits value="18"/>
      <xs:fractionDigits value="2"/>
      <xs:minInclusive value="0"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:simpleType name="CurrencyCodeType">
    <xs:restriction base="xs:string">
      <xs:pattern value="[A-Z]{3}"/>
    </xs:restriction>
  </xs:simpleType>

  <xs:element name="GetReceiptRequest">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="receiptId" type="xs:string"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>

  <xs:element name="GetReceiptResponse">
    <xs:complexType>
      <xs:sequence>
        <xs:element name="processedAt" type="xs:dateTime"/>
        <xs:element name="postingDate" type="xs:date"/>
        <xs:element name="cutoffTime" type="xs:time"/>
        <xs:element name="amount" type="tns:AmountType"/>
        <xs:element name="currency" type="tns:CurrencyCodeType"/>
        <xs:element name="document" type="xs:base64Binary"
                    minOccurs="0"
                    xmime:expectedContentTypes="application/pdf"/>
      </xs:sequence>
    </xs:complexType>
  </xs:element>
</xs:schema>
~~~

Rationale behind these decisions:

1. `processedAt` represents the **processing instant**; this example's business rule requires the server to always emit an offset or `Z` (UTC). XSD 1.0 `xs:dateTime` itself **does not mandate a timezone**; enforce this policy at the boundary or design additional validation.
2. `postingDate` is the **posting calendar date**. Do not convert a pure date to UTC midnight and re-shift it into another timezone unless business rules dictate it.
3. `cutoffTime` represents the daily cutoff time; pinpointing a unique *instant* would also require a date and an agreed timezone/context.
4. `AmountType` specifies a non-negative number with at most 18 total digits and 2 fractional digits per XSD rules. `CurrencyCodeType` checks three uppercase letters syntactically, **without validating** whether the code is an active ISO 4217 currency.
5. `document` is optional; `xmime:expectedContentTypes` is a **MIME-mapping hint** for supporting tools, not proof that the bytes actually form a valid PDF.

A **structurally** compliant response per the XSD above (omitting the optional document field):

~~~xml
<r:GetReceiptResponse xmlns:r="urn:demo:receipt:v1">
  <r:processedAt>2026-11-27T09:18:00+07:00</r:processedAt>
  <r:postingDate>2026-11-27</r:postingDate>
  <r:cutoffTime>17:30:00</r:cutoffTime>
  <r:amount>125000.50</r:amount>
  <r:currency>VND</r:currency>
</r:GetReceiptResponse>
~~~

In WSDL 1.1 document/literal, `wsdl:message` references the **global element** `tns:GetReceiptResponse` via `wsdl:part/@element`. Spring-WS typically routes to `@Endpoint` by the SOAP Body root QName. Internal Java types must never alter the payload QName or child element order.

## 4. Dates and Times: Calendar Date vs. Wall Time vs. Instant

### 4.1. Three Distinct Meanings

| Business Question | Suitable Type | Example | Typical Java Domain Type |
|---|---|---|---|
| On **which calendar date** was the order booked? | `xs:date` | `2026-11-27` | `LocalDate` |
| At **what time of day** does the counter close? | `xs:time` | `17:30:00` | `LocalTime` or `OffsetTime` per contract |
| At **which exact instant** did the event occur? | `xs:dateTime` with explicit offset | `2026-11-27T09:18:00+07:00` | `Instant` or `OffsetDateTime` |

A timezone like `Asia/Ho_Chi_Minh` carries **region rules** including historical/policy transitions; an offset like `+07:00` is merely the displacement at a given point in time. An `xs:dateTime` with an offset **does not directly carry an IANA ZoneId**. If the system needs the original zone/calendar, add a dedicated `zoneId` field with its own validation rules.

### 4.2. Valid Inputs and Interpretation Risks

All of these lexical forms are valid for `xs:dateTime` in XSD 1.0:

~~~text
2026-11-27T09:18:00Z
2026-11-27T09:18:00+07:00
2026-11-27T09:18:00
2026-11-27T09:18:00.123Z
~~~

The line **without a timezone** does not identify a unique global instant. If code converts it using the JVM's default timezone, identical XML can produce two different instants on two servers.

JAXB typically maps `xs:date`, `xs:time`, and `xs:dateTime` to `XMLGregorianCalendar`. Example inspecting the timezone:

~~~java
import javax.xml.datatype.DatatypeConstants;
import javax.xml.datatype.XMLGregorianCalendar;

XMLGregorianCalendar xmlTime = response.getProcessedAt();

if (xmlTime.getTimezone() == DatatypeConstants.FIELD_UNDEFINED) {
    throw new IllegalArgumentException(
            "processedAt must include a UTC offset per business contract");
}

// Only once an offset is verified, intentionally convert to Instant.
java.time.Instant instant = xmlTime
        .toGregorianCalendar()
        .toZonedDateTime()
        .toInstant();
~~~

`getTimezone()` returns the **UTC offset in minutes** or `FIELD_UNDEFINED`. This snippet applies solely to `processedAt` under an offset-required policy; for `postingDate`, never apply the same conversion to an instant just for convenience. For `cutoffTime`, obtaining an instant requires pairing it with a date and an agreed timezone/offset.

### 4.3. Watch Out for Timezone Shifts and Compatibility

- **Do not normalize every temporal value to `LocalDateTime`.** It drops offset information and obscures instant semantics.
- **Do not silently append `Z`** to offset-less timestamps. That is a business assumption, not a safe conversion.
- **Do not conflate posting date with processing instant.** A transaction processed at 00:15 in country A may belong to a different business date in country B.
- **Do not use machine locale formats** such as `dd/MM/yyyy HH:mm` on the wire; always adhere to XML Schema lexical syntax.
- If you need machine-enforceable **required timezones**, XSD 1.1 provides `explicitTimezone`, though support varies across SOAP stacks. Under XSD 1.0, combine schema checks with business policy enforcement or carefully crafted lexical restrictions.

## 5. Decimals: Preserving Precision and Controlling Rounding

### 5.1. Why Use `BigDecimal`?

`xs:decimal` represents exact decimal numbers without binary floating-point approximation like Java `double`. The standard JAXB mapping is `java.math.BigDecimal`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("125000.50");
BigDecimal taxRate = new BigDecimal("0.10");
BigDecimal tax = amount.multiply(taxRate);

// Round only when business rules explicitly require it.
BigDecimal taxRounded = tax.setScale(2, RoundingMode.HALF_UP);
~~~

Never construct `new BigDecimal(0.1)` when exact user-entered decimal digits are required. Use the **String** constructor, or `BigDecimal.valueOf(...)` only when the source is already a `double` and you understand the implications. For monetary values, keep exact decimal representations from the contract/DB throughout.

### 5.2. Scale, Precision, and `fractionDigits` Are Not the Same Thing

- **`BigDecimal` precision** is the total number of digits in the *unscaled value* (excluding sign and decimal point).
- **Scale** is the number of digits to the right of the decimal point in Java's representation (which can be negative).
- **`xs:totalDigits`** and **`xs:fractionDigits`** are XSD constraints on the decimal value; do not mechanically equate them with an instance's `precision()`/`scale()`, especially with trailing zeros or alternative lexical forms.
- `new BigDecimal("10.0").equals(new BigDecimal("10.00"))` is `false` due to differing scale, whereas `compareTo(...) == 0` is true because their numeric values match.

Example checking scale **without silent rounding**:

~~~java
BigDecimal input = new BigDecimal("123.456");
try {
    BigDecimal normalized = input.setScale(2, RoundingMode.UNNECESSARY);
    // If successful, the value can be represented exactly with 2 decimal places.
} catch (ArithmeticException ex) {
    // Reject or route through an agreed rounding policy.
}
~~~

Here `AmountType` specifies `fractionDigits="2"`, so values with non-zero digits beyond two decimal places violate the contract. However, XML `125000.500` and `125000.50` represent **the same numeric value**; how a validator enforces facets follows XML Schema value rules rather than simply counting characters after the dot. Never substitute a handwritten regex for an XSD validator and assume they are equivalent.

### 5.3. Decimal Is Not Currency

`125000.50` does not tell you which currency unit is used, whether subunit rounding applies, or whether negative amounts are allowed for refunds. The XSD should clearly document field meaning and include currency where appropriate, noting that:

- `fractionDigits="2"` is a **contract** choice, not valid for every currency.
- Rounding for taxes, fees, and balances must follow **business rules**, never defaulting blindly to `HALF_UP` or `HALF_EVEN`.
- Passing money through a `double` in any layer can corrupt precision even when SOAP uses `xs:decimal`.
- During manual serialization, `BigDecimal.toPlainString()` avoids scientific notation; let the JAXB serializer produce valid `xs:decimal` lexical output and inspect the actual XML.

Value smoke-test table:

| Case | Expectation |
|---|---|
| `0` or `0.00` | Valid since `minInclusive="0"` |
| `125000.50` | Valid |
| `-0.01` | Invalid |
| `123.456` | Invalid due to fractional digits exceeding limit |
| Number with over 18 significant digits | Invalid due to `totalDigits` |
| `1.2E3` | Not a valid lexical form for `xs:decimal` |

A contract-first SOAP service must test both **boundary values** and **XML lexical forms**, not just Java arithmetic results.

## 6. Binary Data: `base64Binary`, `hexBinary`, and MTOM

### 6.1. XML Does Not Carry Raw Bytes Like Ordinary Text

XML is a text format. To carry arbitrary bytes inside an element, XSD provides two common types:

- **`xs:base64Binary`:** encodes bytes as Base64 characters. For example, the 5 ASCII bytes of `Hello` encode to `SGVsbG8=`.
- **`xs:hexBinary`:** encodes each byte as two hexadecimal digits. The same 5 bytes become `48656C6C6F`.

~~~xml
<xs:element name="inlineData" type="xs:base64Binary"/>
<xs:element name="digest" type="xs:hexBinary"/>
~~~

Corresponding instances:

~~~xml
<r:inlineData xmlns:r="urn:demo:receipt:v1">SGVsbG8=</r:inlineData>
<r:digest xmlns:r="urn:demo:receipt:v1">48656C6C6F</r:digest>
~~~

In Java/JAXB, both can map to `byte[]`. However, their **XML lexical formats** are completely different; using the wrong encoder or XSD declaration will cause the receiver to reject the payload.

In section 3's XSD, `document` is `xs:base64Binary`. A small SOAP payload can send it inline:

~~~xml
<r:document xmlns:r="urn:demo:receipt:v1">SGVsbG8=</r:document>
~~~

This is merely **the 5 demo bytes for "Hello"**, not a PDF. Never assume a file is a valid PDF based on field name, MIME type, or Base64 encoding. For real documents, validate file signature, format, size, malware policy, and integrity per business requirements.

### 6.2. Size and Cost of Base64

Base64 encodes every 3 bytes into 4 characters, making the encoded content roughly **4/3 the original byte size** (excluding XML tags, headers, line breaks, and parser overhead). For a 12 MiB file, raw Base64 text is roughly 16 MiB.

Consequences:

1. Larger SOAP Envelopes and higher bandwidth consumption.
2. XML parsers may hold both the encoded string and decoded bytes in memory simultaneously.
3. `byte[]` forces the application to load the entire document into the heap.
4. Schema validation, canonicalization, and XML signatures amplify CPU and memory load.
5. Even a syntactically valid request can exhaust resources if size limits are absent.

For large blobs, **MTOM (Message Transmission Optimization Mechanism)** and **XOP (XML-binary Optimized Packaging)** optimize transmission by moving binary data into MIME attachments instead of embedding huge Base64 text inside the XML body.

### 6.3. MTOM/XOP Is Not a New Schema Type

The XSD contract still declares `xs:base64Binary`. When both endpoints and the protocol support MTOM, the SOAP message on the wire becomes a **MIME multipart** package in which the SOAP XML contains an include reference:

~~~xml
<r:document xmlns:r="urn:demo:receipt:v1"
            xmlns:xop="http://www.w3.org/2004/08/xop/include">
  <xop:Include href="cid:receipt-pdf-1@example.test"/>
</r:document>
~~~

This is only an **XML fragment extracted from an MTOM/XOP package**, not a standalone request you can send with `curl -H "Content-Type: text/xml"`. The actual MIME package includes a root part, boundaries, content IDs, and binary parts; the `Content-Type` is typically `multipart/related` referencing `application/xop+xml` and the matching SOAP version.

- In the **XML infoset model**, `document` still represents `xs:base64Binary` binary content.
- In the **wire packaging model**, the binary bytes live in an external MIME part outside the SOAP XML.
- Enabling MTOM does **not** turn every blob into an attachment automatically: the runtime may inline small payloads or apply threshold policies.
- MTOM does not inherently sign or encrypt attachments. If a partner uses WS-Security, configure a profile/policy that properly handles attachments and XOP.

### 6.4. When to Use `byte[]` vs. `DataHandler`

| Requirement | Typical Java Type | Trade-off |
|---|---|---|
| Very small payloads, easy testing | `byte[]` | Simple, though data stays in the heap |
| Larger files requiring MIME/MTOM | `jakarta.activation.DataHandler` or suitable stream abstraction | Avoids holding the entire payload in one `byte[]`; actual streaming depends on runtime |
| Binary hashes/digests | `byte[]` + agreed `hexBinary`/`base64Binary` XSD | Must agree on algorithm and encoding |
| Documents too large for SOAP Body | Separate file transfer protocol + metadata/reference | Adds protocol/lifecycle, yet gives tighter control for large files |

When using `DataHandler`, check temp-file spooling/threshold settings, input stream lifetimes, size checks **before and after decoding**, and temp-file cleanup. **MTOM does not guarantee zero-copy** or guarantee the server avoids buffering in RAM; that depends on the exact runtime pipeline.

## 7. Custom JAXB Adapters: When the Schema Is Right but the Domain Model Differs

### 7.1. Where Does `XmlAdapter` Operate?

In JAXB/Jakarta XML Binding, `XmlAdapter<ValueType, BoundType>` converts between the wire representation JAXB understands (`ValueType`) and the Java object you want to use (`BoundType`), in both directions.

~~~mermaid
flowchart LR
    XML["XSD-compliant XML"] --> JAXB["JAXB lexical value"]
    JAXB -->|unmarshal| AD["XmlAdapter"]
    AD --> JAVA["Java domain value"]
    JAVA -->|marshal| AD
    AD --> JAXB
    JAXB --> XML
~~~

Example converting `xs:dateTime` to `Instant`. The contract requires timestamps to carry a timezone/offset and maps them to an absolute instant, without depending on the host's default timezone.

~~~java
package com.example.receipt.xml;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import jakarta.xml.bind.annotation.adapters.XmlAdapter;

public final class InstantOffsetAdapter
        extends XmlAdapter<String, Instant> {

    @Override
    public Instant unmarshal(String text) {
        if (text == null) {
            return null;
        }
        // Require Z or +/-HH:MM; never assume a default timezone.
        return OffsetDateTime.parse(
                text, DateTimeFormatter.ISO_OFFSET_DATE_TIME)
                .toInstant();
    }

    @Override
    public String marshal(Instant instant) {
        if (instant == null) {
            return null;
        }
        // Output convention: UTC ISO-8601 with trailing Z.
        return DateTimeFormatter.ISO_INSTANT.format(instant);
    }
}
~~~

Annotating the JAXB-bound field (illustrating a DTO using field access):

~~~java
import java.time.Instant;
import jakarta.xml.bind.annotation.XmlAccessorType;
import jakarta.xml.bind.annotation.XmlAccessType;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlSchemaType;
import jakarta.xml.bind.annotation.adapters.XmlJavaTypeAdapter;

@XmlAccessorType(XmlAccessType.FIELD)
public class ReceiptXmlModel {

    @XmlElement(name = "processedAt", required = true)
    @XmlSchemaType(name = "dateTime")
    @XmlJavaTypeAdapter(InstantOffsetAdapter.class)
    private Instant processedAt;

    public Instant getProcessedAt() {
        return processedAt;
    }
    public void setProcessedAt(Instant processedAt) {
        this.processedAt = processedAt;
    }
}
~~~

**Example scope:** this adapter + field illustrates converting a single value. This class is not the complete JAXB model for section 3's `GetReceiptResponse` (which has additional fields and namespaces), and should not be used to republish a code-first WSDL. For XSD-generated models, use **external binding customizations** or appropriate JAXB configuration so the adapter survives regeneration; never hand-edit generated sources expecting changes to persist.

**Deliberate restriction:** `xs:dateTime` permits timestamps without offsets, whereas `InstantOffsetAdapter` rejects them. This is an application-level business contract rule not fully captured by raw XSD 1.0 `xs:dateTime`. If a partner validly sends offset-less timestamps, this adapter will fail; align policies with the sender or retain `XMLGregorianCalendar` to preserve exact schema semantics.

### 7.2. `LocalDate` Adapters Only When Policy Is Explicit

For `xs:date` without timezones, Java `LocalDate` is a natural domain type. However, `xs:date` can include a timezone offset; the simple adapter below is **only appropriate** when the contract explicitly mandates `yyyy-MM-dd` dates with no offset:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import jakarta.xml.bind.annotation.adapters.XmlAdapter;

public final class IsoLocalDateAdapter
        extends XmlAdapter<String, LocalDate> {
    @Override
    public LocalDate unmarshal(String text) {
        return text == null ? null :
                LocalDate.parse(text, DateTimeFormatter.ISO_LOCAL_DATE);
    }

    @Override
    public String marshal(LocalDate date) {
        return date == null ? null :
                date.format(DateTimeFormatter.ISO_LOCAL_DATE);
    }
}
~~~

Do not apply this adapter indiscriminately to every `xs:date`: XSD allows timezone suffixes and edge-case year formats not covered by standard `ISO_LOCAL_DATE`. When partners require full XSD lexical coverage, retain `XMLGregorianCalendar` or write a converter/validator tailored to the agreed profile.

### 7.3. Adapters Should Never Silently Mutate Data

Principles for a solid `XmlAdapter`:

1. **Define explicit policy:** which inputs are valid, whether timezones are required, and whether output is canonicalized.
2. **Preserve bidirectional fidelity:** marshal/unmarshal round-trips must not lose critical business information.
3. **Respect null and optional semantics:** distinguish absent, `xsi:nil="true"`, and empty strings where the contract separates them.
4. **Fail loudly:** invalid formats should trigger a controlled conversion failure mapped to a SOAP Fault rather than silently falling back to defaults.
5. **Never hide rounding:** if decimals exceed `fractionDigits`, reject or apply an explicitly agreed business rounding rule.
6. **Stay host-independent:** avoid `ZoneId.systemDefault()`, `Locale.getDefault()`, and regional formatting on wire formats.
7. **Keep sensitive data out of exceptions/logs:** especially account numbers, birthdates, documents, and tokens.

### 7.4. Should You Adapt `BigDecimal` to `String`?

Usually **no**: JAXB already maps `xs:decimal` to `BigDecimal`. Write an adapter only if you truly need a dedicated domain type like `Money` carrying currency and business rules—remembering that two separate XSD fields `amount` + `currency` cannot be collapsed into one XML text value by a single-field JAXB adapter.

If you want `Money` in the domain layer, a cleaner approach is:

~~~java
// Boundary JAXB model retains separate amount and currency fields.
BigDecimal amount = xmlResponse.getAmount();
String currency = xmlResponse.getCurrency();

// Map to domain object via an explicit policy.
Money money = Money.of(amount, currency);
~~~

This illustrates domain model integration: `Money` and `xmlResponse` are defined in your application. It keeps the XSD as the source of truth while separating XML validation from monetary business rules.

## 8. Configuring OXM and MTOM in Spring Web Services

### 8.1. `Jaxb2Marshaller` for a SOAP Client

Spring OXM provides `org.springframework.oxm.jaxb.Jaxb2Marshaller`. With `WebServiceTemplate`, one marshaller can handle both requests and responses:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;

@Configuration
public class ReceiptSoapClientConfig {

    @Bean
    public Jaxb2Marshaller receiptMarshaller() {
        Jaxb2Marshaller m = new Jaxb2Marshaller();
        // Package must contain XSD-generated classes.
        m.setContextPath("com.example.receipt.contract");
        m.setMtomEnabled(true);
        return m;
    }

    @Bean
    public WebServiceTemplate receiptWebServiceTemplate(
            Jaxb2Marshaller receiptMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(receiptMarshaller);
        template.setUnmarshaller(receiptMarshaller);
        return template;
    }
}
~~~

To run properly, you need a JAXB API/runtime compatible with your Spring version, a `com.example.receipt.contract` package containing discoverable JAXB models (`ObjectFactory` or valid `jaxb.index`), and a SOAP message factory/transport supporting attachments. `setMtomEnabled(true)` enables MTOM on the JAXB marshaller; **it does not guarantee the server, gateways, or partners support MTOM**.

For server-side Spring-WS `@Endpoint` methods, argument and return-value adapters have their own JAXB resolution mechanisms. **Do not assume the client `receiptMarshaller` bean is automatically used by every server endpoint adapter**. When using custom `XmlAdapter`s and MTOM, verify both server and client sides.

### 8.2. Invoking the Service with `WebServiceTemplate`

Example assuming `GetReceiptRequest` and `GetReceiptResponse` were generated from the XSD:

~~~java
GetReceiptRequest request = new GetReceiptRequest();
request.setReceiptId("REC-1001");

GetReceiptResponse response = (GetReceiptResponse)
        receiptWebServiceTemplate.marshalSendAndReceive(
            "https://partner.example.test/soap/receipt", request);

BigDecimal amount = response.getAmount();
XMLGregorianCalendar processedAt = response.getProcessedAt();
~~~

This snippet shows the call flow rather than a standalone Java program; real code requires imports, bean injection, live endpoints, security, timeouts, and fault handling. Some schemas generate `JAXBElement<GetReceiptRequest>` and `JAXBElement<GetReceiptResponse>` via `ObjectFactory` instead of `@XmlRootElement`-annotated classes; in that case, marshal and unmarshal the root wrapper properly.

### 8.3. `DataHandler` Instead of `byte[]`

A JAXB-bound model can carry binary data via `DataHandler`:

~~~java
import jakarta.activation.DataHandler;
import jakarta.xml.bind.annotation.XmlElement;
import jakarta.xml.bind.annotation.XmlMimeType;

@XmlElement(name = "document")
@XmlMimeType("application/pdf")
private DataHandler document;
~~~

This is a **field snippet**, not a complete JAXB class. When models are generated from XSDs bearing `xmime:expectedContentTypes`, some JAXB tools select `DataHandler` instead of `byte[]` depending on tooling and binding configs. Always inspect the generated code.

Populating from a trusted file source in an illustrative DTO:

~~~java
import jakarta.activation.DataHandler;
import jakarta.activation.FileDataSource;
import java.io.File;

File file = new File("receipt.pdf");
DataHandler content = new DataHandler(new FileDataSource(file));
response.setDocument(content);
~~~

`setDocument` exists only if the DTO provides that accessor. Never build file paths from untrusted input; verify permissions, path traversal protection, size, true content type, and stream lifetimes. A MIME header or `.pdf` extension never proves the content is safe.

### 8.4. Layer Responsibilities with MTOM

| Layer | Responsibility |
|---|---|
| XSD/WSDL | Declares `xs:base64Binary`, MIME hints, and contract policy |
| JAXB model | Represents binary data as `byte[]` or `DataHandler` |
| OXM | Marshals/unmarshals XML, producing attachments when MTOM is active |
| SOAP message factory | Builds the SOAP package, MIME parts, and Content-IDs |
| HTTP/gateway | Forwards and enforces limits on `multipart/related` |
| WS-Security | Handles signatures/encryption and attachments per profile |
| Application | Validates size, genuine file type, authorization, and cleanup |

One partner may understand **inline Base64** yet reject **MTOM**. Another may require MTOM for large files. Verify the contract and run end-to-end tests across the real HTTP/gateway path.

## 9. Conversion, XSD Validation, and Business Validation Are Three Separate Responsibilities

| Input | Conversion | XSD Validation | Business Validation |
|---|---|---|---|
| `2026-02-30T10:00:00Z` | Date/time parser may fail | Non-existent date ⇒ invalid | Not reached |
| `2026-11-27T09:18:00` | `XMLGregorianCalendar` reads it; `InstantOffsetAdapter` rejects it | Raw `xs:dateTime` permits offset-less values | Offset-required rule ⇒ rejected |
| `123.456` | `BigDecimal` reads it | Fails `fractionDigits=2` | Not posted |
| `-10.00` | `BigDecimal` reads it | Fails `minInclusive=0` | Refunds may require a distinct contract |
| `SGVsbG8=` | Decodes to 5 bytes | Valid `base64Binary` | Not a valid PDF |
| PDF exceeding quota | Bytes may decode cleanly | XSD may not cap byte count | Rejected for exceeding size limit |

Spring-WS provides `PayloadValidatingInterceptor` to validate payloads against configured XSDs; JAXB also supports schema validation depending on integration. **Simply having an XSD or XSD-generated classes does not guarantee full runtime validation.**

~~~mermaid
flowchart TD
  A["SOAP request"] --> B["HTTP/MIME size & resource limits"]
  B --> C["Hardened SOAP/XML parser"]
  C --> D["XSD validation"]
  D --> E["JAXB unmarshal + XmlAdapter"]
  E --> F["Business validation"]
  F --> G["Business service"]
  G --> H["Response JAXB marshal"]
  H --> I["SOAP response"]
~~~

This is a responsibility model, not a claim of exact interceptor/adapter ordering for every configuration. Untrusted input must be bounded and validated before reaching business logic or storage.

### 9.1. Distinguishing Omitted, Nil, and Empty

- **Omitting an element** is valid only when `minOccurs="0"` or the content model permits it.
- **`xsi:nil="true"`** is valid only when the element declares `nillable="true"`.
- **An empty element** like `<amount/>` is not a valid decimal; `<processedAt/>` is not a valid dateTime. For `xs:base64Binary`, an empty string represents a zero-byte array, which still requires business validation.

Never adapt "absent, nil, and empty" into the same default value if the contract distinguishes them.

## 10. SOAP Faults, XML Security, and Certificates

### 10.1. Common Failure Modes

Several failures occur **before the endpoint is ever invoked**:

- Wrong SOAP Envelope namespace/version or malformed XML.
- Lexical errors in dates/times, decimals, Base64, or XSD facet/occurrence violations.
- `XmlAdapter` rejecting missing timezones or disallowed formats.
- Corrupted MIME parts, missing Content-IDs, or size-limit violations.
- Invalid SOAP signature, untrusted certificate, or expired timestamp.

Failures should map to contract-compliant SOAP Faults without exposing stack traces, local file paths, tokens, or raw files. Spring-WS provides `EndpointExceptionResolver` and SOAP fault resolvers; parser/transport/security failures may take different paths, so test the entire pipeline.

### 10.2. XML Parsers and Resource Protection

Control the following:

1. Cap total HTTP body size, MIME part count, individual attachment size, read timeouts, and CPU time.
2. Harden parsers against XXE/external entities; never fetch untrusted external schemas/DTDs.
3. Bound **post-decoding** Base64 bytes; checking raw XML size alone is insufficient.
4. Avoid holding large files entirely in `byte[]` when streaming is needed; verify runtime spooling, temp files, and cleanup.
5. Inspect actual file contents rather than trusting filenames, extensions, MIME headers, or `@XmlMimeType`.
6. Protect XML signature verification, canonicalization, and attachment processing against maliciously complex payloads.

### 10.3. WS-Security with MTOM

TLS/HTTPS protects the transport channel; WS-Security protects parts of the SOAP message with signatures, encryption, tokens, and timestamps. With MTOM/XOP:

- Optimized attachments differ on the wire from inline Base64; signing and canonicalization must use compatible profiles/transforms.
- Verify attachment security policies and actual support across Spring-WS/CXF, gateways, and partners.
- Never assume enabling MTOM leaves SOAP Body signature behavior unchanged; test signature verification in both directions.
- Keystores, truststores, certificate chains, rotation, replay protection, and business authorization are independent of JAXB/OXM.
- Avoid logging full SOAP Bodies or attachments containing sensitive documents or data.

If a partner does not support MTOM or the required WS-Security profile, agree on another approach together. Never alter the official XSD/WSDL unilaterally just to appease one runtime.

## 11. Meaningful Marshalling/Unmarshalling Tests

Do not only test that an object gets created. In SOAP, verify both **Java values** and **generated XML** against the contract. Minimum test matrix:

| Category | Test Input | What Must Be Proven |
|---|---|---|
| Date/Time | `2026-11-27T09:18:00+07:00` and `2026-11-27T02:18:00Z` | Both resolve to the same instant despite differing lexical strings |
| Date/Time | `2026-11-27T09:18:00` without offset | Rejected by policy adapter, or handled per agreed contract |
| Date/Time | Non-existent date, fractional seconds | XSD/parser accepts or rejects accurately |
| Business Date | `2026-11-27` under different server timezones | `LocalDate`/calendar date never shifts to another day |
| Decimal | `0`, `125000.50`, `totalDigits` boundary | Precision preserved, XSD validation accurate |
| Decimal | `-1.00`, `123.456`, `1.2E3` | Lexical/facet error raised without silent rounding |
| Inline Binary | `SGVsbG8=` | Decodes cleanly to the 5 bytes of `Hello` |
| Invalid Binary | Base64 with invalid characters or padding/length | Rejected as invalid input |
| MTOM | Large file via MIME/XOP attachment | SOAP + attachment round-trip preserves bytes and checksum |
| Compatibility | WSDL-generated Java/CXF or .NET client | Real interoperability on namespaces, SOAP Faults, and policies |

### 11.1. Testing Adapters Against Absolute Values

Illustrative JUnit 5 test for section 7's `InstantOffsetAdapter`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import org.junit.jupiter.api.Test;

class InstantOffsetAdapterTest {
    private final InstantOffsetAdapter adapter =
            new InstantOffsetAdapter();

    @Test
    void convertsDifferentOffsetsToSameInstant() {
        Instant fromHcm =
                adapter.unmarshal("2026-11-27T09:18:00+07:00");
        Instant fromUtc =
                adapter.unmarshal("2026-11-27T02:18:00Z");

        assertEquals(fromUtc, fromHcm);
        assertEquals("2026-11-27T02:18:00Z",
                adapter.marshal(fromHcm));
    }

    @Test
    void rejectsTimestampWithoutOffset() {
        assertThrows(DateTimeParseException.class,
                () -> adapter.unmarshal("2026-11-27T09:18:00"));
    }
}
~~~

This test verifies the **adapter rules**; it does not verify that JAXB annotations are wired to the right property or how they affect the WSDL. Add JAXB marshalling/unmarshalling tests, XSD validation, and SOAP integration tests.

### 11.2. Testing `BigDecimal`

Comparison:

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assert a.compareTo(b) == 0;
assert !a.equals(b);

BigDecimal amount = new BigDecimal("125000.50");
assert amount.compareTo(new BigDecimal("125000.50")) == 0;
~~~

In practice, use JUnit assertions instead of Java's `assert` keyword so tests do not depend on JVM `-ea`. This snippet illustrates semantics. To test XSD facets, construct XML with valid and invalid `amount` values and run a **schema validator**; standalone `BigDecimal` tests cannot replace that.

### 11.3. Testing Binary Data Integrity

For binary files, compare **byte arrays or SHA-256 hashes of the raw bytes** before sending and after receiving, rather than comparing MIME boundaries or Base64 strings, because wire encodings may vary while representing identical binary data.

Example SHA-256 check purely to verify data integrity in a test:

~~~java
import java.security.MessageDigest;
import java.util.Arrays;

byte[] before = ...;  // Original bytes read from test fixture.
byte[] after = ...;   // Bytes received and decoded over SOAP.

byte[] digestBefore =
        MessageDigest.getInstance("SHA-256").digest(before);
byte[] digestAfter =
        MessageDigest.getInstance("SHA-256").digest(after);

if (!Arrays.equals(digestBefore, digestAfter)) {
    throw new AssertionError("Binary payload changed during SOAP transfer");
}
~~~

This is not a digital signature or sender authentication mechanism; SHA-256 is used here purely as a test integrity check. For security requirements, use signatures/MACs or WS-Security per agreed policy.

## 12. Compatibility and Versioning When Changing Mappings

A Java change may remain purely internal **or** inadvertently alter emitted XML. Distinguish the two:

| Change | Impact to Check |
|---|---|
| Switching `XMLGregorianCalendar` to `Instant` + adapter while preserving old schema XML | Safe only if it accepts all partner values and preserves semantics |
| Automatically shifting offset-less `dateTime` to UTC | Risks changing **instant semantics**; unsafe unless agreed |
| Changing `xs:decimal` to `xs:double` | Alters contract and precision; likely breaks clients |
| Tightening `fractionDigits` | Previously valid values may start failing |
| Changing `xs:base64Binary` to `xs:hexBinary` | Breaks XML lexical format and contract structure |
| Enabling MTOM while keeping XSD `base64Binary` | Schema type stays identical, yet transport/packaging/policy must be supported by clients |
| Changing optional field to required | Older clients may omit the field |
| Changing JAXB-generated class/namespace | May alter root or child QNames if mapping stability is broken |

Never declare compatibility merely because Java compiles or one service returns HTTP 200. Verify real XML elements, namespaces, offsets, decimal text, binary bytes, SOAP Faults, and security in partner environments.

### A Common Real-World Bug

A system stores `processedAt` in a Java `LocalDateTime`; the adapter falls back to the machine's default timezone. In Vietnam, an offset-less timestamp is interpreted as `09:18 +07:00`; on a UTC server, it is interpreted as `09:18Z`. The exact same XML yields two instants seven hours apart. This is a **semantic bug at the mapping layer**, not a Java parser bug. The fix is locking down timezone policy in the contract and rejecting incomplete inputs when an instant is required.

Another case: monetary value `125000.50` passes through a `double` before being written to the database as decimal. Calculations or rounding can corrupt the value; using `xs:decimal` in SOAP cannot recover precision already lost in Java. Keeping `BigDecimal` end-to-end across monetary pipelines is foundational design.

## 13. Guided Practice Exercises

### Exercise 1 — Same Instant or Not?

Two values:

~~~text
2026-11-27T09:18:00+07:00
2026-11-27T02:18:00Z
~~~

**Question:** Do they represent the same instant? What will `InstantOffsetAdapter` return?

**Hint:** Yes, both equal `2026-11-27T02:18:00Z`. If you need to preserve the original offset for contract display, `Instant` drops that offset; consider `OffsetDateTime` or a separate field.

### Exercise 2 — XSD Accepts, Adapter Rejects

`xs:dateTime` in XSD 1.0 permits `2026-11-27T09:18:00`. Why does the sample adapter reject it?

**Hint:** Because the application enforces an **offset-required policy** to resolve a unique instant. That is a stricter constraint than the base XSD type; it must be published, agreed upon, and tested for compatibility.

### Exercise 3 — Decimals and Rounding

Incoming XML sends `<amount>123.456</amount>` against an XSD with `fractionDigits="2"`. Should unmarshalling silently round it to `123.46`?

**Hint:** Never silently mutate it. That input violates the contract. If business rules want to accept three decimal places and round them, define that rule and update the schema accordingly.

### Exercise 4 — Binary and MTOM

A SOAP client sends a 15 MiB PDF via inline Base64 and the server binds it to `byte[]`. What concerns must you evaluate before switching to MTOM?

**Hint:** Request/decoded byte limits, MIME quotas, memory/streaming behavior, XOP support across server/gateway/client, WS-Security attachment policies, Content-ID handling, and checksum verification of raw bytes.

### Exercise 5 — Fault Testing

A partner sends the string `abc` in the `amount` element declared as `xs:decimal`. The endpoint method is never invoked. What category of error is this?

**Hint:** An XML syntax/type error at the OXM/XSD boundary. Return a controlled SOAP Fault via the stack rather than blaming business service logic or exposing stack traces.

## 14. Pre-Release Checklist for SOAP Contracts

- [ ] XSD uses the right `xs:date`, `xs:time`, `xs:dateTime`, `xs:decimal`, and binary types matching data semantics.
- [ ] Timezone/offset policy is agreed per field; no silent fallback to machine default timezones.
- [ ] `BigDecimal` preserves precision; rounding, scale, and currency follow explicit rules.
- [ ] Every `XmlAdapter` handles null, invalid inputs, round-trips, and potential data loss.
- [ ] JAXB models and namespaces are generated from the authoritative XSD without arbitrary hand edits.
- [ ] Tests cover XML lexical forms and schema validation in addition to Java objects.
- [ ] Payload thresholds are defined to choose between inline Base64 and MTOM appropriately.
- [ ] MIME attachments are size-bounded, validated by genuine file content, and safely streamed/cleaned up.
- [ ] Both Spring-WS clients and independent clients confirm payload QNames, SOAP Faults, and binary bytes.
- [ ] WS-Security, TLS/certificates, XML parser hardening, and attachment policies are tested.
- [ ] Sample XML/MTOM fixtures and regression tests exist to catch changes after upgrading JAXB/Spring-WS/CXF.
- [ ] Successful marshalling/unmarshalling is never mistaken for passing contract, business, or security validation.

**Key takeaway:** Sound OXM design in Spring Web Services keeps **XSD/WSDL as the contract**, uses `XMLGregorianCalendar` or policy-explicit adapters for dates and times, preserves `BigDecimal` for decimals, selects `byte[]`/`DataHandler` and MTOM based on payload size, and tests XML, SOAP Faults, and security with real clients. The goal is preserving data semantics and cross-system interoperability, not merely instantiating Java objects.
