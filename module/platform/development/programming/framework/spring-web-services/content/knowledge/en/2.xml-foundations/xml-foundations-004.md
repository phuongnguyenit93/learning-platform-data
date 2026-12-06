# XML Declarations, Character Encodings, and Special Character Handling

When building **contract-first** SOAP services with Spring Web Services (Spring-WS), XML appears not only in exchanged messages but also as the format of XSD and WSDL files. An unescaped `&` character, a document declaring UTF-8 while actually saved in another encoding, or an illegal control character can cause parsing to fail **before the request ever reaches the endpoint**.

This lesson explains how to write a standard XML declaration, choose and control character encodings, handle special characters, and apply those rules across contract design, JAXB mapping, SOAP messaging, and integration troubleshooting.

## 1. XML Structure and the Document Prolog Declaration

A *well-formed* XML document has exactly one root element, matching opening/closing tags, case-sensitive tag names, quoted attribute values, and properly handled special characters.

Example of a document representing an order creation request:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<ord:TaoDonHangRequest xmlns:ord="urn:example:orders:v1"
                       kenh="B2B">
    <ord:maDon>DH-2026-001</ord:maDon>
    <ord:nguoiNhan>Nguyen Thi Anh</ord:nguoiNhan>
    <ord:ghiChu>Deliver before 17:00 &amp; call on arrival.</ord:ghiChu>
</ord:TaoDonHangRequest>
~~~

The first line is the **XML declaration**, which has the form:

~~~xml
<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
~~~

| Component | Meaning | Recommendation |
| --- | --- | --- |
| `version` | Version of XML rules the parser must apply. | Use `1.0` for standard SOAP integrations; avoid choosing `1.1` unless you have confirmed the entire system supports it. |
| `encoding` | Character encoding name used to decode the document's bytes into characters. | Use `UTF-8` and ensure the actual bytes are also UTF-8. |
| `standalone` | Indicates whether the document relies on external markup declarations that could affect its content. | Usually omitted; do not add `yes` unless you understand DTDs and external declarations. |

Key points to remember:

- An XML declaration is **not mandatory in every document**, but stating the version and encoding makes inspection easier for readers, tools, and integrating systems.
- If an XML declaration is present, it must appear at the very start of the document (after a BOM, if present); no whitespace, comments, or other data may precede it. The order of pseudo-attributes in the declaration is `version`, `encoding`, then `standalone` when present.
- The `<?xml ... ?>` construct may only be used at the **start of a complete XML document**. Do not insert another declaration inside `soap:Body` or an XML fragment embedded inside another document.
- `xmlns:ord` declares the namespace for element names; namespaces determine XML name semantics in the contract, **not** the character encoding. The `ord` prefix can be changed as long as the namespace URI remains correct.
- XSD, WSDL, and SOAP Envelope documents all follow these same fundamental XML rules.

**Distinguishing well-formed from valid:** The document above can be well-formed because its tags and escaping are valid, yet still *invalid against the XSD* if the contract does not allow the `kenh` attribute, lacks a required element, or has a data type mismatch. The parser checks well-formedness; the XSD validation step verifies the contract.

## 2. Encoding: From Bytes on the Wire to Characters in Java

### 2.1. What Problem Does Encoding Actually Solve?

XML is a structured sequence of characters, whereas files and HTTP payloads store **bytes**. Character encoding defines how those bytes are interpreted into Unicode characters, as well as how characters are serialized back into bytes on output.

For example, the character `Á` in `Ánh` is represented by Unicode code point U+00C1. In UTF-8, this character occupies two bytes `C3 81`; meanwhile `&` (U+0026) occupies the byte `26`. The XML escape `&amp;`, by contrast, consists of **five ASCII characters** representing a single `&` character after the parser finishes reading. Encoding and escaping operate at two different layers.

