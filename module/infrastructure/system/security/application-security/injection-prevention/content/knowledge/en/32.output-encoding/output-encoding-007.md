# XML Encoder: Context-Aware Data Encoding When Generating XML to Prevent Injection

## 1. What Problem Does an XML Encoder Solve?

XML (*Extensible Markup Language*) is a markup language with its own syntax. An XML document uses `<` and `>` to delimit element tags, `&` to start entities/references, quotes to wrap attribute values, plus additional rules for CDATA, comments, processing instructions, and namespaces.

An application may generate XML from:
- Customer names submitted from a form.
- Product descriptions or note contents.
- Values exported to SOAP, RSS, Atom, SVG, or configuration files.
- Metadata for documents, invoices, orders, or queue records.
- Database query results sent to a partner system.

An **unsafe** example concatenating raw input into XML:

```python
# AVOID: untrusted_name may contain XML syntax.
xml_document = (
    "<customer><name>"
    + untrusted_name
    + "</name></customer>"
)
```

If `untrusted_name` contains structurally meaningful characters such as `<` or `&`, the generated content may no longer be a **pure text node**. The receiving parser may interpret the data as different element/entity syntax, or reject the malformed document.

An **XML encoder** is a mechanism that converts data characters into a valid representation for a **specific position in an XML document** so the parser does not interpret them as markup. The preferred approach is an **XML serializer / DOM / streaming writer**: pass data into an API for **text content** or **attribute values**, letting the library emit the proper syntax and escaping.

This lesson belongs to the **Output encoding** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores injection when untrusted data is interpreted as commands, queries, or executable syntax; topics include SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense. Here the **sink** is the **XML generator**, where data could be mistaken for **XML syntax**.

> **The goal of XML encoding is to keep data as data within the chosen XML context.** It does not automatically make every XML document safe, does not grant access permissions, and does not replace defenses at downstream parsers or actions.

### Learning Objectives

After completing this lesson, learners can:

1. Explain the differences between **XML text escaping**, **attribute escaping**, and **XML serialization**.
2. Recognize `&`, `<`, `>`, `"`, `'`, and the `]]>` edge case.
3. Know why XML 1.0 **forbids certain Unicode code points**, even when written as numeric character references.
4. Use proper XML builders/serializers in Python, Java, .NET, JavaScript, and Go.
5. Distinguish element text, attribute values, CDATA, comments, processing instructions, element/attribute names, and namespaces.
6. Avoid **double encoding**, decoding after encoding, and encoding in the wrong slot.
7. Understand that XML encoding **does not fix XPath/XQuery injection**, XXE, XSLT injection, or XML signature wrapping.
8. Design validation, schema enforcement, content types, size/depth limits, and authorization.
9. Test using **parse round-trips** and negative cases for special characters, invalid characters, and malformed contexts.
10. Systematically review data flows across SOAP/XML, file exports, RSS/SVG, or XML-based integrations.

## 2. XML Is a Parser Context, Not a Neutral String Type

XML carries at least two layers of meaning:

**Document structure:**

```xml
<order>
  <customer id="C-42">
    <name>Lan</name>
  </customer>
</order>
```

**Data values:**
- Elements `order`, `customer`, `name`.
- Attribute `id`.
- Text values `C-42` and `Lan`.

If user-supplied data is placed directly into syntax positions, the parser can be misled about the **boundary between markup and content**.

### 2.1. Example of User-Supplied Text

User enters:

```text
Tea & Coffee <Premium>
```

Placed into an XML text node with proper encoding:

```xml
<product>
  <name>Tea &amp; Coffee &lt;Premium&gt;</name>
</product>
```

When the XML parser reads the document, the **logical text value** is restored:

```text
Tea & Coffee <Premium>
```

That is the purpose of escaping: **changing the representation in XML source** without altering the meaning of the data the application wants to store or transmit.

### 2.2. Do Not Confuse XML Encoding with URL Encoding, HTML Encoding, or SQL Parameters

| Boundary | Signs of Data Becoming Syntax | Proper Defense |
| --- | --- | --- |
| XML element text/attribute | `<`, `&`, quotes/delimiters | XML writer or XML context-specific escaping |
| HTML/DOM | HTML tags, attributes, JS/CSS contexts | DOM text APIs, context-aware HTML output encoding |
| URL query/path | `?`, `&`, `#`, `/`, percent-encoding | URL parser/builder + component encoding |
| XPath/XQuery expression | Quotes, predicates/operators | XPath/XQuery variables, fixed expressions |
| SQL query | Quotes, comments, SQL operators | Prepared statements/bind parameters |
| OS command | Shell metacharacters/options | Avoid shell, argument array + option policy |
| XML parser reading input | DTD, entities, external resources | Secure parser configuration + resource limits |
| XSLT processor | Stylesheet/program syntax | Trusted stylesheet, secure processing, parameter binding |

**An XML-escaped string is not automatically safe for XPath, SQL, HTML, shells, URLs, or XSLT.** Every parser has its own language and boundaries.

## 3. Five Predefined Entities in XML

XML defines five predefined entity references:

| Data Character | Entity Reference | Commonly Used In |
| --- | --- | --- |
| `&` | `&amp;` | Text and attributes |
| `<` | `&lt;` | Text and attributes |
| `>` | `&gt;` | Text when needed, especially to avoid `]]>` |
| `"` | `&quot;` | Double-quoted attributes |
| `'` | `&apos;` | Single-quoted attributes |

Example:

```xml
<message>Tom &amp; Jerry &lt;example&gt;</message>
```

The XML parser reconstructs the logical text:

```text
Tom & Jerry <example>
```

### 3.1. When Must `&` Be Escaped?

Inside element text, `&` starts a reference, so a literal data ampersand must generally be represented as `&amp;`.

Invalid example:

```xml
<company>Research & Development</company>
```

This is not well-formed XML because `&` does not form a valid reference.

Valid example:

```xml
<company>Research &amp; Development</company>
```

**Principle exception:** XML source can contain valid entities/references such as `&lt;`, `&#38;`, or `&#x26;`. However, when accepting **untrusted input as data**, never try to detect and preserve strings that look like entities. Pass raw input to the writer and let it handle escaping. If a user genuinely enters the text `&amp;`, the logical value must stay those five characters: `&`, `a`, `m`, `p`, `;`.

### 3.2. When Must `<` Be Escaped?

`<` starts markup. Whenever it appears as data in text or attributes, it must be encoded.

Example:

```text
5 < 10
```

Safe XML source:

```xml
<comparison>5 &lt; 10</comparison>
```

### 3.3. `>` Can Appear Directly, Yet Watch `]]>`

XML 1.0 permits `>` directly in many character data positions. However, the sequence `]]>` **is forbidden literally inside character data** because it marks the end of a CDATA section.

Example input text:

```text
payload ends with ]]>
```

Safe XML source can be:

```xml
<note>payload ends with ]]&gt;</note>
```

**Auditable practice:** An XML writer may encode `>` as `&gt;` when needed or unconditionally if serializer policy dictates. Do not claim every `>` in text must be escaped; the core requirement is that XML source is well-formed and preserves the logical text.

### 3.4. Quotes Differ Between Element Text and Attributes

Inside **element text**, `"` and `'` are normally allowed directly. Inside a **double-quoted attribute**, `"` must be escaped; inside a **single-quoted attribute**, `'` must be escaped.

Safe example:

```xml
<note title="Lan &quot;VIP&quot; &amp; friends">
  She's ready.
</note>
```

Never write a custom "escape XML" function without specifying whether it targets **text** or **attributes**.

## 4. Element Text: Let the XML Writer Generate Content

Element text is the content between a start tag and an end tag:

```xml
<description>Data here</description>
```

An XML writer should accept:
- Element names **fixed in application code**.
- Data strings supplied by clients/users.
- An instruction to "write the value as a **text node**."

