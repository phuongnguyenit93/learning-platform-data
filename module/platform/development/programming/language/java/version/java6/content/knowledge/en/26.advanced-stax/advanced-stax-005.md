# Advanced StAX: Writing Namespaces, Attributes, and Escaped Content

## Goals and Scope

When emitting XML from Java, never concatenate markup fragments and user data with `String`. Characters like `&`, `<`, `>`, or `"` carry different semantics inside **element content** vs. **attribute values**; namespaced element names also require properly declared `prefix ↔ namespace URI` pairs. StAX provides standard APIs for **streaming XML output**: `XMLStreamWriter` (cursor-style writer) and `XMLEventWriter` (event writer), created from `XMLOutputFactory`.

These APIs belong to the `java.xml` module, package `javax.xml.stream`, and **remain supported in Java SE 26**. This lesson favors Java 17+ so it compiles and runs across multiple current JDK releases; no legacy APIs are used.

After this lesson, you will be able to:

1. Create an `XMLStreamWriter` and call `writeStartDocument`, `writeStartElement`, `writeAttribute`, `writeCharacters`, `writeEndElement`, and `writeEndDocument` in valid states.
2. Distinguish **namespace URI**, **prefix**, **local name**, and **`QName`**. Understand that a prefix such as `m` is not a business identifier; the namespace URI carries the semantic identity.
3. Write default declarations with `writeDefaultNamespace` and prefixed declarations with `writeNamespace`; understand that `setDefaultNamespace`/`setPrefix` update the namespace context rather than automatically emitting `xmlns` when namespace repair is off.
4. Write **unnamespaced** attributes with `writeAttribute(localName, value)` and **namespaced** attributes with `writeAttribute(prefix, namespaceURI, localName, value)`.
5. Use `XMLOutputFactory.IS_REPAIRING_NAMESPACES` when you want the writer to declare or fix prefix mappings automatically; never rely on auto-generated prefix names.
6. Use `writeCharacters` for dynamic text and `writeAttribute` for dynamic attribute values; know how they escape `&`, `<`, `>`, and `"` in context.
7. Avoid **double escaping** (`&` becoming `&amp;amp;`), and recognize that `writeCData` cannot replace `writeCharacters` when arbitrary content may contain `]]>`.
8. Distinguish **escaping** from **XML well-formedness** checks, validation of XML names/code points/schemas, and XXE prevention on the parser side.
9. Keep the XML declaration encoding aligned with the actual encoding of the `OutputStream`; understand the difference between `Writer` and `OutputStream`.
10. Close both the StAX writer and the underlying stream according to ownership; do not assume `XMLStreamWriter.close()` closes the stream automatically.
11. Build XML with `XMLEventFactory` and `XMLEventWriter` when workflows fit event objects.
12. Run a standalone Java 17+ program with **33 assertion checks**: emitting explicit XML, namespace repairing, and event writer output, then parsing back to verify `QName`, attributes, Unicode, escaping, CDATA, and resource lifecycles.

**Special Note:** Only still-valid knowledge is applied. The methods below are described in Oracle's Java SE 26/24 Javadocs; differences among providers are noted explicitly. Do not rely on attribute ordering or auto-generated prefixes when testing XML.

## 1. Writing XML Is Building Structure, Not String Concatenation

Suppose you want to produce the document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<invoice xmlns="urn:example:orders"
         xmlns:m="urn:example:metadata"
         id="INV-42"
         m:trace="pha &quot;A&quot; &amp; &lt;B&gt; &gt; C">
  <item code="x&quot;&amp;&lt;&gt;">Xin chào &lt;Java&gt; &amp; bạn &gt; "đẹp" 🌏</item>
  <m:flag/>
  <raw><![CDATA[raw < & >]]></raw>
</invoice>
```

This is **illustrative indented XML for readability**. The program in Section 10 writes compact XML and may differ in whitespace placement or how the serializer formats an empty tag. Those differences do not necessarily change XML content.

If you merely concatenate:

```java
String xml = "<item code=\"" + userCode + "\">" + userText + "</item>";
```

input like `x"&<>` breaks the attribute, while `<Java> & bạn` can break structure and inject unintended markup. Instead of trying to replace characters manually, let the writer handle **context-specific escaping**.

```java
xml.writeStartElement("item");
xml.writeAttribute("code", userCode);
xml.writeCharacters(userText);
xml.writeEndElement();
```

This is an **in-method snippet**, requiring an `XMLStreamWriter xml` in the right state. To write namespaced elements, use the right overload and ensure URIs/prefixes are declared or repair is enabled; that is explained next.

## 2. Two Standard APIs for Writing XML in StAX

| API | Object / Role | Approach |
| --- | --- | --- |
| `XMLOutputFactory` | Creates writers; configures namespace repair | `newFactory()`, `createXMLStreamWriter`, `createXMLEventWriter` |
| `XMLStreamWriter` | Writes XML operations directly | `writeStartElement`, `writeAttribute`, `writeCharacters` |
| `XMLEventWriter` | Writes `XMLEvent` objects | `add(XMLEvent)` |
| `XMLEventFactory` | Creates `StartElement`, `Attribute`, `Namespace`, `Characters`, `EndElement`, etc. | `createStartElement`, `createAttribute`, `createNamespace` |
| `XMLInputFactory` + `XMLStreamReader` | Reads/parses output to verify semantics | `getName`, `getAttributeValue`, `getText` |

`XMLOutputFactory.newFactory()` locates an implementation via JAXP provider lookup. Configuring `IS_REPAIRING_NAMESPACES` can change lexical representation; therefore, **never compare raw XML strings** when what you really need is matching namespace URIs and attribute values.

### Input and Output Do Not Share the Same Purpose

- **Output factory** governs how XML is written; writer text escaping is not a parser security policy.
- **Input factory** governs how XML is **read**; when reading external data, disable/restrict DTDs/external entities and enforce resource limits.
- **XML Schema validation** (if needed) is a separate step; StAX writers do not validate documents against an XSD automatically.

## 3. Namespace URI and Prefix: Making the Distinction Clear

XML namespaces place an element/attribute into a **semantic naming scope**. Example:

```xml
<o:invoice xmlns:o="urn:example:orders"
           xmlns:m="urn:example:metadata"
           m:trace="abc">
  <o:item code="A"/>
</o:invoice>
```

In this XML:

- `o:invoice` has semantic `QName` `{urn:example:orders}invoice`.
- `o:item` is `{urn:example:orders}item`.
- `m:trace` is `{urn:example:metadata}trace`.
- `code` **has no prefix**, so it **has no namespace URI**, even though element `o:item` has a namespace.
- Prefixes `o` and `m` are just scoped shorthand aliases; a valid serializer could rename `o` to `ns1` and the XML remains namespace-equivalent.

### Default Namespace Does Not Apply to Unprefixed Attributes

```xml
<invoice xmlns="urn:example:orders" id="42"/>
```

Here `invoice` belongs to namespace `urn:example:orders`, while `id` remains an unqualified attribute. This matters when calling `writeAttribute("id","42")`. **Do not attach the element's URI to every attribute automatically.**

### Prefixes Must Be Properly Bound