| Processing Layer | Example | What Must Be Guaranteed |
| --- | --- | --- |
| XML/XSD/WSDL file | File saved as UTF-8 | Bytes on disk match the declaration. |
| HTTP SOAP | `Content-Type: text/xml; charset=utf-8` | Declared charset matches the bytes of the message body. |
| XML Parser | Bytes → Unicode code points → XML tree | No malformed byte sequences, illegal XML characters, or broken syntax. |
| Java/JAXB | `String` containing `Nguyễn Thị Ánh` | Character values are preserved; Java APIs typically work with UTF-16 code units. |
| XML Serializer | Object tree → XML → bytes | Proper syntax escaping and output in the chosen encoding. |

UTF-8 is the most common choice for enterprise integration: ASCII-compatible for basic characters, supports all of Unicode, and works cleanly for Vietnamese and multilingual text. UTF-16 is also a valid XML encoding, though byte order must be agreed upon; mixing UTF-8, UTF-16, or legacy encodings across components creates hard-to-diagnose bugs. Encodings such as ISO-8859-1 cannot represent Vietnamese characters completely.

### 2.2. XML Declaration, BOM, and HTTP Content-Type

Three common metadata/byte sources when reading an XML message are:

1. **Actual bytes**: the ultimate input stream the parser must decode.
2. **BOM** (*byte order mark*): can be used to detect encoding, especially UTF-16 byte order. UTF-8 can have a BOM, though many pipelines choose **UTF-8 without BOM** to avoid issues in text-processing tools.
3. **XML declaration and transport metadata**: e.g., `encoding="UTF-8"` and the `charset` parameter in HTTP `Content-Type`.

There is no single identical handling behavior across every parser, transport, and input API. The safe integration rule is to **keep the actual bytes, XML declaration, and HTTP charset synchronized**; never rely on the system guessing or silently recovering when they conflict.

Examples of two common Content-Type headers:

~~~http
Content-Type: text/xml; charset=utf-8
~~~

The header above is typically used for SOAP 1.1. For SOAP 1.2, the media type is usually:

~~~http
Content-Type: application/soap+xml; charset=utf-8
~~~

SOAP 1.1 and SOAP 1.2 also differ in their Envelope namespace and how the action is represented; therefore, simply changing Content-Type does not switch SOAP versions.

**Note on BOM:** A UTF-8 BOM at the beginning of an XML document is valid, and compliant parsers recognize it. However, simple tools that mishandle a BOM or concatenate multiple XML documents into one stream can still fail. In modern pipelines, writing UTF-8 without a BOM and checking leading bytes helps reduce cross-environment discrepancies.

### 2.3. Vietnamese Characters, Emoji, and Unicode Normalization

With UTF-8, text like `Đặng Thị Hòa – delivery 🚚` can be represented cleanly in XML 1.0 provided the application and database support those characters. Characters outside the Basic Multilingual Plane, such as emoji, typically take four UTF-8 bytes and are represented in Java as UTF-16 surrogate pairs when accessed via `char`.

Two visually identical strings are not necessarily equal by code points: `é` can be U+00E9 or the combining sequence `e` + U+0301. XML does not automatically normalize all strings to NFC/NFD. If business logic requires normalization for name comparisons, search, or digital signatures, specify it clearly at the application layer and ensure sender and receiver apply the same normalization.

## 3. The Five Predefined Character Entities in XML

Inside XML content, `&` starts an entity or character reference and `<` starts a tag. To write them as literal data, they must be escaped.

| Desired Character | Written in XML | In Element Content | In Attributes |
| --- | --- | --- | --- |
| `&` | `&amp;` | Must escape | Must escape |
| `<` | `&lt;` | Must escape | Must escape |
| `>` | `&gt;` | Usually optional; required to avoid the `]]>` sequence in character data | Can be used directly, though escaping keeps things consistent |
| `"` | `&quot;` | Usually unnecessary | Must escape if the attribute is delimited with `"` |
| `'` | `&apos;` | Usually unnecessary | Must escape if the attribute is delimited with `'` |

These are the **five predefined entity names** in XML. Familiar HTML entities such as `&nbsp;` do not automatically exist in XML. Defining custom entities via a DTD is unsuitable for SOAP because it adds dependencies and widens the attack surface.

Valid examples:

~~~xml
<ord:ghiChu>R&amp;D: 3 &lt; 5, but 5 &gt; 3.</ord:ghiChu>
<ord:nguoiNhan tenHienThi="Duong &quot;An&quot; &amp; Associates"/>
<ord:nguoiNhan tenHienThi='O&apos;Brien'/>
~~~

After the parser processes this, the text value of `ord:ghiChu` is `R&D: 3 < 5, but 5 > 3.`. In the `tenHienThi` attribute, `&quot;` restores double quotes and `&apos;` restores the apostrophe.

Invalid examples:

~~~xml
<!-- Invalid: unescaped & -->
<ord:ghiChu>R&D & Sales</ord:ghiChu>

<!-- Invalid: < is parsed as opening a tag -->
<ord:ghiChu>Price < 100000</ord:ghiChu>

<!-- Invalid: " terminates the attribute prematurely -->
<ord:khach ten="Duong "An""/>
~~~

A common mistake is double-escaping. If the original data is `R&D`, the XML serializer needs to emit `R&amp;D`. If a developer manually replaces `&` with `&amp;` in a `String` and then passes that `String` to JAXB, the serializer may output `R&amp;amp;D`, causing the receiver to read `R&amp;D` instead of `R&D`.

**Rule of thumb:** Keep data as plain characters in your Java model; let JAXB or the XML serializer perform escaping exactly once when writing XML. Never assemble a SOAP Envelope by concatenating raw input strings.

## 4. Numeric Character References and CDATA

### 4.1. Decimal and Hexadecimal Character References

In addition to the five named entities, XML allows referencing characters by Unicode code point:

~~~xml
<ghiChu>Price: 100&#160;000 VND</ghiChu>
<ghiChu>Price: 100&#xA0;000 VND</ghiChu>
<ghiChu>Line 1&#10;Line 2</ghiChu>
~~~

`&#160;` and `&#xA0;` both represent U+00A0 (non-breaking space). `&#10;` is U+000A (line feed). Character references are appropriate when you need to represent a specific Unicode character in XML, but do not overuse them for accented text: UTF-8 can write `Đ`, `ộ`, `ữ` directly and clearly.

A numeric reference **cannot legalize a code point forbidden by XML**. For example, `&#0;` and `&#x0;` are both invalid in XML 1.0; the parser must raise an error even if the file's bytes are valid UTF-8.

### 4.2. CDATA: Preserving Syntax Characters Inside a Text Block

CDATA has the form `<![CDATA[...]]>`. Inside CDATA, `<` and `&` are treated as ordinary text, not as starting tags or entities:

~~~xml
<ord:ghiChu><![CDATA[
  Receiver wants to display: A < B && C > D
]]></ord:ghiChu>
~~~

CDATA is simply an alternative syntax for a **text node**. After parsing, the application receives character content; there is no guarantee that a serializer will preserve CDATA wrapping when outputting XML again.

Important limitations:

- The sequence `]]>` cannot appear intact inside a CDATA section because it marks the end of the section; you must split the section or use escaped XML text.
- CDATA does not permit Unicode code points forbidden by XML 1.0.
- CDATA does not replace XSD validation, security rules, or escaping in other layers such as SQL or HTML.
- With SOAP/JAXB, the standard approach is keeping content in a `String` and letting the serializer escape automatically; manually creating CDATA is rarely needed.

## 5. Which Characters Are Allowed in XML 1.0?

XML 1.0 permits the following code points in document content:

- U+0009 (TAB), U+000A (LF), and U+000D (CR).
- U+0020 through U+D7FF.
- U+E000 through U+FFFD.
- U+10000 through U+10FFFF.

These ranges **exclude** U+0000 (NUL), many control characters between U+0001 and U+001F, and lone UTF-16 surrogates U+D800–U+DFFF. Certain rarely used code points inside the allowed ranges are also discouraged by the XML specification.

