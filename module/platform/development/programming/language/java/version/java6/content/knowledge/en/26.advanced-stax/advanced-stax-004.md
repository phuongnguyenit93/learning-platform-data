# Advanced StAX: XMLOutputFactory, XMLStreamWriter, and XMLEventWriter

## Learning Objectives

In **StAX (Streaming API for XML)**, we can read XML via a pull mechanism using `XMLStreamReader` or `XMLEventReader`. In the reverse direction, an application can **stream XML output** using two writing models:

- **`XMLStreamWriter`**: a **cursor**-based writer. Call `writeStartDocument`, `writeStartElement`, `writeAttribute`, `writeCharacters`, `writeEndElement`, and `writeEndDocument` sequentially to generate XML.
- **`XMLEventWriter`**: an **event**-based writer. Construct XML event objects using `XMLEventFactory`, then push each event into the writer via `add(XMLEvent)` or copy an `XMLEventReader` via `add(XMLEventReader)`.
- **`XMLOutputFactory`**: the factory that creates **both writer types**, selects the destination `OutputStream`, `Writer`, or supported JAXP `Result` types, and configures **namespace repairing**.

This article belongs to **Advanced StAX**, diving deep into generating XML with **proper structure, namespaces, escaping, encoding, and resource lifecycle**. After studying it, you will be able to:

1. Explain the roles of `XMLOutputFactory`, `XMLStreamWriter`, `XMLEventWriter`, and `XMLEventFactory`, and distinguish them from the `XMLInputFactory` parser.
2. Build XML from start to finish with a cursor writer, including **XML declaration, root, child elements, attributes, text, empty elements, and end tags**.
3. Build the same data with an event writer, understanding **event objects, `add`, `flush`, `close`**, and copying an event stream.
4. Configure **`XMLOutputFactory.IS_REPAIRING_NAMESPACES`**, understanding its default value and explicit prefix/URI declarations.
5. Distinguish **character data escaping**, **attribute value escaping**, **CDATA**, **XML comments**, **processing instructions**, and cases where the writer does not automatically verify XML well-formedness.
6. Choose between `OutputStream` and `Writer` so that the **XML declaration encoding matches the actual bytes**.
7. Avoid confusing **`flush()`** with **`close()`**, and avoid relying on the writer's `close()` to close a caller-owned stream.
8. Recognize that **writer text escaping does not mean your XML parser is safe against XXE**; configure security on the input side.
9. Run a **standalone Java 17+** program that compares the semantic output of both writers using `XMLStreamReader`, verifying namespace repair as well as Vietnamese/emoji data.
10. Design streaming XML applications with **resource limits, atomic file output, exception handling, and integration tests**.

**Version scope:** These APIs belong to the standard `java.xml` module, still supported in **Java 17** and **Java SE 26**. The complete example was **compiled with `javac --release 17` and executed on OpenJDK 24.0.2**. Only currently applicable knowledge is used.

## 1. StAX Output Architecture

A stream of Java data can be serialized into an XML document in two ways:

~~~text
                         XMLOutputFactory
                                  │
                ┌─────────────────┴─────────────────┐
                │                                   │
                ▼                                   ▼
       XMLStreamWriter                       XMLEventWriter
       (cursor-based)                        (event-based)
                │                                   ▲
  writeStartElement, writeCharacters,       XMLEventFactory
  writeAttribute, writeEndElement           creates StartElement,
                │                           Characters, EndElement...
                │                                   │
                └─────────────────┬─────────────────┘
                                  ▼
                          Writer / OutputStream
                                  │
                                  ▼
                          XML serialized output
~~~

Crucially, `XMLOutputFactory` **does not automatically create an XML document when you instantiate the factory**. You must call `createXMLStreamWriter(...)` or `createXMLEventWriter(...)` and then **explicitly write the proper sequence of events/tags**.

Most StAX writers **do not perform full XML well-formedness checks on API inputs**. Just because calling `writeStartElement` does not throw an exception does not prove the resulting document is valid. You must construct valid structure and, for important XML, **re-parse the output in tests**.

### 1.1. Classes to Remember

| API | Package | Responsibility |
| --- | --- | --- |
| `XMLOutputFactory` | `javax.xml.stream` | Creates and configures XML output writers |
| `XMLStreamWriter` | `javax.xml.stream` | Writes XML via cursor commands |
| `XMLEventWriter` | `javax.xml.stream` | Writes XML via event objects |
| `XMLEventFactory` | `javax.xml.stream` | Creates `StartElement`, `EndElement`, `Characters`, `Attribute`, `Namespace`, etc. |
| `XMLEvent` | `javax.xml.stream.events` | Root interface of XML events |
| `QName` | `javax.xml.namespace` | Expanded name `namespace URI + local name + prefix` |
| `XMLInputFactory` | `javax.xml.stream` | Creates readers to parse/read XML |
| `XMLStreamReader` | `javax.xml.stream` | Reads XML via cursor, useful for testing output |
| `XMLEventReader` | `javax.xml.stream` | Reads XML as event objects, can feed into `XMLEventWriter` |

**Do not confuse `XMLOutputFactory` with `XMLInputFactory`**: the output factory controls how XML is **written**; the input factory controls how XML is **parsed**, including critical settings for DTDs/external entities.

### 1.2. Choosing Cursor or Event Writer?

| Need | `XMLStreamWriter` | `XMLEventWriter` |
| --- | --- | --- |
| Generating XML from application data | Very direct, fewer event objects | Explicit event types |
| Writing root/child/attribute/text | `write...` methods | `XMLEventFactory` then `add(...)` |
| Pipeline already having `XMLEventReader` | Must manually translate events into calls | Provides `add(XMLEventReader)` |
| Customizing/inserting/removing events | Iterate and control manually | Suits event transformations |
| Guaranteeing absolute well-formedness | No | No |
| Namespace handling | Factory repairing or manual declarations | Namespace events/context and factory policy |
| Resource management | `flush()` and `close()` | `flush()` and `close()` |
| Outputting to byte stream/file | Via factory | Via factory |

Do not claim one is always **faster** or uses **less RAM** across every provider. A cursor writer typically creates fewer event objects in application code, but real-world performance also depends on the factory implementation, serializer, output sink, XML size, and application buffering.

## 2. Creating XMLOutputFactory

Current approach:

~~~java
import javax.xml.stream.XMLOutputFactory;

XMLOutputFactory factory = XMLOutputFactory.newFactory();
~~~

`newFactory()` uses the **JAXP provider lookup mechanism**, so the application may pick up different providers based on runtime/classpath/module configuration. `newDefaultFactory()` selects the **default implementation built into the JDK**, useful when you want to avoid lookup-based provider selection.

There is no need to use the **deprecated** overloads of `newInstance(String, ClassLoader)`; use `newFactory()` or the corresponding current overload when genuinely needed.

### 2.1. Ways to Create Writers

~~~java
// Illustrative snippet: writerSink is a java.io.Writer.
XMLStreamWriter cursor = factory.createXMLStreamWriter(writerSink);
XMLEventWriter events = factory.createXMLEventWriter(writerSink);
~~~

When writing bytes, overloads exist that accept an `OutputStream` and optionally an `encoding`:

~~~java
// Illustrative snippet, OutputStream output is already open.
XMLStreamWriter cursor = factory.createXMLStreamWriter(output, "UTF-8");

// Or:
XMLEventWriter eventWriter = factory.createXMLEventWriter(output, "UTF-8");
~~~

**Do not create both writers on the same `OutputStream` and write interleaved output**, unless there is a very explicit coordination design; two serializers maintain independent state and easily produce corrupted XML. To compare them, write **two independent documents to two separate sinks** as shown in the demo.

Overloads accepting **JAXP `Result`** such as `StreamResult` may **not be supported by a provider**. The `XMLOutputFactory` documentation marks `Result`-based writer creation overloads as optional; they may throw `UnsupportedOperationException`.

### 2.2. Why Configure the Factory Before Creating a Writer?

The factory holds properties used when creating subsequent writers. Configure namespace repairing **before calling `createXMLStreamWriter` or `createXMLEventWriter`**; do not expect changing a property on the factory to retroactively alter an already-created writer.

`XMLOutputFactory.newFactory()` can throw `FactoryConfigurationError` if the provider cannot be initialized. Depending on the application, this is a configuration/runtime error to report clearly, not something to retry creating in an infinite loop.

## 3. XMLStreamWriter: Writing XML in Order

`XMLStreamWriter` is a **stateful writer**. You must balance open/close tags, add attributes/namespaces at the right moment, and properly end the document.

### 3.1. Simple Example

~~~java
// Illustrative snippet with an already-created XMLStreamWriter writer.
writer.writeStartDocument("UTF-8", "1.0");
writer.writeStartElement("user");
writer.writeAttribute("id", "42");
writer.writeStartElement("name");
writer.writeCharacters("Đặng & Lan");
writer.writeEndElement(); // </name>
writer.writeEndElement(); // </user>
writer.writeEndDocument();
writer.flush();
~~~

One valid output form:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<user id="42"><name>Đặng &amp; Lan</name></user>
~~~

**Illustrative output does not guarantee identical whitespace, quote style, or XML declaration formatting across every provider.** What matters is that the XML document is equivalent in structure and content.

### 3.2. Execution Rules

1. **`writeStartDocument(...)`** if an XML declaration is desired, before the root element.
2. **`writeStartElement(...)`** to open the root/child.
3. Immediately after the opening tag, you may call **`writeNamespace(...)`** and **`writeAttribute(...)`** while the start tag is still accepting metadata.
4. **`writeCharacters(...)`** to write **text content**, not markup.
5. Every start element needs a matching end element; use **`writeEndElement()`**.
6. Use **`writeEmptyElement(...)`** to create an empty element like `<empty/>`.
7. **`writeEndDocument()`** once the document is complete; `flush()` to push buffered data.
8. Always **`close()` in `finally`**, while also closing the underlying stream/`Writer` in its owning scope.

`writeEndElement()` closes the **most recently opened element on the writer's stack**. It takes no name argument, so proper ordering must be maintained. `writeEndDocument()` may close remaining open start tags per contract, but **never use it to mask a tag-matching bug**. Balance root/children proactively and re-parse the document in tests.

### 3.3. `writeEmptyElement` Is Not `writeEndElement`

~~~java
// Illustrative snippet, writer is inside root.
writer.writeEmptyElement("empty");
// Creates an empty element.
// Do not follow with writeEndElement() thinking it closes the empty element again.
~~~

If you also call `writeEndElement()` thinking it closes the empty element you just wrote, you may accidentally close the **parent**. An empty element is not pushed onto the open-element stack like an unclosed `writeStartElement`.

### 3.4. Attributes Must Be Written in the Right State

~~~java
writer.writeStartElement("account");
writer.writeAttribute("status", "active");
writer.writeCharacters("Nội dung");
writer.writeEndElement();
~~~

If you write characters first and then try to add an attribute afterwards, the start tag is already finalized; the writer may throw `IllegalStateException` or `XMLStreamException` depending on the condition/provider. Attributes always belong inside the element's **start tag**, never inside text.

`writeAttribute(localName, value)` writes an **unprefixed** attribute. For a namespaced attribute, use the appropriate overload taking a namespace alongside a valid prefix binding or enabled repairing namespaces.

## 4. Escaping: Preventing Invalid XML and Injection

A major reason to use a writer instead of string concatenation is that **the methods for character data and attribute values escape according to contract**.

### 4.1. Character Data

~~~java
writer.writeCharacters("Xin <chào> & Đặng");
~~~

The data is represented in serialized XML output with special characters escaped, for example:

~~~xml
Xin &lt;chào&gt; &amp; Đặng
~~~

`XMLStreamWriter.writeCharacters` must escape **`&`, `<`, `>`** per the interface contract rather than treating input as markup. When parsed back, the XML reader returns **`Xin <chào> & Đặng`** as data.

### 4.2. Attribute Values

~~~java
writer.writeAttribute("code", "A&B");
~~~

The result can be:

~~~xml
code="A&amp;B"
~~~

`writeAttribute` performs context-appropriate escaping for attributes (including double quotes when needed). Do not manually run a replace of `&` to `&amp;` before passing data to the writer: doing so easily causes **double escaping** and alters the original content.

### 4.3. Escaping Is Not Full XML Validation

Per the Oracle Javadoc, **`XMLStreamWriter` does not perform full well-formedness checking on inputs**; `XMLEventWriter` also **is not required to validate XML form**. Element/attribute names, event ordering, comment data, CDATA, and illegal XML characters still require validation.