For instance, `m:trace` must be bound to a namespace URI by an active declaration in scope, such as `xmlns:m="urn:example:metadata"`. Emitting lexical prefix `m:` without a binding produces non-namespace-well-formed XML. Do not assume a prefix name by itself implies a namespace URI.

### When Is an Empty Namespace Needed?

An unnamespaced element inside a default namespace scope may require `xmlns=""` to clear the default namespace for that subtree. If you want children to stay in the parent's namespace, **do not emit an empty namespace by accident**. Verify the result with `XMLStreamReader.getName().getNamespaceURI()`.

## 4. Writing Explicit Namespaces When Namespace Repair Is Off

`XMLOutputFactory.IS_REPAIRING_NAMESPACES` defaults to **`false`** per the Javadoc. When disabled, the application is responsible for ensuring appropriate prefixes and namespace declarations.

Pattern:

```java
XMLOutputFactory factory = XMLOutputFactory.newFactory();
factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, false);
XMLStreamWriter xml = factory.createXMLStreamWriter(out, "UTF-8");
try {
    xml.setDefaultNamespace("urn:example:orders");
    xml.setPrefix("m", "urn:example:metadata");
    xml.writeStartDocument("UTF-8", "1.0");
    xml.writeStartElement("", "invoice", "urn:example:orders");
    xml.writeDefaultNamespace("urn:example:orders");
    xml.writeNamespace("m", "urn:example:metadata");
    xml.writeAttribute("id", "INV-42");
    xml.writeAttribute("m", "urn:example:metadata", "trace", trace);
    xml.writeStartElement("", "item", "urn:example:orders");
    xml.writeAttribute("code", code);
    xml.writeCharacters(text);
    xml.writeEndElement();
    xml.writeEndElement();
    xml.writeEndDocument();
} finally {
    xml.close();
}
```

This is an **integration snippet**, requiring `OutputStream out`, variables `trace`, `code`, `text`, and imports. It corresponds to the complete program in Section 10.

### 4.1. `writeStartElement(prefix, localName, namespaceURI)`

The parameter order of the three-string overload is:

```java
xml.writeStartElement("m", "flag", "urn:example:metadata");
```

**Do not mix up the order `prefix, namespaceURI, localName`.** Reversing the parameters can make the writer emit the wrong tag or fail.

### 4.2. `setPrefix` vs. `writeNamespace`

- `setPrefix("m", META)`: registers the mapping in the **writer's namespace context**, informing how the writer resolves prefix/URI lookups.
- `writeNamespace("m", META)`: **writes** the `xmlns:m="..."` declaration to the XML output.
- With namespace repair **off**, do not call only `setPrefix` and assume the XML already contains the actual declaration.
- If the application requires stable prefixes due to an external protocol, manage namespace declarations **explicitly** and test lexical constraints with integration tests.

### 4.3. `setDefaultNamespace` vs. `writeDefaultNamespace`

- `setDefaultNamespace(ORDER)`: binds the default namespace in the writer context.
- `writeDefaultNamespace(ORDER)`: emits `xmlns="urn:example:orders"`.
- In non-repairing mode, the snippet does **both** before or on the appropriate start tag so the namespace context and XML declaration stay consistent.

### 4.4. Order of Writing Attributes and Namespaces

`writeAttribute` and `writeNamespace` may only be called while the writer is inside an **unclosed start element tag** and state permits. Never call them after `writeCharacters` or after `writeEndElement` has closed that element. The Javadoc documents `IllegalStateException` when state no longer permits writing.

A clear ordering:

```text
writeStartElement("...", ...)
    writeDefaultNamespace(...)
    writeNamespace("m", ...)
    writeAttribute("id", ...)
    writeAttribute("m", ..., "trace", ...)
    writeCharacters(...)
    writeEndElement()
```

Attribute ordering in output is not part of the XML information set; do not assert raw strings expecting identical attribute ordering across all serializers.

## 5. Namespaced Attributes vs. Unnamespaced Attributes

### 5.1. Unnamespaced Attribute

```java
xml.writeAttribute("id", "INV-42");
```

This overload writes an unprefixed attribute. Do not attach the default namespace URI to this attribute; the default namespace applies only to **unprefixed element names**, not to unprefixed attribute names.

### 5.2. Namespaced Attribute

```java
xml.writeAttribute("m", "urn:example:metadata", "trace",
                   "pha \"A\" & <B> > C");
```

The writer creates an attribute with prefix `m` pointing to URI `urn:example:metadata`, **provided the prefix is properly bound or repair mode handles the mapping**. This is a snippet inside an element start tag.

In lexical XML, an attribute value must escape `"` when double-quoted; `writeAttribute` also escapes `&`, `<`, and `>`. The parser reads the original content back as `pha "A" & <B> > C`.

### 5.3. Using the Namespace-URI Overload in Repairing Mode

```java
xml.writeAttribute("urn:repair:attribute", "kind", "A & \"B\"");
```

When `IS_REPAIRING_NAMESPACES=true`, the writer can choose an unused prefix and generate the matching `xmlns:...`. **Do not assert the generated prefix name**, since different providers choose different naming schemes.

When repair is **`false`** and the URI is not bound to a valid prefix, this overload may throw `XMLStreamException` per the Javadoc. Thus portable code must check/bind namespaces or intentionally enable repair.

### 5.4. Dangerous Attribute Values

Suppose the application receives `userInput = "x\"&<>"`. Calling `writeAttribute("code", userInput)` causes the writer to escape according to context, preventing the string from breaking out of the attribute. However, the writer does not verify that attribute name `code` or its business value conforms to your application schema. **Escaping solves syntax context, not authorization or schema validation.**

## 6. `writeCharacters` and Content Escaping Rules

Inside an element's text, StAX `writeCharacters` handles:

| Character in Java `String` | Common XML Lexical Representation | Notes |
| --- | --- | --- |
| `&` | `&amp;` | Unescaped, starts an entity reference |
| `<` | `&lt;` | Unescaped, starts markup |
| `>` | `&gt;` | Javadoc requires escaping; test semantically for portability |
| `"` | May remain literal in element text | Double quotes do not require escaping in element text |
| `'` | May remain literal in element text | Single quotes do not require escaping in element text |
| `🌏`/Vietnamese | UTF-8 bytes or character references depending on output encoding | Must not corrupt Unicode |
| newline/tab | May be emitted per XML rules | Differs between text and attribute normalization |

The official `XMLStreamWriter` Javadoc requires `writeCharacters` to escape `&`, `<`, and `>`, while `writeAttribute` escapes those **and** `"`. Do not manually run `String.replace(...)` replacements before calling the writer.

### Correct Example

```java
String value = "Xin chào <Java> & bạn > \"đẹp\" 🌏";
xml.writeCharacters(value);
```

In the JDK 24 test run, the raw XML string contained `&lt;Java&gt;` and `&amp; bạn`. When parsed back, `XMLStreamReader.getText()` returned the exact **original Java string**: `Xin chào <Java> & bạn > "đẹp" 🌏`.

### Do Not Double Escape

Wrong:

```java
String preEscaped = userInput.replace("&", "&amp;");
xml.writeCharacters(preEscaped); // The '&' in &amp; will be escaped again.
```

If the source contains `A & B`, you can end up generating `A &amp;amp; B`, causing a parser to read **`A &amp; B`** instead of `A & B`. Instead, call `xml.writeCharacters(userInput)` once on the original text.

**Rule:** Separate the *text value* in Java from its *lexical XML representation*. Escape only at the serializer boundary, never repeatedly in the business/domain layer.

## 7. `writeCData`, `writeComment`, and Limits of Escaping

CDATA fits when you **intentionally** want to keep special characters inside a section:

```java
xml.writeStartElement("raw");
xml.writeCData("raw < & >");
xml.writeEndElement();
```

The XML is emitted as `<![CDATA[raw < & >]]>` and the text value received by the parser is `raw < & >`. However, **`writeCData` is not equivalent to `writeCharacters`**:

- CDATA is not an "escape everything" shield against injection. Strings containing the `]]>` token cannot be placed verbatim inside a single CDATA section; you must split sections or use `writeCharacters`.
- `writeComment` has XML comment syntax restrictions (e.g., no arbitrary `--`). StAX writers **do not guarantee full well-formedness checking** on every input.
- `writeDTD` and `writeEntityRef` emit sensitive XML constructs; never generate DTDs/external entities from user input.
- For arbitrary user text, **prefer `writeCharacters`** rather than choosing CDATA to "skip escaping."

In the full runnable fixture, `writeCData("raw < & >")` is used only with a **controlled constant** to illustrate CDATA syntax and round-trip parsing.

## 8. Namespace Repairing: Auto-Generating Declarations Instead of Writing Manually

`XMLOutputFactory.IS_REPAIRING_NAMESPACES` (property name `javax.xml.stream.isRepairingNamespaces`) defaults to **`false`** and is documented in the Javadoc as a standard setting.

```java
XMLOutputFactory factory = XMLOutputFactory.newFactory();
factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, true);
StringWriter output = new StringWriter();
XMLStreamWriter xml = factory.createXMLStreamWriter(output);
try {
    xml.writeStartDocument();
    xml.writeStartElement("p", "root", "urn:repair:root");
    xml.writeAttribute("urn:repair:attribute", "kind", "A & \"B\"");
    xml.writeStartElement("urn:repair:child", "child");
    xml.writeCharacters("one < two & three");
    xml.writeEndElement();
    xml.writeEndElement();
    xml.writeEndDocument();
} finally {
    xml.close();
}
```

This is a **Java 17+ integration snippet**, requiring imports and variables. The pattern is tested in the complete program with Unicode text. With repair mode enabled, the writer can add prefix/namespace declarations to keep the result namespace-well-formed.

### How Repairing Works

- If an element/attribute has a namespace URI without an active prefix, the writer can generate a prefix/declaration.
- If a prefix is already bound to a different URI in scope, the writer can redeclare or choose an alternate prefix.
- If a default namespace is valid and matches the element URI, the writer may use the default namespace.
- If an attribute has a namespace URI, it usually needs a **prefix**, because the default namespace does not apply to unprefixed attributes.
- When resolving prefix collisions, repair mode may change prefixes but **must never alter the actual namespace URI**.

### Testing the Right Way

Do not write:

```java
// Fragile/non-portable:
assert xmlText.contains("xmlns:ns1=\"urn:repair:attribute\"");
```

Writer A may pick `ns1` while writer B picks `ns2`. Parse the generated XML and inspect:

```java
String attr = cursor.getAttributeValue("urn:repair:attribute", "kind");
```

Then compare `attr` against the original value. Also check `cursor.getName().getNamespaceURI()` on elements to verify semantics.

## 9. Comparing Automatic Namespace Repair vs. Explicit Declarations

| Criterion | Non-repairing (`false`) | Repairing (`true`) |
| --- | --- | --- |
| Prefix/URI mapping | App binds explicitly | Writer helps match/fix mappings |
| `xmlns` declarations | App is responsible for writing | Writer can add automatically |
| Stable lexical prefix | Easier to control | May auto-generate/change prefixes |
| Risk of missing namespace binding | High if app writes incorrectly | Lower, yet still needs testing |
| Protocols requiring fixed prefixes | Suitable when managed explicitly | Must verify prefix expectations |
| Namespace URI semantics | Must be right | Must still be right |
| Text/attribute escaping | Handled by writer | Handled by writer |
| Full XML well-formedness | Not guaranteed automatically | **Also not** guaranteed automatically |

**Choice:** When XML must satisfy a recipient requiring **specific lexical prefixes**, declare explicitly and test lexical constraints with integration tests. When only accurate namespace URIs matter and you want less prefix boilerplate, repairing mode is helpful. Both still require validating input names, URIs, XML values, and schemas per business rules.

## 10. Runnable Java 17+ Example: Three Writer Styles and Round-Trip

Create **`StaxNamespaceWriterDemo.java`**. The program builds XML using:

1. **Non-repairing `XMLStreamWriter`**: default namespace, prefix `m`, unqualified/prefixed attributes, Unicode + emoji, text escaping, CDATA, empty prefixed element, UTF-8 bytes.
2. **Repairing `XMLStreamWriter`**: differing URIs for elements and attributes, with the writer generating prefixes/declarations.
3. **`XMLEventWriter`**: creating events via `XMLEventFactory` and writing them sequentially with namespaces/attributes.

Each output is **parsed back** using a namespace-aware `XMLStreamReader` to verify actual results. The demo parser disables DTD/external entities, forbids external DTD protocols, and uses a deny-all `XMLResolver`. Fixtures need no driver, DB, Internet, or external dependencies.

### 10.1. Complete Source Code

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLEventWriter;
import javax.xml.stream.XMLEventFactory;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;
import javax.xml.stream.XMLStreamException;
import javax.xml.namespace.QName;

public final class StaxNamespaceWriterDemo {
    private static final String ORDER = "urn:example:orders";
    private static final String META = "urn:example:metadata";
    private static final String TEXT = "Xin chào <Java> & bạn > \"đẹp\" 🌏";
    private static final String TRACE = "pha \"A\" & <B> > C";
    private static final String CODE = "x\"&<>";

    private static final class TrackedBytes extends ByteArrayOutputStream {
        boolean closed;
        @Override public void close() throws IOException {
            closed = true;
            super.close();
        }
    }