The writer encodes structural characters so data cannot become markup.

### 4.1. Use DOM/Text Nodes Instead of String Concatenation

Good model:

```text
Untrusted value
    -> validate domain/Unicode/XML character policy
    -> writer.writeCharacters(value)
    -> XML document
    -> trusted XML parser
    -> same logical value
```

Broken model:

```text
Untrusted value
    -> string concatenation into "<name>" + value + "</name>"
    -> markup injection or malformed XML
```

### 4.2. Encoding Does Not Mean Filtering User Content

A string containing `<example>` may be a **valid** product name or description. You do not need to strip `<` to prevent XML injection; you need to ensure that when emitted to XML, it stays data.

Conversely, other domain rules may still reject inputs:
- Overly long fields.
- Disallowed control characters.
- An ID containing slashes outside its grammar.
- Text violating product content policy.

**Validation decides whether a value is business-valid; XML encoding decides how the value is represented when emitted into XML.**

## 5. Attribute Values: Know the Delimiting Quote

Two valid attribute value forms:

```xml
<item name="A &amp; B"/>
<item name='Alice &apos;Example&apos;'/>
```

If an attribute is wrapped in `"`, the encoder must protect `"`. If wrapped in `'`, it must protect `'`. Using an **XML writer API** avoids managing quote policies by hand.

Dangerous raw concatenation example:

```python
# AVOID.
xml_document = '<item name="' + user_name + '"/>'
```

If `user_name` contains quotes, attribute structure can break. An XML serializer resolves this by escaping per context.

### 5.1. XML Attribute Whitespace Normalization

Attribute values undergo special whitespace normalization per XML parsers and DTD type semantics. In particular, literal **tab, carriage return, and line feed** characters appearing directly in attribute source can be normalized during reading.

For example, a logical value containing line breaks cannot always round-trip if pasted literally into a quoted attribute string. When exact whitespace must be preserved:
- Prefer **element text** for multiline data.
- Or use a writer/serializer aware of attribute rules and numeric character references for preserved whitespace.
- Test **parse round-trips** instead of merely inspecting XML source.

Some writers emit `&#xA;`, `&#xD;`, or `&#x9;` inside attributes to preserve these characters. Never hand-write XML source assuming raw newlines and character references behave identically across XML processors.

### 5.2. Attributes Are Not Suitable for Every Data Structure

If a value spans multiple lines, multiple paragraphs, a large blob, or rich content, a text element or child elements fit better than an attribute. Do not force everything into an attribute and then try to patch it with complex escaping.

## 6. XML 1.0 Does Not Permit Every Unicode Character

An often-overlooked rule: **escaping `<` and `&` is not enough to guarantee well-formed XML**. XML 1.0 defines a **valid character set**. Certain code points such as `U+0000` or isolated surrogate code points cannot appear in an XML 1.0 document.

Under XML 1.0's `Char` production (commonly Fifth Edition), the valid code point range is essentially:

```text
#x9 | #xA | #xD |
[#x20-#xD7FF] |
[#xE000-#xFFFD] |
[#x10000-#x10FFFF]
```

This means:
- `U+0009` (tab), `U+000A` (LF), and `U+000D` (CR) are permitted.
- `U+0000` (NUL) is forbidden.
- Many control characters below `U+0020` are invalid.
- Surrogate code points `U+D800–U+DFFF` are forbidden.
- `U+FFFE` and `U+FFFF` are outside the permitted range.
- Other noncharacters/controls may need stricter policies per business/profile needs, even where `Char` is broader.

**You cannot make U+0000 valid in XML 1.0 simply by writing `&#x0;`.** A numeric character reference to a forbidden character is still invalid.

### 6.1. XML 1.1 Differs from XML 1.0

XML 1.1 has different rules for certain control characters and character references than XML 1.0. Never adopt XML 1.1 as a way to "allow arbitrary binary bytes"; not every character is valid, and receivers must support XML 1.1.

For standard APIs, **stick to XML 1.0 unless there is an explicit compatibility requirement**, specify the encoding (typically UTF-8), and validate XML 1.0 characters.

### 6.2. Do Not Silently Strip Invalid Characters

Valid policies include:
- Rejecting the request or record.
- Reporting which field is invalid.
- Substituting `U+FFFD` per data contract.
- Encoding binary content as Base64 inside a dedicated element.

**Never silently strip invalid chars** from identifiers, signatures, or high-integrity data. Modifying content silently can create collisions or destroy evidence.

## 7. Python: Prefer `xml.etree.ElementTree`

Instead of concatenating raw strings, build the tree via an API:

```python
from xml.etree import ElementTree as ET

def make_customer_xml(customer_id: str, name: str) -> bytes:
    root = ET.Element("customer", {"id": customer_id})
    ET.SubElement(root, "name").text = name
    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )

xml_bytes = make_customer_xml(
    'C-"42"&',
    'Lan & Friends <Premium>',
)
print(xml_bytes.decode("utf-8"))
```

`ElementTree` handles escaping text and attributes per XML grammar rather than manual string concatenation. Exact XML source formatting may vary depending on how the writer chooses quotes/serialization; **what matters is that logical data is preserved when parsed back**.

### 7.1. XML Serializers Do Not Always Reject Every Illegal Character

Never assume every serializer validates the full XML `Char` production before emitting output. Some libraries emit bytes containing forbidden characters and leave the error to surface when the receiving parser reads them.

Define an explicit validation policy or verify round-trips in tests; for untrusted input, validate XML 1.0 code points before serialization.

Example validation without mutating data:

```python
def xml10_char_allowed(char: str) -> bool:
    cp = ord(char)
    return (
        cp in (0x09, 0x0A, 0x0D)
        or 0x20 <= cp <= 0xD7FF
        or 0xE000 <= cp <= 0xFFFD
        or 0x10000 <= cp <= 0x10FFFF
    )

def require_xml10_text(value: object) -> str:
    if type(value) is not str:
        raise TypeError("Expected Unicode string")

    if len(value) > 20_000:
        raise ValueError("XML field is too long")

    if not all(xml10_char_allowed(char) for char in value):
        raise ValueError("Value contains invalid XML 1.0 character")

    return value
```

This function checks **XML 1.0 character legality** and an illustrative length cap, yet **does not check business rules** such as email format, ID structure, data permissions, or document type. Other Unicode noncharacters can be further restricted per profile/interoperability policy.

### 7.2. Combining Validator and Writer

```python
from xml.etree import ElementTree as ET

def build_customer(customer_id: str, name: str) -> bytes:
    checked_id = require_xml10_text(customer_id)
    checked_name = require_xml10_text(name)

    # Specific schema/ID rules must be validated separately.
    root = ET.Element("customer")
    root.set("id", checked_id)
    ET.SubElement(root, "name").text = checked_name

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
```

All **element names and attribute names** are decided by the server; users control **values** only.

### 7.3. Do Not Store Escaped Values as Canonical Data

Suppose you save `Research &amp; Development` in the database thinking it is "XML-safe." When rendered in HTML or exported to CSV, the data can suffer double encoding or misinterpretation.

**Store domain-validated original data. Encode when writing to each output context.**

## 8. `xml.sax.saxutils.escape`: Use Only in the Right Context

Python provides XML escaping helpers:

```python
from xml.sax.saxutils import escape, quoteattr

text_value = '5 < 10 & "quoted"'
print(escape(text_value))
# 5 &lt; 10 &amp; "quoted"

attribute_value = 'Lan "VIP" & friends'
print(quoteattr(attribute_value))
# Returns a string wrapped in matching quotes.
```

