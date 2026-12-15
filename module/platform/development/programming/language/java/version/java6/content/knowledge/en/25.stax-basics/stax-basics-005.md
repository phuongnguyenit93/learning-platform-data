# Reading Attributes and Text Content with StAX in Java

**StAX (Streaming API for XML)** is Java's event-stream XML processing API (*pull parsing*) in the `java.xml` module. Unlike DOM, StAX can read an XML document sequentially without **requiring a full DOM tree in memory**. This lesson focuses on two core operations: **reading attributes at the opening tag** and **collecting an element's text content accurately**.

With StAX, you typically choose between two models:

- **Cursor API — `XMLStreamReader`:** the reader stands at a current event. Call `next()` to advance and methods such as `getAttributeValue()`, `getAttributeCount()`, `getText()`, and `getElementText()` to extract data. It fits sequential processing and tight state control.
- **Event API — `XMLEventReader`:** `nextEvent()` returns objects such as `StartElement`, `Characters`, or `EndElement`. You use `StartElement.getAttributeByName(QName)` and `XMLEvent.asCharacters().getData()` to retrieve data.

**Note:** attributes are attached to **`START_ELEMENT`**, not emitted as text events equivalent to `CHARACTERS`. Text can appear across **multiple consecutive events**, and may include CDATA, entity references, and whitespace. Therefore, do not assume a single `next()` call delivers an element's entire text content.

This lesson belongs to **StAX Basics**, covering knowledge **still applicable in Java 17+ and Java SE 26**. Both runnable programs in this lesson were **compiled with `javac --release 17` and executed on JDK 24**, covering namespaces, plain and prefixed attributes, text with `&amp;`, CDATA, emoji, mixed content, empty strings, whitespace, text buffers, stream lifecycle, and common misuses.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Use `XMLInputFactory` to create `XMLStreamReader` or `XMLEventReader` from a `Reader`/`InputStream`.
2. Understand that the cursor starts at `START_DOCUMENT` and moves through `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, etc.
3. Call `getAttributeCount()`, `getAttributeName(int)`, and `getAttributeValue(...)` only in the valid state.
4. Distinguish **unnamespaced attributes** from **namespaced attributes**, handling `QName`/URI accurately without relying on prefixes.
5. Recognize that a **missing** attribute returns `null`, distinct from an empty attribute `""`.
6. Use `getElementText()` for **text-only elements**, understanding that it advances the cursor to the closing tag and fails on nested elements.
7. Collect **mixed content** text manually by counting tag depth, or handle structure when markup must be preserved.
8. Read `CHARACTERS`/`CDATA`/`SPACE`, handle whitespace per product requirements, and use `getTextCharacters()`/`getTextStart()`/`getTextLength()` within valid scope.
9. Use the Event API's `StartElement.getAttributes()`/`getAttributeByName()` and `Characters.getData()`.
10. Protect the XML parser from DTD/XXE using current `XMLInputFactory` configuration.
11. Close the reader and input source separately, handle `XMLStreamException`, and bound size/depth when needed.
12. Run two complete programs with verifiable output rather than just reading pseudocode.

## 2. How Does StAX View XML?

Suppose the input XML is:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog xmlns="urn:books" xmlns:m="urn:meta" version="1">
  <book id="b1" m:lang="vi" available="true">
    <title>Java &amp; XML <![CDATA[streaming]]></title>
    <description>Văn bản <em>có thẻ</em> lồng nhau.</description>
    <note>Chào 😀</note>
  </book>
</catalog>
```

Notable details:

- `catalog` declares the **default namespace** `urn:books`, so unprefixed elements such as `book` and `title` belong to that namespace.
- `xmlns:m="urn:meta"` declares prefix `m` bound to URI `urn:meta`.
- `book` has **three ordinary attributes**: `id`, `m:lang`, and `available`.
- `xmlns` and `xmlns:m` **are namespace declarations**, not counted as ordinary attributes in `XMLStreamReader.getAttributeCount()`.
- `title` contains an escaped entity `&amp;` and a CDATA section, yet its text value is `Java & XML streaming`.
- `description` contains **mixed content**: direct text + child element `em` + trailing text.
- `note` contains Vietnamese text and an emoji; Java `String` supports UTF-16/supplementary characters.

A conceptual event sequence:

```text
START_DOCUMENT
  START_ELEMENT catalog  [namespace declarations, version="1"]
    CHARACTERS whitespace
    START_ELEMENT book   [id="b1", m:lang="vi", available="true"]
      CHARACTERS whitespace
      START_ELEMENT title
        CHARACTERS "Java & XML "
        (CDATA or CHARACTERS) "streaming"
      END_ELEMENT title
      CHARACTERS whitespace
      START_ELEMENT description
        CHARACTERS "Văn bản "
        START_ELEMENT em
          CHARACTERS "có thẻ"
        END_ELEMENT em
        CHARACTERS " lồng nhau."
      END_ELEMENT description
      START_ELEMENT note
        CHARACTERS "Chào 😀"
      END_ELEMENT note
    END_ELEMENT book
  END_ELEMENT catalog
END_DOCUMENT
```

**This is not a strict mandatory event list for every parser.** StAX permits splitting or coalescing text chunks differently, especially depending on `XMLInputFactory.IS_COALESCING`. Whitespace may also be emitted under whichever event type the implementation supports. Write code based on **semantics** rather than assuming event counts.

## 3. `XMLInputFactory` and the Two Reader Types

`javax.xml.stream.XMLInputFactory` creates reader instances. Both APIs continue to work on Java 17+:

```java
XMLInputFactory factory = XMLInputFactory.newFactory();

XMLStreamReader cursor = factory.createXMLStreamReader(reader);
XMLEventReader events = factory.createXMLEventReader(reader);
```

This is an illustrative code fragment, not a standalone program: `reader` is an initialized `java.io.Reader`. Each StAX reader needs its own source or a properly reset source; **do not** share a single partially consumed `Reader` between both.

Comparison table:

| Aspect | `XMLStreamReader` | `XMLEventReader` |
| --- | --- | --- |
| Advancement | `next()` returns an `int` code. | `nextEvent()` returns an `XMLEvent`. |
| State | Holds one current event. | Iterates event objects; supports `peek()`. |
| Opening tag | `event == START_ELEMENT` or `isStartElement()`. | `event.isStartElement()`, `asStartElement()`. |
| Attributes | `getAttributeCount`/`getAttributeValue`/`getAttributeName`. | `StartElement.getAttributes`/`getAttributeByName`. |
| Text | `getText`/`getElementText`/`getTextCharacters`. | `Characters.getData`/`XMLEventReader.getElementText`. |
| Closing tag | `END_ELEMENT` or `isEndElement()`. | `event.isEndElement()`. |
| Processing flow | Fewer event objects conceptually. | Event objects suit filter/dispatch patterns. |
| Very large data | Can read event by event. | Also streaming; must manage references/copies. |

**Do not assume one API is always faster than the other in all environments.** The XML parser driver, JDK version, document size, text allocations, and application logic determine actual performance.

### 3.1. Factory by Java API — Do Not Confuse with DOM