| Input Data | Valid in XML 1.0? | Notes |
| --- | --- | --- |
| `Hello, Hanoi` | Yes | Written directly with UTF-8. |
| `A & B` | Yes, if serialized as `A &amp; B` | Raw `&` breaks syntax. |
| Line feed LF (U+000A) | Yes | Parsers apply line-ending normalization rules. |
| Emoji 🚚 (U+1F69A) | Yes | Requires UTF-8 transport and destination system support. |
| NUL (U+0000) | No | Cannot be fixed with `&#0;` or CDATA. |
| Lone surrogate (U+D800) | No | Commonly arises from Java strings truncated mid-pair. |

Example utility checking code points before sending data to an XML system. It uses `codePoints()` rather than iterating `char` by `char` so valid emoji surrogate pairs are not wrongly rejected:

~~~java
public final class Xml10Characters {
    private Xml10Characters() {}

    public static boolean isAllowed(int codePoint) {
        return codePoint == 0x09
                || codePoint == 0x0A
                || codePoint == 0x0D
                || (codePoint >= 0x20 && codePoint <= 0xD7FF)
                || (codePoint >= 0xE000 && codePoint <= 0xFFFD)
                || (codePoint >= 0x10000 && codePoint <= 0x10FFFF);
    }

    public static void requireValid(String value) {
        value.codePoints().forEach(codePoint -> {
            if (!isAllowed(codePoint)) {
                throw new IllegalArgumentException(
                        "Invalid character in XML 1.0: U+"
                        + Integer.toHexString(codePoint).toUpperCase()
                );
            }
        });
    }
}
~~~

When encountering invalid characters from imported files, legacy databases, or partner systems, **find the root cause and establish an explicit handling policy** (reject the data, sanitize according to business rules, or notify the sender). Silently stripping characters can corrupt order contents, especially in description fields with legal significance.

### 5.1. Whitespace Also Has Semantics

XML applies line-ending normalization rules during parsing; in attribute values, literal tab/newline characters are also subject to attribute-value normalization. The XSD layer may normalize further:

- `xs:string`: essentially preserves whitespace in the value after the XML parser processes it.
- `xs:normalizedString`: replaces TAB/LF/CR with spaces per the `whiteSpace` facet.
- `xs:token`: replaces and collapses whitespace sequences, and trims leading/trailing whitespace.

Thus, data that "looks the same" can differ semantically between `xs:string` and `xs:token`. Choose the XSD type based on field meaning: free-form notes typically need `xs:string`; normalized identifiers may suit a more restricted type.

## 6. Applying This to Contract-First SOAP with Spring Web Services

### 6.1. XSD Defines Structure and Data Types

Suppose the order creation service has request element `TaoDonHangRequest` in namespace `urn:example:orders:v1`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:example:orders:v1"
           xmlns:ord="urn:example:orders:v1"
           elementFormDefault="qualified">
    <xs:element name="TaoDonHangRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="maDon" type="xs:string"/>
                <xs:element name="ghiChu" type="xs:string"
                            minOccurs="0"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

This is a **standalone XSD document**, so it has its own XML declaration at the top of the file. A WSDL referencing or embedding this schema is also an XML document and must be stored/served with the proper encoding. The XSD defines `ghiChu` as `xs:string`, yet the value sent over the wire must still follow XML syntax and code point rules.

### 6.2. XML on the Wire Inside a SOAP Envelope

A valid SOAP 1.1 request for the XSD element above might look like:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header/>
    <soap:Body>
        <ord:TaoDonHangRequest>
            <ord:maDon>DH-2026-001</ord:maDon>
            <ord:ghiChu>Deliver to A &amp; B; avoid &lt;back door&gt;.</ord:ghiChu>
        </ord:TaoDonHangRequest>
    </soap:Body>
</soap:Envelope>
~~~

In Java, the content of `ghiChu` after unmarshalling is `Deliver to A & B; avoid <back door>.`. No `<back door>` tag exists in the XML tree because `<` was escaped.

Note that the XML declaration at the top belongs to the **entire SOAP Envelope**. If you construct a payload XML fragment for Spring-WS to place into `soap:Body`, do not add an XML declaration to that fragment. Spring-WS identifies the payload by element name and namespace, not by visible prefixes such as `ord` or `soap`.