Distinctions:
- `escape` by default escapes characters needed for **XML character data**, without wrapping the value in quote delimiters.
- `quoteattr` emits an XML attribute value **including matching quotes**, handling escaping/whitespace per its API.
- Never use `escape` for a dynamic attribute and concatenate quotes yourself without verifying context.
- Never use `quoteattr` as an encoder for XPath expressions or HTML/JavaScript.
- Enforce XML 1.0 valid character checks and domain validation separately.

**When building a whole document**, prefer `ElementTree`/an XML writer over assembling start/end tags from escaped fragments.

## 9. Java: `XMLStreamWriter` (StAX) for XML Text and Attributes

Java provides streaming XML writers to produce output without concatenating raw markup. Example:

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;

public final class CustomerXml {
    public static String encode(
            String customerId,
            String customerName
    ) throws Exception {
        ByteArrayOutputStream output =
            new ByteArrayOutputStream();

        XMLStreamWriter writer =
            XMLOutputFactory.newFactory()
                .createXMLStreamWriter(output, "UTF-8");

        try {
            writer.writeStartDocument("UTF-8", "1.0");
            writer.writeStartElement("customer");
            writer.writeAttribute("id", customerId);

            writer.writeStartElement("name");
            writer.writeCharacters(customerName);
            writer.writeEndElement();

            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }

        return output.toString(StandardCharsets.UTF_8);
    }
}
```

Key points:
- `writeStartElement("customer")` sets a server-determined element name.
- `writeAttribute("id", customerId)` places the untrusted string in an **attribute value**.
- `writeCharacters(customerName)` places the untrusted string in **text content**.
- The writer emits markup and context-appropriate escaping automatically.

**API/implementation note:** Writer implementations can differ on illegal XML char validation, auto-escaping, DTDs, and namespaces. Verify XML 1.0 character rules, serialization errors, and parse round-trips on your real implementation/runtime. The code illustrates StAX and omits field length, schema, and business authorization checks.

### 9.1. Never Use `writeRaw` or Hand-Write Markup for Data

Many libraries provide helpers for raw XML or unescaped output. Use them only for markup controlled by developers who fully understand the parser context.

Anti-pattern example:

```java
// AVOID (illustrates a raw source-writing API):
// rawWriter.writeRaw("<name>" + userName + "</name>");
```

If an **XML subtree** must be inserted, parse a verified structure and append nodes via a controlled DOM/streaming API. Never treat text input as "trusted XML" simply because it parses cleanly.

## 10. .NET: `XmlWriter` and `XmlWriterSettings`

In .NET, `XmlWriter` provides methods separating syntax from data:

```csharp
using System;
using System.IO;
using System.Text;
using System.Xml;

public static class CustomerXml
{
    public static byte[] Build(
        string customerId,
        string customerName
    )
    {
        using var output = new MemoryStream();

        var settings = new XmlWriterSettings
        {
            Encoding = new UTF8Encoding(false),
            ConformanceLevel = ConformanceLevel.Document,
            CheckCharacters = true,
            Indent = false
        };

        using (var writer = XmlWriter.Create(output, settings))
        {
            writer.WriteStartDocument();
            writer.WriteStartElement("customer");
            writer.WriteAttributeString("id", customerId);
            writer.WriteElementString("name", customerName);
            writer.WriteEndElement();
            writer.WriteEndDocument();
        }

        return output.ToArray();
    }
}
```

APIs like `WriteString`, `WriteElementString`, and `WriteAttributeString` apply context-accurate escaping. `CheckCharacters = true` instructs the writer to validate XML character legality within implementation scope.

This is **XML generation**, not **parsing untrusted XML**. When parsing, configure `XmlReaderSettings` separately to restrict DTDs, external entities, and resource usage.

### 10.1. Never Pass User Input to `WriteRaw`

`XmlWriter.WriteRaw` emits raw markup, so never pass user strings intended as text or attribute values. Even a single `WriteRaw` call with tainted data can undo safe `WriteString` calls around it.

## 11. JavaScript: DOM and `XMLSerializer`

In environments with DOM APIs (such as browsers), construct XML documents using nodes:

```javascript
function buildCustomerXml(customerId, customerName) {
  const documentNode =
    document.implementation.createDocument(
      null,
      "customer",
      null
    );

  const root = documentNode.documentElement;
  root.setAttribute("id", customerId);

  const name = documentNode.createElement("name");
  name.textContent = customerName;
  root.appendChild(name);

  return new XMLSerializer().serializeToString(documentNode);
}
```

Here:
- `createElement("name")` uses a developer-chosen element name.
- `textContent` writes logical text without parsing markup.
- `setAttribute` writes the value per DOM semantics.
- `XMLSerializer` serializes the DOM tree to XML source with escaping.

**Do not confuse runtimes:** Browser DOM APIs are absent in the default Node.js runtime; in server-side JavaScript, use a reviewed DOM/XML builder library and verify its XML mode. Test on the actual runtime.

### 11.1. XML in DOM Is Not HTML in DOM

A DOM `XMLDocument` and an HTML `Document` have different parser and serialization semantics. An `innerHTML` operation in HTML context is never a substitute for an XML-safe writer. Use text nodes and attribute setters so input never becomes markup.

### 11.2. Dynamic Element Names Remain a Separate Concern

Never pass raw user input to `createElement(userType)` or as arbitrary namespace/attribute names. Even if the API validates XML Names, the application could still emit a **structure violating the business schema**.

Better approach:
- Element/attribute names are chosen by code.
- If dynamic types are needed, use an **allowlist** mapping business enums to approved node names.
- User data goes exclusively into text or attribute values.

## 12. Go: `encoding/xml` with Fixed Struct Tags

Go provides the `encoding/xml` package:

```go
package main

import (
    "encoding/xml"
    "fmt"
)

type Customer struct {
    XMLName xml.Name `xml:"customer"`
    ID      string   `xml:"id,attr"`
    Name    string   `xml:"name"`
}

func main() {
    value := Customer{
        ID:   `C-"42"&`,
        Name: "Lan & Friends <Premium>",
    }

    output, err := xml.Marshal(value)
    if err != nil {
        panic(err)
    }

    fmt.Println(string(output))
}
```

In this example:
- Struct tags `xml:"customer"`, `xml:"id,attr"`, and `xml:"name"` are developer-controlled.
- `encoding/xml` serializes values per XML rules.
- `xml.Marshal` can return an error for unsupported values.
- Never use raw string concatenation to assemble element tags.

Add domain validation, field limits, and XML name/namespace policies if input structures are complex.

## 13. Cross-Language API Comparison Table

| Language/Runtime | Preferred API | Text Data | Attribute Data |
| --- | --- | --- | --- |
| Python | `ElementTree` | `element.text = value` | `element.set("name", value)` |
| Python | `xml.sax.saxutils` | `escape(value)` when needed | `quoteattr(value)` |
| Java | `XMLStreamWriter` | `writeCharacters(value)` | `writeAttribute(name, value)` |
| .NET | `XmlWriter` | `WriteString(value)` | `WriteAttributeString(name, value)` |
| Browser JS | DOM + `XMLSerializer` | `textContent = value` | `setAttribute(name, value)` |
| Go | `encoding/xml` | Struct field/tag | `xml:"field,attr"` |

**Pick context-aware APIs instead of memorizing character tables.** The entity table in section 3 helps with analysis and code reviews, but production XML generation should be handled by a serializer/writer library.

## 14. XML Names, Namespaces, and Prefixes Are Not Text Values

This is a distinct boundary. Example:

```xml
<customer tier="gold"/>
```

`customer` and `tier` are **names**. You cannot make an arbitrary element name safe using text escaping `&lt;`/`&amp;`; names must obey **XML Name/QName** rules and schema structure.

Flawed design:

```python
# AVOID: user dictates XML tag syntax.
markup = "<" + user_tag + ">" + data + "</" + user_tag + ">"
```

With an XML builder, non-XML-Name values may be rejected or yield invalid documents; even a valid XML Name can still pick a node **disallowed by the business protocol**.

### 14.1. Allowlist for Dynamic Element Names

```python
ALLOWED_FIELDS = {
    "displayName": "name",
    "department": "department",
}