StAX belongs to `javax.xml.stream`, distinct from `javax.xml.parsers.DocumentBuilderFactory` (DOM) or `SAXParserFactory` (SAX). Do not call DOM-specific methods such as `DocumentBuilderFactory.setFeature(...)` on `XMLInputFactory`. StAX security configuration is covered in section 12.

## 4. Reading Attributes with `XMLStreamReader`

`XMLStreamReader` starts at `START_DOCUMENT`. Call `next()` to advance to the next event, and read attributes only when the reader is positioned at **`START_ELEMENT`**.

```java
// Code snippet, assuming XMLStreamReader r is already created:
while (r.hasNext()) {
    int event = r.next();
    if (event == XMLStreamConstants.START_ELEMENT
            && r.getLocalName().equals("book")
            && r.getNamespaceURI().equals("urn:books")) {

        String id = r.getAttributeValue(null, "id");
        String language = r.getAttributeValue("urn:meta", "lang");
        int count = r.getAttributeCount();
    }
}
```

Key methods:

| Method | Return Value |
| --- | --- |
| `getAttributeCount()` | Number of ordinary attributes on `START_ELEMENT`, excluding namespace declarations. |
| `getAttributeName(i)` | `QName` of attribute at index `i`. |
| `getAttributeLocalName(i)` | Local name (without prefix). |
| `getAttributePrefix(i)` | Prefix in XML, if any. |
| `getAttributeNamespace(i)` | Namespace URI of the attribute, if any. |
| `getAttributeValue(i)` | Value of attribute at index `i`. |
| `getAttributeValue(namespaceURI, localName)` | Looks up by namespace URI and local name. Returns `null` if not found. |
| `getAttributeType(i)` | XML attribute type per parser/DTD info. |
| `isAttributeSpecified(i)` | Whether the attribute was explicitly specified or came from a default declaration. |

**Never call `getAttributeCount()` at `CHARACTERS`, `END_ELEMENT`, or `START_DOCUMENT`**. The Javadoc specifies valid states for each method; invalid calls may throw `IllegalStateException`.

### 4.1. 0-Based Indexing; Attribute Order Has No Business Meaning

```java
if (r.getEventType() == XMLStreamConstants.START_ELEMENT) {
    for (int i = 0; i < r.getAttributeCount(); i++) {
        QName attributeName = r.getAttributeName(i);
        String attributeValue = r.getAttributeValue(i);
        // Handle by QName + value; do not rely on order.
    }
}
```

This snippet requires imports for `javax.xml.namespace.QName` and `javax.xml.stream.XMLStreamConstants`. Never write "the first attribute is id" because **attribute order in XML carries no semantic meaning** and parsers may return attributes in a different order. Look up specific fields by name rather than fixed index.

### 4.2. Missing Attributes, Empty Attributes, and Required Fields

Consider two cases:

```xml
<book id="b1" enabled="" />
<book id="b2" />
```

- For `enabled=""`, `getAttributeValue(null, "enabled")` returns `""` (an empty Java `String`).
- For an absent attribute, the method returns **`null`**.
- Do not conflate `null` and `""` when the schema or application distinguishes "missing" from "provided as empty."
- If an attribute is required, check explicitly before calling `Long.parseLong` or `Boolean.parseBoolean`.

```java
String id = r.getAttributeValue(null, "id");
if (id == null || id.isBlank()) {
    throw new XMLStreamException("Missing/blank book id",
            r.getLocation());
}
```

This is an integration snippet, not a standalone program. In production, the application must decide its policy for **whitespace-only IDs**; `isBlank()` works on Java 17.

### 4.3. Attributes Are Strings, Not Automatically Booleans or Numbers

`XMLStreamReader.getAttributeValue(...)` returns a `String`. XML:

```xml
<book available="true" pages="12"/>
```

`available` and `pages` are not automatically converted by StAX to Java `boolean`/`int`. For booleans in a strictly defined `true`/`false` format:

```java
String raw = r.getAttributeValue(null, "available");
if (!"true".equals(raw) && !"false".equals(raw)) {
    throw new XMLStreamException("Invalid boolean attribute",
            r.getLocation());
}
boolean available = Boolean.parseBoolean(raw);
```

`Boolean.parseBoolean("maybe")` **returns `false`** without throwing, so never call it directly if invalid input must be caught.

For integers:

```java
String pagesText = r.getAttributeValue(null, "pages");
if (pagesText == null) {
    throw new XMLStreamException("Missing pages",
            r.getLocation());
}
int pages;
try {
    pages = Integer.parseInt(pagesText);
} catch (NumberFormatException ex) {
    throw new XMLStreamException("Invalid pages", r.getLocation(), ex);
}
if (pages < 0) {
    throw new XMLStreamException("Negative pages", r.getLocation());
}
```

`Integer.parseInt` can throw `NumberFormatException` on empty input, invalid characters, or integer overflow. `getLocation()` helps report the relevant XML position.

## 5. Element Namespace vs. Attribute Namespace

With:

```xml
<book xmlns="urn:books" xmlns:m="urn:meta"
      id="b1" m:lang="vi" />
```

- Element `book` belongs to `urn:books` via the **default namespace**.
- Unprefixed attribute `id` **does not automatically belong to the default namespace**; it is an unqualified attribute.
- Attribute `m:lang` belongs to namespace URI `urn:meta`.
- `xmlns="urn:books"` and `xmlns:m="urn:meta"` are namespace declarations, **not** ordinary attributes.
- The URI, not the prefix string `m`, defines namespace identity. Another XML file could use prefix `meta` for the same URI.

In the cursor API:

```java
String lang = r.getAttributeValue("urn:meta", "lang");
String id = r.getAttributeValue(null, "id");
```

Per the Javadoc, when `namespaceURI == null`, `getAttributeValue` **does not check namespaces**. Therefore `getAttributeValue(null, "lang")` could inadvertently pick a `lang` in the wrong namespace if the document has attributes sharing the same local name. When a namespace applies, **always pass the exact namespace URI**.

In our fixed example, `id` appears once without a prefix, so looking it up with `null` is unambiguous. For untrusted XML with multiple namespaces, verify the exact `QName`/namespace URI rather than relying on local name alone.

### 5.1. `QName` Is the Qualified Name

`javax.xml.namespace.QName` stores:

- Namespace URI
- Local part
- Prefix (optional; prefix does not participate in equality the way namespace URI + local part do)

With the Event API:

```java
StartElement start = event.asStartElement();
Attribute lang = start.getAttributeByName(
        new QName("urn:meta", "lang"));
String value = lang == null ? null : lang.getValue();
```

This snippet requires imports for `QName`, `StartElement`, and `Attribute`. `getAttributeByName` returns `null` if the attribute is absent. Avoid manually splitting `"m:lang"` to match against a fixed prefix.

### 5.2. Reading Namespace Declarations Without `getAttributeCount`

The cursor provides:

```java
if (r.isStartElement()) {
    for (int i = 0; i < r.getNamespaceCount(); i++) {
        String prefix = r.getNamespacePrefix(i);
        String uri = r.getNamespaceURI(i);
        // Namespace declarations on the current START_ELEMENT.
    }
}
```