    private static XMLInputFactory inputFactory() {
        XMLInputFactory in = XMLInputFactory.newFactory();
        in.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        in.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        in.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        in.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        in.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External resolution forbidden");
        });
        return in;
    }

    private static String writeExplicit(TrackedBytes out) throws Exception {
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, false);
        XMLStreamWriter xml = factory.createXMLStreamWriter(out, "UTF-8");
        try {
            xml.setDefaultNamespace(ORDER);
            xml.setPrefix("m", META);
            xml.writeStartDocument("UTF-8", "1.0");
            xml.writeStartElement("", "invoice", ORDER);
            xml.writeDefaultNamespace(ORDER);
            xml.writeNamespace("m", META);
            xml.writeAttribute("id", "INV-42");
            xml.writeAttribute("m", META, "trace", TRACE);
            xml.writeStartElement("", "item", ORDER);
            xml.writeAttribute("code", CODE);
            xml.writeCharacters(TEXT);
            xml.writeEndElement();
            xml.writeEmptyElement("m", "flag", META);
            xml.writeStartElement("", "raw", ORDER);
            xml.writeCData("raw < & >");
            xml.writeEndElement();
            xml.writeEndElement();
            xml.writeEndDocument();
            xml.flush();
        } finally {
            xml.close();
        }
        return out.toString(StandardCharsets.UTF_8);
    }

    private static String writeRepairing() throws Exception {
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, true);
        StringWriter result = new StringWriter();
        XMLStreamWriter xml = factory.createXMLStreamWriter(result);
        try {
            xml.writeStartDocument();
            xml.writeStartElement("p", "root", "urn:repair:root");
            xml.writeAttribute("urn:repair:attribute", "kind", TRACE);
            xml.writeStartElement("urn:repair:child", "child");
            xml.writeCharacters(TEXT);
            xml.writeEndElement();
            xml.writeEndElement();
            xml.writeEndDocument();
        } finally {
            xml.close();
        }
        return result.toString();
    }

    private static String writeEvent() throws Exception {
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        XMLEventFactory events = XMLEventFactory.newFactory();
        StringWriter out = new StringWriter();
        XMLEventWriter writer = factory.createXMLEventWriter(out);
        try {
            writer.add(events.createStartDocument("UTF-8", "1.0"));
            writer.add(events.createStartElement("e", "urn:event", "message",
                    List.of(events.createAttribute("code", CODE)).iterator(),
                    List.of(events.createNamespace("e", "urn:event")).iterator()));
            writer.add(events.createCharacters(TEXT));
            writer.add(events.createEndElement("e", "urn:event", "message"));
            writer.add(events.createEndDocument());
            writer.flush();
        } finally {
            writer.close();
        }
        return out.toString();
    }

    private static final class Facts {
        boolean startDocument;
        boolean endDocument;
        boolean rootNs;
        boolean traceNs;
        boolean rootId;
        boolean childNs;
        boolean code;
        boolean flagNs;
        boolean rawNs;
        boolean kindNs;
        boolean eventNs;
        int starts;
        int ends;
        String itemText = "";
        String rawText = "";
        String childText = "";
        String eventText = "";
        String topLocal = "";
    }

    private static Facts parse(String xml) throws Exception {
        Facts facts = new Facts();
        XMLStreamReader reader = inputFactory().createXMLStreamReader(new StringReader(xml));
        try {
            while (true) {
                switch (reader.getEventType()) {
                    case XMLStreamConstants.START_DOCUMENT -> facts.startDocument = true;
                    case XMLStreamConstants.START_ELEMENT -> {
                        facts.starts++;
                        QName name = reader.getName();
                        facts.topLocal = name.getLocalPart();
                        String uri = name.getNamespaceURI();
                        if (name.getLocalPart().equals("invoice")) {
                            facts.rootNs = ORDER.equals(uri);
                            facts.rootId = "INV-42".equals(reader.getAttributeValue(null, "id"));
                            facts.traceNs = TRACE.equals(reader.getAttributeValue(META, "trace"));
                        }
                        if (name.getLocalPart().equals("item")) {
                            facts.childNs = ORDER.equals(uri);
                            facts.code = CODE.equals(reader.getAttributeValue(null, "code"));
                        }
                        if (name.getLocalPart().equals("flag")) {
                            facts.flagNs = META.equals(uri);
                        }
                        if (name.getLocalPart().equals("raw")) {
                            facts.rawNs = ORDER.equals(uri);
                        }
                        if (name.getLocalPart().equals("root")) {
                            facts.rootNs = "urn:repair:root".equals(uri);
                            facts.kindNs = TRACE.equals(reader.getAttributeValue(
                                    "urn:repair:attribute", "kind"));
                        }
                        if (name.getLocalPart().equals("child")) {
                            facts.childNs = "urn:repair:child".equals(uri);
                        }
                        if (name.getLocalPart().equals("message")) {
                            facts.eventNs = "urn:event".equals(uri);
                            facts.code = CODE.equals(reader.getAttributeValue(null, "code"));
                        }
                    }
                    case XMLStreamConstants.CHARACTERS,
                         XMLStreamConstants.CDATA,
                         XMLStreamConstants.SPACE -> {
                        // The fixture has no nested text-bearing descendants.
                        switch (facts.topLocal) {
                            case "item" -> facts.itemText += reader.getText();
                            case "raw" -> facts.rawText += reader.getText();
                            case "child" -> facts.childText += reader.getText();
                            case "message" -> facts.eventText += reader.getText();
                            default -> { }
                        }
                    }
                    case XMLStreamConstants.END_ELEMENT -> {
                        facts.ends++;
                        facts.topLocal = "";
                    }
                    case XMLStreamConstants.END_DOCUMENT -> facts.endDocument = true;
                    default -> { }
                }
                if (!reader.hasNext()) break;
                reader.next();
            }
        } finally {
            reader.close();
        }
        return facts;
    }

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        TrackedBytes bytes = new TrackedBytes();
        String explicit = writeExplicit(bytes);
        Facts a = parse(explicit);
        check("streamNotClosedByWriter", !bytes.closed);
        check("explicitUtf8Declaration", explicit.contains("encoding=\"UTF-8\""));
        check("explicitNamespacesDeclared",
                explicit.contains("xmlns=\"" + ORDER + "\"")
                        && explicit.contains("xmlns:m=\"" + META + "\""));
        check("explicitAttributeEscaped", explicit.contains("&quot;")
                && explicit.contains("&amp;") && explicit.contains("&lt;"));
        check("explicitTextEscaped", explicit.contains("&lt;Java&gt;")
                && explicit.contains("&amp; bạn"));
        check("explicitNotDoubleEscaped", !explicit.contains("&amp;amp;"));
        check("explicitCdataWritten", explicit.contains("<![CDATA[raw < & >]]>"));
        check("explicitDocumentEvents", a.startDocument && a.endDocument);
        check("explicitBalancedElements", a.starts == 4 && a.ends == 4);
        check("explicitRootQName", a.rootNs);
        check("explicitRootId", a.rootId);
        check("explicitPrefixedTrace", a.traceNs);
        check("explicitChildQName", a.childNs);
        check("explicitUnprefixedAttribute", a.code);
        check("explicitEmptyPrefixedElement", a.flagNs);
        check("explicitRawQName", a.rawNs);
        check("explicitTextRoundTrip", TEXT.equals(a.itemText));
        check("explicitCdataRoundTrip", "raw < & >".equals(a.rawText));

        String repairing = writeRepairing();
        Facts b = parse(repairing);
        check("repairDocumentEvents", b.startDocument && b.endDocument);
        check("repairBalancedElements", b.starts == 2 && b.ends == 2);
        check("repairRootQName", b.rootNs);
        check("repairQualifiedAttribute", b.kindNs);
        check("repairChildQName", b.childNs);
        check("repairTextRoundTrip", TEXT.equals(b.childText));
        check("repairTextEscaped", repairing.contains("&lt;Java&gt;"));
        check("repairAttributeEscaped", repairing.contains("&quot;"));

        String eventXml = writeEvent();
        Facts c = parse(eventXml);
        check("eventDocumentEvents", c.startDocument && c.endDocument);
        check("eventBalancedElements", c.starts == 1 && c.ends == 1);
        check("eventRootNamespace", c.eventNs);
        check("eventUnprefixedAttribute", c.code);
        check("eventTextRoundTrip", TEXT.equals(c.eventText));
        check("eventTextEscaped", eventXml.contains("&lt;Java&gt;"));
        check("eventAttributeEscaped", eventXml.contains("&quot;")
                && eventXml.contains("&amp;"));
    }
}
```

### 10.2. Compiling and Running

In the directory containing `StaxNamespaceWriterDemo.java`:

```bash
javac --release 17 StaxNamespaceWriterDemo.java
java StaxNamespaceWriterDemo
```

No Maven, drivers, database, or external dependencies are needed. The JDK provides `java.xml` and `java.base`. If an application has a `module-info.java`, declare `requires java.xml;`. The program was compiled with `--release 17` and run on OpenJDK 24.

### 10.3. Exact Verified Stdout (33/33)

```text
streamNotClosedByWriter=true
explicitUtf8Declaration=true
explicitNamespacesDeclared=true
explicitAttributeEscaped=true
explicitTextEscaped=true
explicitNotDoubleEscaped=true
explicitCdataWritten=true
explicitDocumentEvents=true
explicitBalancedElements=true
explicitRootQName=true
explicitRootId=true
explicitPrefixedTrace=true
explicitChildQName=true
explicitUnprefixedAttribute=true
explicitEmptyPrefixedElement=true
explicitRawQName=true
explicitTextRoundTrip=true
explicitCdataRoundTrip=true
repairDocumentEvents=true
repairBalancedElements=true
repairRootQName=true
repairQualifiedAttribute=true
repairChildQName=true
repairTextRoundTrip=true
repairTextEscaped=true
repairAttributeEscaped=true
eventDocumentEvents=true
eventBalancedElements=true
eventRootNamespace=true
eventUnprefixedAttribute=true
eventTextRoundTrip=true
eventTextEscaped=true
eventAttributeEscaped=true
```

**33/33 checks PASS.** The `check` method prints `name=true` only when the condition holds; otherwise it throws `AssertionError`. The file was executed for real, not predicted stdout.

### 10.4. What Did We Verify?

| Group | Meaning |
| --- | --- |
| `streamNotClosedByWriter` | `XMLStreamWriter.close` does not close the underlying `OutputStream` in the tested provider; matches Javadoc |
| `explicitUtf8Declaration` | XML declaration contains UTF-8 encoding |
| `explicitNamespacesDeclared` | Default `xmlns` and `xmlns:m` are written explicitly |
| `explicitAttributeEscaped` | Special attribute values are escaped |
| `explicitTextEscaped` | Element text containing `<Java>` and `&` is escaped |
| `explicitNotDoubleEscaped` | Original text is not double-escaped in the test case |
| `explicitCdataWritten` | Constant CDATA is serialized with CDATA syntax |
| `explicitDocumentEvents` | Parser confirms `START_DOCUMENT`/`END_DOCUMENT` |
| `explicitBalancedElements` | Four element pairs: `invoice`, `item`, `flag`, `raw` |
| `explicitRootQName` | Root default namespace has the right URI |
| `explicitRootId` | Unprefixed attribute reads back accurately |
| `explicitPrefixedTrace` | Attribute with prefix `m` reads back with right URI and value |
| `explicitChildQName` | Child `item` inherits the default namespace properly |
| `explicitUnprefixedAttribute` | Unnamespaced `code` attribute keeps the right value |
| `explicitEmptyPrefixedElement` | Empty element `m:flag` has the right URI |
| `explicitRawQName` | `raw` element belongs to the default namespace |
| `explicitTextRoundTrip` | Vietnamese, emoji, `&<>`, and quotes are restored accurately |
| `explicitCdataRoundTrip` | CDATA parses back to the original text |
| `repairDocumentEvents` | Repaired output is an XML document with boundaries |
| `repairBalancedElements` | Repaired output has two pairs: root and child |
| `repairRootQName` | Root prefix may vary, but namespace URI is right |
| `repairQualifiedAttribute` | Namespaced attribute is generated and parsed accurately |
| `repairChildQName` | Child namespace is not accidentally bound to parent URI |
| `repairTextRoundTrip` | Element text in repairing mode round-trips cleanly |
| `repairTextEscaped`, `repairAttributeEscaped` | Escaping also works properly with repairing enabled |
| `eventDocumentEvents`, `eventBalancedElements` | `XMLEventWriter` outputs a valid document and element |
| `eventRootNamespace` | `StartElement` event carries the namespace |
| `eventUnprefixedAttribute` | Attribute event with special characters reads back accurately |
| `eventTextRoundTrip` | `Characters` event preserves Unicode and special chars |
| `eventTextEscaped`, `eventAttributeEscaped` | `XMLEventWriter` escapes text and attributes |

**Limitations:** This test suite uses the JDK 24 provider and specific input cases. It does not prove every parser/provider produces identical **lexical prefixes**, attribute ordering, or whitespace. Assertions prioritize semantic `QName` and text values.

## 11. XMLStreamWriter Does Not Guarantee Every Input Is Well-Formed

This warning appears directly in the `XMLStreamWriter` Javadoc: the interface **does not perform full well-formedness checking on inputs**. Automatic escaping only handles special characters in **text** and **attribute values** when the proper methods are called.

Concerns that remain the application's responsibility:

- Element/attribute names must be valid **XML Name/NCName** tokens per namespace rules and XML version.
- Namespace prefixes/URIs must be properly bound; do not arbitrarily use `xml` or `xmlns` as business prefixes.
- XML 1.0 forbids certain control code points such as NUL (`U+0000`). Do not assume `writeCharacters` strips all illegal characters.
- A Java `String` may contain unpaired UTF-16 surrogates; validate input when data is untrusted.
- Element open/close ordering must be valid, without emitting multiple root elements outside allowed structure.
- CDATA must not contain `]]>` as an unhandled segment.
- XML comments/PIs/DTDs/entity references have additional syntax restrictions and security risks.
- An XML document can be well-formed yet **violate schema/business rules**.

### 11.1. When Element Names Are Dynamic Data

Never accept raw user input and pass it straight into `writeStartElement(userInput)`. Names containing spaces, `<`, or invalid characters can break output or inject unexpected tags. Map business inputs onto an **allowlisted set of XML names**, placing input values inside `writeCharacters`/`writeAttribute`.

### 11.2. XML Schema and Business Validation

Even valid XML such as `<order><units>-7</units></order>` can be wrong business-wise. If a partner requires XSD compliance, validate against the schema using a securely configured XML validator with resource limits. **StAX writers are not XSD validators.**

### 11.3. Never Treat Escaping as XXE Protection

XXE occurs when **parsing XML** permits external entities/DTDs. Calling `writeCharacters` writes text in the proper context, but when receiving or parsing untrusted XML, **configure the parser separately**. The demo configures `XMLInputFactory` not to resolve external entities; production needs provider tests and resource limits.

## 12. Byte Encoding, XML Declaration, and Unicode

### 12.1. `writeStartDocument` Does Not Change the Actual Encoding

Per the Javadoc, `writeStartDocument("UTF-8", "1.0")` writes the **XML declaration**, without configuring the encoding of the underlying output. To write UTF-8 bytes, create the writer properly:

```java
XMLStreamWriter xml =
        XMLOutputFactory.newFactory().createXMLStreamWriter(outputStream, "UTF-8");
