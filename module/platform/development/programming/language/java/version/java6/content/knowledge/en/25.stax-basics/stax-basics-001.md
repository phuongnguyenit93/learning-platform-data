# JSR 173 and Pull-Based XML Processing with StAX (Java 17+)

## 1. What Problem Does StAX Solve?

When working with XML, an application may need to traverse a large document while extracting only a few elements such as product codes, prices, book titles, or a set of transactions. If you always build the entire DOM tree before looking up data, the program can consume unnecessary amounts of memory. If you use SAX, the parser continuously **pushes callbacks** to the application, which can sometimes make control flow difficult to follow.

**StAX — Streaming API for XML** — provides a **pull parsing** model: the application itself calls `next()` / `nextEvent()` to request the next XML event, deciding when to read, what state to keep, and when to stop. StAX also supports **sequential XML writing** using `XMLStreamWriter` or `XMLEventWriter`.

StAX originated from **JSR 173**, approved in 2004. JSR 173 has held **Withdrawn** status in the JCP since 2016 **because standalone StAX distributions ceased to be maintained separately** after the technology stabilized and was integrated into the Java SE platform. This **does not mean the StAX API was removed or deprecated**. In Java 17+ and Java SE 25, StAX remains in the **`java.xml` module** and **`javax.xml.stream`** package, usable directly without downloading legacy standalone StAX JARs. The JSR represents the **origin and API design**; when programming today, follow the **Java SE Javadoc**.

Situations where StAX is a good fit:

- Reading many repeating elements from XML without retaining the whole tree.
- Extracting selected fields and processing sequentially in document order.
- Writing XML sequentially from domain object data.
- Processing an XML stream on demand by the application: read one item, validate, process/pass to a consumer, then read the next item.
- Integrating with JAXP's `StAXSource`/`StAXResult` or libraries that support StAX.
- Controlling parser and external resource policies before parsing untrusted data.

**Three core distinctions:** StAX is **pull** (the application fetches events), SAX is **push** (the parser invokes handlers), and DOM is a **tree model** (a materialized document structure). StAX is not an ORM, is not an XML schema validator by default, and does not automatically protect against XXE if the factory/driver or XML resolver is improperly configured.

## 2. Pull vs. DOM and SAX

| Property | DOM | SAX | StAX |
| --- | --- | --- | --- |
| Model | Builds a `Document`/`Node` tree | Parser emits `ContentHandler` callbacks | Application requests events via `next` |
| Who drives the next event? | No direct stream traversal; tree already built | Parser actively invokes callbacks | **Application actively pulls** |
| Memory | Proportional to the created XML tree | Typically small if handler does not accumulate | Typically small if caller processes/discards events |
| Random access / node modification | Convenient | No, must track state manually | No, forward-only stream |
| Read partially and stop | Possible only after parsing the whole document | Requires designing an abort callback | Can stop calling `next()` and close reader/source |
| Integration with business loop | Traverse existing tree | Business code split across callbacks | Easy to write a `while` loop or sub-element helper |
| Security | Depends on DOM parser factory | Depends on SAX parser factory | Depends on StAX input factory and resolver |
| Writing XML | DOM+Transformer, DOM APIs | SAX event producer/Result | `XMLStreamWriter` / `XMLEventWriter` |
| Actual memory cost | Tree + data | Parser + data retained by handler | Parser + data accumulated by application |

**Do not claim StAX is always O(1) memory in every application.** If the parser is in streaming mode and the application keeps only small state, memory is typically close to XML depth/buffers; however, calling `getElementText()` on an element containing hundreds of MB of text, or adding all parsed objects into an `ArrayList`, still increases memory usage. DTD/entity expansion, driver buffering, and provider implementations also affect memory. You must enforce input limits and measure against real workloads.

### The Pull Processing Flow

~~~text
XML Source (Reader / InputStream)
         │
         ▼
Configured XMLInputFactory
         │
         ▼
XMLStreamReader  (positioned at START_DOCUMENT)
         │
         ├── app: hasNext()?
         ├── app: next() -> START_ELEMENT <book>
         ├── app: read localName, namespace, attributes
         ├── app: next() -> CHARACTERS / START_ELEMENT ...
         ├── app: process one record
         └── app: continue or stop and close()
~~~

**Code structure advantage:** parse state can live in local variables or a sequential state machine without being scattered across callback methods. However, you must actively handle nested elements, whitespace, namespaces, DTD/security, and stream termination — the parser does not automatically convert arbitrary XML into domain objects.

## 3. StAX Interfaces Still Used in Java 17+

