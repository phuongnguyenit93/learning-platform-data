# StAX Basics — Event Loop: Start, Text, End, and End of Document

## Objectives and Scope

**StAX (Streaming API for XML)** is the **pull parser** XML reading API in Java SE: the program actively pulls each event instead of building the entire DOM tree. StAX resides in the `java.xml` module under package `javax.xml.stream` and continues to be supported in **Java SE 26**. Having the package start with `javax` does not make this API legacy.

This lesson focuses directly on the cycle **start document → start element → process text fragments → end element → end document**. After this lesson, you will be able to:

1. Traverse XML using `XMLEventReader.hasNext()` and `nextEvent()`, handling `START_DOCUMENT`, `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, and `END_DOCUMENT`.
2. Traverse the same document using `XMLStreamReader`, understanding the difference of its cursor starting at **`START_DOCUMENT` immediately upon creation**.
3. Retrieve `QName`/namespace, attributes, and text from the **appropriate event type**.
4. Assemble text split into multiple fragments without depending on event count, CDATA, or coalescing configuration.
5. Handle nested elements, empty tags, and mixed content using a `Deque`/stack.
6. Distinguish an element's **direct text** from the full text of its subtree.
7. Use `nextTag()` and `getElementText()` under the right conditions, understanding why they do not replace a general loop.
8. Understand how the root's `END_ELEMENT` **differs** from `END_DOCUMENT`.
9. Close the reader along with the `Reader`/`InputStream` source and handle `XMLStreamException` errors.
10. Configure `XMLInputFactory` to block unauthorized DTD/external entity processing on untrusted input, and recognize provider-specific security limits.
11. Compile a standalone Java 17+ program with **26 automated checks** verified to pass on JDK 24.

**Special Note:** Only currently supported APIs and practices are used; deprecated approaches are not recommended. All runnable code compiles with `javac --release 17`; every snippet depending on external variables or meant solely for illustration is explicitly marked.

## 1. XML Viewed as an Event Stream

Suppose you have the document:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<catalog>
  <book id="a">Java</book>
  <book id="b">XML</book>
</catalog>
```

A typical event stream:

```text
START_DOCUMENT
START_ELEMENT catalog
  START_ELEMENT book (id=a)
  CHARACTERS "Java"
  END_ELEMENT book
  START_ELEMENT book (id=b)
  CHARACTERS "XML"
  END_ELEMENT book
END_ELEMENT catalog
END_DOCUMENT
```

**Note:** The example above omits whitespace-only events from indentation. When reading real XML, the parser may report whitespace fragments between tags. StAX can also emit `COMMENT`, `PROCESSING_INSTRUCTION`, `CDATA`, `SPACE`, `DTD`, or `ENTITY_REFERENCE` depending on configuration and the specific XML.

### Three Distinct Boundaries

- `START_DOCUMENT`: the document-start event, **not** the name of the root element.
- `END_ELEMENT catalog`: the root tag has closed, yet the terminal event has not necessarily been observed yet.
- `END_DOCUMENT`: the final event of the document when parsed completely and validly.

An application wanting to verify that the entire XML source is well-formed should keep reading through `END_DOCUMENT`. Do not simply stop at physical EOF and ignore `XMLStreamException`; XML truncated mid-tag is not a valid document.

### Pull Parsing and Streaming

StAX allows step-by-step streaming processing. If a file contains millions of elements, the program can emit a record immediately at `END_ELEMENT` and discard the old state. However, if you store all events yourself or append all text into an unbounded `StringBuilder`, the application can still consume RAM proportional to data size. Streaming benefits depend on **how you use it**, not merely on choosing StAX.

## 2. Two StAX Reading Interfaces

| Characteristic | Event API | Cursor API |
| --- | --- | --- |
| Interface | `XMLEventReader` | `XMLStreamReader` |
| Created via factory | `createXMLEventReader(...)` | `createXMLStreamReader(...)` |
| Advancing step | `nextEvent()` | `next()` |
| Current data | Returned `XMLEvent` object | Current event inside the reader |
| Type check | `event.isStartElement()`, `getEventType()` | `cursor.getEventType()` |
| Tag name | `event.asStartElement().getName()` | `cursor.getName()` |
| Text | `event.asCharacters().getData()` | `cursor.getText()` |
| Initial state | No event pulled yet | Positioned at `START_DOCUMENT` |
| Closing | `reader.close()` | `cursor.close()` |
| Usage | Convenient for event-object logic | Fewer objects and direct cursor access |

Both are current standard APIs suited to different needs. Do not automatically assert that the Cursor API is always faster: performance depends on the provider, XML input, configuration, and memory allocation pattern.

## 3. Standard Event API Loop

This is an **in-method snippet** (requiring reader creation/closing and exception handling):