def field_element_from_key(root, key: str, value: str):
    tag = ALLOWED_FIELDS.get(key)
    if tag is None:
        raise ValueError("Unsupported XML field name")

    from xml.etree import ElementTree as ET
    ET.SubElement(root, tag).text = value
```

`name`/`department` are server-defined. The user selects a **business key** from an allowlist, not raw XML syntax.

### 14.2. Namespace URIs and Prefixes

XML namespaces carry **URI identity** and prefix/qualified-name mappings. If untrusted input supplies a namespace URI, prefix, or QName, it can yield a syntactically valid document with distorted schema/semantics, breaking signature verification or downstream routing.

Best practices:
- Fix namespace URIs/prefixes per protocol.
- Use namespace-aware XML APIs.
- Separate display data from schema control fields.
- Test default namespaces, prefix rebinding, and attributes declared in other namespaces.

**XML escaping does not guarantee safe namespace or element identity.**

## 15. CDATA Does Not Mean "No Encoding Needed"

CDATA allows many markup characters as text without entity escaping inside the CDATA section:

```xml
<note><![CDATA[5 < 10 & keep going]]></note>
```

Yet **CDATA still has a special closing delimiter**: `]]>` ends CDATA. If raw input contains that sequence, concatenation:

```python
# AVOID: user value can close CDATA.
xml_document = "<note><![CDATA[" + value + "]]></note>"
```

can produce invalid XML or corrupt document structure.

### 15.1. Defenses

- **Prefer regular text nodes** and an XML writer.
- If the protocol mandates CDATA, use the writer's CDATA API that handles splitting safely per implementation.
- Never "swap brackets" with an untested regex.
- Test inputs containing `]]>` and invalid XML characters.
- Never assume CDATA protects downstream sinks (HTML/SQL/XPath).

A value read out of CDATA remains ordinary logical data with no special "trusted" label.

## 16. Comments and Processing Instructions Have Their Own Delimiters

XML comment:

```xml
<!-- Application note -->
```

Under XML grammar, **comment content must not contain `--`** and must not end with `-` right before the closing delimiter. Thus XML text escaping is not a general tool for inserting user text into comments.

Similarly, a processing instruction:

```xml
<?target instruction-data?>
```

has the `?>` delimiter and target naming rules. Never pass raw input as a PI target or data.

**Practical defenses:**
- Keep user data out of XML comments and PIs unless required.
- If required by protocol, use a dedicated XML writer API and validate against comment/PI grammar.
- Never place secrets/PII in comments since they remain in XML source and logs.
- Never assume `&lt;`/`&amp;` handles every delimiter in every context.

## 17. XML Entities and Double Encoding

User input may literally contain the string:

```text
Already wrote &amp; in a text field
```

If the application treats this as **data**, the XML text output should look like:

```xml
<note>Already wrote &amp;amp; in a text field</note>
```

When read back by an XML parser, it yields **the exact original string**:

```text
Already wrote &amp; in a text field
```

This is **not a double-encoding bug** if the user intentionally entered literal `&amp;`. A bug occurs when the application:
1. Pre-escapes the value into an XML source fragment.
2. Stores that pre-escaped value as data.
3. Passes it into a writer, causing `&` to be escaped again.
4. Receivers see literal `&amp;` when business logic meant `&`.

### 17.1. Rule to Prevent Double Encoding

**Store, pass through models, and process business logic using logical data; encode exactly once when serializing to XML source.**

Avoid:
- Calling `html.escape` first and then passing to `ElementTree`.
- Manually replacing `&` with `&amp;` before calling `WriteString`.
- Decoding XML entities after XML escaping in a way that alters meaning.
- Building an XML string and feeding it through a second XML encoder without tracking text vs. markup.

### 17.2. Should Escaping "Skip Already-Existing Entities"?

A function trying to leave `&lt;` untouched while escaping `&other;` must guess between real entity references and user text. When user data genuinely contains literal `&lt;`, leaving it raw alters the logical value.

Better rule: **never auto-detect entities in raw data**. A writer protects data accurately without guessing which strings are "already encoded."

## 18. XML Encoding and XML Parsing Are Two Different Threat Surfaces

A service may both **emit XML** and **ingest XML**. These two paths require different controls:

- **Emitting XML:** protect text/attributes/contexts with a writer.
- **Ingesting XML:** configure parser limits for DTDs, entity expansion, external resource access, size, and depth.

### 18.1. XXE Is Not Prevented by an XML Encoder

**XML External Entity (XXE)** occurs when a parser permits entity/DTD mechanisms or external references under an unsafe configuration and accesses external resources unintentionally.

A safe XML writer **does not fix parser XXE** in another service if that service ingests user-supplied XML documents.

When parsing untrusted XML:
- Disable or restrict DTDs unless required by business logic.
- Disable external general/parameter entities and external DTD loading per parser.
- Prevent resolvers from reading local files or network resources outside policy.
- Bound entity expansion, document bytes, nesting depth, and processing time.
- Review XInclude/schema imports/references if present.
- Use parser APIs with secure defaults verified for your version.

**Never use XML escaping as a way to "sanitize an XML document before parsing."** Escaping a whole document turns markup into text, whereas selectively keeping safe markup is an entirely separate parser/sanitizer/authorization problem.

### 18.2. XML Bombs and Availability

Even without external file access, entities, deep nesting, excessive attributes, or huge documents can exhaust CPU/RAM. Enforce size/depth/resource limits and test parser implementations in an authorized environment.

## 19. XML Encoding Does Not Prevent XPath Injection

XPath is a language for selecting nodes or evaluating expressions over an XML document. XPath has its **own grammar** for string literals, predicates, path expressions, and functions.

Common mistake:

```python
# AVOID: user_id becomes part of the XPath expression.
expression = "//customer[@id='" + user_id + "']"
matches = document.xpath(expression)
```

Even if `user_id` is XML-escaped, that **does not preserve XPath expression structure**. XML escaping addresses `<`/`&` in XML source; XPath string literals use quotes/delimiters per XPath syntax.

### 19.1. Use XPath Variables

In Python `lxml`, an example binding values safely:

```python
from lxml import etree

def find_customer_by_id(root: etree._Element, user_id: str):
    if type(user_id) is not str or len(user_id) > 100:
        raise ValueError("Invalid customer ID")

    return root.xpath(
        ".//customer[@id = $wanted]",
        wanted=user_id,
    )