| Category | Java API | Role |
| --- | --- | --- |
| Input factory | `XMLInputFactory` | Creates stream/event readers from an XML source |
| Cursor reader | `XMLStreamReader` | Forward-only API, accesses the **current event** via getters |
| Event reader | `XMLEventReader` | Iterator API returning `XMLEvent` objects |
| Output factory | `XMLOutputFactory` | Creates stream/event writers |
| Cursor writer | `XMLStreamWriter` | Writes document, elements, attributes, namespaces, text |
| Event writer | `XMLEventWriter` | Adds `XMLEvent` objects to the output |
| Event models | `XMLEvent`, `StartElement`, `EndElement`, `Characters`, `Attribute` | Objects describing XML events |
| Event factory | `XMLEventFactory` | Creates events to pass to `XMLEventWriter` |
| Common constants | `XMLStreamConstants` | `START_DOCUMENT`, `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, ... |
| Failure | `XMLStreamException` | Parsing errors, non-well-formed XML, unsupported constraints |
| Resolver | `XMLResolver` | Defines how XML resources are resolved; must restrict external access |
| Warning reporter | `XMLReporter` | Callback reporting non-fatal errors/warnings per provider |

These APIs reside in `java.xml`, not an external `javax.xml.stream` library that needs to be added from Maven for typical Java 17+ applications. The package name **`javax.xml.stream` remains valid in Java SE 25**; do not mechanically rename it to `jakarta.xml.stream`.

Illustrative factory usage:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
XMLStreamReader stream = inputFactory.createXMLStreamReader(reader);
~~~

This is an **in-method snippet** with an already-open `java.io.Reader reader`; it requires importing `javax.xml.stream.*` and handling `XMLStreamException`. **Do not use this default factory for untrusted XML without security configuration.** In the complete runnable example below, we use a factory with an explicit policy: disabling DTD, external entities, and external DTD access.

### `newFactory()` and `newDefaultFactory()`

`XMLInputFactory.newFactory()` can select an implementation via JAXP lookup/service provider rules, which is suitable when the application allows a StAX provider other than the JDK's. `XMLInputFactory.newDefaultFactory()` requests the JDK's built-in default implementation, avoiding provider discovery dependencies when a clearer path is desired. Both are modern factory creation APIs, but **neither certifies that the parser is already secure**; the application must still configure and verify the exact properties required.

Similarly, `XMLOutputFactory.newFactory()` and `newDefaultFactory()` are used to create writer factories. Do not hardcode internal `com.sun.xml.internal.*` classes or attempt to download outdated standalone StAX JARs: internal classes are not a supported public contract.

## 4. Cursor API: `XMLStreamReader` and the Current Event

With `XMLStreamReader`, a newly created reader is typically positioned at the **`START_DOCUMENT`** event. Most information is queried from the **current event**; calling `next()` advances to the next event and returns its event type.

~~~java
XMLStreamReader xml = factory.createXMLStreamReader(reader);
try {
    System.out.println(xml.getEventType() == XMLStreamConstants.START_DOCUMENT);

    while (xml.hasNext()) {
        int event = xml.next();
        switch (event) {
            case XMLStreamConstants.START_ELEMENT -> {
                System.out.println(xml.getLocalName());
            }
            case XMLStreamConstants.CHARACTERS -> {
                System.out.println(xml.getText());
            }
            case XMLStreamConstants.END_ELEMENT -> {
                System.out.println("/" + xml.getLocalName());
            }
            default -> { /* May be COMMENT, PI, DTD, SPACE... */ }
        }
    }
} finally {
    xml.close();
}
~~~

This is an **in-method illustrative snippet** with a configured `factory` and an open `reader`, not a standalone Java file. The reader only moves forward; you cannot call `previous()` to go back to an earlier event.

**State before and after `next()`:** when `xml.next()` is called, the current event changes. Getters such as `getLocalName()` or `getAttributeCount()` are valid only on appropriate event types; calling them while positioned at `CHARACTERS` may throw `IllegalStateException`. When reading attributes, process them **immediately at `START_ELEMENT`**, before calling `next()` again.

### Basic Event Types

| Event | When It Occurs | What to Read |
| --- | --- | --- |
| `START_DOCUMENT` | Start of the document | Encoding/version if provided by the provider |
| `START_ELEMENT` | Opening tag `<book>` | `getName`, `getLocalName`, `getNamespaceURI`, attributes |
| `CHARACTERS` | Text between tags | `getText`, `isWhiteSpace` |
| `SPACE` | Whitespace reported separately when applicable | May be ignored if allowed by schema |
| `CDATA` | A CDATA section, depending on coalescing/parser | `getText` |
| `END_ELEMENT` | Closing tag `</book>` | `getLocalName`, namespace |
| `COMMENT` | XML comment | Process only if business logic requires |
| `PROCESSING_INSTRUCTION` | Processing instruction | Accept only if needed and validated |
| `DTD` | DTD declaration | Usually **rejected** for untrusted XML |
| `ENTITY_REFERENCE` | Entity reference (depends on configuration) | Do not resolve external entities automatically |
| `END_DOCUMENT` | End of document | Terminate parsing |

On some implementations, adjacent text may be split across multiple `CHARACTERS` events; never assume "each element always has exactly one `CHARACTERS` event." `XMLInputFactory.IS_COALESCING` can change text/CDATA merging behavior, but it **does not change** whether an element has nested children or attributes/namespaces.

### `getElementText()` for Text-Only Elements

When the current event is `START_ELEMENT` of an element containing no nested elements, you can call:

~~~java
if (xml.getEventType() == XMLStreamConstants.START_ELEMENT
        && "title".equals(xml.getLocalName())) {
    String title = xml.getElementText();
    // Current event is now at END_ELEMENT of <title>.
}
~~~

`getElementText()` reads the text content and combines text sections into a single `String`. It **requires the current event to be `START_ELEMENT`**; after a successful call, the reader stands at the **corresponding `END_ELEMENT`**. If there is a nested `START_ELEMENT` inside, the method throws `XMLStreamException` because the element is no longer text-only. If the text is very large, `getElementText()` materializes the entire content into a `String`; when memory must be bounded, iterate over `CHARACTERS` in chunks with a limit.

**Cursor control trap:** do not unconditionally call `next()` after `getElementText()` if the outer loop also calls `next()` on its own; you may skip an important event. In the complete example, the helper loop accounts for `getElementText()` consuming through `END_ELEMENT` and continues from the right place afterward.

### How `nextTag()` Differs from `next()`

~~~java
int type = xml.nextTag();
if (type == XMLStreamConstants.START_ELEMENT) {
    String name = xml.getLocalName();
}
~~~

`nextTag()` skips allowed whitespace text, comments, and processing instructions to find the next **`START_ELEMENT`** or **`END_ELEMENT`**. If it encounters **non-whitespace** text (mixed content), it may throw `XMLStreamException`; do not use `nextTag()` everywhere when the XML contains free-form prose.

`next()` is more general and is used when reading text/CDATA/processing instructions, or when you need to inspect DTD events yourself. Both `next()` and `nextTag()` can encounter malformed XML errors or disallowed external content as the parser reads further.

### Attributes Are Read Only on `START_ELEMENT`

~~~java
if (xml.getEventType() == XMLStreamConstants.START_ELEMENT) {
    String id = xml.getAttributeValue(null, "id");
    for (int i = 0; i < xml.getAttributeCount(); i++) {
        System.out.println(xml.getAttributeLocalName(i) + "="
                + xml.getAttributeValue(i));
    }
}
~~~

This is an in-method illustrative snippet with `xml`. `getAttributeValue(null, "id")` retrieves an attribute **not belonging to a namespace** with local name `id`; it is **not** the content of `<id>...</id>`. For a namespaced attribute, pass the exact namespace URI. A default namespace declared on an element **does not automatically apply to unprefixed attributes** under XML Namespaces.

## 5. Namespaces and XML Names: Prefix Is Not Identity

Suppose we have:

~~~xml
<catalog xmlns="urn:demo:catalog">
  <book id="b1">
    <title>Java &amp; XML</title>
  </book>
</catalog>
~~~

With a namespace-aware parser:

- `getLocalName()` on `<book>` is `"book"`.
- `getNamespaceURI()` is `"urn:demo:catalog"`.
- `getPrefix()` is typically `""` or the corresponding prefix string.
- `getAttributeValue(null, "id")` returns `"b1"` because the `id` attribute has no namespace.
- The parsed text of `title` is `"Java & XML"`; the predefined entity `&amp;` has been converted to the `&` character.
- Do not check namespaces by comparing literal prefixes like `c` or `ns1`: prefixes can vary while XML semantics remain equivalent.

If the XML is rewritten as:

~~~xml
<c:catalog xmlns:c="urn:demo:catalog">
  <c:book id="b1"><c:title>Java &amp; XML</c:title></c:book>
</c:catalog>
~~~

The application should recognize the same structure when **localName + namespace URI** match, even if the prefix changes. `QName` represents a namespace-qualified name; for the StAX event API, use `StartElement.getName()` to obtain a `QName`.

**Do not** disable namespace-awareness merely for the convenience of matching the name `"book"` if namespaces matter in the data. A payload with the same `localName` but a malicious or different business schema namespace could be invalid.

### Simple Tree with Nested Child Elements

Given the XML:

~~~xml
<book xmlns="urn:demo:catalog">
  <title><em>Java</em> &amp; XML</title>
</book>
~~~

`getElementText()` is **not suitable** for reading `title` because it contains a child element `<em>`. You need a state machine tracking **element depth**, or a parser supporting mixed content. Do not catch `XMLStreamException` and ignore nested children if business requirements demand preserving the exact text content.

## 6. `XMLEventReader`: Pulling Events as Objects

Alongside the cursor API, `XMLEventReader` returns each `XMLEvent`:

~~~java
XMLEventReader events = factory.createXMLEventReader(reader);
try {
    while (events.hasNext()) {
        XMLEvent event = events.nextEvent();
        if (event.isStartElement()) {
            StartElement start = event.asStartElement();
            System.out.println(start.getName().getLocalPart());
        }
    }
} finally {
    events.close();
}
~~~

This is an in-method illustrative snippet requiring imports for `XMLEventReader`, `XMLEvent`, `StartElement`, a hardened `factory`, and an open `Reader reader`. Event objects allow code to pass events to other consumers or inspect additional metadata such as namespaces/attributes when the event type matches.

### How Do the Cursor API and Event API Differ?

| `XMLStreamReader` | `XMLEventReader` |
| --- | --- |
| Getters inspect the parser's **current event** | `nextEvent()` returns an object representing the event |
| `getEventType()`/`next()` | `peek()`, `nextEvent()`, `nextTag()` |
| Typically fewer object allocations with cursor style | Typically easier to pass event objects across layers |
| Must read attributes/text before the reader moves past the current event | Can inspect the retrieved event according to the event object contract |
| Suited for high-performance loops and state machines | Suited for event processing, filtering/transform pipelines |

Do not claim the event API is "always exactly N times slower": it depends on the implementation and workload. Choose based on code clarity and real measurements.

### `peek()` and `nextEvent()`

`peek()` lets you inspect the **next event** without consuming it, which is useful when deciding how to continue parsing. `nextEvent()` consumes and returns the event; `hasNext()` checks whether more events remain. `XMLEventReader.nextTag()` skips certain ignorable events and returns the next start/end element, but can still throw `XMLStreamException` if it encounters non-whitespace text.

With `XMLEventReader`, `event.asStartElement().getAttributeByName(new QName("id"))` can read the `id` attribute. `new QName("id")` creates a QName with no namespace; if the attribute has a namespace, you must specify the namespace URI. `event.asCharacters().getData()` retrieves the text of a `Characters` event; multiple consecutive text events may still need controlled concatenation.

### When to Choose Which Model?

If you only need to stream through millions of `<record>` elements, `XMLStreamReader` usually makes it easier to avoid excess allocations. If you need to pass/write events, build pipelines, or integrate with `XMLEventWriter`, `XMLEventReader` is useful. **Both APIs are pull-based**, not SAX callbacks.

## 7. Complete Java 17+ Program: Read, Write, Round-Trip, and Block DTD

The following example is **a single runnable Java file** requiring only JDK 17+; no Maven, database, network, or external XML libraries are needed. The program uses:

1. `XMLInputFactory.newDefaultFactory()` with namespace-awareness enabled, `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, `ACCESS_EXTERNAL_DTD=""`, and a resolver that rejects external XML resources.
2. `XMLStreamReader` traversing the XML catalog, reading `book`/`title`/`price`, extracting the `id`/`currency` attributes, and converting to `BigDecimal`.
3. `XMLEventReader` counting the number of `book` `START_ELEMENT` events.
4. `XMLOutputFactory.newDefaultFactory()` and `XMLStreamWriter` writing XML back out, properly escaping `&` and declaring namespaces.
5. Re-reading the written XML and verifying that the domain object values are unchanged.
6. Testing a payload containing `DOCTYPE`/external entity; the securely configured parser or DTD event check rejects it.