```java
while (events.hasNext()) {
    XMLEvent event = events.nextEvent();

    if (event.isStartDocument()) {
        // Start of document.
    } else if (event.isStartElement()) {
        StartElement element = event.asStartElement();
        System.out.println("START " + element.getName());
    } else if (event.isCharacters()) {
        Characters characters = event.asCharacters();
        String fragment = characters.getData();
        // Append fragment to the currently open element.
    } else if (event.isEndElement()) {
        System.out.println("END " + event.asEndElement().getName());
    } else if (event.isEndDocument()) {
        // Consumed terminal END_DOCUMENT.
    }
}
```

### Event Types in the Loop

- `XMLEvent.isStartDocument()`: document start event.
- `XMLEvent.isStartElement()`: element opening; `asStartElement()` returns `StartElement`.
- `XMLEvent.isCharacters()`: character data present; `asCharacters().getData()` returns **one fragment**.
- `XMLEvent.isEndElement()`: element closing; `asEndElement()` returns `EndElement`.
- `XMLEvent.isEndDocument()`: terminal event.
- Other types require an explicit policy; do not convert `event.toString()` into text by default.

**Do not call `asStartElement` on `CHARACTERS`** or `asCharacters` on `START_ELEMENT`: `as...` conversion methods are valid only when the event has the matching type. Check the `is...` helper first.

### `XMLEventReader.hasNext` and `nextEvent`

`hasNext()` asks whether more parsing events remain; `nextEvent()` retrieves and consumes the next event. If the parser cannot process the XML, `XMLStreamException` may be thrown when creating the reader or reading events. Never catch it and turn the failure into a successful empty document.

## 4. `START_ELEMENT`: Name, Namespace, and Attributes

Suppose the XML is:

```xml
<doc xmlns="urn:demo" version="2">
  <item id="a">Xin chào</item>
</doc>
```

Once `event.isStartElement()` is confirmed:

```java
StartElement se = event.asStartElement();
QName qname = se.getName();
String localName = qname.getLocalPart();
String namespaceUri = qname.getNamespaceURI();

Attribute id = se.getAttributeByName(new QName("id"));
String value = id == null ? null : id.getValue();
```

The snippet requires imports for `javax.xml.namespace.QName` and `javax.xml.stream.events.Attribute`. `QName` helps distinguish two tags with the same local name but different namespace URIs.

### Default Namespace and Unprefixed Attributes

`<item>` above belongs to `urn:demo` due to the default namespace. However, `id` without a prefix **does not automatically belong to the default namespace**. Therefore `new QName("id")` is how you retrieve an unprefixed attribute.

Do not rely solely on `qname.getLocalPart()` to key data if the document contains two different namespaces sharing the tag name `item`.

### Attributes Are Not Necessarily Separate Events Between START and TEXT

In the event stream when reading normal XML documents, `StartElement` supplies the tag's attributes. Do not write logic assuming every attribute must appear as its own `ATTRIBUTE` event. Most XML-reading code fetches attributes **right when encountering `START_ELEMENT`**.

## 5. `CHARACTERS`, CDATA, Entities, and Text Fragments

With XML:

```xml
<item>Xin <![CDATA[chào]]> &amp; bạn</item>
```

The meaningful text value is:

```text
Xin chào & bạn
```

The parser may return one or more `CHARACTERS` events depending on coalescing, CDATA, entities, and buffering. **Do not assert a specific count of text chunks.** Accumulate data per element currently being processed.

```java
StringBuilder result = new StringBuilder();
// Inside the event.isCharacters() branch:
result.append(event.asCharacters().getData());
```

This is just one piece of a state machine. With multiple elements, a single `StringBuilder` shared across the entire document easily **mixes contents together**; assign a builder per current element frame or field being collected.

### Enabling Coalescing

```java
factory.setProperty(XMLInputFactory.IS_COALESCING, true);
```

This property requests merging adjacent character data fragments. It does not turn mixed content containing child tags into a single event, and does not guarantee every provider reports exactly one text event for an entire element.

### CDATA Is Still Character Data

CDATA preserves markup characters literally within a text region. When coalescing is enabled, CDATA boundaries may not be preserved as separate events. If preserving the exact lexical XML representation is required, choose an appropriate parser/serializer rather than inspecting text values alone.

### Entities Are Normally Decoded

`&amp;` in XML text is read as the `&` character, not the five-character literal `"&amp;"`. Do not enable external entity resolution merely to handle `&amp;` and predefined XML entities.

### Meaningful Whitespace

Do not call `getData().trim()` on every fragment if text can contain significant whitespace. For example, `<p>Xin <b>chào</b> bạn</p>`: the spaces after `Xin` and before `bạn` are part of the content. Depending on business rules, indentation-only whitespace may be skipped conditionally, without corrupting mixed content.

## 6. `END_ELEMENT` and a Stack for Nested XML