### 6.3. JAXB Handles XML Escaping Automatically

In a system using modern Spring-WS with Jakarta JAXB, the request object can be mapped from XSD to a Java class. The example below demonstrates marshalling an object annotated with `@XmlRootElement` into a standalone XML document:

~~~java
import jakarta.xml.bind.JAXBContext;
import jakarta.xml.bind.Marshaller;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

// TaoDonHangRequest is a JAXB class generated/mapped from the XSD,
// annotated with @XmlRootElement matching the contract's root element.
TaoDonHangRequest request = new TaoDonHangRequest();
request.setMaDon("DH-2026-001");
request.setGhiChu("Deliver to A & B; avoid <back door>.");

JAXBContext context = JAXBContext.newInstance(TaoDonHangRequest.class);
Marshaller marshaller = context.createMarshaller();
marshaller.setProperty(Marshaller.JAXB_ENCODING, "UTF-8");
marshaller.setProperty(Marshaller.JAXB_FORMATTED_OUTPUT, true);

try (OutputStream out = Files.newOutputStream(Path.of("request.xml"))) {
    marshaller.marshal(request, out);
}
~~~

In the output file, JAXB encodes `&` and `<` using proper XML syntax. Do not call `replace("&", "&amp;")` on the data before `setGhiChu`. If the XSD-generated class uses `JAXBElement` rather than `@XmlRootElement`, you may need the corresponding `ObjectFactory` method to marshal the proper root element.

In Spring-WS applications, `Jaxb2Marshaller` is commonly paired with `WebServiceTemplate` (client) or endpoint payload marshalling. It handles object/XML mapping; the **SOAP Envelope, headers, and HTTP charset** also depend on message factory and transport configuration. The `Marshaller.JAXB_ENCODING` property in the standalone file example does not automatically override transport configuration.

With older Spring-WS versions using `javax.xml.bind` JAXB, encoding and escaping behavior remains the same; only the Java API package namespace and library dependencies differ.

### 6.4. At Which Layers Does Validation Happen?

A request can be rejected at several stages:

1. **Byte decoding / XML parsing:** charset errors, invalid entities, forbidden characters, or broken tag structure. The endpoint has usually not been invoked yet.
2. **XSD validation:** XML is well-formed, but `maDon` is missing, or the namespace or data type is wrong. In Spring-WS, a schema-validating interceptor can be used when configured appropriately.
3. **JAXB unmarshalling:** XML structure cannot be mapped to the defined class/type.
4. **Business processing at the endpoint:** values parse cleanly, but violate application rules—for example, a note exceeding an allowed limit.

Errors at these layers can result in a SOAP Fault depending on server configuration and exception mapping. Check logs at the corresponding layer rather than assuming an encoding failure is endpoint business logic.

## 7. XML Security and WS-Security Related to Character Content

**Entities and DTDs:** Beyond the five predefined entities, XML supports DTD declarations and custom entities. For enterprise SOAP integrations, configure parsers handling untrusted XML to restrict DTDs, external entities, and external resources to mitigate XXE and entity expansion risks. In Java, options such as `XMLConstants.FEATURE_SECURE_PROCESSING`, `XMLConstants.ACCESS_EXTERNAL_DTD`, `XMLConstants.ACCESS_EXTERNAL_SCHEMA`, and parser-specific flags for SAX/DOM/StAX must be configured for the API/parser in use; do not assume defaults are safe.

**XML Signature / WS-Security:** Digital signatures typically apply transforms and XML Canonicalization (C14N). Changing line endings, adding/altering namespaces, re-serializing a signed document, or inconsistent Unicode normalization can break signature verification even when the message looks nearly identical to a human reader. Do not manually edit signed XML; use compatible WS-Security libraries, configure the canonicalization algorithm per the contract, and finalize content before signing.

**Certificates do not fix encoding:** TLS and digital signatures authenticate or protect the channel or message, but they do not turn misencoded bytes, unescaped `&`, or U+0000 into valid XML. Transport security and well-formed XML are independent requirements that must both be satisfied.