**Demo limitations:** the XML input is a trusted literal in source code, so no size-limiting reader is needed. For untrusted input in production, you must enforce **payload-size, nesting-depth, item-count, and text-length limits**; the example does not prove that every parser provider implements identical DTD-blocking behavior, only verifying the built-in JDK provider that was run. Any XML processing outside JDK boundaries must be tested separately.

Create the file **`StaxPullDemo.java`** with the following Java 17 code:

~~~java
import java.io.StringReader;
import java.io.StringWriter;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;
import javax.xml.stream.events.XMLEvent;

public final class StaxPullDemo {
    private static final String NS = "urn:demo:catalog";
    private static final String INPUT = """
            <?xml version="1.0" encoding="UTF-8"?>
            <catalog xmlns="urn:demo:catalog">
              <book id="b1">
                <title>Java &amp; XML</title>
                <price currency="USD">12.50</price>
              </book>
              <book id="b2">
                <title>Ti\u1EBFng Vi\u1EC7t \uD83D\uDE00</title>
                <price currency="VND">99</price>
              </book>
            </catalog>
            """;
    record Book(String id, String title, BigDecimal price, String currency) {}

    static XMLInputFactory secureInputFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External XML resolution blocked");
        });
        return factory;
    }

    static List<Book> readBooks(String xml) throws XMLStreamException {
        List<Book> books = new ArrayList<>();
        try (StringReader source = new StringReader(xml)) {
            XMLStreamReader reader = secureInputFactory().createXMLStreamReader(source);
            try {
                while (reader.hasNext()) {
                    int type = reader.next();
                    if (type == XMLStreamConstants.DTD) {
                        throw new XMLStreamException("DOCTYPE is not allowed");
                    }
                    if (type == XMLStreamConstants.START_ELEMENT
                            && NS.equals(reader.getNamespaceURI())
                            && "book".equals(reader.getLocalName())) {
                        String id = reader.getAttributeValue(null, "id");
                        String title = null;
                        String currency = null;
                        BigDecimal price = null;

                        while (reader.hasNext()) {
                            type = reader.next();
                            if (type == XMLStreamConstants.DTD) {
                                throw new XMLStreamException("DOCTYPE is not allowed");
                            }
                            if (type == XMLStreamConstants.START_ELEMENT
                                    && NS.equals(reader.getNamespaceURI())) {
                                if ("title".equals(reader.getLocalName())) {
                                    title = reader.getElementText();
                                } else if ("price".equals(reader.getLocalName())) {
                                    currency = reader.getAttributeValue(null, "currency");
                                    price = new BigDecimal(reader.getElementText());
                                }
                            } else if (type == XMLStreamConstants.END_ELEMENT
                                    && "book".equals(reader.getLocalName())
                                    && NS.equals(reader.getNamespaceURI())) {
                                break;
                            }
                        }
                        if (title == null || price == null || currency == null) {
                            throw new XMLStreamException("Book missing required data");
                        }
                        books.add(new Book(id, title, price, currency));
                    }
                }
            } finally {
                reader.close();
            }
        }
        return books;
    }

    static int countBooksWithEvents(String xml) throws XMLStreamException {
        int books = 0;
        try (StringReader source = new StringReader(xml)) {
            XMLEventReader reader = secureInputFactory().createXMLEventReader(source);
            try {
                while (reader.hasNext()) {
                    XMLEvent event = reader.nextEvent();
                    if (event.getEventType() == XMLStreamConstants.DTD) {
                        throw new XMLStreamException("DOCTYPE is not allowed");
                    }
                    if (event.isStartElement()
                            && NS.equals(event.asStartElement()
                                    .getName().getNamespaceURI())
                            && "book".equals(event.asStartElement()
                                    .getName().getLocalPart())) {
                        books++;
                    }
                }
            } finally {
                reader.close();
            }
        }
        return books;
    }

    static String writeBooks(List<Book> books) throws XMLStreamException {
        StringWriter text = new StringWriter();
        XMLStreamWriter writer = XMLOutputFactory.newDefaultFactory()
                .createXMLStreamWriter(text);
        try {
            writer.writeStartDocument();
            writer.setPrefix("c", NS);
            writer.writeStartElement("c", "catalog", NS);
            writer.writeNamespace("c", NS);

            for (Book book : books) {
                writer.writeStartElement("c", "book", NS);
                writer.writeAttribute("id", book.id());

                writer.writeStartElement("c", "title", NS);
                writer.writeCharacters(book.title());
                writer.writeEndElement();

                writer.writeStartElement("c", "price", NS);
                writer.writeAttribute("currency", book.currency());
                writer.writeCharacters(book.price().toPlainString());
                writer.writeEndElement();

                writer.writeEndElement();
            }
            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }
        return text.toString();
    }

    public static void main(String[] args) throws XMLStreamException {
        List<Book> books = readBooks(INPUT);
        System.out.println("stream books: " + books.size());
        System.out.println("first id: " + books.get(0).id());
        System.out.println("first title: " + books.get(0).title());
        System.out.println("second unicode exact: "
                + "Ti\u1EBFng Vi\u1EC7t \uD83D\uDE00".equals(books.get(1).title()));
        System.out.println("event reader books: " + countBooksWithEvents(INPUT));

        String serialized = writeBooks(books);
        System.out.println("escaped ampersand: " + serialized.contains("&amp;"));
        System.out.println("writer round-trip: "
                + books.equals(readBooks(serialized)));

        String dangerous = "<!DOCTYPE catalog [<!ENTITY xxe SYSTEM "
                + "\"file:///dont-read-secret.txt\">]>"
                + "<catalog xmlns=\"urn:demo:catalog\">&xxe;</catalog>";
        boolean blocked = false;
        try {
            readBooks(dangerous);
        } catch (XMLStreamException securityRejection) {
            blocked = true;
        }
        System.out.println("DOCTYPE blocked: " + blocked);
    }
}
~~~