xml.writeStartDocument("UTF-8", "1.0");
```

If the declared encoding does not match the output writer's encoding, `XMLStreamException` may be thrown. In practice, all bytes sent over HTTP/files/DB must be consistent with the declaration and any transport metadata.

### 12.2. `StringWriter` Has Different Semantics from `OutputStream`

`StringWriter` holds Java Unicode `char`s, not file bytes yet. Thus `writeStartDocument("UTF-8","1.0")` on a `StringWriter` does not guarantee the data is later transmitted as UTF-8. When eventually encoding the `String` into bytes, pick an explicit charset and avoid conflicting declarations.

### 12.3. Preserving Vietnamese Unicode and Supplementary Code Points

Data such as `Xin chào 🌏` contains a Unicode code point outside the BMP. With UTF-8 output, the writer must serialize valid bytes so the parser can restore the characters. Round-trip tests in the demo verify via **`String.equals`**, not merely by checking length or eyeballing the console.

### 12.4. XML Escaping and HTML Escaping Differ

XML text has its own rules. Do not apply an HTML entity escaper with named HTML entities such as `&nbsp;` and expect an XML parser to accept them without entity declarations. For standard XML, use StAX methods, XML predefined entities, and valid numeric character references when genuinely needed.

## 13. Closing Writers and Streams According to Ownership

`XMLStreamWriter.close()` frees writer resources, yet the Javadoc states it **does not close the underlying `OutputStream`/`Writer`**. For streams you opened yourself, you must close them:

```java
try (OutputStream out = Files.newOutputStream(path)) {
    XMLStreamWriter xml = XMLOutputFactory.newFactory()
            .createXMLStreamWriter(out, "UTF-8");
    try {
        xml.writeStartDocument("UTF-8", "1.0");
        xml.writeStartElement("root");
        xml.writeCharacters("Xin chào");
        xml.writeEndElement();
        xml.writeEndDocument();
        xml.flush();
    } finally {
        xml.close();
    }
}
```

This is an **integration snippet**, requiring `Path path` and imports `java.nio.file.Files`/`java.io.OutputStream`. It will not run standalone without `path`. Do not assume `XMLStreamWriter` is `AutoCloseable` for direct placement in a Java 17 try-with-resources header.

### Why `flush` Is Not `close`

- `flush` pushes cached data from the writer to the underlying output, while the writer can still remain in use.
- `close` frees writer resources; it does not take ownership of closing the underlying stream.
- `writeEndDocument` closes the document structure during serialization; **it does not mean the `OutputStream` is closed**.
- If a network protocol expects bytes to finish and the stream to close, outer code must decide the proper time to close.

In the demo, `TrackedBytes` records that `XMLStreamWriter.close` did not invoke `OutputStream.close`. Note that this is an **in-memory** output; with files or sockets, flush and close genuinely according to ownership.

### Try-with-Resources and Exception Suppression

For `OutputStream`, try-with-resources keeps the body failure as primary and attaches cleanup failures as suppressed. With `XMLStreamWriter`, you typically use `finally` because it does not implement `AutoCloseable` in the Java 17 API; if cleanup also fails, follow a policy that preserves the primary error. You can write an application-owned `AutoCloseable` adapter to manage `XMLStreamWriter.close`, though that is not part of the StAX API.

## 14. Writing with XMLEventWriter

`XMLEventWriter` fits when the application already works with `XMLEvent` objects, such as transforming an event stream or producing output under the event model. `XMLEventFactory` constructs the objects:

```java
XMLEventFactory f = XMLEventFactory.newFactory();
XMLEventWriter writer =
        XMLOutputFactory.newFactory().createXMLEventWriter(out);