**Never pass unvalidated user input directly as an XML name into `writeStartElement`.** `writeCharacters` protects text content; it does not turn an arbitrary string into a valid XML name. For documents/schemas with business constraints, validate inputs and parse outputs in tests.

### 4.4. CDATA Is a Representation Choice, Not a "Magic Escape"

~~~java
// Illustrative snippet:
writer.writeCData("A < B");
~~~

Normally this produces a CDATA section. However, CDATA **cannot contain the literal sequence `]]>` intact inside a single section**. `writeCData` is not an escape hatch for every situation. For uncontrolled client text, prefer **`writeCharacters`** and use CDATA only when a product has specific serialization requirements, with safe CDATA splitting if needed.

### 4.5. Comments and Processing Instructions

~~~java
writer.writeComment("generated document");
writer.writeProcessingInstruction("mode", "fast");
~~~

XML comments must not contain invalid sequences such as **`--`** inside them; processing instructions have their own rules for targets and data. Do not pass raw untrusted text into these APIs assuming the serializer will sanitize it. Use only controlled values or validate against the XML grammar.

Never call `writeDTD` on arbitrary user input. For application-generated XML, if DTDs are not needed, **do not emit a DTD**. XXE security primarily concerns **reading/parsing XML**, yet avoiding unintended external entity references on output is also sound policy.

## 5. XML Namespaces and `IS_REPAIRING_NAMESPACES`

XML namespaces separate the **display prefix** from the **actual namespace URI**. An XML name is defined by **namespace URI + local name**, while a prefix like `p` is a shorthand label that can differ across serializations.

Example:

~~~xml
<p:catalog xmlns:p="urn:demo">
  <p:item code="A&amp;B">Xin chào</p:item>
</p:catalog>
~~~

`p` is the prefix; `urn:demo` is the namespace URI. Another serializer could use `n1` instead of `p` with identical semantics as long as URI/name bindings match.

### 5.1. Default: Namespace Repairing Disabled

Standard property:

~~~java
XMLOutputFactory factory = XMLOutputFactory.newFactory();
factory.setProperty(
        XMLOutputFactory.IS_REPAIRING_NAMESPACES, Boolean.FALSE);
~~~

Per the Javadoc, **the default is `false`**, and the `javax.xml.stream.isRepairingNamespaces` property has **required** support in the configuration table.

In this mode, **the application is responsible for declaring valid namespace bindings**. When a prefixed name is needed, you can use:

~~~java
writer.writeStartElement("p", "catalog", "urn:demo");
writer.writeNamespace("p", "urn:demo");
writer.writeStartElement("p", "item", "urn:demo");
writer.writeCharacters("Xin chào");
writer.writeEndElement();
writer.writeEndElement();
~~~

Do not assume calling `setPrefix("p", "urn:demo")` on the writer automatically writes **`xmlns:p`** to the output when repairing is `false`. Prefix mappings in the writer and **serialized namespace declarations** are distinct concepts to understand; declare explicitly with `writeNamespace` or `writeDefaultNamespace` where needed, then parse the output to verify.

Calling an overload requiring a bound `namespaceURI` when no binding exists while **repairing=false** may throw `XMLStreamException`.

### 5.2. When repairing=true

~~~java
XMLOutputFactory factory = XMLOutputFactory.newFactory();
factory.setProperty(
        XMLOutputFactory.IS_REPAIRING_NAMESPACES, Boolean.TRUE);
~~~

The writer can then **automatically add namespace declarations, assign suitable prefixes, or resolve prefix conflicts** per the algorithm described in the Javadoc.

~~~java
// Illustrative snippet: writer created from a factory with repairing=true.
writer.writeStartElement("urn:repair", "root");
writer.writeAttribute("urn:repair", "id", "7");
writer.writeEndElement();
~~~

With this API, the writer can auto-generate a prefix for the namespaced attribute. **Do not hardcode expectations for specific prefixes**, because providers may choose different names, such as `zdef...`, `ns...`, or use a default namespace where appropriate.

### 5.3. Attributes and Default Namespaces Differ from Elements

Per XML Namespaces rules, **an unprefixed attribute does not automatically belong to the element's default namespace**. Therefore:

~~~xml
<item xmlns="urn:items" code="A"/>
~~~

the `item` element has namespace `urn:items`, but the `code` attribute **has no namespace**. If business rules require the attribute to have its own namespace, an explicit prefix is required:

~~~xml
<item xmlns="urn:items" xmlns:m="urn:meta" m:code="A"/>
~~~

With namespace repairing enabled, the library can add the required prefix/declaration for the attribute. Still, you must pass the **correct namespace URI** when calling the API.

### 5.4. Do Not Compare Serializations by Raw String When Only XML Semantics Matter

Two documents can represent identical XML content while differing in:

- Generated prefixes (`p` vs. `ns1`).
- Attribute quote styles.
- Empty-element syntax (`<e/>` vs. `<e></e>`).
- Whitespace/formatting.
- XML declaration style and ordering of namespace/attribute declarations.

When verifying business data, **parse the output and compare structure/namespace URIs/attributes/text**. If the application requires byte-for-byte identical XML (digital signatures or hashes), you need dedicated **canonicalization and charset policies**; StAX does not guarantee canonical XML.

## 6. XMLEventWriter and XMLEventFactory

`XMLEventWriter` accepts event objects from `javax.xml.stream.events`. It fits well when the application already reads/transforms XML at the event level or wants to construct events independently of calling numerous `write...` methods in order.

### 6.1. Creating an Event Writer

~~~java
XMLOutputFactory output = XMLOutputFactory.newFactory();
XMLEventFactory events = XMLEventFactory.newFactory();
XMLEventWriter writer = output.createXMLEventWriter(target);
~~~

`target` can be an application-owned `Writer`. `XMLEventFactory.newFactory()` creates `StartDocument`, `StartElement`, `EndElement`, `Characters`, `Attribute`, `Namespace`, etc.

### 6.2. Writing Sequentially with add

~~~java
// Illustrative snippet, writer and events already created.
writer.add(events.createStartDocument("UTF-8", "1.0"));
writer.add(events.createStartElement("", "", "user"));
writer.add(events.createStartElement("", "", "name"));
writer.add(events.createCharacters("Đặng & Lan"));
writer.add(events.createEndElement("", "", "name"));
writer.add(events.createEndElement("", "", "user"));
writer.add(events.createEndDocument());
writer.flush();
~~~