Note that `getNamespaceCount` on an element reports only declarations **on that element/event**, not all namespaces inherited from ancestors. `getNamespaceContext()` or `getNamespaceURI(prefix)` is appropriate when querying active mappings from parent scopes.

## 6. Reading Text with `XMLStreamReader`

Text content in StAX is not a fixed field on `START_ELEMENT`. To read event by event directly, inspect the text-related event types:

```java
int event = r.next();
if (event == XMLStreamConstants.CHARACTERS
        || event == XMLStreamConstants.CDATA
        || event == XMLStreamConstants.SPACE) {
    String chunk = r.getText();
}
```

The API defines these event types:

| Event | Meaning |
| --- | --- |
| `CHARACTERS` | Character data. |
| `CDATA` | CDATA section when reported separately by the parser, though some implementations report it as characters. |
| `SPACE` | Whitespace classified separately by the parser, typically from DTD-aware processing. |
| `ENTITY_REFERENCE` | Entity reference reported separately when not replaced with character data; requires an explicit policy. |
| `COMMENT` | Comment; not automatically part of an element's text value. |
| `PROCESSING_INSTRUCTION` | Processing instruction; not ordinary text content. |
| `START_ELEMENT` / `END_ELEMENT` | Tag boundaries used to delimit text collection scope. |

When `XMLInputFactory.IS_COALESCING` is `true`, the parser is requested to **merge contiguous character data and CDATA** into appropriate text events. When `false`, chunks may remain separate. **Never write code that depends on chunk count**: an XML parser can still split text along buffer or input boundaries.

### 6.1. Escaped Entities and CDATA

XML:

```xml
<title>Java &amp; XML <![CDATA[streaming]]></title>
```

At the text level, the result is:

```text
Java & XML streaming
```

`&amp;` is converted by the parser to `&`. CDATA preserves literal characters in the source up to `]]>`, yet when reading **text content**, those characters are still text data. `getElementText` returns the combined text, not the lexical string `<![CDATA[...]]>`.

**Do not equate text content with verbatim XML source.** If you need a round-trip preserving CDATA boundaries, source whitespace, attribute order, comments, or quote styles, concatenating `getText()` is **not enough**. Choose a solution matching your XML serialization/canonicalization needs rather than assuming StAX text extraction retains all original input bytes.

### 6.2. Is Whitespace Data?

Example:

```xml
<note>  Xin chào  </note>
```

The text value has **two leading/trailing spaces**, which may be meaningful business data. `getElementText()` typically returns text **preserving whitespace**. Do not automatically call `trim()`/`strip()` when exact preservation is required.

Conversely, indentation between child elements such as:

```xml
<catalog>
    <book/>
</catalog>
```

also produces whitespace-only `CHARACTERS` events. When traversing an element tree only, you can skip whitespace-only chunks via `r.isWhiteSpace()` or `nextTag()`, **but only when the XML schema genuinely specifies element-only content**.

**Classic mistake:** skipping every text chunk where `isWhiteSpace() == true` and applying that logic to `<note>  </note>`, silently dropping data consisting of two spaces.

## 7. `getElementText()`: Convenient, but Only for Text-Only Elements

Quick way to read content of an element with no child elements:

```java
if (r.isStartElement() && r.getLocalName().equals("title")) {
    String text = r.getElementText();
}
```

**Precondition:** the cursor is at `START_ELEMENT`.

**Postcondition:** the cursor is positioned at the matching `END_ELEMENT` after the method completes successfully.

`getElementText()` reads character events, CDATA, SPACE, and resolved entity references, skipping comments and processing instructions per contract. It returns the **coalesced content**, regardless of `IS_COALESCING`. On an empty element `<empty/>`, it returns **`""`**.

**Do not use on mixed content** containing child tags:

```xml
<description>Văn bản <em>có thẻ</em> lồng nhau.</description>
```

Calling `getElementText()` at `<description>` throws `XMLStreamException` upon encountering `<em>`, because this is **no longer a text-only element**. The main example verifies this behavior.

### 7.1. Avoid Skipping Tags After `getElementText`

If you are at `START_ELEMENT title` and call `r.getElementText()`, the cursor has already moved to **`END_ELEMENT title`**. A normal `while (r.hasNext()) { int type = r.next(); ... }` loop continues right after the closing tag without needing an extra `next()` call inside the `title` branch.

Conversely, calling `next()` immediately after `getElementText` just to "skip the closing tag" can make you **skip the next event**.

### 7.2. When Should You Avoid `getElementText`?

- Elements containing child elements (mixed content).
- Documents with huge text requiring streaming **without allocating one giant `String`**.
- When comments, CDATA boundaries, or inner markup must be preserved.
- When processing chunk by chunk with early size-limit checks.
- When distinguishing parent direct text from descendant text.

## 8. Reading Mixed Content by Counting Depth

If XML contains both text and child tags:

```xml
<description>Văn bản <em>có thẻ</em> lồng nhau.</description>
```

and the application needs **only the text of the entire subtree**, one approach is traversing events with `depth`:

```java
// Illustrative method; requires XMLStreamReader positioned at START_ELEMENT.
// Strips markup while preserving subtree text order.
static String mixedText(XMLStreamReader r) throws XMLStreamException {
    int depth = 1;
    StringBuilder result = new StringBuilder();
    while (r.hasNext()) {
        int event = r.next();
        if (event == XMLStreamConstants.START_ELEMENT) {
            depth++;
        } else if (event == XMLStreamConstants.END_ELEMENT) {
            if (--depth == 0) return result.toString();
        } else if (event == XMLStreamConstants.CHARACTERS
                || event == XMLStreamConstants.CDATA
                || event == XMLStreamConstants.SPACE) {
            result.append(r.getText());
        } else if (event == XMLStreamConstants.ENTITY_REFERENCE) {
            throw new XMLStreamException(
                    "Unexpected entity reference in restricted parser");
        }
    }
    throw new XMLStreamException("Missing closing element");
}
```

Returns:

```text
Văn bản có thẻ lồng nhau.
```

How `depth` works:

1. Starts at `START_ELEMENT description` so `depth = 1`.
2. Seeing `START_ELEMENT em` increments it to 2.
3. Seeing `END_ELEMENT em` decrements it to 1; **`description` has not ended yet**.
4. Seeing `END_ELEMENT description` drops it to 0 and returns the text.
5. `CHARACTERS` chunks stay in order of appearance.

**This extracts text of the entire subtree**, not solely the direct text of `description`. To keep only direct text, append only when `depth == 1`; the result would then be `"Văn bản  lồng nhau."` (potentially having two adjacent spaces because child text was omitted). To preserve `<em>` markup, build structured output or use an XML writer rather than a plain `StringBuilder`.

### 8.1. Guarding Against Overly Deep or Oversized Documents

For XML from untrusted sources, bound depth and accumulated text:

```java
if (depth > 64) {
    throw new XMLStreamException("XML nesting too deep");
}
if (result.length() > 1_000_000) {
    throw new XMLStreamException("Text too large");
}
```

The limits above are **example policies**, not universal JDBC/StAX limits. In production, check size **before appending** so a huge single chunk does not overshoot the cap, and consider streaming output to a downstream consumer instead of retaining a huge `StringBuilder`.