try {
    writer.add(f.createStartDocument("UTF-8", "1.0"));
    writer.add(f.createStartElement("e", "urn:event", "message",
            List.of(f.createAttribute("code", "x\"&<>")).iterator(),
            List.of(f.createNamespace("e", "urn:event")).iterator()));
    writer.add(f.createCharacters("Xin chào <Java> & bạn"));
    writer.add(f.createEndElement("e", "urn:event", "message"));
    writer.add(f.createEndDocument());
    writer.flush();
} finally {
    writer.close();
}
```

This is an integration snippet requiring `Writer out` and imports from `javax.xml.stream` and `java.util.List`. The program in Section 10 contains the full runnable `writeEvent()` method.

### Key Points for the Event Writer

- `createStartElement` has overloads accepting an **attribute iterator** and a **namespace iterator**.
- `createNamespace(prefix, URI)` is a declaration event; do not confuse it with `createAttribute("xmlns:...", value)`.
- `createAttribute("code", value)` creates an unqualified attribute event; a namespaced attribute must use the overload taking `prefix`/`namespaceURI`.
- `createCharacters(value)` creates a text event, not an arbitrary XML markup fragment.
- `createEndElement` must match the opening `QName`.
- `add` writes events; `flush` and `close` manage the event writer's resources.
- Namespace repair rules still apply per the output factory/provider configuration; never assume fixed lexical prefixes.

## 15. Round-Trip Parsing: Verifying **Semantics**, Not Just XML Strings

To verify output:

```java
XMLStreamReader reader = inputFactory.createXMLStreamReader(new StringReader(xml));
try {
    while (true) {
        int event = reader.getEventType();
        if (event == XMLStreamConstants.START_ELEMENT) {
            QName name = reader.getName();
            String uri = name.getNamespaceURI();
            String attr = reader.getAttributeValue("urn:example:metadata", "trace");
            // Check name/uri/attr against expected schema.
        } else if (event == XMLStreamConstants.CHARACTERS
                || event == XMLStreamConstants.CDATA) {
            String fragment = reader.getText();
            // Accumulate fragments and compare with original value.
        }
        if (!reader.hasNext()) break;
        reader.next();
    }
} finally {
    reader.close();
}
```

This is an integration snippet. `getAttributeValue` may only be called at `START_ELEMENT`; `XMLStreamReader` getters have state preconditions. XML parsers may split text across multiple chunks, especially around CDATA/entities; never assert that an element has exactly one `CHARACTERS` event.

### Do Not Treat Lexical Prefixes as Identity

Both `<a:item xmlns:a="urn:x">` and `<b:item xmlns:b="urn:x">` share the expanded `QName` `{urn:x}item`. Unless the receiving system mandates fixed prefixes, compare **namespace URI + local name**.

### Do Not Compare Full Raw XML Text When Serializers May Differ Lexically

Serializers may differ in:

- Prefixes generated by repairing mode.
- Ordering of attributes and declarations.
- Syntax `<empty/>` vs. `<empty></empty>`.
- Representation of certain entities and character references.
- Whitespace/indentation outside significant content.
- UTF-8 bytes vs. a Java `String` holding characters.

**Test what actually matters:** element `QName`s, qualified/unqualified attribute values, parsed text, start/end pair counts, `END_DOCUMENT`, and security policy.

### Hardening the Parser for Untrusted Input

Fixture example:

```java
XMLInputFactory in = XMLInputFactory.newFactory();
in.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
in.setProperty(XMLInputFactory.SUPPORT_DTD, false);
in.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
in.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
in.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External resolution forbidden");
});
```

These properties are accepted by the JDK 24 provider in tests. If a production provider rejects a security property, **fail closed** or switch to a compliant provider. Also enforce input size limits, entity expansion limits, depth, element counts, and timeouts per the threat model.

## 16. Performance and Practical Streaming

For large XML, `XMLStreamWriter` lets you write record by record without a DOM tree:

```java
xml.writeStartDocument("UTF-8", "1.0");
xml.writeStartElement("orders");
for (Order order : orders) {
    xml.writeStartElement("order");
    xml.writeAttribute("id", order.id());
    xml.writeStartElement("message");
    xml.writeCharacters(order.message()); // Automatically escaped in element text.
    xml.writeEndElement();
    xml.writeEndElement();
}
xml.writeEndElement();
xml.writeEndDocument();
```

This is **Java pseudocode based on a business model**: it assumes an `Order` type with matching methods, `orders`, and an active `xml`; it is not standalone compilable code. If the output needs namespaces, use namespace-aware overloads and proper declarations. Never call `writeStartDocument` repeatedly per order.

When writing to files/network, consider:

- Appropriate buffering and `flush` cadence.
- Limits on total output size and record counts.
- Cancellation handling when a client cancels a request.
- I/O errors and `OutputStream` cleanup.
- If recipients require a complete document before committing, write to a bounded staging file/buffer and publish **only after `writeEndDocument`/close succeeds**.
- Never write raw user input as tag names without validation.

**Do not equate StAX streaming with an end-to-end streaming pipeline**: if the application already holds millions of records in a `List` before starting to write, heap memory still scales with those records. For true streaming, the record source must also stream/emit incrementally.

## 17. Troubleshooting

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| XML parse error from `&` in text | Concatenated text directly into markup | Use `writeCharacters` |
| XML parse error from `"` in attribute | Concatenated attributes manually | Use `writeAttribute` |
| Parsed text becomes `&amp;` instead of `&` | Pre-escaped manually and escaped again by writer | Pass raw text once |
| XML has prefix without `xmlns:prefix` | Called only `setPrefix` without emitting declaration while repair is off | Call `writeNamespace` explicitly |
| Attribute namespace dropped | Used unprefixed overload | Use prefix/namespaceURI overload |
| Auto-generated prefix differs from expectation | Repairing mode chooses its own prefix | Compare namespace URI, not prefix |
| Default namespace not applied to attribute | Expected per XML Namespaces | Write qualified attribute with prefix if needed |
| `XMLStreamException` writing namespace URI | Prefix/URI unbound and repair off | Bind + declare or enable repair |
| `IllegalStateException` on `writeAttribute` | Text already written or start tag closed | Write attributes right after `writeStartElement` |
| Output has XML declaration yet bytes use wrong charset | Declared encoding mismatches output | Create `XMLStreamWriter` with matching encoding |
| `writeCData` produces malformed XML | Data contains `]]>` | Use `writeCharacters` or split CDATA safely |
| XML contains invalid control codes | Writer does not validate all XML chars | Validate XML 1.0 code points |
| File handle remains open after writer `close` | Underlying stream not closed | Use try-with-resources for `OutputStream` |
| Truncated XML on write failure | Stream/network failed mid-document | Use staging/atomic publish when needed |
| Parser test reports differences on raw output | Different prefixes, attr order, or entities | Test semantic round-trip |
| Untrusted XML input triggers external resource access | Parser lacks XXE hardening | Harden `XMLInputFactory` and limit resources |
| Test uses string contains `xmlns:ns1` | Auto-generated prefixes are unstable | Parse `QName` and attribute namespaces |
| Writer emits XML yet schema rejects it | Writer does not validate XSD | Validate schema/business rules separately |