Use a `Deque<Frame>` or stack to track structure:

```text
START doc       -> push doc
  START item    -> push item
    TEXT "ABC"  -> append to item
  END item      -> pop item, finalize item
END doc         -> pop doc
END_DOCUMENT    -> stack must be empty
```

At `END_ELEMENT`:

```java
QName closing = event.asEndElement().getName();
// Pop frame, compare QName, save/emit completed record.
```

A `Frame` can hold `QName`, `StringBuilder directText`, and domain info. When reading a list of items, once an item closes you can convert it to a DTO/emit it and discard the frame. This is the key advantage of pull parsing.

### Empty Elements

`<empty/>` is reported as **`START_ELEMENT`** and **`END_ELEMENT`**. There will not necessarily be a `CHARACTERS ""` event in between; if you expect an empty text result, initialize an empty builder at START and read it at END.

### Mixed Content: Direct Text vs. Subtree Text

With `<mixed>Trước <b>đậm</b> sau</mixed>`:

- Direct text of `mixed` is `Trước  sau`.
- Direct text of `b` is `đậm`.
- Text of the entire subtree in order is `Trước đậm sau`.

The practice program tracks **direct text of the top frame**. If you want subtree text, accumulate descendant text in order of appearance and clearly define the desired output. Never use a single `currentTag` variable, because child tags will overwrite the parent tag's state.

## 7. `END_DOCUMENT` and the Cursor API Loop

When using `XMLStreamReader`, immediately after creating the reader, the **current event** is `START_DOCUMENT`. Therefore the loop should read the current event first:

```java
while (true) {
    int kind = cursor.getEventType();

    if (kind == XMLStreamConstants.START_DOCUMENT) {
        // Start of document.
    } else if (kind == XMLStreamConstants.START_ELEMENT) {
        QName name = cursor.getName();
    } else if (kind == XMLStreamConstants.CHARACTERS
            || kind == XMLStreamConstants.CDATA
            || kind == XMLStreamConstants.SPACE) {
        String text = cursor.getText();
    } else if (kind == XMLStreamConstants.END_ELEMENT) {
        QName name = cursor.getName();
    } else if (kind == XMLStreamConstants.END_DOCUMENT) {
        // End of document.
    }

    if (!cursor.hasNext()) break;
    cursor.next();
}
```

This is a snippet inside a method with `cursor` and exception handling. `getText()` cannot be called arbitrarily on `START_ELEMENT` or `END_DOCUMENT`; cursor getters have valid event states described in the Javadoc. Calling one in an invalid state may throw `IllegalStateException`.

### Why Not Start with `cursor.next()`?

Because `XMLStreamReader` **is already positioned at `START_DOCUMENT`**. Calling `next` before processing the current event skips `START_DOCUMENT`. If an application intentionally ignores it, that may be a valid choice, but since this lesson observes the entire document lifecycle, we process it.

### Root `END_ELEMENT` and `END_DOCUMENT`

Closing the root tag does not mean the parser has consumed all input. Depending on the document, trailing comments/PIs and the terminal `END_DOCUMENT` may follow. For the cursor after `END_DOCUMENT`, `hasNext()` returns `false`. Do not call `next()` unconditionally past the terminal state.

### EOF Is Not Equivalent to Valid XML

If the input is `<root><child></root>` or truncated mid-way, the parser reports `XMLStreamException`. Never interpret an input stream running out of bytes as completing a well-structured document.

## 8. `nextTag()` and `getElementText()`

`nextTag()` is convenient when XML contains elements separated by whitespace/comments/PIs and code only wants to advance to start/end tags. It is **not** a way to read all text in mixed content.

```java
int type = cursor.nextTag();
if (type == XMLStreamConstants.START_ELEMENT) {
    String text = cursor.getElementText();
    // Cursor is now at the matching END_ELEMENT.
}
```

`getElementText()` is suitable only when the current element has **text-only content**. It merges text fragments and CDATA; it throws `XMLStreamException` if it encounters a child `START_ELEMENT` inside the content being read.

Example:

```xml
<value>A &amp; <![CDATA[B]]></value>
```

`getElementText()` returns `A & B` from the `value` element.

However:

```xml
<value>A<child/>B</value>
```

`getElementText()` throws `XMLStreamException` because of the nested element. In this case, use a general start/text/end loop.

The Event API also provides `XMLEventReader.nextTag()` and `getElementText()`; the text helper advances the reader to the matching `END_ELEMENT`. Do not continue processing the same START/END pair as though the helper left the position unchanged.

## 9. Error Handling and Closing Resources

### `XMLStreamException` and Error Location

`XMLStreamException` can arise when creating, reading, or closing a reader. Position information can be obtained via `getLocation()`:

```java
try {
    while (events.hasNext()) {
        XMLEvent e = events.nextEvent();
        // Process...
    }
} catch (XMLStreamException failure) {
    var loc = failure.getLocation();
    int line = loc == null ? -1 : loc.getLineNumber();
    int column = loc == null ? -1 : loc.getColumnNumber();
    // Log safe metadata; do not expose sensitive raw XML.
    throw failure;
} finally {
    events.close();
}
```

This snippet requires an already-created `events` variable and a method declaring `throws XMLStreamException`. If XML data may contain personal information, do not log raw XML for debugging.

### Closing Both the Parser and the Source

`XMLStreamReader.close()` frees parser-related resources but **does not close the underlying input source** per Javadoc. To prevent file/stream leaks, manage the input separately:

```java
try (Reader source = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    XMLEventReader events = factory.createXMLEventReader(source);
    try {
        while (events.hasNext()) {
            // Process events.
            events.nextEvent();
        }
    } finally {
        events.close();
    }
}
```

This is a snippet requiring `path` of type `Path`, a configured `factory`, and imports for `Files`, `StandardCharsets`, and `Reader`. Use the UTF-8 charset here only when the file actually has that encoding; if the XML uses another encoding and is passed through a mis-decoded `Reader`, the XML declaration cannot recover the original bytes. With `InputStream`, the parser handles raw bytes and XML encoding rules.

Do not share **a single** reader currently being iterated across multiple threads. If parallel processing is needed, isolate parsed records into DTOs with clear ownership.

## 10. XML Security When Reading Untrusted Input

Reading XML from HTTP requests, file uploads, or external services requires restricting DTDs, external entities, URL/file access, and resource exhaustion. Modern Java settings:

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External references are disabled");
});
```

Explanation:

- `SUPPORT_DTD=false` asks the processor not to process DTDs; **it does not by default guarantee every provider throws immediately upon seeing `DOCTYPE`**. If policy bans `DOCTYPE` completely, test and apply a specific rejection mechanism.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false` requests not resolving external entities.
- `XMLConstants.ACCESS_EXTERNAL_DTD=""` disallows protocols for accessing external DTD/ENTITY resources. This is a supported property in modern JAXP; JDK 24 tests verified the setting.
- `XMLResolver` rejects external references if invoked, serving as an extra layer of protection.

`setProperty` may throw `IllegalArgumentException` if the provider does not support a property or value. For untrusted input, **fail closed** rather than ignoring configuration errors. Also enforce limits on input bytes, depth, element count, text size, processing time, and XML parser resource limits. **Simply setting a few properties does not mean the system is immune to all XML attacks.**

This lesson does not teach enabling unnecessary DTD/external entity resolution. No external file/network access is performed in the examples.

## 11. Complete Java 17+ Example: Two Loops and 26 Checks

The fixture uses `StringReader` with a small XML input containing a namespace, attributes, CDATA, an entity, an empty element, and nested mixed content. `IS_COALESCING=true` is configured, yet nothing depends on chunk counts. A `Deque` tracks open frames; each text fragment is appended to the top frame.

**Fixture limitation:** `Facts.directText` uses the local name as a map key because the test XML has no duplicate element names. For large XML or repeating items, a production parser must key by path/`QName` or emit a list of records; otherwise the map gets overwritten. Assertions verify the JDK 24 provider; they do not replace tests for other providers.

### File `StaxEventLoopDemo.java`