```

**Separate two responsibilities:**
- The XPath expression `".//customer[@id = $wanted]"` is fixed in server code.
- The `wanted` variable binds the untrusted string as a **value**, never concatenated into XPath syntax.

Still required:
- Parse XML safely if the XML source is untrusted.
- Verify `root` is the intended document/scope.
- Check authorization per customer/tenant.
- Bound node count and result size.
- Never let input dictate freeform XPath expressions.

### 19.2. Dynamic XPath Selectors

If users may pick a field to filter by:

```text
"name" -> XPath field name
"id"   -> XPath field id
```

never concatenate an arbitrary field selector from raw input. Use an **allowlist** mapping business field names to approved XPath expressions.

**XML-escaping a field name does not make it a valid or authorized XPath name.**

## 20. XML Encoding Does Not Prevent XQuery or XSLT Injection

### 20.1. XQuery Has Its Own Language

If an application concatenates raw input into XQuery source, input can alter the expression. An XML writer does not turn that value into XQuery data.

Right approach:
- Keep the XQuery program fixed.
- Use external variables or processor parameter APIs.
- Restrict dynamic query templates.
- Never pass raw field/path expressions from users.
- Enforce query cost limits and data authorization.

### 20.2. XSLT Is an XML Processing Program

XSLT stylesheets contain templates, expressions, and—depending on the processor—can access external resources. If an app lets clients supply an arbitrary stylesheet, **XML-encoding data inputs does not constrain stylesheet privileges**.

Defenses:
- Server-managed stylesheets/templates only.
- Never accept raw user XSLT without an explicit sandbox policy.
- Disable/restrict external document access and extension functions.
- Use XSLT parameter binding when injecting data.
- Cap processing time, memory, and output size.
- Never run XSLT inside a process holding broad filesystem/network secrets.
- Test on the exact processor/version.

A syntactically valid XML stylesheet can still **perform actions the application never intended**. Well-formed XML does not mean safe execution.

## 21. XML Embedded in SVG, RSS, and Active-Content Documents

XML frequently serves as **container syntax** for formats with distinct behaviors.

Examples:
- **SVG**: has URL attributes, external references, and in some environments scripts/event handlers.
- **RSS/Atom**: has descriptions, links, and embedded HTML.
- **XHTML**: markup browsers can interpret into a live DOM.
- **Office-like XML packages**: multiple XML parts, relationships, metadata, and references.
- **SOAP**: XML envelope with body/headers carrying business semantics.
- **SAML/XML signatures**: XML documents with claims, IDs, and digital signatures.

### 21.1. XML-Encoded Text Does Not Make URI Attributes Safe

Suppose an app generates an SVG:

```xml
<svg xmlns="http://www.w3.org/2000/svg">
  <a href="https://docs.example.com/help">
    <text>Help</text>
  </a>
</svg>
```

If the URL can be client-supplied, the XML writer only protects quotes/ampersands **at the attribute syntax level**. It **does not verify protocol, origin, redirects, or SVG viewer behavior**.

For URL-bearing attributes:
1. Parse the URL per URL grammar.
2. Allowlist schemes/origins or asset IDs per business rules.
3. Reject control characters, credentials, and unsupported schemes.
4. Use the XML writer to emit the attribute value.
5. Apply browser/CSP/sandbox policies when rendered in browsers.
6. Never serve untrusted active SVG content under sensitive origins without isolation.

**XML encoding and URL validation must be two separate steps.**

### 21.2. RSS/Atom Can Carry HTML as Text

A feed description may need literal HTML markup as text or a protocol-permitted rich content type. When user text is not trusted markup:
- The XML serializer puts it in a text node.
- If the client renders that text into HTML, **the client must still use safe DOM/text APIs**.
- If business logic permits rich HTML, apply separate HTML sanitization/allowlisting where HTML enters the DOM, not just XML escaping.

Never mistake a feed returning `&lt;p&gt;` for "HTML content already safe in every context."

## 22. XML Over HTTP: Charset, Headers, and Data

An HTTP response returning XML should declare an appropriate content type:

```http
Content-Type: application/xml; charset=utf-8
```

Inside the XML document, the declaration may state:

```xml
<?xml version="1.0" encoding="UTF-8"?>
```

### 22.1. Character Encoding vs. Output Escaping

**UTF-8** is a character encoding turning Unicode into bytes. **XML escaping** turns structurally meaningful characters into entity/character references inside XML source.

Two independent concerns:
- UTF-8 does not strip markup meaning from `<`.
- XML escaping does not fix a charset mismatch.
- The XML declaration and actual transmitted bytes must match.

Use a serializer that writes bytes directly in the declared encoding rather than emitting a UTF-8 declaration with differently encoded bytes.

### 22.2. HTTP Headers Are Not Protected by XML Escaping

Filenames in `Content-Disposition` or other response headers must be constructed via an HTTP header API blocking CRLF/header injection for the header context. XML-escaping a filename and interpolating it into a header **is not a valid defense**.

### 22.3. XML Responses and Browser Sniffing

When exporting/downloading user-influenced files:
- Pick the Content-Type matching business requirements.
- Apply `X-Content-Type-Options: nosniff` where appropriate.
- Avoid serving raw active XML/SVG under credentialed origins unnecessarily.
- Use CSP/sandbox/`Content-Disposition: attachment` per display goal.
- Never let users set raw header values.

Encoding handles **XML data grammar** only, not **content delivery policy**.

## 23. XML Digital Signatures and Canonicalization Are Not XML Encoding

In XML Digital Signatures, canonicalization (*C14N*) creates a deterministic representation of the signed/verified XML fragment. It handles namespace declarations, attribute ordering, and syntactic details per the chosen algorithm.

**C14N is not a sanitizer.** It does not make attacker-controlled data trusted, verify sender authorization, or guarantee an application selects the right signed node.

### 23.1. Why Do `escape` and `canonicalize` Differ?

- **XML escape:** keeps text/attribute values from being parsed as markup during serialization.
- **XML canonicalization:** normalizes a node-set/XML fragment per canonicalization algorithm for comparison/signing.
- **Signature validation:** verifies the cryptographic signature and references per policy.
- **Business authorization:** decides which actions a signed assertion/document is permitted to trigger.

### 23.2. XML Signature Wrapping

In SAML/SOAP/XML security flows, an application may:
1. Verify the signature on one valid XML element.
2. Then extract **another element** with the same name/role to read claims/authorization.

This is a **signature wrapping / signed-node selection confusion** risk, not something solved by `&lt;`/`&amp;` escaping.

Defenses:
- Verify the exact referenced/signed element.
- Bind the node used for business actions directly to the signature-verified node.
- Enforce ID uniqueness and reject duplicate IDs.
- Restrict algorithms, references, and transforms per policy.
- Disable unneeded external reference resolution.
- Never modify or re-serialize signed content such that verification and consumption inspect different representations.
- Use a reviewed signature library and test for node selection ambiguity.

**An XML document that is both well-formed and validly signed can still be unauthorized if issuer, audience, tenant, or expiry is wrong.**

## 24. XML Schema (XSD) Validation Complements, Not Replaces, XML Encoders

XSD/schema validation verifies:
- Allowed element/attribute names.
- Element order and cardinality.
- Data types, required fields, and enumerations.
- Min/max lengths, facets, and document structure.

For example, a protocol defines `<order>` with fixed `<id>` and `<status>`. Using an XML writer prevents values from altering markup; schema validation confirms the document obeys the **business schema**.

### 24.1. XSD Does Not Automatically Prevent XXE or Downstream Injection

An XSD-valid XML document can still:
- Contain another tenant's resource ID.
- Contain a disallowed URL that the backend later fetches.
- Contain dangerous text if the client renders it as HTML.
- Be passed into a concatenated XPath expression.
- Exhaust resources if the schema/processor permits massive structures.

Configure the XSD validator not to fetch external schemas/resources from client-supplied `schemaLocation` values outside policy. Use pre-stored schemas or a trusted catalog with restricted resolution.

### 24.2. Validate Output Against Schema When Required

Workflow:
1. Validate input data against contract.
2. Build XML via writer/DOM.
3. Verify well-formedness and XSD/schema if needed.
4. Ensure parser/validator uses secure settings.
5. Emit matching bytes and headers.

**Never substitute XML schema validation for XML escaping during serialization**; if raw input corrupts structure prior to validation, damage can already arise from how the document was constructed.

## 25. Correctness of Whitespace and Encoding

Subtle bugs do not always produce malformed XML:
- Spaces stripped by `trim()` before writing.
- Text line breaks normalized differently across document/attribute contexts.
- Unicode NFC/NFD altered, causing ID mismatches.
- Ampersands double-encoded.
- Attribute values split across template engine layers.
- Charset declarations disagreeing with raw bytes.
- Intermediate systems decoding/re-encoding and losing the original representation.

### 25.1. Do Not Apply One XML Text Policy to All Data

**Identifiers:** may permit narrow ASCII only, never silently trimmed, preserving leading zeros.

**Personal names:** often need Unicode and punctuation; may follow a business normalization contract, yet never reject `<` simply because it is a markup character.

**Free text:** may need newlines and tabs; element text usually fits better than attributes.

**Binary data:** encode as Base64 or use a proper attachment format rather than stuffing raw bytes into XML strings.

**Cryptographically signed text:** altering whitespace or canonicalization can break signatures or identity; apply protocol-specific handling.

### 25.2. XML 1.0 vs. 1.1 in Inter-System Exchange

If a partner only supports XML 1.0:
- Never emit XML 1.1 documents.
- Never expect numeric references to XML-1.0-forbidden characters to be accepted.
- Declare the explicit version in the contract.
- Test parser compatibility with UTF-8 and non-BMP Unicode.

Never assume "my serializer didn't error" proves protocol compatibility; test against the **receiver's parser** in an integration environment.

## 26. Encode Exactly Once at the Point of Emission

A safe pipeline:

```mermaid
flowchart TD
    A["Untrusted HTTP/DB/queue value"] --> B["Validate domain + XML Char legality"]
    B --> C["Typed logical data model"]
    C --> D["XML builder / serializer"]
    D --> E["Element text / attribute writer"]
    E --> F["UTF-8 XML bytes"]
    F --> G["Parser or HTTP integration"]
    G --> H["Schema + permissions + consumer-specific policy"]
    I["No pre-escaping in model"] --- C
    J["No string-concatenated XML source"] --- D