Compile and run commands in the directory containing `StaxPullDemo.java`:

~~~bash
javac --release 17 StaxPullDemo.java
java StaxPullDemo
~~~

**Exact stdout**, compiled and run with **OpenJDK 24.0.2** targeting `--release 17`:

~~~text
stream books: 2
first id: b1
first title: Java & XML
second unicode exact: true
event reader books: 2
escaped ampersand: true
writer round-trip: true
DOCTYPE blocked: true
~~~

### Explaining the Output and Resources

- The parser reads two `book` elements, so `stream books: 2`. `record Book` uses Java records supported since Java 16, valid on Java 17+.
- `first title: Java & XML` proves `getElementText()` decodes `&amp;` in text to `&`.
- `second unicode exact: true` verifies Java `String.equals` with Vietnamese characters and emoji U+1F600, independent of whether the terminal renders the glyph properly.
- `event reader books: 2` confirms the event API traverses the same content without using DOM.
- `escaped ampersand: true` confirms `XMLStreamWriter` escapes `&` when writing text instead of concatenating raw XML.
- `writer round-trip: true` proves the record list after writing and re-reading equals the original list. This tests **application values**, not raw byte or XML declaration comparison.
- `DOCTYPE blocked: true` confirms the DTD payload is rejected on the **code path run on the tested JDK**. The application-configured parser disallows external resources, and the code also rejects `DTD` events.
- `XMLStreamReader.close()` and `XMLEventReader.close()` release resources **internal to the reader**, but **do not guarantee closing the external `Reader`/`InputStream`**. The example uses `try (StringReader source = ...)` to own the source itself.
- `XMLStreamWriter.close()` closes the StAX writer; the `StringWriter` source is retained to read the result. With real `OutputStream`/`Writer` instances, ownership/flush/close of the underlying stream must be made explicit.
- Fake XML involves no network and requires no SQL; production testing must enforce input size/depth limits against the actual StAX provider being deployed.
- `new BigDecimal(reader.getElementText())` in the example can throw `NumberFormatException` if the price is invalid. Production code must validate numeric format, range, and currency, and turn errors into contextual responses without leaking sensitive XML data.

**Important limitation of this parser:** When encountering a deeply nested `<book>` or unexpected children, this inner loop is not a strict schema validator and does not check maximum depth, duplicate IDs, multiple titles/prices, or the content model. This is a basic StAX example, not a parser for arbitrary or malicious XML. A real system must validate namespaces, element ordering, multiplicity, and schema/domain constraints.

## 8. StAX Writer and `XMLOutputFactory`

StAX does not just perform pull reading; it also provides an API for **structured XML writing**. `XMLStreamWriter` helps create elements, attributes, namespaces, character data, and comments/processing instructions when needed.

Focused example:

~~~java
XMLStreamWriter writer = outputFactory.createXMLStreamWriter(output);
try {
    writer.writeStartDocument();
    writer.writeStartElement("message");
    writer.writeAttribute("lang", "vi");
    writer.writeStartElement("text");
    writer.writeCharacters("Xin chào & tạm biệt");
    writer.writeEndElement();
    writer.writeEndElement();
    writer.writeEndDocument();
    writer.flush();
} finally {
    writer.close();
}
~~~