```java
import java.io.Reader;
import java.io.StringReader;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.events.Attribute;
import javax.xml.stream.events.Characters;
import javax.xml.stream.events.StartElement;
import javax.xml.stream.events.XMLEvent;

public final class StaxEventLoopDemo {
    private static final String XML =
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>" +
        "<doc xmlns=\"urn:demo\" version=\"2\">" +
        "<item id=\"a\">Xin <![CDATA[chào]]> &amp; bạn</item>" +
        "<empty/>" +
        "<mixed>Trước <b>đậm</b> sau</mixed>" +
        "</doc>";

    private static final class Frame {
        final QName name;
        final StringBuilder directText = new StringBuilder();
        Frame(QName name) { this.name = name; }
    }

    private static final class Facts {
        final Map<String, String> directText = new LinkedHashMap<>();
        final List<String> tags = new ArrayList<>();
        boolean startDocument;
        boolean endDocument;
        boolean itemId;
        boolean rootNamespace;
        boolean cursorEnded;
        int starts;
        int ends;
        int textChunks;
    }

    private static XMLInputFactory secureFactory() {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.IS_COALESCING, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External references are disabled");
        });
        return factory;
    }

    private static void start(Facts facts, Deque<Frame> stack,
                              QName name, String id, String version) {
        facts.starts++;
        stack.push(new Frame(name));
        facts.tags.add("START:" + name);
        if (name.getLocalPart().equals("doc")) {
            facts.rootNamespace = name.getNamespaceURI().equals("urn:demo")
                    && "2".equals(version);
        }
        if (name.getLocalPart().equals("item")) {
            facts.itemId = "a".equals(id)
                    && name.getNamespaceURI().equals("urn:demo");
        }
    }

    private static void text(Facts facts, Deque<Frame> stack, String value) {
        facts.textChunks++;
        if (!stack.isEmpty()) stack.peek().directText.append(value);
    }

    private static void end(Facts facts, Deque<Frame> stack, QName name)
            throws XMLStreamException {
        if (stack.isEmpty()) throw new XMLStreamException("Unexpected end");
        Frame frame = stack.pop();
        if (!frame.name.equals(name)) {
            throw new XMLStreamException("Element mismatch: " + frame.name + " vs " + name);
        }
        facts.ends++;
        facts.tags.add("END:" + name);
        facts.directText.put(name.getLocalPart(), frame.directText.toString());
    }

    private static Facts eventLoop(String xml) throws Exception {
        Facts facts = new Facts();
        Deque<Frame> stack = new ArrayDeque<>();
        XMLInputFactory factory = secureFactory();
        try (Reader source = new StringReader(xml)) {
            XMLEventReader reader = factory.createXMLEventReader(source);
            try {
                while (reader.hasNext()) {
                    XMLEvent event = reader.nextEvent();
                    if (event.isStartDocument()) {
                        facts.startDocument = true;
                    } else if (event.isStartElement()) {
                        StartElement se = event.asStartElement();
                        Attribute id = se.getAttributeByName(new QName("id"));
                        Attribute version = se.getAttributeByName(new QName("version"));
                        start(facts, stack, se.getName(),
                                id == null ? null : id.getValue(),
                                version == null ? null : version.getValue());
                    } else if (event.isCharacters()) {
                        Characters characters = event.asCharacters();
                        text(facts, stack, characters.getData());
                    } else if (event.isEndElement()) {
                        end(facts, stack, event.asEndElement().getName());
                    } else if (event.isEndDocument()) {
                        facts.endDocument = true;
                    }
                    // COMMENT, PROCESSING_INSTRUCTION, DTD etc. require
                    // a deliberate policy; they are not element text here.
                }
            } finally {
                reader.close();
            }
        }
        if (!stack.isEmpty()) throw new XMLStreamException("Unclosed element");
        return facts;
    }

    private static Facts cursorLoop(String xml) throws Exception {
        Facts facts = new Facts();
        Deque<Frame> stack = new ArrayDeque<>();
        XMLInputFactory factory = secureFactory();
        try (Reader source = new StringReader(xml)) {
            XMLStreamReader cursor = factory.createXMLStreamReader(source);
            try {
                while (true) {
                    int type = cursor.getEventType(); // includes initial START_DOCUMENT
                    if (type == XMLStreamConstants.START_DOCUMENT) {
                        facts.startDocument = true;
                    } else if (type == XMLStreamConstants.START_ELEMENT) {
                        String id = cursor.getAttributeValue(null, "id");
                        String version = cursor.getAttributeValue(null, "version");
                        start(facts, stack, cursor.getName(), id, version);
                    } else if (type == XMLStreamConstants.CHARACTERS
                            || type == XMLStreamConstants.CDATA
                            || type == XMLStreamConstants.SPACE) {
                        text(facts, stack, cursor.getText());
                    } else if (type == XMLStreamConstants.END_ELEMENT) {
                        end(facts, stack, cursor.getName());
                    } else if (type == XMLStreamConstants.END_DOCUMENT) {
                        facts.endDocument = true;
                    }
                    if (!cursor.hasNext()) {
                        facts.cursorEnded =
                            cursor.getEventType() == XMLStreamConstants.END_DOCUMENT;
                        break;
                    }
                    cursor.next();
                }
            } finally {
                cursor.close();
            }
        }
        if (!stack.isEmpty()) throw new XMLStreamException("Unclosed element");
        return facts;
    }

    private static String cursorElementText(String xml) throws Exception {
        XMLInputFactory factory = secureFactory();
        try (Reader source = new StringReader(xml)) {
            XMLStreamReader cursor = factory.createXMLStreamReader(source);
            try {
                int next = cursor.nextTag();
                if (next != XMLStreamConstants.START_ELEMENT)
                    throw new XMLStreamException("Expected start tag");
                String value = cursor.getElementText();
                if (cursor.getEventType() != XMLStreamConstants.END_ELEMENT)
                    throw new XMLStreamException("Expected end tag");
                return value;
            } finally {
                cursor.close();
            }
        }
    }

    private static String eventElementText(String xml) throws Exception {
        XMLInputFactory factory = secureFactory();
        try (Reader source = new StringReader(xml)) {
            XMLEventReader events = factory.createXMLEventReader(source);
            try {
                XMLEvent tag = events.nextTag();
                if (!tag.isStartElement())
                    throw new XMLStreamException("Expected start tag");
                return events.getElementText();
            } finally {
                events.close();
            }
        }
    }

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        Facts event = eventLoop(XML);
        Facts cursor = cursorLoop(XML);
        check("eventStartDocument", event.startDocument);
        check("eventEndDocument", event.endDocument);
        check("eventBalancedElements", event.starts == 5 && event.ends == 5);
        check("eventRootNamespace", event.rootNamespace);
        check("eventItemAttribute", event.itemId);
        check("eventItemText", "Xin chào & bạn".equals(event.directText.get("item")));
        check("eventNestedBold", "đậm".equals(event.directText.get("b")));
        check("eventMixedDirectText", "Trước  sau".equals(event.directText.get("mixed")));
        check("eventEmptyElement", "".equals(event.directText.get("empty")));
        check("eventTextChunksPresent", event.textChunks >= 3);
        check("cursorStartDocument", cursor.startDocument);
        check("cursorEndDocument", cursor.endDocument);
        check("cursorBalancedElements", cursor.starts == 5 && cursor.ends == 5);
        check("cursorRootNamespace", cursor.rootNamespace);
        check("cursorItemAttribute", cursor.itemId);
        check("cursorTextMatchesEvents", cursor.directText.equals(event.directText));
        check("cursorTagOrderMatchesEvents", cursor.tags.equals(event.tags));
        check("cursorReachedTerminalEvent", cursor.cursorEnded);
        check("cursorTextChunksPresent", cursor.textChunks >= 3);
        String textOnly = "<value>Hi &amp; <![CDATA[chào]]></value>";
        check("cursorGetElementText",
                "Hi & chào".equals(cursorElementText(textOnly)));
        check("eventGetElementText",
                "Hi & chào".equals(eventElementText(textOnly)));
        boolean mixedRejected = false;
        try {
            cursorElementText("<value>A<child/>B</value>");
        } catch (XMLStreamException expected) {
            mixedRejected = true;
        }
        check("mixedGetElementTextRejected", mixedRejected);
        boolean malformedRejected = false;
        try {
            eventLoop("<root><child></root>");
        } catch (XMLStreamException expected) {
            malformedRejected = true;
        }
        check("malformedXmlRejected", malformedRejected);
        XMLInputFactory security = secureFactory();
        check("dtdSupportDisabled",
                Boolean.FALSE.equals(security.getProperty(XMLInputFactory.SUPPORT_DTD)));
        check("externalEntitiesDisabled",
                Boolean.FALSE.equals(
                    security.getProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES)));
        check("externalDtdProtocolsDenied",
                "".equals(security.getProperty(XMLConstants.ACCESS_EXTERNAL_DTD)));
    }
}
```