These events produce **an XML structure equivalent** to the cursor writer example. `createCharacters` carries text data and the output writer serializes it into properly XML-escaped text, though that does not guarantee the event writer enforces full structure/nesting validation.

### 6.3. Attributes and Namespaces in a StartElement Event

`XMLEventFactory` has a `createStartElement` overload accepting **iterators of attributes and namespaces**:

~~~java
writer.add(events.createStartElement(
        "p", "urn:demo", "catalog",
        java.util.List.of(
                events.createAttribute("version", "1")).iterator(),
        java.util.List.of(
                events.createNamespace("p", "urn:demo")).iterator()));
~~~

This example places the **namespace declaration directly on the `StartElement` event**. When the writer has `repairing=false`, this ensures the serialized XML output has a valid binding.

**Do not mix up parameter order:** `XMLStreamWriter.writeStartElement(prefix, localName, namespaceURI)` differs from `XMLEventFactory.createStartElement(prefix, namespaceURI, localName)`. This is a common mistake when switching from the cursor writer to the event writer.

### 6.4. Essential Events

| XMLEventFactory Method | Event |
| --- | --- |
| `createStartDocument(...)` | XML declaration / document start |
| `createEndDocument()` | Document end |
| `createStartElement(...)` | Opening tag, with attributes/namespaces if needed |
| `createEndElement(...)` | Closing tag |
| `createCharacters(...)` | Text |
| `createSpace(...)` | Whitespace event |
| `createAttribute(...)` | Attribute object |
| `createNamespace(...)` | Namespace declaration object |
| `createComment(...)` | Comment |
| `createProcessingInstruction(...)` | Processing instruction |
| `createCData(...)` | CDATA content event |

`XMLEventWriter` provides **`add(XMLEvent)`** and **`add(XMLEventReader)`**. With the reader overload, the implementation consumes events from the input until `hasNext()` is `false` and adds each event to the writer; this is a stream-copy utility, not a filter that automatically strips DTDs or sanitizes input.

### 6.5. Copying an Event Reader to an Event Writer

~~~java
// Illustrative snippet when XMLEventReader eventReader was created securely.
XMLEventWriter out = XMLOutputFactory.newFactory()
        .createXMLEventWriter(output);
try {
    out.add(eventReader);
    out.flush();
} finally {
    out.close();
}
~~~

**The input must be parsed by an `XMLInputFactory` configured with security policies**, alongside appropriate size/depth/event quotas. `add(eventReader)` does not automatically make a dangerous or invalid document valid.

Copying also does not guarantee **byte-for-byte identical** output: the parser/serializer may alter CDATA/text splitting, prefixes, whitespace, or the XML declaration. If exact byte signatures must be preserved, do not rely on generic parse-and-reserialize.

## 7. Encoding: Declaration Differing from Actual Bytes

One of the most common output bugs is writing an XML declaration with **`encoding="UTF-8"`** while actually writing bytes in a different charset.

`XMLStreamWriter.writeStartDocument(encoding, version)` **only describes the encoding in the XML declaration**; per the Javadoc, this method **does not set the charset on the underlying output**. The actual encoding must be established when creating the writer/sink.

### 7.1. Clear Approach with OutputStream

~~~java
// Illustrative snippet: Path destination is application-controlled.
try (java.io.OutputStream bytes =
        java.nio.file.Files.newOutputStream(destination)) {
    XMLOutputFactory output = XMLOutputFactory.newFactory();
    XMLStreamWriter xml = output.createXMLStreamWriter(bytes, "UTF-8");
    try {
        xml.writeStartDocument("UTF-8", "1.0");
        xml.writeStartElement("message");
        xml.writeCharacters("Xin chào Việt Nam 😀");
        xml.writeEndElement();
        xml.writeEndDocument();
        xml.flush();
    } finally {
        xml.close();
    }
}
~~~

**In this illustrative snippet**, the `OutputStream` is owned by the application's try-with-resources block. `XMLStreamWriter` is closed in `finally` and does not substitute for closing the `OutputStream`.

### 7.2. Using Writer with an Explicit Charset

~~~java
// Illustrative snippet with Path destination.
try (java.io.Writer sink =
        java.nio.file.Files.newBufferedWriter(
                destination, java.nio.charset.StandardCharsets.UTF_8)) {
    XMLStreamWriter xml = XMLOutputFactory.newFactory()
            .createXMLStreamWriter(sink);
    try {
        xml.writeStartDocument("UTF-8", "1.0");
        xml.writeStartElement("message");
        xml.writeCharacters("Đặng & Lan");
        xml.writeEndElement();
        xml.writeEndDocument();
        xml.flush();
    } finally {
        xml.close();
    }
}
~~~

Here the actual charset is determined by **`Files.newBufferedWriter(..., UTF_8)`**. With an in-memory `StringWriter`, data is Java characters; only when the `String` is later serialized to bytes does a concrete charset apply. If you write a UTF-8 XML declaration and later convert the `String` to bytes using a different charset, the contract breaks.

### 7.3. Why Not Use the Platform Default?

If you convert an XML `String` to bytes using **`getBytes()` without specifying a charset**, output may depend on the environment or fall out of sync with the protocol. Use **`StandardCharsets.UTF_8`** or the encoding required by the application specification.

When sending XML over HTTP/gRPC/files, keep **actual bytes**, **XML declaration**, and **Content-Type charset** consistent where the protocol applies. Never update only the declaration while forgetting the sink's encoding.

## 8. Complete Java 17+ Example: Cursor Writer, Event Writer, and Namespace Repair

The program **`StaxOutputDemo.java`** below runs standalone on the JDK without a DBMS or external libraries. It creates two XML documents with identical semantics:

- `streamDocument()`: uses `XMLStreamWriter`, manually declares namespace `p` with `repairing=false`, writes attributes and text with special characters, and writes an empty element.
- `eventDocument()`: uses `XMLEventFactory` + `XMLEventWriter` to create `StartElement`/`EndElement`/`Characters` events with the same content and namespace.
- `inspect(...)`: re-parses with a **securely configured `XMLStreamReader`** and extracts root, namespace URI, item text, attributes, and empty-element count.
- `repairedDocument()`: enables **`IS_REPAIRING_NAMESPACES=true`**, omits explicit prefixes, and lets the writer generate bindings for namespaced root and attribute.
- `main()`: verifies text/attribute escaping, semantic equality, and namespace repairing without relying on generated prefixes.