```

Points to keep distinct:

- Input validation: does the value match the field contract?
- XML encoding: how is the value represented as data inside XML source?
- Parsing: is the XML source well-formed and guarded against XXE/resource abuse?
- Business semantics: is the data authorized for use?
- Downstream injection: if the value continues into XPath/SQL/HTML/URLs, are sink-specific defenses applied?

### 26.1. When Is an Encoded String Treated as Raw Markup?

Almost **never**. If a user genuinely needs to submit an XML fragment:
1. Define which markup subset the protocol permits.
2. Parse the fragment with a secure parser inside a controlled boundary.
3. Validate against a schema/allowlist of nodes and attributes.
4. Strip disallowed features (DTD/PI/comments/URLs per policy).
5. Build a new XML subtree from approved nodes.
6. Attach the subtree to the document via DOM/streaming APIs.
7. Enforce authorization and resource limits.

That is a **structured XML input** problem, not "telling the writer to skip escaping."

## 27. Python Unit Tests: Element Text and Attribute Round-Trips

A practical verification technique is **generating XML, parsing it back, and comparing logical values**. This tests that data values do not alter XML structure.

Using `build_customer` from section 7:

```python
import pytest
from xml.etree import ElementTree as ET

@pytest.mark.parametrize("value", [
    "Normal",
    "Tom & Jerry",
    "5 < 10",
    "A > B",
    "Alice 'VIP'",
    'Lan "VIP"',
    'ends with ]]>',
    "&amp;",
    "&lt;not-an-element&gt;",
    "dòng 1\ndòng 2",
    "tab\tinside",
    "CR\rinside",
    "Tiếng Việt có dấu",
    "emoji 😀",
])
def test_xml_round_trip_text_and_attribute(value):
    xml_bytes = build_customer(value, value)
    parsed = ET.fromstring(xml_bytes)

    assert parsed.tag == "customer"
    assert parsed.attrib["id"] == value
    assert parsed.findtext("name") == value
    assert len(list(parsed)) == 1
```

**Important:**
- Input `"&amp;"` is **literal text** entered by the user, so after round-tripping it stays `"&amp;"`, not `"&"`.
- `"ends with ]]>"` must not emit raw `]]>` in character data causing a parser error.
- Quotes in attributes must not spawn a second attribute.
- Newline/tab/CR round-tripping through attributes depends on the serializer emitting proper character references; test on your real implementation.
- Non-BMP Unicode must pass through UTF-8 without producing broken surrogate text.

These tests verify **serializer behavior**, not user authorization or business schemas.

### 27.1. Checking Source and Parsed Structure

Additional check:

```python
def test_xml_writer_does_not_create_extra_elements():
    payload = '<admin enabled="true"/> & text'

    xml_bytes = build_customer("C-42", payload)
    parsed = ET.fromstring(xml_bytes)

    assert parsed.tag == "customer"
    assert [child.tag for child in parsed] == ["name"]
    assert parsed.findtext("name") == payload
    assert parsed.find("admin") is None
```

This is a harmless illustrative payload testing that **markup remains data**. No file-reading, network, or command-execution payload is needed.

## 28. Unit Tests: Invalid XML Characters and Size Limits

An XML 1.0 writer should reject inputs containing forbidden characters upfront.

```python
import pytest

@pytest.mark.parametrize("value", [
    "\x00",
    "\x01",
    "\x08",
    "\x0b",
    "\x0c",
    "\x0e",
    "\ud800",
    "\udfff",
    "\ufffe",
    "\uffff",
])
def test_invalid_xml10_chars_are_rejected(value):
    with pytest.raises(ValueError):
        require_xml10_text(value)

def test_xml10_legal_controls():
    assert require_xml10_text("a\tb\nc\rd") == "a\tb\nc\rd"

def test_xml_field_size_limit():
    with pytest.raises(ValueError):
        require_xml10_text("x" * 20_001)

def test_xml_field_wrong_type():
    with pytest.raises(TypeError):
        require_xml10_text(42)
```

**Why reject `\x00` instead of encoding it as `&#0;`?** Because XML 1.0 forbids that character anywhere in a document, even via numeric character references. Encoding never changes code point legality under XML `Char` rules.

### 28.1. Test XML 1.1 If Actually Used

If the system supports XML 1.1, write dedicated tests for its restricted characters and character reference rules rather than assuming XML 1.0 tests apply verbatim.

### 28.2. A Test Failing Due to Parser Incompatibility Is an Important Signal

If your serializer emits output that the receiving parser rejects, the system fails its integration contract. Never "fix" a test by dropping parser round-trips and declaring output "valid" merely because the XML file looks nice.

## 29. Testing XML Attribute Whitespace and Entity Literals

```python
from xml.etree import ElementTree as ET

def test_attribute_quotes_are_data():
    value = 'Alice "VIP" and Bob & Co'
    result = ET.fromstring(build_customer(value, value))

    assert result.get("id") == value
    assert result.findtext("name") == value

def test_entity_spelling_is_not_interpreted_as_markup():
    value = "&lt;discount&gt;"
    result = ET.fromstring(build_customer("ID42", value))

    assert result.findtext("name") == "&lt;discount&gt;"
    assert result.find("discount") is None

def test_multiline_attribute_is_preserved_by_writer():
    value = "line1\nline2\tCR\rdone"
    result = ET.fromstring(build_customer(value, "normal"))

    assert result.get("id") == value
```

**Note:** a writer preserving attribute whitespace encodes line breaks/tabs using numeric references. If a writer cannot preserve them, change the API/storage or move the data into **element text** per protocol rather than concatenating an attribute string manually.

## 30. Cross-Language Testing and XML Parser Settings

A Python service emits XML for a Java/.NET system to ingest. Python unit tests alone are only the first step.

### 30.1. End-to-End Integration Testing

1. Client sends data with `&`, `<`, quotes, Unicode, and line breaks.
2. Server validates domain constraints.
3. XML writer emits UTF-8 XML 1.0 bytes.
4. Receiver parses using **secure XML parser settings**.
5. Data values preserve their exact meaning.
6. Schema validation passes with expected element/attribute names.
7. No out-of-schema elements/attributes arise from user input.
8. No external resources are fetched automatically during parsing.
9. Authorization and business actions operate solely on permitted data.
10. Memory/time/size budgets are enforced.

### 30.2. Test Parser Behavior per Version