### Compile and Run Commands

```bash
javac --release 17 StaxEventLoopDemo.java
java StaxEventLoopDemo
```

No external dependencies beyond the JDK are required. In an application using `module-info.java`, declare `requires java.xml;`. The program was compiled with `--release 17` and run on OpenJDK 24; it is not an untested hypothetical example.

### Exact Stdout (OpenJDK 24)

```text
eventStartDocument=true
eventEndDocument=true
eventBalancedElements=true
eventRootNamespace=true
eventItemAttribute=true
eventItemText=true
eventNestedBold=true
eventMixedDirectText=true
eventEmptyElement=true
eventTextChunksPresent=true
cursorStartDocument=true
cursorEndDocument=true
cursorBalancedElements=true
cursorRootNamespace=true
cursorItemAttribute=true
cursorTextMatchesEvents=true
cursorTagOrderMatchesEvents=true
cursorReachedTerminalEvent=true
cursorTextChunksPresent=true
cursorGetElementText=true
eventGetElementText=true
mixedGetElementTextRejected=true
malformedXmlRejected=true
dtdSupportDisabled=true
externalEntitiesDisabled=true
externalDtdProtocolsDenied=true
```

This is **26/26 assertions PASS**. Each line is printed only if `check` confirms it; failure throws `AssertionError`. The code runs with the StAX provider on JDK 24. Chunk counts are checked with an inequality rather than asserting an exact number across all providers.

### Interpreting the Result Groups