**Note on stdout:** The line `differentSerialization=true` is the result on **OpenJDK 24.0.2** because the two writers serialize empty elements differently. That **is not a portability contract**; another provider can easily produce identical raw XML strings while semantics remain valid. In cross-provider integration tests, assert `sameSemantics=true`, not that raw serializations always differ.

### 8.1. Single File: StaxOutputDemo.java

~~~java
import java.io.StringReader;
import java.io.StringWriter;
import java.util.List;
import java.util.Objects;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLEventFactory;
import javax.xml.stream.XMLEventWriter;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;

public final class StaxOutputDemo {
    private static final String NS = "urn:demo";
    private static final String TEXT = "Xin <chào> & Đặng 😀";

    record Report(String root, String item, String code, String version,
                  int emptyCount, String namespace) {}

    static String streamDocument() throws XMLStreamException {
        StringWriter target = new StringWriter();
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, Boolean.FALSE);
        XMLStreamWriter writer = factory.createXMLStreamWriter(target);
        try {
            writer.writeStartDocument("UTF-8", "1.0");
            writer.writeStartElement("p", "catalog", NS);
            writer.writeNamespace("p", NS);
            writer.writeAttribute("version", "1");
            writer.writeStartElement("p", "item", NS);
            writer.writeAttribute("code", "A&B");
            writer.writeCharacters(TEXT);
            writer.writeEndElement();
            writer.writeEmptyElement("p", "empty", NS);
            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }
        return target.toString();
    }

    static String eventDocument() throws XMLStreamException {
        StringWriter target = new StringWriter();
        XMLOutputFactory output = XMLOutputFactory.newFactory();
        XMLEventFactory events = XMLEventFactory.newFactory();
        XMLEventWriter writer = output.createXMLEventWriter(target);
        try {
            writer.add(events.createStartDocument("UTF-8", "1.0"));
            writer.add(events.createStartElement("p", NS, "catalog",
                    List.of(events.createAttribute("version", "1")).iterator(),
                    List.of(events.createNamespace("p", NS)).iterator()));
            writer.add(events.createStartElement("p", NS, "item",
                    List.of(events.createAttribute("code", "A&B")).iterator(),
                    List.of(events.createNamespace("p", NS)).iterator()));
            writer.add(events.createCharacters(TEXT));
            writer.add(events.createEndElement("p", NS, "item"));
            writer.add(events.createStartElement("p", NS, "empty"));
            writer.add(events.createEndElement("p", NS, "empty"));
            writer.add(events.createEndElement("p", NS, "catalog"));
            writer.add(events.createEndDocument());
            writer.flush();
        } finally {
            writer.close();
        }
        return target.toString();
    }

    static XMLInputFactory safeInputFactory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entity forbidden");
        });
        return f;
    }

    static Report inspect(String xml) throws XMLStreamException {
        XMLStreamReader reader = safeInputFactory()
                .createXMLStreamReader(new StringReader(xml));
        String root = null, item = null, code = null, version = null, ns = null;
        int empties = 0;
        try {
            while (reader.hasNext()) {
                int kind = reader.next();
                if (kind == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE forbidden");
                }
                if (kind != XMLStreamConstants.START_ELEMENT) continue;
                String local = reader.getLocalName();
                if ("catalog".equals(local)) {
                    root = local;
                    ns = reader.getNamespaceURI();
                    version = reader.getAttributeValue(null, "version");
                } else if ("item".equals(local)) {
                    code = reader.getAttributeValue(null, "code");
                    item = reader.getElementText();
                } else if ("empty".equals(local)) {
                    if (!reader.getElementText().isEmpty()) {
                        throw new XMLStreamException("Expected empty element");
                    }
                    empties++;
                }
            }
        } finally {
            reader.close();
        }
        return new Report(root, item, code, version, empties, ns);
    }

    static String repairedDocument() throws XMLStreamException {
        StringWriter target = new StringWriter();
        XMLOutputFactory factory = XMLOutputFactory.newFactory();
        factory.setProperty(XMLOutputFactory.IS_REPAIRING_NAMESPACES, Boolean.TRUE);
        XMLStreamWriter writer = factory.createXMLStreamWriter(target);
        try {
            writer.writeStartDocument("UTF-8", "1.0");
            writer.writeStartElement("urn:repair", "root");
            writer.writeAttribute("urn:repair", "id", "7");
            writer.writeEndElement();
            writer.writeEndDocument();
        } finally {
            writer.close();
        }
        return target.toString();
    }

    public static void main(String[] args) throws Exception {
        String cursorXml = streamDocument();
        String eventXml = eventDocument();
        Report cursor = inspect(cursorXml);
        Report events = inspect(eventXml);

        System.out.println("cursorEscapesText="
                + cursorXml.contains("Xin &lt;chào&gt; &amp; Đặng"));
        System.out.println("eventEscapesText="
                + eventXml.contains("Xin &lt;chào&gt; &amp; Đặng"));
        System.out.println("cursorEscapesAttribute="
                + cursorXml.contains("A&amp;B"));
        System.out.println("eventEscapesAttribute="
                + eventXml.contains("A&amp;B"));
        System.out.println("sameSemantics=" + cursor.equals(events));
        System.out.println("root=" + cursor.root());
        System.out.println("namespace=" + cursor.namespace());
        System.out.println("item=" + cursor.item());
        System.out.println("code=" + cursor.code());
        System.out.println("version=" + cursor.version());
        System.out.println("emptyCount=" + cursor.emptyCount());

        String repaired = repairedDocument();
        XMLStreamReader reader = safeInputFactory()
                .createXMLStreamReader(new StringReader(repaired));
        try {
            while (reader.hasNext()
                    && reader.next() != XMLStreamConstants.START_ELEMENT) {}
            System.out.println("repairNamespace=" + reader.getNamespaceURI());
            System.out.println("repairAttribute="
                    + reader.getAttributeValue("urn:repair", "id"));
        } finally {
            reader.close();
        }
        System.out.println("differentSerialization="
                + !Objects.equals(cursorXml, eventXml));
    }
}
~~~