Never rely on asserting "contains `&amp;` in source" as complete proof. Writers may choose numeric character references or equivalent escaping. **Parsing and comparing logical values** is far stronger than byte-for-byte XML comparison.

Exception: when the protocol **signs, canonicalizes, or requires byte stability**, test exact bytes/canonicalization per the specified profile.

### 30.3. Test Unusual Sizes

- Text of several kilobytes up to the max size.
- Attribute values up to their length limits.
- High element/list counts.
- Deep XML nesting.
- Inputs with many Unicode code points.
- Large source files or compressed messages.
- Heavily repeated data.
- Errors/rollbacks when the writer is interrupted mid-stream.

Avoid buffering entire outputs in memory when business volume requires streaming.

## 31. XML Encoder Test Matrix

| Input / Scenario | XML Context | Expected Result |
|---|---|---|
| `Tom & Jerry` | Text | Well-formed XML, exact logical round-trip |
| `5 < 10` | Text | `<` does not become markup |
| `A > B` | Text | Valid, preserves logic |
| `]]>` | Text | No invalid raw delimiter emitted |
| `Alice "VIP"` | Double-quoted attribute | Quotes do not close attribute |
| `Bob 'VIP'` | Single-quoted attribute | Quotes handled by writer |
| `&lt;tag&gt;` (literal text) | Text | Parses back as literal spelling |
| `&amp;` (literal text) | Text | Not treated as a data entity |
| CR/LF/tab | Attribute | Preserved or rejected per contract |
| `U+0000` | XML 1.0 | Rejected |
| Isolated surrogate | XML 1.0 | Rejected |
| `U+FFFE`/`U+FFFF` | XML 1.0 | Rejected |
| Non-BMP emoji | UTF-8 XML | Parses round-trip cleanly if valid |
| Over max length | Field limit | Rejected before serialization |
| Invalid attribute name | XML structure | Server-chosen names; no raw user names |
| Dynamic element name | XML structure | Business-to-tag allowlist |
| User-controlled namespace | QName/namespace | Restricted per protocol |
| Data containing `--` | Comment | Never placed raw inside comments |
| Data containing `?>` | Processing instruction | Never placed raw inside PIs |
| Data containing `]]>` | CDATA | Writer splits or uses text nodes |
| User XML fragment | Structural markup | Never appended raw; parse/validate if allowed |
| Off-policy URL attribute | SVG/XML URL sink | Independent URL policy |
| XPath filter with quotes | XPath sink | Variable binding, no string concatenation |
| Dynamic XQuery expression | XQuery sink | Fixed query + variables |
| User-supplied XSLT stylesheet | Transformation | Never execute off-policy stylesheets |
| DTD/external entity in input | XML parse | Secure parser blocks/restricts |
| External XSD `schemaLocation` | Schema validation | Never fetches external resources |
| Duplicated XML signed node | Signature | Verify referenced node and bind exact node |
| XML response charset mismatch | HTTP/bytes | Declaration and bytes match |
| Headers containing newlines | HTTP header | Separate HTTP serializer/policy |
| Feed content rendered to HTML | HTML sink | Separate DOM text/HTML encoding |
| Raw XML literal with untrusted text | Code review | Replace with XML writer |
| Writer called after pre-escape | Double encoding | Pass raw data model |
| Large XML document | Availability | Streaming/size/depth quotas |
| Two-tenant XML data | Authorization | Never leak cross-tenant data |
| XML library version upgrade | Regression | Rerun unit + integration tests |

**A good test suite includes both positive and negative cases**: data containing `<` or `&` is accepted as valid text, while illegal code points and disallowed structures are rejected.

## 32. Anti-Patterns and Replacements

| Anti-Pattern | Why It Is Wrong | Better Practice |
|---|---|---|
| `"<name>" + user + "</name>"` | User alters XML markup | Text node/writer |
| `"<item id=\"" + user + "\">"` | Quotes break attribute | Attribute writer |
| XML-escape once and reuse everywhere | Contexts differ | Encode per sink |
| HTML-escape for all XML values | HTML entities/semantics differ from XML | XML writer/serializer |
| Store `&amp;` in DB as canonical data | Causes double encoding | Store logical text |
| Preserve entity-looking strings raw | Alters user's literal text | Writer escapes literal ampersands |
| Ban `<` in personal names | Corrupts legitimate data | XML text encoding |
| Convert `U+0000` to `&#0;` | Still forbidden in XML 1.0 | Reject or explicit business transform |
| Concatenate input into CDATA | `]]>` terminates section | Text node or tested CDATA writer |
| Put user text into XML comments | `--` violates grammar | Avoid, or dedicated validation |
| XML-escape XPath filters | XPath syntax differs from XML | XPath variables |
| XML-escape to prevent XXE | XXE is parser configuration | Secure XML parser |
| XML-escape to prevent XSLT injection | Stylesheets are programs | Trusted XSLT + sandbox |
| XML-encode URLs without scheme checks | URL behavior stays dangerous | URL validation + egress controls |
| Dynamic tags/namespaces from raw input | XML names are not text | Allowlist schema nodes |
| Assume valid XML implies authorized data | Well-formedness differs from authz | Principal/resource checks |
| Verify XML signature then read another node | Signature wrapping confusion | Bind verified node to business action |
| Disable all escaping to keep HTML | Markup injection | Structured allowlist or text |
| Unbounded output size | Memory/CPU/network pressure | Streaming/quotas |
| Byte-for-byte comparison on XML source | Serializers choose equivalent escapes | Round-trip parsed values, except signed protocols |
| Log raw XML containing PII | Data exposure | Structured redacted logs |

## 33. Practical Scenario: Exporting Orders to a Partner System

A platform exports orders in XML format:

```xml
<order id="O-42">
  <customer>
    <name>Lan</name>
  </customer>
  <note>Deliver before noon</note>
</order>
```

`id`, `name`, and `note` may come from a database or API. Fields can contain punctuation, Unicode, quotes, ampersands, and line breaks.

### 33.1. Unsafe Initial Design

```python
# AVOID: raw values concatenated into XML source.
def export_order(order):
    return (
        '<order id="' + order["id"] + '">'
        '<name>' + order["name"] + '</name>'
        '<note>' + order["note"] + '</note>'
        '</order>'
    )
```

Problems:
1. Quotes in `id` break the attribute.
2. Ampersands produce malformed XML.
3. `<` in `name` or `note` can become markup.
4. `]]>` can produce invalid character data.
5. NUL/invalid XML code points remain unhandled.
6. No XML schema or domain checks.
7. No authorization checks on the order/tenant.
8. Transmission over SOAP/RSS/HTTP may suffer charset mismatches.
9. Pre-XML-escaped values could be double-encoded.
10. No limits on output bytes or batch size.

### 33.2. Proposed Design

```python
from xml.etree import ElementTree as ET

def export_order_xml(order: dict) -> bytes:
    order_id = require_xml10_text(order["id"])
    customer_name = require_xml10_text(order["name"])
    note = require_xml10_text(order["note"])

    # Other domain validation runs at the business layer:
    # - order_id is valid / authorized for export
    # - correct tenant and receiving partner
    # - bounds on order count and data fields

    root = ET.Element("order")
    root.set("id", order_id)

    customer = ET.SubElement(root, "customer")
    ET.SubElement(customer, "name").text = customer_name
    ET.SubElement(root, "note").text = note

    return ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )
```

**Data enters values only**; all element and attribute names are chosen by code.

### 33.3. Security Layers of the Export Pipeline

```mermaid
flowchart TD
    A["Request export orderId"] --> B["Authn + tenant export permission"]
    B --> C["Load order via parameterized query"]
    C --> D["Select allowed fields + schema validation"]
    D --> E["Validate Unicode/XML 1.0 characters"]
    E --> F["XML serializer (text/attribute)"]
    F --> G["UTF-8 bytes + Content-Type"]
    G --> H["Partner integration / secure parser"]
    I["Batch/result/time limits"] --> C
    J["No raw XML concatenation"] --- F
    K["Redacted logs + correlation ID"] --- H
```