## 9. Complete Example: Cursor and Event APIs on the Same XML

The following program uses an XML document containing namespaces, attributes, escaped `&amp;`, CDATA, mixed content, and emoji. It demonstrates **two ways of reading** the same data with two independent readers. Finally, it intentionally calls `getElementText()` on an element containing a nested tag to verify `XMLStreamException`.

**File:** `StaxAttributeTextDemo.java`

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.events.Attribute;
import javax.xml.stream.events.StartElement;
import javax.xml.stream.events.XMLEvent;

public final class StaxAttributeTextDemo {
    private static final String XML = """
            <?xml version="1.0" encoding="UTF-8"?>
            <catalog xmlns="urn:books" xmlns:m="urn:meta" version="1">
              <book id="b1" m:lang="vi" available="true">
                <title>Java &amp; XML <![CDATA[streaming]]></title>
                <description>Văn bản <em>có thẻ</em> lồng nhau.</description>
                <note>Chào 😀</note>
              </book>
            </catalog>
            """;

    private static XMLInputFactory factory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        f.setProperty(XMLInputFactory.IS_COALESCING, false);
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        return f;
    }

    private static String mixedText(XMLStreamReader r) throws XMLStreamException {
        int depth = 1;
        StringBuilder result = new StringBuilder();
        while (r.hasNext()) {
            int event = r.next();
            if (event == XMLStreamConstants.START_ELEMENT) {
                depth++;
            } else if (event == XMLStreamConstants.END_ELEMENT) {
                if (--depth == 0) return result.toString();
            } else if (event == XMLStreamConstants.CHARACTERS
                    || event == XMLStreamConstants.CDATA
                    || event == XMLStreamConstants.SPACE) {
                result.append(r.getText());
            } else if (event == XMLStreamConstants.ENTITY_REFERENCE) {
                throw new XMLStreamException(
                        "Entity references not supported in this demo");
            }
        }
        throw new XMLStreamException("Missing closing element");
    }

    private static String mixedText(XMLEventReader r) throws XMLStreamException {
        int depth = 1;
        StringBuilder result = new StringBuilder();
        while (r.hasNext()) {
            XMLEvent event = r.nextEvent();
            if (event.isStartElement()) {
                depth++;
            } else if (event.isEndElement()) {
                if (--depth == 0) return result.toString();
            } else if (event.isCharacters()) {
                result.append(event.asCharacters().getData());
            } else if (event.isEntityReference()) {
                throw new XMLStreamException(
                        "Entity references not supported in this demo");
            }
        }
        throw new XMLStreamException("Missing closing element");
    }

    private static void cursorExample(XMLInputFactory factory) throws Exception {
        XMLStreamReader reader =
                factory.createXMLStreamReader(new StringReader(XML));
        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event != XMLStreamConstants.START_ELEMENT) continue;
                String name = reader.getLocalName();
                if (name.equals("book")) {
                    System.out.println("cursor.book.id="
                            + reader.getAttributeValue(null, "id"));
                    System.out.println("cursor.book.lang="
                            + reader.getAttributeValue("urn:meta", "lang"));
                    System.out.println("cursor.book.available="
                            + reader.getAttributeValue(null, "available"));
                    System.out.println("cursor.attributeCount="
                            + reader.getAttributeCount());
                    System.out.println("cursor.book.namespace="
                            + reader.getNamespaceURI());
                } else if (name.equals("title")) {
                    System.out.println("cursor.title=" + reader.getElementText());
                } else if (name.equals("description")) {
                    System.out.println("cursor.description=" + mixedText(reader));
                } else if (name.equals("note")) {
                    System.out.println("cursor.note=" + reader.getElementText());
                }
            }
        } finally {
            reader.close();
        }
    }

    private static void eventsExample(XMLInputFactory factory) throws Exception {
        XMLEventReader reader =
                factory.createXMLEventReader(new StringReader(XML));
        try {
            while (reader.hasNext()) {
                XMLEvent event = reader.nextEvent();
                if (!event.isStartElement()) continue;
                StartElement start = event.asStartElement();
                String name = start.getName().getLocalPart();
                if (name.equals("book")) {
                    Attribute id = start.getAttributeByName(new QName("id"));
                    Attribute lang = start.getAttributeByName(
                            new QName("urn:meta", "lang"));
                    System.out.println("event.book.id="
                            + (id == null ? "missing" : id.getValue()));
                    System.out.println("event.book.lang="
                            + (lang == null ? "missing" : lang.getValue()));
                } else if (name.equals("title")) {
                    System.out.println("event.title=" + reader.getElementText());
                } else if (name.equals("description")) {
                    System.out.println("event.description=" + mixedText(reader));
                } else if (name.equals("note")) {
                    System.out.println("event.note=" + reader.getElementText());
                }
            }
        } finally {
            reader.close();
        }
    }

    private static void negativeExample(XMLInputFactory factory) throws Exception {
        XMLStreamReader reader = factory.createXMLStreamReader(
                new StringReader("<p>hello <b>world</b></p>"));
        try {
            while (reader.hasNext()) {
                int event = reader.next();
                if (event == XMLStreamConstants.START_ELEMENT) {
                    try {
                        reader.getElementText();
                        throw new AssertionError(
                                "Expected getElementText to reject nested element");
                    } catch (XMLStreamException expected) {
                        System.out.println("nested.getElementText=REJECTED");
                    }
                    break;
                }
            }
        } finally {
            reader.close();
        }
    }

    public static void main(String[] args) throws Exception {
        XMLInputFactory f = factory();
        cursorExample(f);
        eventsExample(f);
        negativeExample(f);
    }
}
```

### 9.1. Compile and Run

Create a UTF-8 file without BOM named exactly `StaxAttributeTextDemo.java`, then:

```bash
javac --release 17 -encoding UTF-8 StaxAttributeTextDemo.java
java StaxAttributeTextDemo
```

Only JDK 17+ is required; the code uses **text blocks** and `StringReader`, requiring no external XML library or database.

### 9.2. Exact Verified Stdout on JDK 24

```text
cursor.book.id=b1
cursor.book.lang=vi
cursor.book.available=true
cursor.attributeCount=3
cursor.book.namespace=urn:books
cursor.title=Java & XML streaming
cursor.description=Văn bản có thẻ lồng nhau.
cursor.note=Chào 😀
event.book.id=b1
event.book.lang=vi
event.title=Java & XML streaming
event.description=Văn bản có thẻ lồng nhau.
event.note=Chào 😀
nested.getElementText=REJECTED
```

**14 stdout lines.** This file compiled with `--release 17` and ran on JDK 24; namespace settings, attributes, and text data are all verified.

### 9.3. Explaining Key Points

**`cursor.book.id=b1`:** `getAttributeValue(null, "id")` looks up the attribute unambiguously in this fixture. If the XML source has multiple namespaces and colliding local names, pass the explicit URI to avoid picking the wrong attribute.

**`cursor.book.lang=vi`:** `getAttributeValue("urn:meta", "lang")` uses the namespace URI, **not** `"m:lang"` as the local name. Prefixed attributes are accessed by URI + local part.

**`cursor.attributeCount=3`:** counts only `id`, `m:lang`, and `available`; namespace declarations `xmlns`/`xmlns:m` are not among the three ordinary attributes.

**`cursor.book.namespace=urn:books`:** the default namespace applies to element `book`; it does not automatically apply to unprefixed attribute `id`.

**`cursor.title=Java & XML streaming`:** `&amp;` is unescaped to `&`, and CDATA is read as text. `getElementText()` automatically combines text chunks of a text-only element.

**`cursor.description=Văn bản có thẻ lồng nhau.`:** `mixedText` uses depth to gather text across descendants; never try calling `getElementText` on an element containing nested tags.

**`cursor.note=Chào 😀`:** Java `String` supports Unicode, including emoji. With `StringReader`, no byte-encoding conversion occurs during reading; the snippet still includes the XML declaration for clear formatting.

**`event.*`:** The Event API uses `StartElement.getAttributeByName(QName)` and `XMLEventReader.getElementText()`/`Characters.getData()` analogously. The illustrative code matches only local parts on this **fixed fixture**; production code should verify both namespace URI/`QName` for untrusted input.

**`nested.getElementText=REJECTED`:** text-only reading is rejected upon seeing `START_ELEMENT b`. This is **misuse of a text-only API on mixed content**, not malformed input — `<p>hello <b>world</b></p>` is valid XML.

### 9.4. Example Limitations

- `mixedText` builds a `StringBuilder` for the entire subtree, so it is unsuitable for unbounded text; add size limits or stream output if needed.
- The code handles a fixture XML of known structure; for formats with multiple namespaces or same-named elements, validate qualified names and the exact schema.
- Security settings rely on the JDK StAX implementation supporting the configured properties. Other providers must be verified; never silently ignore a rejected security property.
- Execution time and heap were not measured; the example verifies only API behavior and output.
- Reading text differs from preserving original markup/serialization.

## 10. `XMLEventReader`: Attributes via `StartElement` and Text via `Characters`

The Event API does not have a "cursor standing on a `START_ELEMENT`" like `XMLStreamReader`. `XMLEventReader.nextEvent()` returns an `XMLEvent`, which you cast to its subtype after checking the type:

```java
XMLEvent event = events.nextEvent();
if (event.isStartElement()) {
    StartElement start = event.asStartElement();
    QName name = start.getName();
    Attribute id = start.getAttributeByName(new QName("id"));
}
if (event.isCharacters()) {
    String chunk = event.asCharacters().getData();
}
```

Key APIs:

| Interface/Method | Purpose |
| --- | --- |
| `XMLEvent.isStartElement()` | Checks whether the event is a start element. |
| `XMLEvent.asStartElement()` | Extracts `StartElement` from an event of matching type. |
| `StartElement.getName()` | `QName` of the element. |
| `StartElement.getAttributes()` | `Iterator<Attribute>` of ordinary attributes. |
| `StartElement.getAttributeByName(QName)` | Finds an attribute by `QName`. |
| `StartElement.getNamespaces()` | Namespace declarations appearing on the element. |
| `XMLEvent.isCharacters()` | Checks for a character event. |
| `XMLEvent.asCharacters().getData()` | Retrieves text data. |
| `Characters.isCData()` / `isWhiteSpace()` | Distinguishes CDATA/whitespace when reported by the parser. |
| `XMLEventReader.peek()` | Inspects the next event without consuming it. |
| `XMLEventReader.getElementText()` | Reads text-only content after `StartElement` has been pulled from the reader, skipping needed events. |
| `XMLEventReader.nextTag()` | Advances to a start/end tag when content permits. |

### 10.1. Do Not Rely on Attribute `Iterator` Order

`StartElement.getAttributes()` returns an iterator over all ordinary attributes, **but attribute order is not guaranteed to be meaningful**. When you need a specific attribute, use `getAttributeByName`.

```java
Iterator<Attribute> attrs = start.getAttributes();
while (attrs.hasNext()) {
    Attribute attr = attrs.next();
    QName qname = attr.getName();
    String value = attr.getValue();
    // Record QName + value, do not rely on fixed index.
}
```

This snippet requires imports for `java.util.Iterator`, `Attribute`, and `QName`. Use the iterator only when traversing all attributes, not for looking up individual known fields.

### 10.2. Event-Based `getElementText` Also Has Preconditions

With `XMLEventReader`, call `getElementText()` **immediately after pulling the appropriate `StartElement`** from `nextEvent()`; the method consumes content through the matching end tag. If child elements appear, it throws `XMLStreamException`.

Do not call `events.nextEvent()` first to "step into the text" before calling `events.getElementText()`; that violates the precondition and skips events.

## 11. Edge Cases: Empty Text, Whitespace, Buffers, and `nextTag`

StAX exhibits behaviors that are easy to misinterpret:

- `<empty/>` emits **separate `START_ELEMENT` and `END_ELEMENT`** events, without necessarily emitting an empty text chunk.
- `getElementText()` on `<empty/>` returns `""`.
- `getAttributeValue(..., "missing")` returns `null`.
- `nextTag()` skips whitespace, comments, and processing instructions to reach a `START`/`END` tag; it **must not** be used when significant non-whitespace text is present.
- `getTextCharacters()` may return an array containing characters outside the current event, requiring offset and length.
- `XMLStreamReader.close()` does not guarantee closing the supplied `Reader`/`InputStream`, so manage the input source separately.

The second example verifies all of these points.

### 11.1. File `StaxEdgeCases.java`

```java
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class StaxEdgeCases {
    static XMLInputFactory factory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        return f;
    }

    static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    static final class TrackReader extends StringReader {
        boolean closed;
        TrackReader(String source) { super(source); }
        @Override public void close() { closed = true; super.close(); }
    }

    public static void main(String[] args) throws Exception {
        XMLInputFactory f = factory();
        TrackReader stream = new TrackReader(
                "<root xmlns='urn:root' id='7'>\n  <!-- a -->\n  <empty/>\n"
                + "  <text>  A&amp;B 😀  </text>\n</root>");
        XMLStreamReader r = f.createXMLStreamReader(stream);
        try {
            check("startAtDocument",
                    r.getEventType() == XMLStreamConstants.START_DOCUMENT);
            check("rootTag",
                    r.nextTag() == XMLStreamConstants.START_ELEMENT
                    && r.getLocalName().equals("root"));
            check("missingAttribute",
                    r.getAttributeValue(null, "missing") == null);
            check("idValue",
                    "7".equals(r.getAttributeValue(null, "id")));
            check("skipsWhitespaceAndComment",
                    r.nextTag() == XMLStreamConstants.START_ELEMENT
                    && r.getLocalName().equals("empty"));
            check("emptyElementText", r.getElementText().isEmpty());
            check("nextTagToText",
                    r.nextTag() == XMLStreamConstants.START_ELEMENT
                    && r.getLocalName().equals("text"));

            StringBuilder text = new StringBuilder();
            while (r.hasNext()) {
                int event = r.next();
                if (event == XMLStreamConstants.CHARACTERS
                        || event == XMLStreamConstants.CDATA
                        || event == XMLStreamConstants.SPACE) {
                    char[] chars = r.getTextCharacters();
                    int start = r.getTextStart();
                    int length = r.getTextLength();
                    String slice = new String(chars, start, length);
                    if (!slice.equals(r.getText()))
                        throw new AssertionError("buffer mismatch");
                    text.append(slice);
                } else if (event == XMLStreamConstants.END_ELEMENT
                        && r.getLocalName().equals("text")) {
                    break;
                }
            }
            check("textExact", "  A&B 😀  ".equals(text.toString()));
        } finally {
            r.close();
        }
        check("closeDoesNotCloseReader", !stream.closed);
        stream.close();
        check("manualReaderClose", stream.closed);

        XMLStreamReader mixed = f.createXMLStreamReader(
                new StringReader("<root>text<child/></root>"));
        try {
            mixed.nextTag();
            try {
                mixed.nextTag();
                throw new AssertionError("Expected nextTag to reject text");
            } catch (XMLStreamException expected) {
                System.out.println("nextTagRejectsText=PASS");
            }
        } finally {
            mixed.close();
        }
    }
}
```

### 11.2. Compile and Run

```bash
javac --release 17 -encoding UTF-8 StaxEdgeCases.java
java StaxEdgeCases
```

**Exact stdout from JDK 24:**

```text
startAtDocument=PASS
rootTag=PASS
missingAttribute=PASS
idValue=PASS
skipsWhitespaceAndComment=PASS
emptyElementText=PASS
nextTagToText=PASS
textExact=PASS
closeDoesNotCloseReader=PASS
manualReaderClose=PASS
nextTagRejectsText=PASS
```

**11/11 checks PASS.** The example proves `getTextCharacters` requires offset/length and `getText` matches the slice exactly. Additionally, in the tested JDK implementation, `XMLStreamReader.close()` does not close the source `Reader`. Per contract, applications should manage the source independently.

### 11.3. `getTextCharacters`: Transient Buffer

`XMLStreamReader.getTextCharacters()` may return a **temporary `char[]`** owned by the parser. To read the current chunk properly, use:

```java
char[] buffer = r.getTextCharacters();
int offset = r.getTextStart();
int count = r.getTextLength();
String data = new String(buffer, offset, count);
```

**Do not** use `new String(buffer)` because the array may contain characters outside the current event. **Do not mutate the buffer** as the Javadoc states it must be treated as read-only. **Do not retain a reference to the array after calling `r.next()`**, since the parser may reuse its memory.

For large inputs, the overload `getTextCharacters(int sourceStart, char[] target, int targetStart, int length)` copies a slice into an application-owned buffer. Still, that covers only the **current event's text**, not all events in an element; you must loop over events for the complete content.

### 11.4. `nextTag` Is Only for Element-Only Content

A document containing:

```xml
<root>
  <!-- comment -->
  <child/>