This is an **in-method illustrative snippet** with `outputFactory` and `output` already provided, requiring imports and `XMLStreamException` handling. `writeCharacters` escapes special characters in text, while `writeAttribute` escapes attribute values according to the writer's XML rules. **Never concatenate user input values directly into raw XML markup strings.**

### Namespaces When Writing XML

StAX writers provide several overloads:

~~~java
writer.setPrefix("c", "urn:demo:catalog");
writer.writeStartElement("c", "catalog", "urn:demo:catalog");
writer.writeNamespace("c", "urn:demo:catalog");
writer.writeEndElement();
~~~

As in the demo, the code **declares the namespace** for the prefix used on the element. `setPrefix` establishes the mapping on the writer, while `writeNamespace` writes the XML namespace declaration to the output per the API. Do not assume that setting a prefix in the internal namespace context automatically prints `xmlns:c` across every writer/configuration. `XMLOutputFactory.IS_REPAIRING_NAMESPACES` is the property related to namespace repair; if enabled, the writer may automatically generate/add declarations depending on the implementation. Do not rely on fixed textual prefixes to verify XML semantics after serialization: inspect the URI and local name when re-parsing.

### `XMLEventWriter` and `XMLEventFactory`

When the application already has `XMLEvent` objects, it can write them using the event writer:

~~~java
XMLEventFactory eventFactory = XMLEventFactory.newFactory();
XMLEventWriter eventWriter = outputFactory.createXMLEventWriter(output);
try {
    eventWriter.add(eventFactory.createStartDocument());
    eventWriter.add(eventFactory.createStartElement("", "", "message"));
    eventWriter.add(eventFactory.createCharacters("Xin chào"));
    eventWriter.add(eventFactory.createEndElement("", "", "message"));
    eventWriter.add(eventFactory.createEndDocument());
    eventWriter.flush();
} finally {
    eventWriter.close();
}
~~~

This is an **illustrative snippet** with a valid `outputFactory`/`output` and corresponding imports. `XMLEventWriter.add(XMLEventReader)` is also useful for certain event-copy pipelines, but you must pay attention to reader/writer ownership, namespaces, external entities, and event filters. Copying raw events from untrusted XML straight to output **does not automatically sanitize business data or enforce XML policies**.

### Serialization Is Not Canonicalization

`XMLStreamWriter` may vary the XML declaration, quote style, whitespace, or namespace prefixes while still representing the same XML data. Do not compare serialized bytes with `String.equals` if semantic equality is required; re-parse and compare XML structure/text/QNames. If the XML is **digitally signed**, you need a dedicated canonical XML algorithm and XML signature security model; `XMLStreamWriter` is not an automatic canonicalization tool.

## 9. Modern StAX Security: DTD, XXE, SSRF, and Resource Limits

**XML parsing is a security boundary.** XML from uploads, requests, message queues, databases, or filesystems may contain references to external resources. If external entity resolution is not restricted, the parser can read local files or send requests to internal networks (XXE/SSRF).

### Creating an Input Factory with an Explicit Policy

In the runnable example:

~~~java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External XML resolution blocked");
});
~~~

The choices:

- `SUPPORT_DTD=false`: instructs the provider not to process DTDs per factory policy. Some providers may still emit a DTD event or throw an error upon encountering a DTD.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: disables support for external parsed entities.
- `XMLConstants.ACCESS_EXTERNAL_DTD=""`: disallows external protocols for DTDs/external entities. In modern JAXP this is a property that should be supported; set it explicitly to avoid relying on defaults.
- `XMLResolver`: the custom resolver in the example **throws an exception if asked to resolve**, preventing the application from supplying external content.
- In the `next()`/`nextEvent()` loop, the application checks for and rejects `XMLStreamConstants.DTD` as **defense in depth**.

If a provider throws `IllegalArgumentException` because it does not support a required security property, **fail closed**: reject parsing untrusted XML rather than catching the exception and continuing with an unhardened parser. Test with the exact StAX provider and version deployed in production; choosing `newDefaultFactory` ensures the example uses the default implementation, which does not guarantee identical behavior across all third-party providers.

**Do not** treat `SUPPORT_DTD=false` alone as proof that every external resource path has been disabled. Security posture must account for external entities, `XMLResolver`, and system/JAXP policies. In systems with managed resource catalogs, a resolver may serve allowlisted external content; the resolver itself must enforce an explicit policy.

### Why `FEATURE_SECURE_PROCESSING` Is Not the Primary StAX Setting