### 33.4. Protections Still Required Even with Correct XML Encoding

- Export requests must never pull orders belonging to another tenant.
- The `order` table is queried with bound parameters.
- Attached files/documents enforce their own ACLs.
- Partner endpoints cannot be arbitrarily chosen by users if the service fetches them.
- If XML signatures are used, sign the exact node and verify the exact reference.
- If partners parse with DTDs/external references, they still need a secure parser.
- Large batches must stream and cap bytes.
- If the XML carries data later rendered into HTML, the frontend must encode for the HTML context.

### 33.5. Minimum Test Suite

1. Positive test with ordinary names.
2. Names with `&`, `<`, `>`, and quotes preserved after parsing.
3. Notes containing `]]>` do not create markup.
4. Invalid XML chars rejected prior to serialization.
5. ID attributes with newlines preserved or rejected per policy.
6. Output contains only schema-defined elements/attributes.
7. Orders belonging to another tenant cannot be exported.
8. UTF-8 bytes and XML declaration match.
9. Partner successfully parses and schema-validates in staging.
10. Oversized files/batches are bounded.
11. Raw PII and user-controlled external URLs are kept out of logs.
12. Regression tests run after changing XML writer/parser libraries.

## 34. Code Review Checklist: XML Encoder

1. **Source:** Does input arrive from HTTP, DB, queue, file, SOAP, webhook, or XML fragment?
2. **Sink:** Is data placed in element text, an attribute, CDATA, a comment, a PI, a tag name, or XPath/XQuery?
3. **Writer:** Is a DOM/serializer/streaming XML writer used instead of string concatenation?
4. **Element names:** Are they fixed in code or mapped via a business allowlist?
5. **Attributes:** Is an attribute writer used rather than manual quote concatenation?
6. **Escaping:** Are ampersands, less-than, and `]]>` handled accurately?
7. **XML character policy:** Are illegal XML 1.0 code points rejected?
8. **XML version:** Is XML 1.0 or 1.1 used, and does the receiver support it?
9. **Charset:** Are UTF-8 bytes, XML declaration, and HTTP charset consistent?
10. **Whitespace:** Do CR/LF/tabs in attributes round-trip as required?
11. **Data model:** Are logical values stored rather than pre-escaped fragments?
12. **Double encoding:** Is pre-escaping avoided before calling the writer?
13. **Entities:** Is entity-looking user text treated as literal data?
14. **CDATA:** Is raw interpolation avoided and `]]>` tested?
15. **Comments/PIs:** Are user-controlled delimiter strings kept out?
16. **Namespaces:** Do URIs/prefixes adhere to the protocol allowlist?
17. **XML fragments:** If allowed, is secure parsing plus dedicated schema/sanitization enforced?
18. **XPath/XQuery:** Are variable binding and fixed queries used?
19. **XSLT:** Are stylesheets, extension functions, and external resources restricted?
20. **XXE:** Does the input parser enforce DTD/entity/external-access policies?
21. **XSD:** Is external fetching of `schemaLocation`/imports blocked?
22. **XML Signature:** Are exact signed nodes, unique IDs, and references verified?
23. **SVG/RSS:** Are URL/HTML/active-content policies enforced beyond XML encoding?
24. **Authorization:** Are principal/action/resource/tenant checks enforced?
25. **Downstream:** Do SQL/URL/path/HTML/shell sinks use their own encoders/builders?
26. **Limits:** Are XML bytes, depth, element count, attribute length, and time bounded?
27. **Tests:** Are there parse round-trip tests for text + attributes + Unicode?
28. **Negative tests:** Are invalid characters, malformed sources, and CDATA/comment/PI cases tested?
29. **Cross-language:** Is the partner parser verified compatible with the serializer?
30. **Operations:** Are log redaction, tracing, rate quotas, and incident handling in place?

**Syntactically valid XML output is not automatically secure output.** Reviewers must verify who controls node names, which writer escapes data, which features the receiving parser enables, and what actions consume the data.

## 35. Self-Assessment Questions

1. How does an XML encoder differ from UTF-8 character encoding?
2. Why must `&` be escaped inside XML text?
3. How should `<` inside a product name be handled?
4. Why can `>` appear directly in text while `]]>` is forbidden literally?
5. What are the five predefined entities in XML?
6. When using a `"`-delimited attribute, which character needs special escaping?
7. What difference can attribute whitespace normalization cause?
8. Why do XML attributes containing newlines require round-trip tests?
9. Does `&#x0;` make U+0000 valid in XML 1.0?
10. Which Unicode code point classes are disallowed by XML 1.0?
11. How does `ElementTree` improve on string concatenation?
12. How does `xml.sax.saxutils.escape` differ from `quoteattr`?
13. How does `writeCharacters` in StAX differ from `writeRaw`?
14. In which context is `XmlWriter.WriteString` in .NET used?
15. What does `XMLSerializer` do in Browser DOM?
16. Where should struct tags in Go `encoding/xml` come from?
17. Why should users not choose element/attribute names freely?
18. Is CDATA a data context that never requires validation?
19. Why does `]]>` matter for CDATA?
20. Which delimiters apply specifically to comments and processing instructions?
21. When a user enters literal `&amp;`, what is the expected round-trip result?
22. Why does pre-escaping before an XML writer easily cause double encoding?
23. Does XML encoding fix XPath injection? What is the right solution?
24. Can XSLT execute logic beyond merely "displaying data"?
25. Does an XML writer automatically disable XXE in another parser?
26. How do XSD validation and authorization answer different questions?
27. Why does C14N differ from XML escaping?
28. Which node-selection mistake causes XML signature wrapping?
29. Is an XML-escaped URL safe for a backend fetch?
30. When SVG output is rendered in a browser, what additional policies are needed?
31. Why must HTTP `Content-Type`/charset match actual bytes?
32. Can a well-formed XML document still leak another tenant's data?
33. When testing, why are parse round-trips stronger than comparing XML source strings?
34. If a Python service emits XML consumed by Java, what tests must run?
35. What approach avoids writing XML escaping logic per field?
36. What should be re-checked after upgrading an XML writer/parser library or XML version?

## 36. Summary

An **XML encoder** keeps **untrusted data as data** when generating XML, preventing characters such as `&`, `<`, quotes, or `]]>` from altering document structure. The key rule is **context**: element text, attributes, CDATA, comments, PIs, and XML names each follow distinct rules. Rather than concatenating source strings, use an **XML serializer/DOM/streaming writer** such as Python `ElementTree`, Java `XMLStreamWriter`, .NET `XmlWriter`, Browser DOM `XMLSerializer`, or Go `encoding/xml`.

XML encoding does not solve every data problem. Enforce **XML 1.0 valid character checks**, length/depth limits, canonical logical values prior to serialization, and parse round-trip tests—especially for ampersands, quotes, CR/LF, Unicode, and literal entity-looking strings. If a value continues into XPath, XQuery, SQL, HTML, URLs, or shells, **apply variable binding, output encoding, or APIs tailored to the next parser**. XML parsers ingesting untrusted documents also require defenses against XXE, entity expansion, XInclude, schema imports, and resource exhaustion.

Finally, **well-formed XML does not prove authorization, data provenance, or digital signature validity**. Across SOAP, SAML, SVG, RSS, and XML signatures, protect schema, namespaces, node identity, signed references, URL behaviors, and principal/action/resource permissions.

**Core code review question:** "Is the user value passed through an **XML writer in the right context**, or concatenated into **XML source**; and which **authorization, syntax, and resource boundaries** remain at the downstream XML parser and business consumer?"