</root>
```

allows `nextTag()` to skip indentation and comments, advancing to `START_ELEMENT child`.

However:

```xml
<root>text<child/></root>
```

contains non-whitespace text `"text"`, so `nextTag()` **must not be used** to skip over that data; per the API, it throws `XMLStreamException`. If you explicitly intend to ignore text, use `next()` and handle/account for text intentionally rather than misusing `nextTag()` against its contract.

## 12. XML Security: Configuring StAX Against XXE/DTD

XML from HTTP uploads, message queues, databases, or other services may contain **`DOCTYPE`**, external entity references, expansion bombs, or oversized payloads. Without protection, the parser can access unintended files or network targets (XXE/SSRF) or consume excessive CPU/RAM.

A StAX configuration based on current APIs:

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
```

These settings are used in both runnable programs.

| Setting | Effect |
| --- | --- |
| `IS_NAMESPACE_AWARE=true` | Enables parser awareness of namespace URIs and qualified names. |
| `SUPPORT_DTD=false` | Requests the StAX processor not to support DTDs; reduces attack surface. |
| `IS_SUPPORTING_EXTERNAL_ENTITIES=false` | Disables resolving external parsed entities. |
| `ACCESS_EXTERNAL_DTD=""` | Disallows external protocols for accessing DTD/entities via JAXP property (where supported by implementation). |
| `IS_COALESCING=false/true` | Controls how the parser merges text chunks; **not** a security property. |