### 8.2. Compiling and Running

Save the file with the exact name **`StaxOutputDemo.java`**. From the directory containing the file, using JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 StaxOutputDemo.java
java StaxOutputDemo
~~~

These commands also work in Windows PowerShell. No Maven, Gradle, JDBC driver, or libraries outside the JDK are needed.

### 8.3. Exact Verified Stdout

~~~text
cursorEscapesText=true
eventEscapesText=true
cursorEscapesAttribute=true
eventEscapesAttribute=true
sameSemantics=true
root=catalog
namespace=urn:demo
item=Xin <chào> & Đặng 😀
code=A&B
version=1
emptyCount=1
repairNamespace=urn:repair
repairAttribute=7
differentSerialization=true
~~~

**Compiled/executed on OpenJDK 24.0.2 with `--release 17`**, matching all **14 stdout lines** verbatim. `differentSerialization=true` is implementation-dependent, not a requirement across every provider.

### 8.4. Explaining the Checks

- **`cursorEscapesText=true`** and **`eventEscapesText=true`**: input text containing `<`, `>`, and `&` is output as properly XML-escaped text.
- **`cursorEscapesAttribute=true`** and **`eventEscapesAttribute=true`**: attribute value containing `&` was serialized with `&amp;`.
- **`sameSemantics=true`**: re-parsing both outputs produces identical `Report` records with matching root, item text, attributes, namespace, and count. This checks semantics, not raw strings.
- **`root=catalog`**, **`namespace=urn:demo`**: both writers create the root with the same expanded name.
- **`item=Xin <chào> & Đặng 😀`**: the parser decodes entity escaping and preserves Vietnamese Unicode/emoji.
- **`code=A&B`**: the attribute is returned in its original value, with no escaped sequence remaining in the Java value.
- **`version=1`**: metadata attribute is correct.
- **`emptyCount=1`**: both outputs contain one semantic empty element, even though serialized text may be `<p:empty/>` or `<p:empty></p:empty>`.
- **`repairNamespace=urn:repair`**: the repairing writer created the element in the correct namespace URI.
- **`repairAttribute=7`**: the attribute in `urn:repair` can be retrieved by namespace URI + local name without knowing the generated prefix.
- **`differentSerialization=true`**: only indicates that the writers on the tested JDK produced different text output. **Do not treat this line as a cross-provider invariant.**

### 8.5. Why Does inspect Use XMLStreamReader?

`inspect(...)` verifies XML by parsing it back from **`StringReader`**. Rather than just searching for literal substrings in the output, it reads **root, namespace, attributes, leaf text, and empty-element count**. This is a useful pattern when writing **unit/integration tests for XML serializers**.

The test's input factory enables key protections to block **DTDs/external entities**. In production, also enforce XML size, element depth, schema validation, and security behavior of the real provider. The demo's `inspect` function omits quotas because the input is tiny and program-generated.

### 8.6. What Did the Test Prove and Not Prove?

**Proven on JDK 24.0.2:**

- The code uses Java APIs available at target `--release 17`.
- Cursor and event outputs produce identical XML semantics for self-constructed input.
- Text and attributes perform required escaping.
- Namespace repairing creates valid expanded names.
- Writers are explicitly closed in `finally`, leaving no app-managed resources open in the in-memory example.

**Not proven:**

- That every other provider serializes identically byte-for-byte.
- That writers automatically validate all XML names, comments, CDATA, or control characters.
- That file/network storage across all charsets or I/O failures is safe.
- That parsing untrusted input across every runtime/provider shares identical settings.
- That `XMLEventWriter` always performs better or worse than `XMLStreamWriter`.
- That large output uses O(1) RAM if the application chooses `StringWriter`.

`StringWriter` in the demo intentionally holds the entire XML in memory for short comparisons; production code generating large XML must write to a genuinely streaming `OutputStream`/`Writer`, with limits and file-atomicity policies.

## 9. `flush()`, `close()`, and Underlying Output Ownership

Both `XMLStreamWriter` and `XMLEventWriter` provide:

~~~java
writer.flush();
writer.close();
~~~

**`flush()`** pushes buffered data down to the output mechanism. It **does not end the XML document**, does not close the writer, and does not guarantee durable storage on disk.

**`close()`** frees writer resources. For `XMLStreamWriter`, the Javadoc specifies that `close()` **must not close the underlying output stream**. For `XMLEventWriter`, the contract states it frees resources associated with the writer; thus the application should **manage the underlying `Writer`/`OutputStream` according to its own ownership**, without relying on implementation-specific side effects.

### 9.1. Writer Interfaces on Java 17

In **Java 17**, `XMLStreamWriter` and `XMLEventWriter` have a `close()` method but **are not `AutoCloseable` for direct use like `try (XMLStreamWriter w = ...)`**. Therefore, the main example uses:

~~~java
XMLStreamWriter xml = factory.createXMLStreamWriter(sink);
try {
    // Write the document.
} finally {
    xml.close();
}
~~~

Java's underlying `Writer` or `OutputStream` is `AutoCloseable`, so an **outer** `try-with-resources` block can be used.

Note that if `xml.close()` also throws `XMLStreamException` in `finally`, it can mask an earlier exception unless an exception policy is in place. For critical applications, preserve the **primary failure** and attach cleanup failures as **suppressed exceptions** or report them separately per architecture.

### 9.2. Opening Files and Exporting Safely

A sensible file flow:

~~~text
Validate destination and quota
       │
       ▼
Create temporary file in an allowed directory
       │
       ▼
Open OutputStream/Writer with explicit charset
       │
       ▼
XMLOutputFactory → XMLStreamWriter or XMLEventWriter
       │
       ▼
Write complete XML, flush, close writer
       │
       ▼
Close underlying stream
       │
       ▼
Validate artifact if required by business rules
       │
       ▼
Atomic move/publish when supported by filesystem
       │
       ▼
Clean up temp file on error
~~~

Do not write files to paths supplied arbitrarily by users without validation, and do not leave temporary files containing sensitive data behind after failed requests. When output is sent over the network, manage backpressure, timeouts/cancellation, and client disconnects.

### 9.3. Streaming Does Not Automatically Bound Memory