DOM/SAX parsers and JAXP Transformers use `XMLConstants.FEATURE_SECURE_PROCESSING`; **StAX `XMLInputFactory` does not have an equivalent mechanism enforced in the same way**. Use the **proper StAX properties** such as `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, and `ACCESS_EXTERNAL_DTD`. If an application uses DOM, SAX, XSLT, and StAX together, configure each factory type separately rather than copy-pasting one option and assuming all parsers are safe.

StAX lets `XMLInputFactory` create parsers upfront; **you must lock it down before creating `XMLStreamReader`/`XMLEventReader`**. If a library receives an `XMLInputFactory` from outside or returns an already-created `XMLStreamReader`, configuring another factory afterward will not retroactively fix a parser that has already started parsing.

### Size and Resource Limits

Even when XML has no DTD, input can still exhaust RAM or CPU:

- Very long XML or a huge text node causes `getElementText()` to allocate a massive `String`.
- Very deep XML nesting causes large state depth or errors when processing nested content.
- Millions of `<book>` elements cause `ArrayList<Book>` to consume RAM even though the parser processes small events one by one.
- Extremely long element names, attributes, or namespace declarations can consume memory.
- Compressed inputs (zip/gzip) can expand beyond limits after decompression.
- XML with DTD/entity expansion can cause an entity bomb if the parser is not locked down.
- The parser may read from network streams; request deadlines and cancellation must coordinate with I/O timeouts.

Production systems must enforce **byte/character count limits at the input boundary**, limits on **element count**, **depth**, **attribute count**, **text length**, **domain record count**, and **deadlines**. The Oracle JAXP Security Guide describes additional implementation limits and system properties; apply limits appropriate to the running JDK/provider without assuming every provider supports the exact same property names.

### Do Not Trust StAX-Parsed Data to Be Business-Valid

StAX is a streaming XML parser, not an XSD validator by default. It can verify that a document is well-formed once read to completion and report parsing errors, but it does **not** automatically verify that:

- The document conforms to the expected XSD/schema.
- There is a single root matching the business contract with the right namespace/version.
- Monetary fields fall within valid ranges and currencies belong to the allowed list.
- IDs are unique and no required children are missing.
- No unexpected elements appear or a `<book>` is nested in a way the business rejects.
- No HTML/script content causing XSS is present when XML data is rendered on the web.

For XSD validation, use `SchemaFactory`/`Validator` from JAXP with an appropriate security policy, or a verified **streaming validation pipeline**. Do not mistake `XMLInputFactory.IS_VALIDATING` for a guarantee that every StAX provider supports XML Schema validation; JSR 173 did not make a validation API a goal.

## 10. Using StAX with Real Data Sources

### Reading a File with Explicit Encoding

~~~java
try (InputStream input = Files.newInputStream(Path.of("catalog.xml"))) {
    XMLStreamReader xml = secureInputFactory()
            .createXMLStreamReader(input);
    try {
        while (xml.hasNext()) {
            int type = xml.next();
            // Handle START_ELEMENT, CHARACTERS, END_ELEMENT...
        }
    } finally {
        xml.close();
    }
}
~~~

This is an **in-method illustrative snippet** requiring `Files`, `Path`, `InputStream`, and an available `secureInputFactory()`, handling `IOException`/`XMLStreamException`. When using `InputStream`, the parser handles the **XML declaration / BOM / XML encoding** per the XML standard and provider; this suits files with explicit XML encoding declarations. With `Reader`, byte decoding occurs before the parser sees the data, so the application must choose the correct charset when creating the `Reader`. Do not force every XML file to UTF-8 via a `Reader` if the XML declaration and actual bytes do not match.

**Important:** `XMLStreamReader.close()` does not mean the underlying `InputStream` has been closed; let try-with-resources own the underlying stream. If the app reads a stream from an HTTP upload, also enforce read size limits, timeouts, and prevent arbitrary URI/`systemId` values from input from triggering network access.

### Reading from `String`/`Reader`

~~~java
try (StringReader input = new StringReader(xmlText)) {
    XMLStreamReader xml = secureInputFactory()
            .createXMLStreamReader(input);
    try {
        // Pull events...
    } finally {
        xml.close();
    }
}
~~~

This is an illustrative snippet; `xmlText` is a safely constructed Java `String`. XML text in a `String` is already materialized in RAM, so it is **not** end-to-end streaming from the network. For large XML, consume a byte/char stream directly from a trusted source with a bounded reader to avoid an extra memory copy.

### StAX and JDBC `SQLXML`

If the database supports `SQLXML`, `SQLXML.getSource(StAXSource.class)` can return a `StAXSource` wrapping an `XMLStreamReader` or `XMLEventReader`. However, **the driver may have created the parser before the application receives the reader**; for untrusted XML, check the driver's security policy or obtain the raw `SQLXML.getCharacterStream()`/`getBinaryStream()` and construct a hardened parser if the JDBC driver supports it. `SQLXML` is typically one-shot and must have `free()` called within the transaction lifetime. This is an integration point between StAX and JDBC, **not a change** to JSR 173's pull-parsing principle.

### StAX with Networks and Message Queues

When the source is an `InputStream` from HTTP, S3/object storage, or a queue payload, the application can stop mid-stream to avoid unnecessary parsing once it has enough data. In practice, however, network connections, buffering, closing, and cancellation belong to the transport layer; StAX does not set HTTP request deadlines on its own. Enforce max input bytes, read timeouts, quotas, and cancellation at the **source**; never let the parser hold a connection open indefinitely after a business decision has already been made.

## 11. Error Handling and Resource Lifecycle

### `XMLStreamException` and Error Location

Parse operations commonly throw `XMLStreamException`. Depending on the provider, the exception carries `getLocation()` (line/column/`systemId`) and a cause. When XML is not well-formed, treat it as a **validation failure** at the input boundary; never return a half-populated domain object as if parsing succeeded.

~~~java
try {
    consumeXml();
} catch (XMLStreamException ex) {
    Location loc = ex.getLocation();
    if (loc != null) {
        System.err.println("XML error at line " + loc.getLineNumber()
                + ", column " + loc.getColumnNumber());
    }
    throw ex;
}
~~~

This is an **in-method illustrative snippet** requiring `consumeXml()` and imports for `XMLStreamException`/`Location`. Production logging should not print raw XML payloads, URIs containing secrets, access tokens, or full PII; log only a correlation ID, error category, location, and sanitized metadata.

### Error Taxonomy

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| Factory `setProperty` fails | Provider does not support the security property | Fail closed for untrusted XML, switch provider/configuration |
| `XMLStreamException` on `next()` | Malformed XML, forbidden DTD, external access denied | Report data error, do not continue with partial objects |
| `IllegalStateException` on `getAttributeCount` | Current event is not `START_ELEMENT` | Check `getEventType` before reading |
| `getElementText` reports nested element | Element is not text-only | Traverse with a state machine/stack and child nodes |
| `NumberFormatException` from `BigDecimal` | Invalid monetary text | Validate value and convert to a domain input error |
| `getLocalName` matches but wrong business record | Different namespace URI | Compare both URI + `localName` |
| Fails to read XML with different namespace prefixes | Comparing literal prefixes instead of `QName` | Use `QName`/namespace URI |
| Text split across multiple events | Non-coalescing parser / mixed content | Concatenate chunks with limits or use `getElementText` when valid |
| `nextTag` throws exception | Encountered non-whitespace text | Use `next` and handle text |
| XML output missing `xmlns` | Namespace prefix not declared | Use `writeNamespace` / namespace repairing policy |
| XML output contains `&amp;amp;` | Manually pre-escaped before `writeCharacters` | Pass raw Java text to the writer |
| Invalid XML output / missing closing tags | Forgot `writeEndElement`/`writeEndDocument` | Verify balanced events / round-trip |
| Leaked streams / file descriptors | Closed StAX reader without closing `InputStream` | Own the underlying stream via try-with-resources |
| OOM despite using StAX | App keeps a large `List` or huge `getElementText` | Process incrementally with limits and backpressure |
| XML DTD pointing to file/http gets opened | Factory/resolver not locked down | Disable DTD/external entities/access and test XXE |
| Test asserts only serialized XML bytes | Prefix/declaration/whitespace differs | Assert semantic round-trip, namespaces, and text |

### Concurrency

`XMLStreamReader`/`XMLEventReader` are stateful cursors/iterators; **do not share a single reader across multiple threads** calling `next`. Create a dedicated reader per request/stream and close it promptly. `XMLInputFactory` is a mutable object with properties and provider-specific thread-safety behavior; do not mutate properties concurrently with reader creation unless the thread-safety contract is known. A cautious approach is configuring the factory during initialization, creating readers within a clear scope, and testing the provider; if the API/provider does not guarantee thread safety, consider a factory per task or appropriate synchronization.

### Is Processing Only Part of an XML Document Safe?

If you stop after reading a few records, you **have not verified that the rest of the document is well-formed**. For an untrusted source where the business contract requires **the entire document to be valid**, you must parse through `END_DOCUMENT` (or run a validation pass) before treating the data as valid. Early stopping can be appropriate when only an event-stream prefix is needed in a trusted application, provided trust boundaries and semantics are explicit.

Do not trigger non-rollbackable side effects (sending emails, processing payments, writing to external systems) immediately upon reading the first record of an unvalidated XML document. If parsing fails at the 100th record, the previous 99 side effects may be impossible to undo; validate upfront or use staging/transactions/outbox patterns.

## 12. Production Workflow: Pull One Record and Process Safely

A conceptual pipeline:

~~~text
InputStream (bounded, authenticated source)
      │
      ▼
Secure XMLInputFactory (DTD/XXE restrictions)
      │
      ▼
XMLStreamReader
      │
      ├─ START_DOCUMENT / root namespace validation
      ├─ <record> + attributes
      ├─ fields: text-only / nested state machine
      ├─ validate domain fields + limits
      ├─ emit validated record to bounded sink
      └─ END_DOCUMENT + final document checks
      │
      ▼
Commit staged work / publish safely
      │
      ▼
Close XMLStreamReader + underlying InputStream
~~~

An application can use a dedicated consumer callback:

~~~java
@FunctionalInterface
interface RecordConsumer {
    void accept(Book book) throws Exception;
}
~~~

This is an illustrative interface, where `Book` is the domain record. When the consumer has side effects, you need an explicit **error and transaction policy**: if the consumer throws an exception on item 100, how were the preceding 99 items handled? When untrusted XML requires whole-document validity, staging followed by commit or a validation pass before commit is safer.

Additional validation in a production parser:

- Accept only the expected root/namespace/version; reject unexpected elements.
- Reject duplicate IDs/fields when disallowed by the domain; bound the number of records.
- Limit max depth, maximum text length, total bytes, max attributes, and wall-clock deadline.
- Verify element names/text/price/currency at the exact schema path.
- Prevent XML entities/DTDs from fetching external resources.
- Stop cleanly if the consumer is too slow; do not hold connections/streams open indefinitely.
- If all-or-nothing guarantees are required, enforce staging and transaction commit boundaries.
- Test Unicode, namespaces, CDATA, whitespace, malformed XML, and XXE.

**StAX lets you pull when you want; it does not automatically provide HTTP backpressure or transaction management.** A Java application must connect these layers through proper pipeline design.

## 13. Testing StAX: From Unit to Integration

### Data Matrix

| Case | Expected Behavior |
| --- | --- |
| Root `<catalog>` and exact namespace | Parsed properly, namespace URI matches |
| Root with same `localName` but different URI | Rejected by domain parser |
| Two `<book>` elements | Cursor/event readers both count 2 |
| One `<book>` missing title | Domain validation reports an error |
| Unnamespaced `id` attribute | `getAttributeValue(null, "id")` succeeds |
| XML default namespace changed to prefix `c:` | Domain result unchanged if URI/`localName` match |
| Text `Java &amp; XML` | `getElementText` returns `Java & XML` |
| Vietnamese Unicode + emoji | `String.equals` preserves exact code points |
| CDATA/text split into multiple events | Parser handles/concatenates properly without dropping data |
| Title with nested `<em>` | `getElementText` throws or domain parser handles mixed content |
| Whitespace/indentation | Does not produce junk records |
| `nextTag` encounters non-whitespace text | Appropriate `XMLStreamException` behavior |
| Malformed XML | `XMLStreamException`, no partial commit |
| `DOCTYPE`/external entity | Rejected, no file read or SSRF |
| Extreme entity expansion/nesting | Resource limits take effect |
| Output XML containing `&` | `writeCharacters` escapes it, round-trip parses cleanly |
| Output namespaces | Valid `xmlns`, URI/`localName` match after parsing |
| Output schema/encoding/declaration | Complies with policy, without requiring byte identity unnecessarily |
| Early stop | Reader/source closed, application semantics clear |
| Concurrency | Dedicated reader per parse, no shared mutable state |
| Large input | Measure memory/CPU and bounded buffering |

### Assertions in the Demo

The results in section 7 verify:
- `XMLStreamReader` and `XMLEventReader` observe the same item count.
- `getElementText` decodes predefined entities properly.
- `XMLStreamWriter` produces well-formed output with namespaces.
- Read-after-write preserves domain values.
- The parser/configuration rejects DTDs in the active JDK.

**The demo does not replace** measuring parser throughput, size limits, and correctness on production XML. For very large documents, instead of returning `List<Book>`, a production reader can read each `Book`, validate it, and emit it to a bounded consumer (with a staging/transaction policy).

### Measuring Performance Properly

Do not benchmark solely the parse time of a 50-byte XML snippet and declare which parser is best. Use realistic data sizes and structures, proper warm-up, and measure allocations, resident heap, GC pauses, latency, throughput, and retained domain objects. `XMLStreamReader` generally reduces event-object allocations compared to `XMLEventReader`, but the difference depends on the JAXP provider and application logic; code complexity sometimes matters more than raw speed.

If code uses `getElementText()` on a large text node, memory grows even though the cursor API is "streaming." If code obtains `XMLInputFactory` from an external library or an alternate JAXP provider, run full security tests before deployment.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "JSR 173 is Withdrawn, so StAX was removed from Java." | The standalone JSR ended; **StAX remains a Java SE API** in `java.xml` |
| "Java 17 requires adding an old standalone StAX JAR." | Usually no; the `java.xml` module already includes the API |
| "`javax.xml.stream` must be changed to `jakarta.xml.stream`." | Current Java SE still uses `javax.xml.stream` |
| "StAX is just SAX with a new name." | SAX pushes callbacks; StAX callers pull events |
| "StAX is like DOM and can edit any node." | StAX is forward streaming with no random-access document tree |
| "StAX is always O(1) RAM." | Callers can hold huge Lists or text; parsers also buffer |
| "`hasNext()` automatically advances the reader to the next event." | `next()` advances the current event |
| "Calling `getAttributeValue` on `CHARACTERS` is valid." | Attributes belong to `START_ELEMENT` |
| "`getElementText` reads any nested XML." | Only text-only elements; throws on nested `START_ELEMENT` |
| "After `getElementText`, the cursor stays at `START_ELEMENT`." | The cursor is at `END_ELEMENT` |
| "`nextTag` can always replace `next`." | Non-whitespace text can cause an exception |
| "An element always produces exactly one `CHARACTERS` event." | Text may be split across multiple events |
| "Different prefixes mean different XML." | Namespace URI + `localName` define the expanded name |
| "Default namespace applies to unprefixed attributes too." | No; attribute `id` has no namespace |
| "StAX blocks all XXE by default." | You must configure the factory, external access, and resolver, and test the provider |
| "`FEATURE_SECURE_PROCESSING` is a universal StAX property." | StAX uses `SUPPORT_DTD`, external entity, and external access properties |
| "Setting `SUPPORT_DTD=false` alone suffices on all providers." | You must control external entities, resolver, resource limits, and fail closed |
| "The parser automatically validates the app's XSD/schema." | StAX is not a schema validator by default |
| "`XMLStreamReader.close()` definitely closes `InputStream`." | Not guaranteed; the owner closes the underlying stream |
| "`writeCharacters` accepts raw XML markup to inject into the document." | It writes **text** with XML escaping; use element methods for markup |
| "Output XML must be byte-identical to be correct." | Namespace prefixes/whitespace/declarations may differ while remaining semantically equivalent |
| "Stopping after two items means the whole XML is well-formed." | The remainder has not been parsed/validated |
| "Sharing one `XMLStreamReader` per request is lightweight." | The reader holds mutable cursor state and is not thread-safe by design |
| "Adding more event loops automatically gives transactions/backpressure." | You must integrate deadlines, bounded queues, staging, and transactions |
| "XML with Vietnamese/emoji needs manual re-encoding inside `String`." | Java `String` is Unicode; you only need the right charset at bytes↔characters boundaries |

## 15. Self-Check Questions

1. **Which JSR introduced StAX?** JSR 173 — Streaming API for XML.
2. **Does JSR 173 being Withdrawn make the StAX API obsolete?** No; the APIs were integrated and remain in current Java SE.
3. **Is StAX push or pull?** Pull: the application calls `next()`/`nextEvent()`.
4. **Which module and package contain StAX?** `java.xml` and `javax.xml.stream`.
5. **What are the two main reader APIs?** `XMLStreamReader` (cursor) and `XMLEventReader` (event objects).
6. **What is the difference between SAX and StAX?** A SAX parser invokes callbacks; a StAX caller requests events.
7. **What event does a new `XMLStreamReader` start at?** Typically `START_DOCUMENT`.
8. **Does `hasNext()` consume an event?** No, `next()` advances it.
9. **When can `getElementText()` be used?** When positioned at `START_ELEMENT` of a text-only element.
10. **Where is the reader positioned after `getElementText()`?** At the matching `END_ELEMENT`.
11. **Does `nextTag()` skip non-whitespace text?** No; it typically throws `XMLStreamException`.
12. **When should you read the `id` attribute?** At `START_ELEMENT`; use `getAttributeValue(null, "id")` if `id` has no namespace.
13. **What should namespaces be compared by?** Namespace URI + `localName`, not literal prefixes.
14. **What does the text `Java &amp; XML` read as?** Java `"Java & XML"`.
15. **Why can't you call `getElementText` on `<title><em>Java</em></title>`?** It has a nested element and is not text-only.
16. **When using `writeCharacters("A & B")`, do you need to escape `&` beforehand?** No; the writer escapes according to XML rules.
17. **What is `newDefaultFactory` used for?** Selecting the built-in default provider instead of looking up external providers.
18. **What are the three main anti-XXE StAX settings?** Disable DTD, disable external entities, restrict `ACCESS_EXTERNAL_DTD`; plus control the resolver and limits.
19. **Does StAX automatically validate XSD?** No, a separate validation step is needed per policy.
20. **Why must the `Reader`/`Stream` still be closed?** `XMLStreamReader.close` does not guarantee closing external sources.
21. **If you stop parsing early, do you know whether the rest of the XML is well-formed?** No.
22. **How does `XMLEventReader.peek` differ from `nextEvent`?** `peek` does not consume; `nextEvent` consumes.
23. **How do `XMLStreamWriter` and `XMLEventWriter` differ?** One writes structural parts via methods; the other accepts event objects.
24. **Is an `InputFactory` shared across requests guaranteed thread-safe?** Not by default; avoid concurrent mutation and check the provider contract.
25. **Why is testing round-trips by domain values better than raw XML `String`?** Serializers may change prefixes, whitespace, or escaping without changing semantics.
26. **Does StAX make processing huge files always safe?** Only if the application does not accumulate unbounded data and enforces limits.
27. **When reading XML from `SQLXML`, should you check driver parser security?** Yes, the driver may instantiate the parser before the app intervenes.
28. **Why shouldn't text-only `getElementText` be used for mixed-content XML?** It does not handle nested child elements.
29. **What is the standard exception for StAX parsing errors?** `XMLStreamException`, which may include a `Location`.
30. **What happens if a writer does not declare a namespace?** The XML may lack `xmlns`/prefix mappings; use `writeNamespace` or a namespace-repairing policy.
31. **If XML contains an external DTD that business logic doesn't need, how should it be handled?** Reject the DTD and do not fetch external resources.
32. **Did JSR 173 provide an XML schema validation API?** That was not a goal of the JSR; validation is a separate layer.

## 16. Official Current Sources

- [JCP — JSR 173: Streaming API for XML](https://jcp.org/en/jsr/detail?id=173): history, pull parser purpose, and reason for ending standalone JSR distribution, **which does not mean the Java SE API was removed**.
- [Java SE 25 — javax.xml.stream package](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/package-summary.html): factories, readers/writers, and `XMLStreamException` in `java.xml`.
- [Java SE 25 — XMLInputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): `newFactory`, `newDefaultFactory`, `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, `IS_COALESCING`, and external-access properties.
- [Java SE 25 — XMLStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): `next`, `nextTag`, `getElementText`, event state, namespaces, attributes.
- [Java SE 25 — XMLEventReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): `nextEvent`, `peek`, `nextTag`.
- [Java SE 25 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): elements, attributes, namespaces, and escaping.
- [Java SE 25 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): creating `XMLStreamWriter`/`XMLEventWriter` and namespace repair properties.
- [Java SE 25 — XMLEventFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLEventFactory.html): creating `XMLEvent`s for writing.
- [Java SE 25 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): event type constants.
- [Java SE 25 — XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): `ACCESS_EXTERNAL_DTD` and XML security properties.
- [Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): restricting external access, entity processing, and resource limits.
- [W3C — Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/): URI/`localName` vs. prefix, unprefixed attributes, and expanded names.

**Summary:** JSR 173 introduced **StAX**, and although maintenance of the **standalone specification** has ended, the **StAX pull model remains a current Java SE API**. Developers actively pull XML events using `XMLStreamReader` or `XMLEventReader`, processing sequentially instead of building a DOM or receiving SAX callbacks. To write correct and secure code, preserve current-event invariants, handle text/nested structures/namespaces properly, close both the reader and the data source, configure DTD/XXE restrictions **before parsing**, and enforce input/resource limits on untrusted XML.