**Unlike DOM/SAX:** StAX does not support `XMLConstants.FEATURE_SECURE_PROCESSING` in the same way DOM/SAX factories do. Never call `factory.setProperty(XMLConstants.FEATURE_SECURE_PROCESSING, true)` and treat it as a complete StAX security policy. The Oracle JAXP Security Guide specifies protecting StAX via DTD properties, external-access restrictions, and appropriate processing limits.

### 12.1. Fail Closed When a Security Property Is Unsupported

`XMLInputFactory.setProperty` can throw `IllegalArgumentException` if a property is unsupported by the implementation. Never catch and **ignore** DTD/external-entity settings, leaving the parser insecure. If the application uses a provider outside the JDK, verify property support and effective enforcement via security tests.

Beyond the flags above, for untrusted XML you should also:

- Limit input bytes, element counts, attributes, text length, nesting depth, and processing time.
- Use JDK XML processing limits or verified runtime-appropriate configuration.
- Control external URI resolvers/catalogs if business rules legitimately require certain allowlisted resources.
- Never treat the XML parser as a business schema validator; if XSD validation is needed, configure a hardened `SchemaFactory`/validator separately.
- Never assume external entities are blocked just because `IS_COALESCING` or `IS_NAMESPACE_AWARE` is set.
- Distinguish errors from malformed XML vs. errors from security policies rejecting `DOCTYPE`.
- Test realistically with XML containing `DOCTYPE`, external references, and nested entities **in a sandbox**, avoiding unintended file or network access.

### 12.2. Text Content Is Not a Code Execution Context

When reading text:

```xml
<note>&lt;script&gt;hello&lt;/script&gt;</note>
```

StAX returns the text `<script>hello</script>`; the parser **does not execute JavaScript**. However, if the application renders that text into HTML without context-appropriate escaping, it can introduce XSS. Thus, **XML decoding does not replace output encoding** for HTML/SQL/URLs/logs. For SQL, use prepared statements; for HTML, escape for the HTML context.

## 13. Reading Input Streams and Managing Resources

A StAX reader has a `close()` method, yet that **must not be assumed to close the underlying file/`InputStream`/`Reader`**. When you open the input source, manage its lifecycle yourself.

Example structure for processing a UTF-8 XML file in an application:

```java
// Code snippet; imports java.nio.file.*, java.io.*,
// javax.xml.stream.*; factory is already securely configured.
try (InputStream input = Files.newInputStream(path)) {
    XMLStreamReader r = factory.createXMLStreamReader(input);
    try {
        while (r.hasNext()) {
            int event = r.next();
            // Read attributes / text on START_ELEMENT or CHARACTERS.
        }
    } finally {
        r.close();
    }
}
```

The `InputStream` in try-with-resources closes **outside** `r.close()`. For a byte source, the parser can infer encoding from BOM/XML declaration per XML rules; if forcing an encoding onto an external `Reader`, ensure it matches the actual content.

### 13.1. `Reader` vs. `InputStream`