## 18. Implementation Checklist

1. Choose `XMLStreamWriter` for direct procedural writes; choose `XMLEventWriter` if the pipeline works with `XMLEvent`s.
2. Know the XML document structure, version, and actual output encoding.
3. Choose non-repairing mode if specific lexical prefixes are required; manage prefixes and declarations explicitly.
4. Choose repairing mode if only URI semantics matter without relying on generated prefix names.
5. Call `writeStartDocument` at most once when an XML declaration is desired.
6. Use the right parameter order for `writeStartElement(prefix, localName, namespaceURI)`.
7. Ensure default namespace and prefixed namespace declarations are written in the proper scope.
8. Write `writeAttribute` inside the open start tag, before text or child elements.
9. Remember that unprefixed attributes **do not inherit the default namespace**.
10. For namespaced attributes, use the proper prefix/namespace URI or repairing mode.
11. Use `writeCharacters` for dynamic text data without pre-escaping.
12. Never rely on `writeCData` for input that may contain `]]>`.
13. Never treat an XML writer as a full well-formedness checker or XSD validator.
14. Validate XML names, code points, and reserved namespace prefixes when accepting untrusted input.
15. Never manually concatenate raw XML/namespace/attribute data from user input.
16. Verify the XML declaration encoding matches the `OutputStream` encoding.
17. Close the writer, then close the underlying stream according to ownership.
18. When processing external XML, configure the parser against XXE/DTD/external entities.
19. Test round-trips using a namespace-aware parser rather than raw text comparison alone.
20. Never assert attribute order, serializer-specific whitespace, or generated prefixes.
21. For large XML, stream records and enforce memory/depth/size limits.
22. Run integration tests on the target JDK/provider and realistic XML payloads.

## 19. Practical Exercises

### Exercise 1 — Attributes with Special Characters

Change `CODE` to `"x\"&<> ñ"` in the demo. Keep using the writer as before and verify that parsing back `getAttributeValue(null, "code")` matches the exact `String`. Observe `&quot;`, `&amp;`, and `&lt;` in the raw XML.

### Exercise 2 — Text and Double Escaping

Change `TEXT` to `"A & B < C > D"` and intentionally escape `&` before calling `writeCharacters`. Observe how the parsed output changes, then remove the pre-escaping and assert a clean round-trip.

### Exercise 3 — Different Prefix, Same QName

In the non-repairing XML, change `m` to `info` in `setPrefix`, `writeNamespace`, and `writeAttribute`. Parse back and verify the attribute still has URI `urn:example:metadata` and localName `trace`, even though the raw XML prefix changed.

### Exercise 4 — Default Namespace Does Not Apply to Attributes

Keep the `item` element in `urn:example:orders`. Call `writeAttribute("id", "x")` and confirm `getAttributeValue(null, "id")` matches, while `getAttributeValue(ORDER, "id")` does **not** return that value.