| Group | Meaning |
| --- | --- |
| `eventStartDocument`/`eventEndDocument` | `EventReader` observes both document boundaries |
| `eventBalancedElements` | Five start/end pairs for `doc`, `item`, `empty`, `mixed`, `b` |
| `eventRootNamespace` | Root namespace `urn:demo` and `version` attribute match |
| `eventItemAttribute` | Retrieves unprefixed attribute `id="a"` |
| `eventItemText` | CDATA + entity produce `Xin chào & bạn` |
| `eventNestedBold` | Text of child tag `b` is kept separately |
| `eventMixedDirectText` | Parent direct text `Trước  sau` |
| `eventEmptyElement` | Empty element still has a start/end pair |
| `cursorStartDocument`/`cursorEndDocument` | Cursor handles current `START_DOCUMENT` and terminal `END_DOCUMENT` |
| `cursorTextMatchesEvents`/`cursorTagOrderMatchesEvents` | Both reading styles yield identical semantic results and tag order |
| `cursorReachedTerminalEvent` | Cursor rests at `END_DOCUMENT` when events finish |
| `cursorGetElementText`/`eventGetElementText` | Text-only helpers read properly and merge entity/CDATA |
| `mixedGetElementTextRejected` | `getElementText` is unsuitable when nested elements exist |
| `malformedXmlRejected` | Parser reports an error on structurally invalid XML |
| `dtdSupportDisabled`, `externalEntitiesDisabled`, `externalDtdProtocolsDenied` | Factory is hardened per the tested settings |

## 12. Which Results Should Not Be Over-Generalized from the Fixture?

1. **Text chunk count is not fixed.** `IS_COALESCING` reduces some adjacent splits, yet does not guarantee turning every document into a single `CHARACTERS` event.
2. **A map keyed by local name does not fit repeating data.** The demo has unique local names; a production parser needs lists, paths, or `QName`s combined with business keys.
3. **Security factory settings must be tested per provider.** The demo shows JDK 24 accepts the settings; it does not prove every other XML provider behaves identically.
4. **Reading to `END_DOCUMENT` does not mean business validation succeeded.** Well-formed XML can still have negative amounts, missing fields, or invalid data.
5. **`StringReader` does not test raw-byte decoding.** The UTF-8 XML declaration is just text in the fixture; with a real `InputStream`, verify BOM/charset handling.
6. **Mixed content has multiple semantics.** The demo picks direct text. Obtaining full subtree text or preserving markup/CDATA boundaries requires a different output structure.
7. **Order/comments/PIs depend on input.** The demo focuses on start/text/end; applications need policies for other events if the document permits them.
8. **StAX is not an XML signature validator.** If data requires signature/schema/authorization verification, implement the appropriate dedicated check layer.

## 13. Common Pitfalls Checklist

| Mistake | Correction |
| --- | --- |
| Calling `asCharacters` without checking event type | Check `event.isCharacters()` first |
| Calling `next()` before reading the initial cursor event | Read `getEventType()` at `START_DOCUMENT` |
| Stopping after root `END_ELEMENT` | Continue to / verify `END_DOCUMENT` if full parse is needed |
| Appending all text to one shared builder | Keep a builder per frame/field |
| Calling `trim()` on every character fragment | Preserve meaningful whitespace |
| Treating CDATA as a child tag | Handle as character data while parsing |
| Assuming `<empty/>` has no `END_ELEMENT` | Always handle the start/end pair |
| Expecting every text element to have one `CHARACTERS` event | Handle multiple fragments |
| Comparing `localName` while ignoring namespace | Use `QName` |
| Ignoring attributes at `START_ELEMENT` | Retrieve from `StartElement` or cursor in the right state |
| Using `getElementText` on XML with children | Use a general loop |
| Using `nextTag` on meaningful text | Use `next`/`nextEvent` |
| Treating `END_DOCUMENT` as error-free EOF | Propagate/handle `XMLStreamException` |
| Not closing the underlying `FileInputStream` | Use try-with-resources for the source |
| Allowing default external entities for untrusted XML | Harden `XMLInputFactory` and test |
| Not bounding XML depth/text length | Add quotas to the parser/pipeline |
| Testing on one provider and locking chunk counts | Assert text/hierarchy instead of chunk counts |
| Auto-committing data whenever the parser succeeds | Separate XML parse correctness from DB transaction policy |

## 14. Practice Exercises

### Exercise 1: Simple XML

Use the Event API with `<data><name>Lan</name></data>`. Record `START_DOCUMENT`, `START_ELEMENT data`, `START_ELEMENT name`, text `Lan`, two `END_ELEMENT`s, and `END_DOCUMENT`. Write assertions verifying the stack returns to empty.

### Exercise 2: CDATA and Entity

Change the text to `Xin <![CDATA[chào]]> &amp; bạn` and try `IS_COALESCING=true/false`. Compare observed chunks; the final value must be `Xin chào & bạn`. Do not assert a fixed chunk count.

### Exercise 3: Empty Element

Add `<empty/>` inside root and verify the two structural events, without requiring an empty `CHARACTERS` event to be emitted.

### Exercise 4: Repeating Elements

Create two `<item id="a">A</item>`, `<item id="b">B</item>`. Replace the localName-keyed Map in the fixture with `List<Item>` so entries do not overwrite. Emit `Item` at `END_ELEMENT`.