- `createXMLStreamReader(Reader)`: the application supplies **already-decoded characters**, suitable when the encoding is known at the read boundary and strict control over malformed byte sequences is desired.
- `createXMLStreamReader(InputStream)`: the parser receives **bytes** and can use BOM/XML declaration to resolve encoding per XML rules.
- In `StringReader` tests, you cannot draw conclusions about malformed UTF-8/UTF-16 files because the data is already a Java `String`.
- Files containing invalid UTF-8 should be tested separately with `InputStream` and a strict decoder if required; never assume every parser replaces invalid characters under the same policy.

### 13.2. `XMLStreamException` Carries Error Location

`XMLStreamException` may provide `getLocation()`. When present, you can extract line and column, though they are relative only to the source reported by the parser. Do not assume location is always populated or corresponds to raw network byte offsets.

```java
try {
    // Read XML via StAX.
} catch (XMLStreamException ex) {
    var location = ex.getLocation();
    int line = location == null ? -1 : location.getLineNumber();
    int column = location == null ? -1 : location.getColumnNumber();
    // Log type, line, column, and a safe correlation ID.
    // Avoid logging raw XML containing PII or secrets.
    throw ex;
}
```

This snippet belongs inside a method declaring `throws XMLStreamException`, not a standalone program. `var` is available in Java 17.

### 13.3. Never Call `next` After Closing the Reader

`XMLStreamReader.close()` releases parser-associated resources; never call `next()` or `getText()` after closing. Conversely, if you own the file handle, wrap it in try-with-resources so the source does not leak even if the parser throws.

## 14. Performance and Large Text Data

StAX fits reading large XML well, yet does not guarantee tiny memory automatically if code buffers all text into a `StringBuilder` or calls `getElementText()` on an element holding hundreds of MB of text.

### 14.1. Choosing the Right Reading Approach

| Case | Reading Method | Why |
| --- | --- | --- |
| Short attribute | `getAttributeValue(...)`. | Direct lookup at `START_ELEMENT`. |
| Short text-only element | `getElementText()`. | Convenient; coalesces chunks automatically. |
| Mixed-content element | Loop with `next()` and depth. | Must handle nested `START`/`END` tags. |
| Long text, streaming desired | Loop `CHARACTERS`/`CDATA` events and process chunks immediately. | Avoids building a full `String`. |
| Element tags only | `nextTag()` when content is element-only. | Skips valid whitespace/comments. |
| All attributes needed | `getAttributeCount()` + loop or `StartElement.getAttributes()`. | Independent of order. |
| Namespace-aware matching | `getNamespaceURI()` + `getLocalName()` or `QName`. | Prefixes can vary. |
| Preserving XML markup | Build structured representation / serialize via XML writer. | Text-only extraction discards markup. |

### 14.2. Cost of `getElementText` and `StringBuilder`

`getElementText()` returns a `String`, requiring enough memory for the entire content. If an element has millions of characters, allocating a `String` can cause memory pressure despite streaming parsing. For an export or indexing job, process each text event, write to a downstream writer/consumer, and drop the old buffer.

Do not measure performance using `System.currentTimeMillis` on a single run over tiny input. Benchmark with realistic XML sizes, namespaces, text lengths, CDATA, encodings, and providers; measure throughput/heap/GC rather than a single latency number.

### 14.3. Event Boundaries Are Not Business Record Boundaries

StAX can split an element's text into multiple chunks. Do not treat a `CHARACTERS` event as a "complete record," nor a CDATA event as a separate invocation boundary. Business records are normally delimited by **`START_ELEMENT` and `END_ELEMENT`** of the target element, accumulating inner fields inside.

## 15. Common Errors and Fixes

| Error | Cause | Fix |
| --- | --- | --- |
| `getAttributeValue` at `CHARACTERS` | Method valid only on start element. | Check `START_ELEMENT`. |
| `getAttributeCount() == 0` despite `xmlns` | Namespace declarations differ from ordinary attributes. | Use `getNamespaceCount`. |
| Picking attribute at index 0 | XML attribute order is unreliable. | Look up by `QName`/URI+local. |
| Searching `"m:lang"` as local name | Namespace prefix is not part of local part. | Use `"urn:meta", "lang"`. |
| Applying default namespace to `id` | Unprefixed attributes do not inherit default namespace. | Distinguish element and attribute `QName`s. |
| Assuming `getAttributeValue(null, "lang")` is always safe | `null` skips namespace matching. | Pass explicit URI for namespaced attributes. |
| Confusing missing attribute with empty | Absent returns `null`; empty attribute returns `""`. | Check separately. |
| Parsing booleans with `Boolean.parseBoolean("maybe")` | Returns `false` instead of throwing. | Validate `true`/`false` first. |
| Parsing `int` without error handling | Can throw `NumberFormatException`. | Catch and report XML location. |
| Reading one `getText()` chunk as complete | Parser may split text across events. | Loop until matching `END_ELEMENT`. |
| Calling `getElementText()` on mixed content | Nested `START_ELEMENT` causes `XMLStreamException`. | Use a depth-aware event loop. |
| Calling `next` after `getElementText` to skip `END` | Cursor is already at matching `END_ELEMENT`. | Continue normal event loop. |
| Using `nextTag` to skip text | `nextTag` rejects significant text. | Use `next` and handle text. |
| Treating entire `getTextCharacters()` array as content | Array has offset/length and may be reused. | Use `getTextStart`/`getTextLength`. |
| Retaining `char[]` after `next` | Buffer is transient. | Copy before advancing. |
| Always calling `trim`/`strip` on text | Can lose meaningful whitespace. | Follow schema/business policy. |
| Counting `CHARACTERS` events to infer word count | Chunk boundaries are parser-dependent. | Assemble per scope or stream to consumer. |
| Treating CDATA as markup | CDATA yields text content. | Do not assume automatic lexical CDATA recovery. |
| Assuming `IS_COALESCING=true` saves memory | Can create huge text strings. | Cap sizes / process as stream. |
| Disabling only external entities while allowing arbitrary DTDs | Leaves entity-expansion/DTD risks. | Disable DTD, external access, and set limits. |
| Using DOM `FEATURE_SECURE_PROCESSING` on StAX | StAX factory lacks the same FSP mechanism. | Use proper StAX/JAXP properties. |
| Silently ignoring unsupported security property | Parser may run insecurely. | Fail closed and test provider. |
| Assuming closing `XMLStreamReader` closes `InputStream` | Source lifecycle is independent. | Close both. |
| Catching only `IOException` while parsing | StAX normally throws `XMLStreamException`. | Catch `XMLStreamException` and inspect location. |
| Matching `localName` only on untrusted XML | May misread elements from another namespace. | Compare namespace URI + local. |
| Thinking parser retains original XML bytes | Text extraction discards lexical details. | Use XML serialization/canonicalization as required. |

## 16. Pre-Production StAX Checklist