### Exercise 5 — Auto Repair Prefix

Enable `IS_REPAIRING_NAMESPACES` and write an attribute with an undeclared namespace URI. Print the raw XML to observe the auto-generated namespace declaration; do not hardcode an assertion on the prefix name.

### Exercise 6 — Writer State Ordering

Try calling `xml.writeAttribute("late", "value")` after `writeCharacters` or `writeEndElement`. Predict the state error; **do not** introduce this anti-pattern into production.

### Exercise 7 — CDATA Delimiter

Prepare text containing `]]>`. Compare the safety of writing via `writeCharacters` against the risk of passing it directly into a single `writeCData`. Where CDATA is strictly required, study how to split CDATA sections safely.

### Exercise 8 — UTF-8 Bytes

Replace `TrackedBytes` with `Files.newOutputStream(path)` and create an `XMLStreamWriter` with UTF-8 encoding. After closing the stream, re-read the file via `XMLInputFactory.createXMLStreamReader(InputStream)` and verify Unicode + namespaces.

### Exercise 9 — Event API

Add a second namespace to `XMLEventFactory.createStartElement`. Create a qualified attribute using `createAttribute(prefix, uri, localName, value)` with its matching namespace declaration; parse back to verify the URI.

### Exercise 10 — Checking Invalid XML

Try writing an illegal XML 1.0 control character into text. Do not assume every writer rejects it at the same stage. Parse the output with a secure parser, then add input validation before the writer.

### Exercise 11 — Large Documents

Write a loop emitting 100,000 `<item>` elements from a record stream. Measure memory in the application without materializing the entire XML. Verify a single root, balanced end tags, and `END_DOCUMENT` when parsing the output.

### Exercise 12 — Parser Security

Test untrusted XML input with `SUPPORT_DTD=false`, external entities disabled, and `ACCESS_EXTERNAL_DTD=""`. Never let tests open real files or network endpoints containing sensitive data. If a provider ignores an essential setting, fail closed.

## 20. Self-Check Questions

**1. What is the default of `XMLOutputFactory.IS_REPAIRING_NAMESPACES`?**

`false` per Javadoc; the application must actively manage mappings and declarations in non-repairing mode.

**2. Does `setPrefix` automatically write `xmlns`?**

Do not assume it does. It binds the prefix in the writer's context; when not repairing, you must write the appropriate namespace declaration via `writeNamespace`.

**3. When is `writeDefaultNamespace` used?**

When you want to emit the `xmlns="namespaceURI"` declaration for the default namespace in the current scope.

**4. Does an unprefixed attribute belong to the default namespace?**

No. The default namespace does not apply to unprefixed attributes.

**5. Must `writeAttribute("code", "x\"&<>")` escape `"`?**

Yes. The Javadoc specifies that attribute escaping includes `&`, `<`, `>`, and `"`.

**6. Must `writeCharacters` escape `"`?**

Not like attribute values; quotes do not have to be escaped in normal element text. The writer is responsible for critical characters such as `&`, `<`, and `>`.

**7. Why should you not pre-escape `&` before calling the writer?**

Because the writer will escape it again, producing `&amp;amp;` and changing the parsed text value.

**8. Is `writeCData` safe for all user input?**

No. The `]]>` token breaks a CDATA section unless handled; prefer `writeCharacters` for arbitrary data.

**9. Does namespace repairing allow exact raw prefix comparisons?**

No. The writer may generate or change prefixes; inspect `QName`/URI instead.

**10. Does an XML writer validate XML Schema?**

No. A writer is not an XSD validator, and the Javadoc notes it does not verify full well-formedness.

**11. Does `writeStartDocument("UTF-8","1.0")` automatically make the bytes UTF-8?**

No. The actual encoding must be configured when creating the writer over the underlying output.

**12. Does `XMLStreamWriter.close()` also close the `OutputStream`?**

Per the Javadoc, no. Manage and close the stream separately.

**13. Can an element and attribute using the same prefix point to different URIs in the same scope?**

A single prefix mapping cannot be used contradictorily in the same namespace context. Repairing mode can generate a different prefix; non-repairing mode must manage bindings explicitly.

**14. How do you verify a namespaced attribute is right?**

Parse with a namespace-aware parser and call `getAttributeValue(namespaceURI, localName)`.

**15. Why should you not compare raw XML strings across two providers?**

Because prefixes, attribute ordering, and certain lexical representations can differ while semantics remain valid.

**16. What does `XMLEventWriter` accept?**

`XMLEvent` instances created by `XMLEventFactory`, such as `StartElement`, `Characters`, and `EndElement`.

**17. Can XML with properly escaped text be assumed guaranteed well-formed?**

No. It could still have invalid XML names, broken namespace bindings, illegal code points, invalid CDATA, or unbalanced tags.

**18. Why must the round-trip parsing example harden `XMLInputFactory`?**

Because parsing and serialization are separate security boundaries; when handling untrusted XML you must restrict DTDs/external entities/resource access.

**19. When XML is very large, what limitation does `StringWriter` have?**

`StringWriter` materializes the entire XML in memory; use streaming `OutputStream` output and design quotas when bounding RAM.

**20. What is the preferred way to test correctness?**

Round-trip parsing and asserting **namespace URIs, local names, attribute values, text values, and document structure**, rather than relying on raw XML strings.

## Current Official Documentation

- [Oracle Java SE 26 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): creating writers, `IS_REPAIRING_NAMESPACES`, namespace repair algorithm, and `false` default.
- [Oracle Java SE 26 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): `writeNamespace`, `writeAttribute`, `writeCharacters`, `writeCData`, `writeStartDocument`, `close`, and writer states.
- [Oracle Java SE 24 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/24/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): reference for the same interface on the JDK used to run the fixture, namespace repair table, and escaping.
- [Oracle Java SE 26 — XMLEventFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventFactory.html): creating `StartElement`/`EndElement`/`Attribute`/`Namespace`/`Characters` events.
- [Oracle Java SE 26 — XMLEventWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventWriter.html): writing event sequences, `add`, `flush`, `close`.
- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): namespace-aware parsing, DTD/external entity controls.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): round-trip parsing, `QName`, namespace URI, attribute getters, and text fragments.
- [Oracle Java SE 26 — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): expanded `QName` and namespace URI.
- [Oracle Java SE 26 — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): external DTD access control.
- [Oracle Java API for XML Processing Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html): XXE, external resources, and parser limits.

**Key takeaway:** For StAX XML output, use **`writeStartElement` + `writeNamespace`/`writeDefaultNamespace` + `writeAttribute` + `writeCharacters` + `writeEndElement`** in valid states. **Prefixes and namespace URIs are distinct concepts**; unprefixed attributes do not inherit the default namespace. `writeCharacters`/`writeAttribute` escape in context automatically, so **do not pre-escape**. Enable `IS_REPAIRING_NAMESPACES` when you want less manual prefix management, while still validating **`QName`/URI semantics** and never treating the writer as a validator. Keep encodings accurate, close writers and underlying outputs according to ownership, and use a securely configured parser for round-trip tests.