When a writer writes to a `StringWriter`, the entire output remains on the heap. When writing directly to a file/socket `OutputStream` or buffered `Writer`, the application **can** avoid materializing the whole document, though providers still maintain buffers and internal structures. Measure memory with real payloads rather than inferring it from API names.

If an application must generate multi-GB XML, pull input in streaming batches, serialize incrementally, avoid collecting all objects into a large `List` or `String` beforehand, enforce quotas, and handle mid-stream errors.

## 10. XML Security on Both Write and Read Sides

### 10.1. Write Side: Output Encoding and Structure

- **Do not manually concatenate XML strings** from user-supplied data when a serializer is available.
- Use `writeCharacters` or `createCharacters` for **text**, and `writeAttribute`/`createAttribute` for **attribute values**.
- Validate **element/attribute names and namespace URIs** against the application schema.
- Do not pass unvalidated strings into `writeCData`, `writeComment`, `writeProcessingInstruction`, `writeDTD`, or entity references.
- Ensure **XML well-formedness, proper nesting, and exactly one root**, re-parsing when necessary.
- Cap output size and content depth to prevent denial of service from inputs that amplify output disproportionately.
- Secure file paths/temp files/logging; do not log full XML containing secrets/PII.

### 10.2. Read Side: XXE and XML Bombs

If `XMLEventReader` or `XMLStreamReader` reads XML from an untrusted source before feeding it to a writer:

~~~java
// Illustrative input factory snippet blocking external access.
XMLInputFactory input = XMLInputFactory.newFactory();
input.setProperty(XMLInputFactory.SUPPORT_DTD, false);
input.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
input.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
input.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External entity forbidden");
});
~~~

**Do not silently ignore `setProperty` failures** if the provider does not support a required policy. Sensitive applications must fail closed and test with XML containing `DOCTYPE`/internal/external entities in a safe environment. Also enforce byte limits, element depth, entity expansion, and processing time limits as appropriate.

**Output escaping does not prevent XXE on input.** An event writer merely writes the events it receives; if the input parser has already opened external entities, the damage can occur **before the writer ever emits data**.

### 10.3. Do Not Treat Event Copy as a Sanitizer

~~~java
// Illustrative snippet:
out.add(eventReader);
~~~

This overload is merely a convenience to copy an event stream. It does not replace an XML **validation/sanitization/whitelisting** policy. If a pipeline must keep only certain elements/attributes, build a filter at the event parsing/transform layer, validate names/values, and emit valid schema-compliant output.

## 11. Debugging Errors When Writing XML

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `XMLStreamException` due to unbound prefix | `Repairing=false` yet namespace URI lacks a binding | `writeNamespace`/`writeDefaultNamespace` or `repairing=true` |
| Right element name but wrong namespace | Incorrect prefix/URI mapping | Re-parse and compare expanded names |
| `IllegalStateException` when writing attribute | Attribute written after text/child was written | Write attributes while the start tag is still open |
| XML output not well-formed | Wrong event order or unbalanced end tags | Balance structure; parse output |
| Text contains `&amp;amp;` | Manually escaped beforehand and escaped again by writer | Pass raw text into `writeCharacters` |
| Attribute contains strange characters | Raw markup used or improper manual escaping | Use `writeAttribute`, validate names |
| CDATA breaks XML | Text contains the `]]>` sequence | Use `writeCharacters` or split CDATA safely |
| Random namespace prefix | `Repairing=true` may auto-generate prefixes | Compare URI/local name, do not hardcode raw output |
| Partial output only | Missing `flush`/`close` or I/O error | Write end document, `flush`/`close`, handle `IOException` |
| Wrong XML declaration encoding | Sink charset differs from declaration | Create writer with real UTF-8 and write matching declaration |
| Writing to `StringWriter` causes OOM | Keeping entire output in RAM | Stream via `OutputStream`/`Writer` with quotas |
| SAX/DOM/JAXP `Result` unsupported | Optional provider feature | Use supported `Writer`/`OutputStream` overloads |
| Event writer produces different XML than cursor | Different lexical serialization | Compare semantics after parsing |
| Event copy contains malicious DTD | Insecure input factory or missing validation | Disable DTD/entities, inspect events |
| Writer `close` masks prior write error | `finally` cleanup exception | Preserve primary, add suppressed per policy |
| XML written to wrong/over-privileged path | Output destination unvalidated | Allowlist path, use temp file/atomic publish |
| New provider produces different output | JAXP service-provider resolution | Integration test on deployed JDK/provider |

### 11.1. Debugging in Order

1. Identify whether the actual writer is **`XMLStreamWriter`** or **`XMLEventWriter`** and which provider came from the factory.
2. Check `IS_REPAIRING_NAMESPACES` and when it was configured.
3. Verify each element is properly opened and closed.
4. Verify attributes/namespaces are written before character content.
5. Inspect namespace URI and `localName` using a parser rather than eyeballing prefixes.
6. Verify text/attribute escaping and sink encoding.
7. Verify `writeEndDocument`/`createEndDocument` was called followed by proper `flush`/`close`.
8. Check whether the underlying output stream is closed by its owner.
9. If reading input XML, verify `XMLInputFactory` DTD/XXE security.
10. If errors occur only on large XML, measure buffering, output quotas, and I/O timeouts.
11. If errors vary by environment, compare provider/JDK versions and input/output encodings.
12. If parser validation fails, retain safe diagnostics without logging raw PII documents.

## 12. Designing Tests for XML Writers

| Test | Expected Result |
| --- | --- |
| Basic cursor writer | Valid XML declaration, root, children, and end tags |
| Basic event writer | Identical XML semantics after parsing |
| Text with `<`, `>`, and `&` | Escaped on serialization, round-trips to original text |
| Attribute with `&`/quotes | Properly escaped, `getAttributeValue` returns original value |
| Vietnamese and emoji | No Unicode corruption with UTF-8 |
| Empty element | Counted accurately and parsed across both lexical forms |
| Manual prefix | Valid `xmlns:p` when `repairing=false` |
| `Repairing namespaces=true` | Correct expanded names, independent of generated prefix |
| Namespaced attribute | Read back by URI/local name |
| Different factory provider | Does not assume identical raw serialization |
| `writeCharacters` on input containing markup | Input treated as text, not XML tags |
| Invalid element name | Rejected by validation policy or caught by re-parse |
| CDATA containing `]]>` | Application controls/rejects/splits cleanly |
| Comment `--` | Input validation blocks invalid comments |
| Encoding mismatch | Test catches XML declaration differing from actual bytes |
| `flush`/`close` | Output complete and underlying stream ownership respected |
| Mid-write I/O failure | Incomplete file cleaned up, primary exception preserved |
| Large payload | Memory/throughput within quota |
| `EventReader`→`EventWriter` pipeline | Events copied accurately without opening XXE |
| Multiple threads | Does not share a mutable writer lacking thread-safety guarantees |
| JAXP `Result` overload | Does not assume providers must support it |