- [ ] Using an appropriate `XMLInputFactory` with security configured **before** creating the reader?
- [ ] `SUPPORT_DTD=false` and external entity access locked down when DTD is not needed?
- [ ] Tested against the actual runtime provider without ignoring unsupported security properties?
- [ ] Enforced product-appropriate limits on input bytes/text/depth/attributes?
- [ ] Distinguished cursor `XMLStreamReader` vs. event `XMLEventReader`?
- [ ] Reading attributes only at `START_ELEMENT` and looking them up by `QName`?
- [ ] Not confusing namespace declarations with ordinary attributes?
- [ ] Checked missing attributes (`null`) separately from empty attributes (`""`)?
- [ ] Validated boolean/number/enum attributes instead of accepting arbitrary input?
- [ ] Using namespace URIs rather than hardcoded prefixes when matching elements/attributes?
- [ ] Calling `getElementText` only when the element has no child elements?
- [ ] Using depth-aware processing for mixed content and clarifying whether markup is kept or text-only?
- [ ] Handling `CHARACTERS`/`CDATA`/`SPACE` and whitespace per policy?
- [ ] Not relying on chunk counts/event segmentation or attribute order?
- [ ] Using `getTextCharacters` with proper offset/length and copying before `next`?
- [ ] Closing `XMLStreamReader`/`XMLEventReader` and the underlying `InputStream`/`Reader` separately?
- [ ] Distinguishing `XMLStreamException` for malformed XML from I/O or security failures?
- [ ] Avoiding logging raw XML with PII/secrets while keeping correlation ID and error location?
- [ ] Tested emoji/CDATA/`&amp;`/namespaces/nested content/empty text?
- [ ] Avoiding passing unencoded extracted XML text straight into HTML/SQL?

## 17. Practice Exercises

**Exercise A — Namespaced attributes.** Change prefix `m` to `meta` while keeping URI `urn:meta`, then re-run. Does `lang`'s value change? Why is URI-based matching better than prefix matching?

**Exercise B — Missing/empty.** Add attribute `optional=""` and look up nonexistent `missing`. Explain why `null` and `""` must be distinguished.

**Exercise C — Numeric validation.** Add `pages="12"`, parse as a validated `int`, then test `pages="x"`, `pages="-1"`, and `pages="99999999999999999"`.

**Exercise D — Boolean validation.** Change `available="true"` to `"maybe"`. Compare calling `Boolean.parseBoolean` directly against explicit validation.

**Exercise E — CDATA.** Replace `title` with three consecutive text/CDATA chunks. With `IS_COALESCING=false`, check whether `getElementText` output changes. Do not assert a fixed event count.

**Exercise F — Mixed content.** With `description` containing two child tags, extend `mixedText` to collect only text at depth 1. Compare output against full subtree text.

**Exercise G — Whitespace.** Change `note` to `<note>  </note>` and check `getElementText().length()`. What data is lost if you call `trim`?

**Exercise H — `getTextCharacters`.** Use `getTextStart`/`getTextLength` to reconstruct each chunk and compare with `getText`; after calling `next`, verify why the old buffer must not be retained.

**Exercise I — `nextTag`.** Test `<root> \n <child/></root>` vs. `<root>text<child/></root>`. Why is only the first valid for `nextTag` from root?

**Exercise J — XML security.** In a sandbox, test XML with `DOCTYPE` and external entities using a fail-closed parser configuration. Observe errors without letting the parser touch files or the network.

**Exercise K — Resource lifecycle.** Create a custom `Reader` counting `close()` calls and test `XMLStreamReader.close()` vs. closing the source manually. Re-test on your target provider if not using the JDK's.

**Exercise L — Large data.** Generate a multi-MB XML with thousands of `book` elements, process each `book` to a consumer, and measure heap before/after compared to loading the whole document as a `String`.

## 18. Self-Check Questions

**1.** Are attributes emitted as `CHARACTERS` events? — **No.** Read them on `START_ELEMENT` using attribute APIs.

**2.** What does `getAttributeValue(null, "id")` return when missing? — **`null`**, unlike `id=""` which returns an empty string.

**3.** Does `getAttributeValue(null, "lang")` always pick the namespaced `m:lang` safely? — **No.** A `null` `namespaceURI` skips namespace checking, so pass the explicit URI.

**4.** Does default namespace `xmlns="urn:books"` apply to unprefixed `id`? — **No.** It applies to elements, not automatically to unqualified attributes.

**5.** Why does `getAttributeCount` return 3 in the main program despite two `xmlns` declarations? — Because `xmlns` declarations are namespace declarations, not ordinary attributes.

**6.** Can `getElementText` be used on `<p>hello <b>world</b></p>`? — **No.** The nested element causes the method to throw `XMLStreamException`.

**7.** Where is the cursor positioned after `getElementText`? — At the **matching `END_ELEMENT`**; do not call `next` again manually just to skip that tag.

**8.** Does `getElementText` return the right text even if split into multiple `CHARACTERS` events? — **Yes**, it combines text-only content.

**9.** Must `<empty/>` emit an empty `CHARACTERS` event? — **No**. `getElementText` returns `""` and structurally there is a `START`/`END` pair.

**10.** Can `getTextCharacters()` be used directly as a whole array without offset/length? — **No**. Use `getTextStart`/`getTextLength`; the array is transient.

**11.** Can `nextTag()` skip meaningful text? — **No**; it may throw `XMLStreamException` when encountering significant text.

**12.** Does `IS_COALESCING=true` replace understanding mixed content? — **No**. It affects only merging character data/CDATA, not nested elements.

**13.** Once `XMLStreamReader` is closed, is the source `InputStream` guaranteed closed? — **No**. Manage the `InputStream` separately.

**14.** Does StAX use `XMLConstants.FEATURE_SECURE_PROCESSING` like DOM? — **No**. Use StAX-specific DTD/entity settings and appropriate JAXP external-access limits.

**15.** In what environment were both programs verified? — `javac --release 17` and JDK 24 Java runtime; no database or external dependencies needed.

## 19. Current Official Documentation

- [XMLStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): current event, `getAttributeValue`, `getText`, `getElementText`, `getTextCharacters`, `nextTag`, reader lifecycle.
- [XMLEventReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): event access, `nextEvent`, `peek`, `getElementText`.
- [StartElement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/StartElement.html): `getAttributes`, `getAttributeByName`, `getNamespaces`.
- [Attribute — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/Attribute.html): `getName`, `getValue`, `isSpecified`.
- [Characters — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/Characters.html): `getData`, `isCData`, `isWhiteSpace`.
- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): namespace/coalescing/DTD/external entity properties, cursor/event factories.
- [XMLStreamConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `START_ELEMENT`, `CHARACTERS`, `CDATA`, `SPACE`, `END_ELEMENT`.
- [XMLStreamException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): XML parsing errors and location.
- [QName — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): namespace URI/local part/prefix.
- [JAXP Security Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): StAX DTD restrictions, external access properties, entity limits, and differences from DOM/SAX FSP.
- [XMLStreamReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): compatibility for `--release 17` source target.

**Remember:** With StAX, **attributes are read on `START_ELEMENT`**, matched by namespace URI + local name when needed; **text often spans multiple events** and can be combined with `getElementText()` when the element is **text-only**, or via a **depth-aware** loop for mixed content. Never rely on attribute order, chunk counts, or XML prefixes; handle whitespace deliberately, close resources, and configure DTD/XXE protections before parsing.