## 8. Troubleshooting Common Errors

| Symptom | Likely Cause to Check | How to Resolve |
| --- | --- | --- |
| `Content is not allowed in prolog` | Stray bytes/characters before the document, concatenated files, or non-XML data. | Inspect leading bytes, BOM, actual HTTP body, and ensure the declaration is at position zero. |
| `Invalid byte ... of ... UTF-8 sequence` | Data was written in another encoding while the parser decodes UTF-8, or bytes are corrupted. | Compare raw bytes, declaration, and HTTP charset; emit consistent UTF-8. |
| `The entity name must immediately follow the '&'` | Raw `&` appears in text or an attribute. | Use `&amp;` or let the XML serializer escape automatically. |
| `The element type ... must be terminated` | Raw `<` was parsed as a tag, or opening/closing tags do not match. | Parse with an XML parser, escape `<` in data, and fix tag structure. |
| `An invalid XML character (Unicode: 0x0)` | String contains NUL or a code point forbidden by XML 1.0. | Check the data source and reject/sanitize under a controlled policy. |
| `Undeclared entity 'nbsp'` (or similar) | Using an HTML entity in XML where it is undefined. | Write UTF-8 characters directly or `&#160;` if U+00A0 is required. |
| JAXB reads `R&amp;D` instead of `R&D` | Double-escaped before marshalling. | Pass raw `String` values into JAXB; inspect serialized XML output. |
| SOAP Fault on validation/namespace | Element has wrong namespace or content mismatches XSD. | Re-check QName (namespace URI + local name), XSD, WSDL, and actual message. |
| WS-Security signature verification fails after proxy edits XML | Signed content/transforms no longer match. | Do not alter signed SOAP messages and verify the canonicalization pipeline. |

When investigating an error, save a sanitized test copy of the message and **compare raw bytes, HTTP Content-Type, and parser results**. Looking only at text already decoded by logs or a console can hide encoding root causes.

## 9. Hands-On Verification and Self-Test Workflow

Use the same XSD and SOAP request from Section 6 to test the following scenarios:

| Test Case | Initial `ghiChu` Data | Expectation |
| --- | --- | --- |
| 1 — Special characters | `R&D < priority group > 1` | JAXB emits well-formed XML; unmarshalling restores the exact original string. |
| 2 — Vietnamese and Unicode | `Deliver to Da Nang 🚚` | Sent/received over UTF-8 without losing accents or emoji. |
| 3 — Forbidden character | String containing U+0000 | Caught before sending or rejected by parser; `&#0;` does not fix the error. |
| 4 — Double escaping | Passing `R&amp;D` into `String` instead of `R&D` | Caught as altered value after marshal/unmarshal round-trip; fix at the data-creation layer. |
| 5 — Contract mismatch | Changing request namespace to another URI | XML may still be well-formed but no longer matches contract/XSD/endpoint. |
| 6 — Encoding mismatch | File saved in another encoding while declaring `UTF-8` | Parser fails or text corrupts; synchronize bytes and metadata. |

A practical test flow is **create Java data → marshal XML → parse XML → validate XSD → unmarshal → compare strings**. Afterward, run integration tests against a real SOAP client/server to uncover issues in HTTP headers, message factories, interceptors, and WS-Security. For character errors, verify both round-trip results and actual byte contents.

### Implementation Takeaways

- For SOAP/XSD/WSDL, standardize on **XML 1.0 + consistent UTF-8** from files to the wire.
- **Encoding** converts between bytes and characters; **XML escaping** represents syntax-significant characters. Neither replaces the other.
- Five predefined entities: `&amp;`, `&lt;`, `&gt;`, `&quot;`, `&apos;`. Numeric references and CDATA must still obey XML's legal character set.
- Use **JAXB/Spring-WS** to produce and read payloads; keep `String` values as raw text and avoid manual XML string concatenation or escaping.
- Treat **well-formed XML, XSD, namespaces, transport charset, and parser security** as separate layers; inspect errors at the right layer to pinpoint root causes quickly.