### 12.1. Testing Semantics Instead of Raw Bytes

When business logic cares about XML document data, verify:

- Root `localName` + `namespaceURI`.
- Child elements in meaningful order.
- Attributes by `QName`/namespace.
- Character text after decoding XML escaping.
- Element counts and empty-element semantics.
- Whitespace where schema-significant.
- XML declaration/encoding contract, if important.
- Absence of DTDs/external entities per policy.

If a **canonical byte representation** is needed for XML signatures/hashing, parsing and re-serializing with StAX alone is insufficient. Standard XML canonicalization and signing must be defined explicitly.

## 13. Self-Practice Exercises

1. Run the program and explain why `sameSemantics=true` while `differentSerialization=true` on the tested JDK.
2. Add `<p:price currency="VND">100</p:price>` using both cursor and event writers and compare after parsing.
3. Change `TEXT` to `Đặng & Lan <Tốt>`; verify escaping and round-trip.
4. Add an attribute value containing double quotes; verify `writeAttribute` escaping.
5. Disable repairing and attempt to write a namespaced attribute with an unbound URI; observe the `XMLStreamException` on your provider.
6. Enable repairing and compare **namespace URIs** without relying on generated prefixes.
7. Compare `writeEmptyElement` with a `writeStartElement`/`writeEndElement` pair in parse results.
8. Use `XMLEventFactory.createComment` and `createProcessingInstruction` with valid data.
9. Create an event reader from safe XML, pass it to `XMLEventWriter.add(eventReader)`, and re-parse the output.
10. Test `writeCharacters("<admin>true</admin>")` and verify it does not become an `admin` element.
11. Use a UTF-8 `OutputStream`/`Writer` to write a document to a temp file and verify emoji round-trip.
12. Intentionally choose a charset mismatching the XML declaration and test that the parser reports an error or reads corrupted content; never use production data.
13. Call an attribute method after character data and observe the exception on the provider in use.
14. Design a helper `writeXmlSafely(OutputStream, Consumer<XMLStreamWriter>)` with clear sink ownership and cleanup failure handling.
15. Generate a document with nested elements and enforce depth and node-count limits.
16. Create a separate XML schema validation test for output documents; remember writers do not validate the full grammar.
17. Write output files via a temp file followed by atomic rename when supported by the filesystem.
18. Profile `StringWriter` vs. `BufferedOutputStream` for large XML, keeping provider buffering in mind.
19. Try another JAXP provider and compare semantics; do not treat generated namespace prefixes as fixed.
20. Write a unit test against XXE for the input factory before using an event-copy pipeline.

## 14. Production Readiness Checklist

- [ ] Use `XMLOutputFactory.newFactory()` or `newDefaultFactory()` per an explicit provider policy.
- [ ] Choose `XMLStreamWriter` for cursor-style; `XMLEventWriter` + `XMLEventFactory` for event-style.
- [ ] Do not use deprecated overloads for provider lookup when current APIs exist.
- [ ] Configure `IS_REPAIRING_NAMESPACES` before creating the writer.
- [ ] Understand that `repairing=false` is the default and valid bindings must be declared.
- [ ] Check namespaces by URI + localName, never raw prefix.
- [ ] For namespaced attributes, use the right overload and prefix/repairing.
- [ ] Balance start/end elements and handle empty elements properly.
- [ ] Write attributes/namespaces inside the start tag before moving to the body.
- [ ] Write user text with `writeCharacters`/`createCharacters`, never raw XML concatenation.
- [ ] Never double-escape `&` or markup characters.
- [ ] Validate XML names, comments, CDATA, and processing instructions not fully checked by the writer.
- [ ] Match XML declaration encoding with the actual sink charset.
- [ ] Close writers with `close` and `flush` as needed; close the underlying stream separately.
- [ ] Do not treat `flush` as `fsync`/durable storage or `close` as a commit.
- [ ] Handle I/O failures, cleanup failures, and partial output.
- [ ] Enforce size/depth/attribute/event quotas and cancellation.
- [ ] Write files/responses to approved locations and clean up temp output on error.
- [ ] When accepting XML input, lock down DTD/external entities and test provider security.
- [ ] Do not treat `XMLEventWriter.add(XMLEventReader)` as a sanitizer.
- [ ] Unit/integration test semantic round-trips, plus exact bytes where required by contract.
- [ ] Do not extrapolate performance or serialization details from one provider to all providers.
- [ ] Rely only on knowledge and APIs still supported in current JDKs.

## Conclusion

**`XMLOutputFactory`** is the entry point for configuring and creating StAX's two output writers. **`XMLStreamWriter`** writes XML via cursor-state `write...` methods, fitting cases where the application builds documents directly. **`XMLEventWriter`** writes via `XMLEvent` objects from `XMLEventFactory`, fitting event-oriented transformations and pipelines.

Both require **valid structure, namespace bindings, escaping, and matching encoding**, along with **`flush`/`close` respecting ownership**. Enabling **`IS_REPAIRING_NAMESPACES`** helps the writer add or repair namespace prefixes/declarations, but does not remove the need to supply accurate namespace URIs and local names. For untrusted external data, enforce parser security on the read side; for generated data, verify XML using **round-trip parse tests**.

**Current, valid official references:**

- [XMLOutputFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html)
- [XMLOutputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html)
- [XMLStreamWriter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html)
- [XMLEventWriter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventWriter.html)
- [XMLEventFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventFactory.html)
- [XMLEvent — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/XMLEvent.html)
- [XMLInputFactory — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLStreamReader — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html)
- [JAXP Security Guide — Java SE 17](https://docs.oracle.com/en/java/javase/17/security/java-api-xml-processing-jaxp-security-guide.html)