### Exercise 5: Mixed Content

With `<p>Trước <strong>đậm</strong> sau</p>`, compute direct text and subtree text separately. Define the exact target clearly before concatenating.

### Exercise 6: First Cursor Event

Try calling `cursor.next()` before the loop and observe the `START_DOCUMENT` assertion failing. Restore the loop so it processes the current event before calling `next`.

### Exercise 7: Error Location

Feed `<root><child></root>` to the parser, catch `XMLStreamException`, and retrieve `getLocation().getLineNumber()` if present; never treat invalid input as a successful parse.

### Exercise 8: ElementText

Test `<x>A &amp; B</x>` with `getElementText`, then test `<x>A<b>B</b>C</x>`. Explain why the second case is not text-only.

### Exercise 9: Large Data

Design a streaming parser for `<orders><order>...</order>...</orders>`; retain at most one order DTO and the stack. Commit a batch only when atomicity is required and the entire document has been checked up to `END_DOCUMENT`.

### Exercise 10: Untrusted XML

Verify factory properties as in the demo. Write tests for DTD/external entities **without accessing real resources holding sensitive data**, and confirm the parser does not access the network/filesystem outside policy.

## 15. Knowledge Check Questions

**1. Is StAX a pull or push parser?** Pull: the application calls `next`/`nextEvent` to fetch data.

**2. What does `XMLEventReader` return after `nextEvent()`?** An `XMLEvent` object representing the next event.

**3. Where is `XMLStreamReader` positioned right after creation?** `START_DOCUMENT`.

**4. Is the root's `END_ELEMENT` the same as `END_DOCUMENT`?** No. They are two different events.

**5. Does `<empty/>` require a `CHARACTERS` event?** No, though it has a start/end pair.

**6. How many text events does XML with CDATA and an entity require?** Not fixed. Concatenate fragments within the proper scope.

**7. What does `getData()` return for XML `&amp;`?** The `&` character in decoded text.

**8. Is stripping whitespace with `trim()` on every chunk safe?** No for mixed text; meaningful spaces may be lost.

**9. What does `QName` help with?** Distinguishing local name and namespace URI.

**10. Does an unprefixed `id` attribute belong to the default namespace?** No.

**11. Does `getElementText` support nested elements?** No; it may throw `XMLStreamException`.

**12. Can `nextTag` replace a general `nextEvent` loop?** Not when meaningful text must be processed.

**13. Does `reader.close()` always close the underlying source?** Do not assume so; close the source separately.

**14. With malformed input, can reaching the end of input be treated as success?** No; `XMLStreamException` must be handled.

**15. Is a default `XMLInputFactory` enough to block XXE?** Do not rely on defaults; configure and test.

**16. Does StAX validate business data automatically?** No; it handles XML parsing.

**17. How should large XML be processed to save memory?** Emit records at `END_ELEMENT` and cap buffers/depth.

**18. Why does the demo avoid asserting an exact text chunk count?** Because segmentation depends on provider and configuration.

## Current Official Documentation

- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html) — creating event/cursor readers and security properties.
- [Oracle Java SE 26 — XMLEventReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html) — `hasNext`/`nextEvent`/`nextTag`/`getElementText`/`close`.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html) — current event, `next`, `hasNext`, valid getters, `END_DOCUMENT`.
- [Oracle Java SE 26 — XMLEvent](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/XMLEvent.html) — event types and `as`/`is` helpers.
- [Oracle Java SE 26 — StartElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/StartElement.html) — `QName`, namespaces, and attributes.
- [Oracle Java SE 26 — Characters](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/Characters.html) — `getData`, whitespace, and CDATA.
- [Oracle Java SE 26 — EndElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/EndElement.html) — closing `QName`.
- [Oracle Java SE 26 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html) — event codes.
- [Oracle Java SE 26 — XMLStreamException](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html) — parse errors, location.
- [Oracle Java SE 26 — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html) — namespace-aware names.
- [Oracle Java SE 26 — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html) — external DTD protocol access control.
- [Oracle Java API for XML Processing Security Guide](https://docs.oracle.com/en/java/javase/26/security/java-api-xml-processing-jaxp-security-guide.html) — XXE/DTD defense configuration and resource limits.

**Remember:** The StAX loop processes **START_DOCUMENT → START_ELEMENT → CHARACTERS (possibly multiple fragments) → END_ELEMENT → END_DOCUMENT**. The event reader uses `nextEvent`, while the cursor reader processes the current `getEventType` before calling `next`. Always concatenate text in the right element scope, distinguish namespaces and mixed content, read to `END_DOCUMENT` when whole-document verification is needed, close both parser and source, handle `XMLStreamException`, and configure `XMLInputFactory` securely for untrusted input.
