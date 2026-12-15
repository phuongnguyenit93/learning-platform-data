# XMLEventReader and the Event-Object Model in StAX (Java 17+)

## 1. Goal: Reading XML Using Event Objects

When a Java application processes XML from files, HTTP, integration gateways, or databases, StAX (Streaming API for XML) enables sequential reading without building a full DOM tree. Alongside the **cursor**-style `XMLStreamReader`, Java also provides **`XMLEventReader`**, which acts as an **iterator of event objects**.

Starting point:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
XMLEventReader events = factory.createXMLEventReader(source);
```

This is an **illustrative snippet**: `source` is the corresponding `java.io.Reader` or `InputStream` overload, and when receiving untrusted XML you must **configure the factory securely before creating the reader** as shown in Section 6. Do not copy these two lines as a complete Java program.

With `XMLEventReader`, instead of calling `cursor.next()` and then reading data from the cursor's state, the application calls `events.nextEvent()` to receive an object implementing `javax.xml.stream.events.XMLEvent`. That object carries the event type and methods for reading element names, attributes, text, document location, and more.

**Simplified model:**

```text
XML bytes or XML characters
               |
     XMLInputFactory (hardened)
               |
    createXMLEventReader(...)
               |
          XMLEventReader
               |
         peek / nextEvent
               |
      +--------+---------+
      |                  |
    XMLEvent         XMLEvent ...
      |
      +-- StartDocument / EndDocument
      +-- StartElement / EndElement
      +-- Characters / Comment
      +-- ProcessingInstruction
      +-- DTD / EntityReference (depending on configuration)
               |
        consumer / filter / writer
               |
 close XMLEventReader and input
```

This article belongs to **Advanced StAX**, focusing on the **event-object model**, extracting data from subtypes, controlling the iterator, filtering events, forwarding to `XMLEventWriter`, security, and performance. All APIs are supported on Java 17+; the `javax.xml.stream` package remains part of the `java.xml` module and **is not a legacy API**.

After this article, you will be able to:
1. Distinguish `XMLEventReader` from `XMLStreamReader` and DOM.
2. Create an event reader via `XMLInputFactory` from a `Reader`/`InputStream`.
3. Use `peek()`, `nextEvent()`, `hasNext()`, `nextTag()`, and `getElementText()` under the right preconditions.
4. Classify `XMLEvent` into `StartElement`, `EndElement`, `Characters`, `Comment`, `StartDocument`, etc., and handle `QName`/attributes/namespaces.
5. Filter events with `EventFilter` and `createFilteredReader` without breaking logic.
6. Defend against XXE, DTD/external entities, XML bombs, and provider differences across parsers.
7. Properly close sources and readers, handle errors/line locations, and test Unicode.
8. Compile and run two Java 17+ examples: **reading/filtering** XML and **creating/re-reading** events.

## 2. How Does XMLEventReader Differ from XMLStreamReader?

Both are StAX pull parsers, but **what each read returns is different**:

| Criterion | `XMLStreamReader` (cursor) | `XMLEventReader` (event iterator) |
| --- | --- | --- |
| Obtaining an event | `int event = cursor.next();` | `XMLEvent event = reader.nextEvent();` |
| Event data | Read from the current cursor: `getLocalName()`, `getText()`, etc. | Held inside the `XMLEvent` object or subtype: `asStartElement()`, `asCharacters()`, etc. |
| Looking ahead | Has `getEventType()` for the current state; no `peek()` equivalent to event reader. | `peek()` inspects the next event **without consuming it**. |
| Filtering | `StreamFilter` + `createFilteredReader(XMLStreamReader, StreamFilter)`. | `EventFilter` + `createFilteredReader(XMLEventReader, EventFilter)`. |
| Connecting to a writer | `XMLStreamWriter` writes method by method. | `XMLEventWriter.add(XMLEvent)` makes selective event forwarding easy. |
| Temporarily keeping events | Cursor state changes after `next()`; needed information must be copied. | Events are value objects; they can be kept while needed, though keeping too many consumes RAM. |
| Allocation | Typically fewer wrapper objects. | Creates/returns event objects; allocation cost depends on the provider. |
| DOM tree | Does not automatically build a full DOM tree. | Also does not build a full DOM tree. |

**Do not assume the event reader is always slower than the cursor reader:** actual performance depends on the implementation, data, allocation/GC, filtering approach, and application logic. Only benchmarking with the actual provider and real XML can evaluate it. The event reader is convenient when you need event objects to inspect, forward, filter, or separate processing stages.

Example of two approaches equivalent in purpose:

```java
// Cursor: getters read state at the current position.
int eventType = cursor.next();
if (eventType == XMLStreamConstants.START_ELEMENT) {
    String elementName = cursor.getLocalName();
}

// Event: getters read from the received value object.
XMLEvent event = events.nextEvent();
if (event.isStartElement()) {
    String elementName =
            event.asStartElement().getName().getLocalPart();
}
```

This is a **comparison snippet** without declaring `cursor`, `events`, or imports; it is not a standalone program. Both read **sequentially** and do not natively support random access to an arbitrary XML node.

## 3. Creating XMLEventReader Correctly

`XMLInputFactory` provides the relevant overloads:

```java
XMLEventReader createXMLEventReader(Reader reader);
XMLEventReader createXMLEventReader(InputStream stream);
XMLEventReader createXMLEventReader(
        InputStream stream, String encoding);
XMLEventReader createXMLEventReader(
        String systemId, Reader reader);
XMLEventReader createXMLEventReader(
        String systemId, InputStream stream);
XMLEventReader createXMLEventReader(Source source);
XMLEventReader createXMLEventReader(XMLStreamReader reader);
```

These are **summarized API signatures** from `XMLInputFactory`, not a full Java class definition. The overloads may throw `XMLStreamException`.

**Choosing an overload:**
- Already have an XML `String`: wrap it with `new StringReader(xmlText)`.
- Already have a UTF-8/Unicode `Reader`: use `createXMLEventReader(reader)`.
- Have **XML bytes**: use `InputStream`; the parser applies XML encoding/BOM/declaration rules.
- Have bytes with a known encoding: use the `(InputStream, String encoding)` overload.
- Have a JAXP `Source`: use the `(Source)` overload if the provider supports that source.
- Already have an `XMLStreamReader`: you can ask the factory to create an event reader from the cursor, but you must still manage the reader/source lifecycle and track how far the parser has consumed events.
- `systemId` is a source identifier/base URI, **not XML content**; do not pass an untrusted URL and allow access to external resources.

### 3.1. newDefaultFactory or newFactory?

```java
XMLInputFactory defaultFactory =
        XMLInputFactory.newDefaultFactory();

XMLInputFactory discoveredFactory =
        XMLInputFactory.newFactory();
```

`newDefaultFactory()` (Java 9+) selects the system-default StAX implementation built into the JDK. `newFactory()` uses the JAXP service provider lookup mechanism, which may select a third-party library. Both are valid on Java 17+. For an example that needs predictable behavior, use `newDefaultFactory()`; in production, if another provider is selected, verify its security properties and performance.

**Do not instantiate with `new XMLInputFactory()`:** it is an abstract class with a `protected` constructor. Also do not assume a newly created factory automatically prevents XXE. Policy must be configured before creating a reader.

### 3.2. StringReader and Reader Life Cycle

```java
String sourceXml = "<msg><text>Xin chào</text></msg>";
XMLInputFactory factory = secureFactory();

try (Reader input = new StringReader(sourceXml)) {
    XMLEventReader reader = factory.createXMLEventReader(input);
    try {
        while (reader.hasNext()) {
            XMLEvent event = reader.nextEvent();
            // Process the event.
        }
    } finally {
        reader.close();
    }
}
```

This is a **snippet**; `secureFactory()` is shown in the complete example in Section 9. According to the Javadoc, `XMLEventReader.close()` **does not close the underlying source**, so you must close the `Reader` separately in a try-with-resources block. `XMLEventReader` does not directly implement `AutoCloseable`, so you cannot use `try (XMLEventReader reader = ...)` like a Java `Reader`.

The same applies to `InputStream`: close the event reader and close the byte stream separately. If the XML comes from an HTTP body or JDBC `SQLXML`, the source is also tied to the response/transaction; do not let the event reader outlive the source object.

### 3.3. Reader Is Characters, InputStream Is Bytes

- `Reader` supplies already-decoded Java `char`/UTF-16 units. The parser does not use the XML declaration to "fix" a charset that was decoded incorrectly beforehand.
- `InputStream` supplies bytes; the parser must handle XML encoding detection per the XML specification, using BOM/declaration when present.
- `String.length()` and a `Reader` count in UTF-16 code units, which is not equivalent to UTF-8 bytes or the number of Unicode code points.
- Data containing Vietnamese characters, emoji, combining diacritics, and other encodings requires integration tests, especially when XML passes through a database or HTTP.
- Do not assume XML output in a `StringWriter` holds UTF-8 bytes; `StringWriter` only holds Java characters, not encoded bytes.

**If the XML source is untrusted**, lock down external entities/DTD before calling either the `InputStream` or `Reader` overload. No overload is exempt from security requirements.

## 4. XMLEventReader: Iterator API and Preconditions

`XMLEventReader` extends `Iterator<Object>` and adds StAX-specific methods. Prefer **`nextEvent()`** when working with XML because it returns `XMLEvent` and can throw `XMLStreamException`.

| Method | Behavior | Notes |
| --- | --- | --- |
| `hasNext()` | Checks whether more events remain. | Does not guarantee subsequent data is well-formed; errors may surface only on further reading. |
| `nextEvent()` | Retrieves and consumes the next event; returns `XMLEvent`. | Throws `XMLStreamException` on parser errors, `NoSuchElementException` when no events remain. |
| `peek()` | Inspects the **next event** without consuming it. | May return `null` when no events remain. |
| `nextTag()` | Skips eligible whitespace/comments/processing instructions and returns the next `START_ELEMENT`/`END_ELEMENT`. | Do not use to skip meaningful text data; may throw `XMLStreamException`. |
| `getElementText()` | Reads all text of the current element. | Must have just consumed the `START_ELEMENT` of a **text-only** element; advances to the matching `END_ELEMENT`. |
| `getProperty(name)` | Queries an implementation property. | Unsupported names may throw `IllegalArgumentException`. |
| `close()` | Releases reader resources. | **Does not automatically close the underlying input source**; may throw `XMLStreamException`. |
| `next()` from Iterator | Returns `Object` per the `Iterator` API. | For XML, `nextEvent()` provides clearer typing and error semantics. |

### 4.1. Using peek() to Inspect an Event Before Reading

Immediately after `XMLInputFactory.createXMLEventReader`, the reader typically has a `StartDocument` event next. You can inspect it without consuming it:

```java
XMLEvent preview = events.peek();

if (preview != null && preview.isStartDocument()) {
    // START_DOCUMENT is ahead.
}

XMLEvent consumed = events.nextEvent();
// consumed is still the event that was inspected by peek().
```

This is a **snippet**, requiring `XMLEventReader events` and `XMLEvent`. Do not rely on `peek()` as an "infinite lookahead" mechanism: it only inspects the immediate next event. If you need multi-event lookahead, you must design a bounded buffer or a dedicated state machine.

**Difference from cursor:** `XMLStreamReader.getEventType()` reports the **current** event, whereas `XMLEventReader.peek()` reports the **next unconsumed event**. Do not swap the two operations when porting code from the cursor model to the event model.

### 4.2. getElementText() and Post-Call State

When the `nextEvent()` loop has just returned the `StartElement` of a small text-bearing element:

```java
XMLEvent current = events.nextEvent();

if (current.isStartElement()
        && "customer".equals(
                current.asStartElement().getName().getLocalPart())) {
    String customer = events.getElementText();
    // All customer content has been retrieved.
}
```

This is a **snippet**; the full sample code in Section 9 checks the namespace as well. **Precondition** of `getElementText()`: the current event must be `START_ELEMENT`. It consumes content up to the corresponding `END_ELEMENT`, advancing the read position. If the element contains a **nested child element**, the method may throw `XMLStreamException` because it is not a text-only element.

**Do not use `getElementText()` on extremely large XML bodies**: the method accumulates all text into a single `String`, losing the benefit of bounded memory. For long text, iterate over `Characters` events in chunks and write directly to a `Writer` or another bounded sink.

### 4.3. nextTag(): Suitable Only for Element-Only Content

```java
XMLEvent tag = events.nextTag();

if (tag.isStartElement()) {
    StartElement element = tag.asStartElement();
    // Read tag name/information.
}
```

This is a snippet when the reader is positioned where the next event is valid per the `nextTag()` contract. The method skips insignificant whitespace/comment/processing-instruction events and expects a tag. If it encounters text such as `"Hello"` between two tags, it may throw `XMLStreamException`. **Mixed-content** XML requires a `nextEvent()` loop so text is not lost or rejected. Do not use `nextTag()` to "jump to the next order" regardless of content.

## 5. The Event-Object Model: XMLEvent and Its Subtypes

`javax.xml.stream.events.XMLEvent` is the common interface for XML events. Each instance provides:
- `getEventType()`: event type integer compatible with `XMLStreamConstants`.
- Predicates such as `isStartElement()`, `isEndElement()`, `isCharacters()`, `isStartDocument()`, `isEndDocument()`, `isAttribute()`, `isNamespace()`, `isEntityReference()`, and `isProcessingInstruction()`.
- Specialized conversion methods `asStartElement()`, `asEndElement()`, `asCharacters()` — **call only when the predicate/type matches**.
- `getLocation()`: input location attached to the event (line/column may be incomplete depending on the parser).
- `getSchemaType()`: schema type associated with the event when the implementation has that information; may be `null`.

Subtypes in the `javax.xml.stream.events` package:

| Subtype | Content Kind | Notable Methods |
| --- | --- | --- |
| `StartDocument` | XML declaration/document beginning. | `getVersion()`, `getCharacterEncodingScheme()`, `isStandalone()`. |
| `EndDocument` | End of the XML document. | Final marker of the event stream. |
| `StartElement` | Opening tag with attributes/namespaces. | `getName()`, `getAttributes()`, `getAttributeByName()`, `getNamespaces()`. |
| `EndElement` | Closing tag. | `getName()`, `getNamespaces()`. |
| `Characters` | Text/CDATA/whitespace event. | `getData()`, `isCData()`, `isWhiteSpace()`, `isIgnorableWhiteSpace()`. |
| `Attribute` | Attribute of an element. | `getName()`, `getValue()`, `isSpecified()`. |
| `Namespace` | Namespace declaration, a specialized form of `Attribute`. | `getPrefix()`, `getNamespaceURI()`, `isDefaultNamespaceDeclaration()`. |
| `Comment` | XML comment. | `getText()`. |
| `ProcessingInstruction` | Processing instruction. | `getTarget()`, `getData()`. |
| `DTD` | DTD declaration. | `getDocumentTypeDeclaration()` and entity information depending on the provider. |
| `EntityReference` | Entity reference if the parser emits this event type. | `getName()`, `getDeclaration()`. |

**Not every input produces a standalone instance of every subtype.** For example:
- Attributes are usually accessed via `StartElement.getAttributes()` rather than expecting a standalone top-level `ATTRIBUTE` event from the reader.
- A parser may surface CDATA as `Characters` events, or coalesce text according to configuration.
- When DTD/external entities are disabled, how the parser represents `DTD` and `EntityReference` varies by provider.
- Text may be split across multiple `Characters` events; do not assume each text node corresponds to a single event.

### 5.1. Combining getEventType() with asStartElement()

```java
while (events.hasNext()) {
    XMLEvent event = events.nextEvent();

    if (event.isStartElement()) {
        StartElement start = event.asStartElement();
        QName qName = start.getName();
        String local = qName.getLocalPart();
        String namespaceUri = qName.getNamespaceURI();

    } else if (event.isEndElement()) {
        EndElement end = event.asEndElement();

    } else if (event.isCharacters()) {
        Characters chars = event.asCharacters();
        String text = chars.getData();
    }
}
```

This is a **snippet**; the variables `local`, `namespaceUri`, `end`, and `text` are illustrative only, and it requires imports for `XMLEventReader`, `XMLEvent`, `StartElement`, `EndElement`, `Characters`, and `QName`. When you only need to count or route events, you can compare `event.getEventType() == XMLStreamConstants.START_ELEMENT` instead of calling a predicate.

**Do not call `asCharacters()` on a `COMMENT` or `START_ELEMENT` event:** that makes no sense and can throw `ClassCastException`. Check the subtype first.

### 5.2. StartElement, QName, and Namespaces

Example XML:

```xml
<o:order xmlns:o="urn:demo:orders"
         id="A-01" amount="12.50">
    <o:customer>Hà Nội</o:customer>
</o:order>
```

`StartElement start` on the `order` tag has:
- `start.getName()`, which is a `QName` containing namespace URI `urn:demo:orders`, local part `order`, and prefix `o`.
- `start.getAttributeByName(new QName("amount"))`, which returns the unnamespaced `Attribute` with value `12.50`.
- `start.getAttributes()`, which provides an iterator over attributes.
- `start.getNamespaces()`, which provides namespace declarations associated with **that specific tag**.
- `start.getNamespaceURI("o")`, which looks up the URI by prefix in the start tag's namespace context if provided.

**A namespace prefix is not a stable business identifier**: `<o:order>` and `<x:order>` with the same URI share the same expanded name. When checking schemas or routing, compare **URI + local part**. `getAttributeByName(new QName("amount"))` only searches for an **unnamespaced** attribute; if the attribute has a prefix, you must construct a `QName` with the proper URI.

Note on XML namespaces: a default namespace on an element **does not automatically apply to unprefixed attributes**. Therefore, an unprefixed `id` attribute normally has a `QName` with an empty namespace URI; do not look it up using the element's namespace `QName`.

### 5.3. Iterators of Attributes and Namespaces

```java
StartElement start = event.asStartElement();

Iterator<?> attributes = start.getAttributes();
while (attributes.hasNext()) {
    Attribute attribute = (Attribute) attributes.next();
    QName name = attribute.getName();
    String value = attribute.getValue();
}

Iterator<?> namespaces = start.getNamespaces();
while (namespaces.hasNext()) {
    Namespace ns = (Namespace) namespaces.next();
    String prefix = ns.getPrefix();
    String uri = ns.getNamespaceURI();
}
```

This is an illustrative snippet assuming `event` is definitely a `START_ELEMENT` and importing `java.util.Iterator`, `StartElement`, `Attribute`, `Namespace`, and `QName`. In real applications, use the generic types provided by the API or dedicated helpers to avoid unchecked casts. **Iterate only when necessary**: a document with many attributes/namespace declarations allocates many objects; enforce limits on counts and lengths per policy.

`Attribute.isSpecified()` distinguishes an attribute explicitly present in the document from a default value declared in a DTD as supported by the parser; however, when DTDs are disabled for security, do not rely on DTD defaults. Do not use `isSpecified()` to make business security decisions on untrusted input.

### 5.4. Characters, CDATA, and Whitespace

`Characters.getData()` returns the text of **a single event**. XML such as:

```xml
<message>Xin <![CDATA[chào]]> &amp; XML</message>
```

may produce multiple text events. With `IS_COALESCING=true`, the parser is requested to merge adjacent text/CDATA per contract, though implementations may still buffer differently. Do not rely on a single event to receive the entire content.

Useful checks:
- `event.isCharacters()` and `event.asCharacters().getData()`.
- `Characters.isCData()`: indicates a CDATA event per the parser representation.
- `Characters.isWhiteSpace()`: data consists entirely of whitespace per the XML definition.
- `Characters.isIgnorableWhiteSpace()`: whitespace considered ignorable in certain defined contexts; do not strip whitespace automatically if the XML schema or mixed content requires preserving it.
- `Characters.getData().length()` counts Java UTF-16 code units, **not UTF-8 bytes or grapheme clusters**.

For large text-heavy documents, call `getData()` to stream directly to a `Writer` and drop the reference early. **Do not accumulate an unbounded `StringBuilder`** only to parse everything at the end. Limit field sizes/records and check whether the data source buffers internally.

### 5.5. Events Can Be Retained, but Do Not Retain All of Them

Unlike `XMLStreamReader` cursor state, `XMLEvent` is a value object representing a received event, so it can be passed to a handler or retained briefly while the parser advances. However, keeping a `List<XMLEvent>` of millions of events virtually eliminates the benefits of streaming. For large XML:
- Keep only the current record's state or small metadata.
- Do not retain every event or text chunk.
- When consumers are asynchronous, pass **business data detached from the parser** through a bounded queue.
- If you need to transform XML intact, forward events directly to an `XMLEventWriter` within a clear lifetime scope.

## 6. Securing XMLInputFactory When Creating XMLEventReader

**Security applies to both `XMLEventReader` and `XMLStreamReader`** because both are created by `XMLInputFactory`. XML input can originate from partners, uploads, databases, or untrusted APIs. If the parser resolves external DTDs/entities, it can lead to **XXE, SSRF, local file disclosure**, or resource exhaustion.

Secure configuration verified on JDK 17+:

```java
static XMLInputFactory secureFactory() {
    XMLInputFactory factory = XMLInputFactory.newDefaultFactory();

    factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(
            XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");

    factory.setXMLResolver(
            (publicId, systemId, baseURI, namespace) -> {
                throw new XMLStreamException(
                        "External entity blocked");
            });

    return factory;
}
```

This is a **method snippet** with imports `javax.xml.XMLConstants`, `javax.xml.stream.XMLInputFactory`, and `XMLStreamException`; the complete program is in Section 9.

Meaning:
1. `IS_NAMESPACE_AWARE=true`: distinguishes namespace URIs and local names.
2. `SUPPORT_DTD=false`: disables DTD processing when the application does not need it.
3. `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: disables resolving external parsed entities.
4. `ACCESS_EXTERNAL_DTD=""`: denies protocols for accessing DTDs/external resources, if the JAXP provider supports the setting.
5. `setXMLResolver`: the resolver **throws an exception**, preventing any fallback to opening files or network connections.
6. Inside the event loop, if `getEventType() == XMLStreamConstants.DTD`, the application can proactively reject `DOCTYPE` according to policy.

**Do not misunderstand this:** `SUPPORT_DTD=false` **does not force every StAX provider to throw an exception on every `<!DOCTYPE>`**. Some parsers ignore the DTD and continue. If business rules forbid `DOCTYPE` in any form, you must test your provider and use an appropriate rejection mechanism; do not test only payloads containing external entities. The example includes one external-entity payload and proves **that payload** is rejected, without claiming to have tested every form of `DOCTYPE`.

StAX **does not provide `FEATURE_SECURE_PROCESSING` via the same feature-setting mechanism as DOM/SAX**. Use StAX properties and appropriate resource limits instead. **If a required security setting is unsupported and `setProperty` throws `IllegalArgumentException`, fail closed.** Never catch a hardening error and fall back to parsing with a weaker configuration.

### 6.1. Limiting XML Bombs and Malicious Data

Blocking external entities **is not enough**: a document can contain millions of nested elements, huge text, long attributes, or an unbounded number of records. You need:
- Limits on **input bytes** before/during parsing per source (file/network/JDBC).
- Limits on depth, element count, attribute count, and record count.
- Limits on field length, digits, operation counts, and objects retained in memory.
- Limits on parse duration, threads/concurrency, and downstream backpressure.
- Tests for XXE, SSRF, entity expansion, malformed input, deeply/widely nested XML, and cancellation.
- If XSD/XSLT validation is used in another layer, configure security on `SchemaFactory`/`TransformerFactory` themselves; StAX settings do not automatically propagate to them.

The program in Section 9 caps the number of orders as an illustration and is **not a complete XML security gateway**. With third-party providers, verify parser limits and actual resolver behavior after every upgrade.

### 6.2. DTD Events and Entity-Related Events

`XMLEvent` can represent `DTD` or `EntityReference` if the provider is configured to emit them. **Do not rely on the presence or absence of an event to conclude whether the parser touched the network.** Defensive policies must be set **before creating the reader**. Throwing on a `DTD` event is an extra check, not a replacement for disabling resolvers and external access.

If the application needs a trusted internal DTD, security requirements are more complex: specify an allowlisted source, restrict entity expansion, and test the provider; never enable `SUPPORT_DTD=true` broadly for user-uploaded XML.

## 7. Filtering Events with EventFilter

`XMLInputFactory` provides:

```java
XMLEventReader filtered =
        factory.createFilteredReader(original, eventFilter);
```

`EventFilter` is a functional interface with the method `boolean accept(XMLEvent event)`. The filter returns `true` for events the consumer should see. It lets you obtain a stream containing only matching events without writing `if` checks for every event type in the consumer.

Example observing only **`START_ELEMENT`** named `order` in the desired namespace:

```java
EventFilter onlyOrders = event ->
        event.isStartElement()
        && "order".equals(
                event.asStartElement().getName().getLocalPart())
        && "urn:demo:orders".equals(
                event.asStartElement().getName().getNamespaceURI());

XMLEventReader filtered =
        factory.createFilteredReader(original, onlyOrders);

try {
    int count = 0;
    while (filtered.hasNext()) {
        filtered.nextEvent();
        count++;
    }
} finally {
    filtered.close();
}
```

This is a **snippet** where `factory` is already hardened and `original` is a valid reader; manage the underlying source/original reader separately per API/provider, as in the sample program. The filter above counts **order `START_ELEMENT`s** without building a DOM or keeping all events.

### 7.1. A Filter Is Neither a Validator Nor a Sanitizer

A very common mistake: filtering for `START_ELEMENT` only and then calling `getElementText()` on the filtered reader. Because `EventFilter` hid `CHARACTERS` and `END_ELEMENT`, logic that reads a text-only element may miss required events depending on the implementation. **Do not use a filtered reader as a full XML parser after stripping essential events.**

- If you need to read an order's text fields, use an unfiltered reader with a clear state machine.
- If you only want to count or route start tags, a filter can be appropriate.
- If you want to forward an XML document to a writer, do not blindly filter out `END_ELEMENT` or namespace events or the output will not be well-formed.
- The filter only affects events **delivered to the consumer**; the underlying parser still processes the full XML input and enforces factory security. **It is not an XXE prevention mechanism.**
- `EventFilter.accept` may be called by the provider during `peek`/`hasNext`/`nextEvent`; do not place non-idempotent side effects inside the predicate. Keep filters pure boolean predicates as much as possible.

### 7.2. createFilteredReader Has Two Distinct Overloads

`XMLInputFactory.createFilteredReader(XMLEventReader, EventFilter)` returns `XMLEventReader`. The other overload `createFilteredReader(XMLStreamReader, StreamFilter)` returns `XMLStreamReader`. Do not use `StreamFilter` with an event reader or cast between the two reader types; they are two mechanisms matched to the two different StAX models.

## 8. XMLEventFactory and XMLEventWriter: Creating and Forwarding Events

When you need to generate XML or build a transformation pipeline, use:
- `XMLEventFactory`: creates **event objects** such as `StartDocument`, `StartElement`, `Attribute`, `Characters`, `EndElement`, and `EndDocument`.
- `XMLOutputFactory`: creates the output-side `XMLEventWriter`.
- `XMLEventWriter.add(event)`: writes an event to the XML output, typically escaping text passed through `createCharacters()`.

Flow:

```text
Application / domain objects
           |
     XMLEventFactory
           |
  StartElement / Attribute
  Characters / EndElement
           |
     XMLEventWriter
           |
      Writer / OutputStream
           |
         XML text
```

Do not confuse **`XMLEventFactory`** with **`XMLInputFactory`**: one creates event objects, the other creates parsers. `XMLEventWriter` also has `add(XMLEventReader)` to forward a reader, but when input is untrusted you must still parse with a hardened reader and filter/transform carefully to preserve well-formedness.

### 8.1. Namespace Declarations Must Be Written Correctly

If the output uses prefix `o`, there must be a namespace declaration `xmlns:o="urn:demo:orders"` in the appropriate scope. Merely calling `createStartElement("o", uri, "orders")` without declaring the prefix can produce namespace-invalid XML depending on the writer. The complete sample in Section 10 adds `events.createNamespace("o", NS)` directly on the root element.

### 8.2. XMLEventFactory.createCharacters() and Escaping

`XMLEventFactory.createCharacters("Hà Nội & 🌏")` represents **text**, not markup. When written through a writer per the XML contract, `&` must be escaped as `&amp;` in the serialized XML. When re-read by a parser, the text content is restored as `Hà Nội & 🌏`.

**Do not manually concatenate `"<order>" + untrustedInput + "</order>"`** without encoding XML text; that easily produces malformed XML or XML markup injection. For binary data, use a different representation strategy (base64, attachment) rather than passing arbitrary bytes into `createCharacters()`.

### 8.3. Reader Events → Writer Events and Integrity

An `XMLEventWriter.add(XMLEventReader)` pipeline or a `while (...) writer.add(reader.nextEvent())` loop can preserve **XML structure** but does not necessarily preserve exact **byte serialization**. Prefixes, whitespace, attribute order, encoding declarations, or escaping style may change. If the data carries digital signatures or requires byte-exactness, you need dedicated canonicalization and integrity handling.

## 9. First Java 17+ Program: XMLEventReaderDemo.java

A **complete, compilable, and runnable** example on JDK 17+, requiring no JDBC driver, database, or external JARs. It:
1. Creates an XML string containing namespaces, a comment, two orders, decimal money, and Vietnamese text/emoji.
2. Configures a secure `XMLInputFactory`.
3. Uses `peek()` to verify the initial `StartDocument` event.
4. Iterates via `XMLEventReader.nextEvent()`, classifying `Comment`/`StartElement`/`DTD`.
5. Reads `StartElement.getAttributeByName` and sums with `BigDecimal`.
6. Uses `getElementText()` for **small, text-only** `customer` and `note` elements.
7. Uses `EventFilter` to separately count the two `order` `START_ELEMENT`s.
8. Tests XML containing an external entity and verifies the parser rejects it.
9. Closes every event reader and `Reader` in `finally`/try-with-resources.

### 9.1. Full Source Code

Create **`XMLEventReaderDemo.java`**:

```java
import java.io.Reader;
import java.io.StringReader;
import java.math.BigDecimal;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.stream.EventFilter;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.events.Attribute;
import javax.xml.stream.events.StartElement;
import javax.xml.stream.events.XMLEvent;

public final class XMLEventReaderDemo {
    private static final String NS = "urn:demo:orders";

    record Summary(int orders, BigDecimal total,
                   String firstCustomer, String firstNote,
                   int comments) {}

    static XMLInputFactory secureFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver(
                (publicId, systemId, baseURI, namespace) -> {
                    throw new XMLStreamException("External entity blocked");
                });
        return factory;
    }

    static Summary parse(XMLInputFactory factory, String input)
            throws Exception {
        try (Reader source = new StringReader(input)) {
            XMLEventReader events = factory.createXMLEventReader(source);
            try {
                boolean atDocumentStart =
                        events.peek() != null && events.peek().isStartDocument();
                System.out.println("startDocument=" + atDocumentStart);

                int orders = 0;
                BigDecimal total = BigDecimal.ZERO;
                String firstCustomer = "";
                String firstNote = "";
                int comments = 0;

                while (events.hasNext()) {
                    XMLEvent event = events.nextEvent();
                    if (event.getEventType() == XMLStreamConstants.DTD) {
                        throw new XMLStreamException("DOCTYPE not allowed");
                    }
                    if (event.getEventType() == XMLStreamConstants.COMMENT) {
                        comments++;
                        continue;
                    }
                    if (!event.isStartElement()) {
                        continue;
                    }
                    StartElement start = event.asStartElement();
                    QName name = start.getName();
                    if (!NS.equals(name.getNamespaceURI())) {
                        throw new XMLStreamException("Unexpected namespace");
                    }
                    if ("order".equals(name.getLocalPart())) {
                        if (++orders > 1000) {
                            throw new XMLStreamException("Too many orders");
                        }
                        Attribute amount =
                                start.getAttributeByName(new QName("amount"));
                        if (amount == null) {
                            throw new XMLStreamException("Missing amount");
                        }
                        total = total.add(new BigDecimal(amount.getValue()));
                    } else if ("customer".equals(name.getLocalPart())) {
                        String customer = events.getElementText();
                        if (orders == 1) firstCustomer = customer;
                    } else if ("note".equals(name.getLocalPart())) {
                        String note = events.getElementText();
                        if (orders == 1) firstNote = note;
                    }
                }
                return new Summary(
                        orders, total, firstCustomer, firstNote, comments);
            } finally {
                events.close();
            }
        }
    }

    static int countFilteredOrders(XMLInputFactory factory, String input)
            throws Exception {
        try (Reader source = new StringReader(input)) {
            XMLEventReader original = factory.createXMLEventReader(source);
            EventFilter onlyOrders = event ->
                    event.isStartElement()
                    && "order".equals(
                            event.asStartElement().getName().getLocalPart())
                    && NS.equals(
                            event.asStartElement().getName().getNamespaceURI());
            XMLEventReader filtered =
                    factory.createFilteredReader(original, onlyOrders);
            try {
                int count = 0;
                while (filtered.hasNext()) {
                    filtered.nextEvent();
                    count++;
                }
                return count;
            } finally {
                filtered.close();
                original.close();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String xml = """
                <?xml version="1.0" encoding="UTF-8"?>
                <o:orders xmlns:o="urn:demo:orders">
                  <!-- Bản ghi hợp lệ -->
                  <o:order id="A-01" amount="12.50">
                    <o:customer>Hà Nội</o:customer>
                    <o:note>Xin chào &amp; 🌏</o:note>
                  </o:order>
                  <o:order id="A-02" amount="7.25">
                    <o:customer>Đà Nẵng</o:customer>
                    <o:note>Đã nhận</o:note>
                  </o:order>
                </o:orders>
                """;

        XMLInputFactory factory = secureFactory();
        Summary result = parse(factory, xml);
        int filteredOrders = countFilteredOrders(factory, xml);

        String malicious = """
                <!DOCTYPE o:orders [
                  <!ENTITY secret SYSTEM "file:///not-for-reading">
                ]>
                <o:orders xmlns:o="urn:demo:orders">&secret;</o:orders>
                """;
        boolean externalEntityRejected = false;
        try (Reader source = new StringReader(malicious)) {
            XMLEventReader events = factory.createXMLEventReader(source);
            try {
                while (events.hasNext()) {
                    XMLEvent event = events.nextEvent();
                    if (event.getEventType() == XMLStreamConstants.DTD) {
                        throw new XMLStreamException("DOCTYPE not allowed");
                    }
                }
            } catch (XMLStreamException expected) {
                externalEntityRejected = true;
            } finally {
                events.close();
            }
        }

        System.out.println("orders=" + result.orders());
        System.out.println("total=" + result.total());
        System.out.println("customer=" + result.firstCustomer());
        System.out.println("note=" + result.firstNote());
        System.out.println("comments=" + result.comments());
        System.out.println("filteredOrders=" + filteredOrders);
        System.out.println("externalEntityRejected=" + externalEntityRejected);
    }
}
```

### 9.2. Compiling and Running

```bash
javac -encoding UTF-8 XMLEventReaderDemo.java
java XMLEventReaderDemo
```

Java `record` and text blocks have been stable features since before Java 17; the code runs on JDK 17+ without `--enable-preview`. Save the source file in UTF-8 so Vietnamese characters and emoji display properly.

**Exact stdout compiled and verified on JDK:**

```text
startDocument=true
orders=2
total=19.75
customer=Hà Nội
note=Xin chào & 🌏
comments=1
filteredOrders=2
externalEntityRejected=true
```

**Explanation:**
- `startDocument=true`: `peek()` sees `StartDocument` ahead without consuming it.
- `orders=2`: reads two `StartElement`s with `QName` belonging to namespace `urn:demo:orders`.
- `total=19.75`: adds `12.50` and `7.25` using `BigDecimal`, avoiding floating-point precision loss from `double`.
- `customer=Hà Nội`: Vietnamese accented text is read accurately.
- `note=Xin chào & 🌏`: `&amp;` in XML serialization becomes `&` in the content, and the emoji is preserved.
- `comments=1`: classifies one `COMMENT` event.
- `filteredOrders=2`: `EventFilter` passes through only the two `order` `START_ELEMENT`s without retaining an event list.
- `externalEntityRejected=true`: the payload **containing a referenced external entity** is rejected by the configured parser; the mentioned local file is not read.

**Demo limitations:** the code assumes XML conforms to a small schema and a single namespace; it **does not verify parent-child structure strictly enough** for production input. If an `<order>` appears in the wrong place, the parser still counts it. Production code must validate root, nesting depth, namespaces, attribute value length/format, negative values, XML size, max digits, entity/security policies, and business rules. `getElementText()` is only used for short fields; never apply it to unbounded body sizes.

**Regarding security testing:** the goal is solely to verify that an XML document with a DTD/external entity is rejected. Do not conclude from one test that the provider throws an error for every `DOCTYPE` without a referenced entity. If policy requires forbidding every `DOCTYPE`, write an additional test with a plain `DOCTYPE` and enforce a provider-supported rejection mechanism.

## 10. Second Java 17+ Program: XMLEventFactory + XMLEventWriter

With the event model, Java can **construct individual `XMLEvent`s**, write them out as XML, and read them back to verify content. The second program focuses on:
- `XMLEventFactory.newFactory()` to create an event factory.
- `XMLOutputFactory.newDefaultFactory()` to create an XML event writer.
- `writer.add(...)` to write `StartDocument`, `StartElement`, `Namespace`, `Attribute`, `Characters`, `EndElement`, and `EndDocument`.
- `createCharacters("Hà Nội & 🌏")` so the writer escapes the ampersand according to XML syntax.
- Re-reading the XML with `XMLEventReader` and `getElementText()`.
- Checking the namespace URI, root, and XML text after parsing.

### 10.1. File XMLEventWriterDemo.java

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.namespace.QName;
import javax.xml.stream.XMLEventFactory;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLEventWriter;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.events.StartElement;
import javax.xml.stream.events.XMLEvent;

public final class XMLEventWriterDemo {
    private static final String NS = "urn:demo:orders";

    static String buildXml() throws Exception {
        StringWriter output = new StringWriter();
        XMLEventFactory events = XMLEventFactory.newFactory();
        XMLOutputFactory outputFactory =
                XMLOutputFactory.newDefaultFactory();
        XMLEventWriter writer =
                outputFactory.createXMLEventWriter(output);
        try {
            writer.add(events.createStartDocument());
            writer.add(events.createStartElement("o", NS, "orders"));
            writer.add(events.createNamespace("o", NS));
            writer.add(events.createStartElement("o", NS, "order"));
            writer.add(events.createAttribute("amount", "12.50"));
            writer.add(events.createCharacters("Hà Nội & 🌏"));
            writer.add(events.createEndElement("o", NS, "order"));
            writer.add(events.createEndElement("o", NS, "orders"));
            writer.add(events.createEndDocument());
            writer.flush();
        } finally {
            writer.close();
        }
        return output.toString();
    }

    public static void main(String[] args) throws Exception {
        String xml = buildXml();
        XMLInputFactory input = XMLInputFactory.newDefaultFactory();
        input.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        input.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        input.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        input.setXMLResolver((publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException("External entity blocked");
        });
        String root = "";
        String body = "";
        String namespace = "";
        XMLEventReader reader =
                input.createXMLEventReader(new StringReader(xml));
        try {
            while (reader.hasNext()) {
                XMLEvent event = reader.nextEvent();
                if (event.isStartElement()) {
                    StartElement start = event.asStartElement();
                    QName name = start.getName();
                    if ("orders".equals(name.getLocalPart())) {
                        root = name.getLocalPart();
                        namespace = name.getNamespaceURI();
                    }
                    if ("order".equals(name.getLocalPart())) {
                        body = reader.getElementText();
                    }
                }
            }
        } finally {
            reader.close();
        }
        System.out.println("root=" + root);
        System.out.println("namespace=" + namespace);
        System.out.println("orderText=" + body);
        System.out.println("escapedAmpersand=" + xml.contains("&amp;"));
    }
}
```

**Note:** `StringWriter` and `StringReader` do not hold OS handles but use heap memory, making them suitable for small demos. For large XML, open a `Writer`/`OutputStream` from a file or network stream and close the underlying source separately via try-with-resources. Per the API, `XMLEventWriter.close()` **is not guaranteed to close the underlying `Writer`/`OutputStream`**; manage external sources/destinations according to their own contracts.

### 10.2. Compiling, Running, and Stdout

```bash
javac -encoding UTF-8 XMLEventWriterDemo.java
java XMLEventWriterDemo
```

**Exact stdout verified on JDK:**

```text
root=orders
namespace=urn:demo:orders
orderText=Hà Nội & 🌏
escapedAmpersand=true
```

**Explanation:**
1. `root=orders` and `namespace=urn:demo:orders`: the event writer emitted a valid namespace declaration.
2. `orderText=Hà Nội & 🌏`: the reader read back Unicode and the text that was XML-escaped during serialization.
3. `escapedAmpersand=true`: the XML output contains `&amp;` instead of a raw `&`.
4. `XMLEventFactory` creates events; `XMLEventWriter` serializes them; `XMLEventReader` parses them back to verify semantic integrity.

**Extension:** If the goal is exporting large XML, replace `StringWriter` with `Files.newBufferedWriter(path, UTF_8)` and feed data record by record into the writer. Even when input/output is streamed, the application still needs limits on record count, text length, cancellation, and backpressure.

## 11. Event-Processing Architecture in Real Applications

### 11.1. Scanning Records via a State Machine

When XML contains many records, you can process it in a single pass without creating a DOM:
1. Catch `StartElement` `order` in the valid namespace.
2. Read the `id`/`amount` attributes.
3. Start a small domain object or state for the current record.
4. Receive text/nested elements while enforcing field limits.
5. Upon receiving the matching `EndElement` `order`, validate the record and send it to the sink.
6. Clear the record state before reading the next record.

If the XML allows nested elements with the same name, **do not rely on a single boolean `insideOrder`**. You must maintain depth/a stack and `QName` to identify the exact closing point, avoiding closing a record prematurely or accepting a tag belonging to an unexpected parent.

Diagram:

```text
StartElement(orders)
    |
StartElement(order) -> read attributes
    |
  StartElement(customer)
    |
    Characters chunks -> bounded accumulation
    |
  EndElement(customer)
    |
  StartElement(note)
    |
    Characters chunks -> process/write output
    |
  EndElement(note)
    |
EndElement(order) -> validate + emit record
    |
[next order] ...
    |
EndElement(orders)
```

For large fields, **do not call `getElementText()`**. Instead, while inside the corresponding text region, process `event.asCharacters().getData()` in chunks. Do not keep a `List<XMLEvent>` of the entire document before analyzing it.

### 11.2. Separate EventHandler Instead of One Giant Loop

A useful architecture:
- **XML layer:** factory creation, hardening, closing the reader/source.
- **Parser state layer:** converts valid events into domain objects, checks `QName`/depth.
- **Validation layer:** checks field sizes, types, and business rules.
- **Sink layer:** writes to a database, message queue, file, or batch consumer.
- **Observability layer:** counts records/errors, measures timing, and avoids logging sensitive payloads.

If the sink is slow, use a bounded queue/backpressure so the parser does not push records into RAM without bound. In asynchronous processing, do not hand an `XMLEventReader` to another thread and close the source on the original thread; the parser and source must share a clear ownership/lifetime. Although `XMLEvent` objects can be stored, they hold text/metadata and are not free.

### 11.3. Error Policy: Malformed, Policy Rejection, and Sink Errors

Distinguish between:
- **`XMLStreamException`**: malformed XML, parser error, DTD policy rejection.
- **`IllegalArgumentException`**: unsupported factory property or invalid property value.
- **`NumberFormatException`**: non-numeric or oversized attribute value.
- **`IOException`**: source/destination read/write failure (depending on API wrappers).
- **`SQLException`** or downstream errors: persisting parsed data to the database fails.

Do not retry the same malformed XML payload or XML whose entities were rejected by security policy. For transient I/O errors, retrying requires **opening a new source**; an old event reader cannot automatically rewind from where it left off. If downstream has already received a subset of records, you need an idempotency/checkpoint/rollback policy to prevent duplicate writes.

## 12. XML Namespaces and Practical Validation

### 12.1. QName, Local Part, Prefix, and URI

`javax.xml.namespace.QName` has three common parts: `namespaceURI`, `localPart`, and `prefix`. Use `getNamespaceURI()` and `getLocalPart()` for business routing; the prefix is just how it is written in the XML document.

For example, the following two documents have equivalent expanded names:

```xml
<a:order xmlns:a="urn:demo:orders" amount="12.50"/>
```

```xml
<b:order xmlns:b="urn:demo:orders" amount="12.50"/>
```

If code compares the string literal `"a:order"`, it may fail on `"b:order"` even though the namespace is the same. Use `QName` to avoid this bug. `StartElement.getAttributeByName` also requires a `QName` matching the attribute's namespace.

### 12.2. StAX Is a Parser, Not a Default XSD Validator

`XMLEventReader` parses **well-formed XML** according to the parser/configuration. It does not automatically guarantee that:
- Root/child elements appear in the business schema's order.
- The `amount` attribute is always present, a valid number, and within precision bounds.
- Text data complies with length/normalization policies.
- The XML passes XSD validation.
- The content does not contain sensitive information or domain-level malicious data.

If XSD validation is needed, use a separately hardened `SchemaFactory`/`Validator`, lock down external schema/DTD access, and use only trusted schemas. StAX security settings **do not automatically apply** to another validator or transformer. Schema validation and business processing may require two passes or a provider-compatible streaming validator; design data sizing and access permissions carefully.

## 13. Data Preservation, Encoding, and Event Locations

### 13.1. Input Encoding

`Reader` is already decoded; `InputStream` is bytes. If XML declares `encoding="UTF-8"` but the application manually decodes it using the wrong charset before creating a `Reader`, StAX cannot undo all the corruption that already occurred. Use `Files.newBufferedReader(path, StandardCharsets.UTF_8)` when the file is known to be UTF-8, or supply an `InputStream` so the parser detects XML encoding per the specification.

For output from an event writer, avoid declaring `UTF-8` in the XML declaration while writing bytes with a different charset. When digitally signing XML or comparing documents, determine whether the product requires **identical XML semantics** or **byte-for-byte equality**: parsers/writers can alter escaping, attribute order, namespace prefixes, whitespace, or encoding declarations.

### 13.2. Event getLocation()

`XMLEvent.getLocation()` returns a `Location` supporting line/column/public ID/system ID when the provider has that data. `XMLStreamException.getLocation()` helps pinpoint parser errors, though line/column may be unknown or best-effort; do not infer exact byte offsets from line/column.

Snippet example:

```java
try {
    while (events.hasNext()) {
        XMLEvent event = events.nextEvent();
        Location location = event.getLocation();
        if (location != null
                && event.isStartElement()) {
            System.out.println(
                    "line=" + location.getLineNumber());
        }
    }
} catch (XMLStreamException e) {
    Location error = e.getLocation();
    if (error != null) {
        System.err.println(
                "invalidXmlAtLine=" + error.getLineNumber());
    }
    throw e;
}
```

This is a **snippet**, requiring imports for `javax.xml.stream.Location`, `XMLEventReader`, `XMLEvent`, `XMLStreamException`, and `throws XMLStreamException` on the method. There is no fixed stdout because line/column numbers vary by document and provider. **Do not log entire XML payloads or source URLs containing secrets** just to debug line locations.

### 13.3. Unicode and Text Analysis

`Characters.getData()` is a Java `String`. `String.length()` counts **UTF-16 code units**. The emoji `🌏` typically takes two `char`s, whereas its code point count is one. If enforcing field limits measured in bytes, characters, code points, or grapheme clusters, define the unit explicitly per business requirements; do not substitute byte size for code point count.

In the example, `"Xin chào &amp; 🌏"` in XML is converted by the parser into `"Xin chào & 🌏"`. This is normal XML unescaping, **not data loss**. If the XML stream is re-serialized, different lexical representations of the same text can be equivalent.

## 14. Performance and Memory of the Event-Object Model

An `XMLEventReader` creates/returns event objects. It is useful when:
- Events need to flow through a multi-stage processing pipeline.
- `peek()` is needed to route the upcoming event.
- An `EventFilter` predicate is needed to obtain a subset of events.
- An XML stream needs to be forwarded to an `XMLEventWriter`.

However, there are trade-offs:
- Many events increase object allocation and GC pressure compared to the cursor style in some providers.
- `getElementText()` can coalesce an entire element's content into a large `String`.
- `XMLEvent` can hold references to strings/attributes/namespaces; caching too many events grows the heap.
- `createFilteredReader` must consume events from the underlying parser to skip rejected ones; filtering does not shrink input size or guarantee all XML is safe.
- If input comes from JDBC/HTTP, the driver/client may buffer before passing a `Reader`.
- Extremely large XML text elements or namespace maps can cause memory spikes even without a DOM.

### 14.1. Meaningful Benchmarks

Measure on real data and the real provider:
1. **Peak heap / allocation rate / GC pauses** between `XMLStreamReader` and `XMLEventReader`.
2. **Events/s** and **records/s**, total latency, and time-to-first-record.
3. Input size, depth, attribute count, Unicode, and text lengths.
4. Number of objects/records retained by the application.
5. Network/database buffering, and pool occupancy if the source is `SQLXML`.
6. XML validation/hardening overhead and filter impact.

If very little information is needed per event, the cursor API is often simpler on allocations. If the pipeline requires event objects, the event reader reduces boilerplate when forwarding or transforming. **Choose based on correctness and benchmarks, not the word "advanced".**

### 14.2. Thread Safety and Ownership

`XMLEventReader` holds sequential state; do not share one reader across threads or requests. `XMLInputFactory` is mutable and its threading contract depends on the provider; do not mutate properties on a shared factory while concurrently creating parsers without verifying thread safety. `XMLEventFactory`/`XMLEventWriter` also require checking provider docs before sharing.

A clean pattern is **one parsing operation owns its source + event reader**, closing both in the same scope; parsed domain values can be passed downstream through independent interfaces and bounded queues.

## 15. Common Errors When Using XMLEventReader

| Issue | Why It Happens | How to Fix |
| --- | --- | --- |
| `nextEvent()` throws `XMLStreamException` | Malformed XML, input/encoding error, or security policy rejection. | Inspect input, parser location, hardening; never disable security just to "make it run". |
| `nextEvent()` hits EOF when called again | Not checking `hasNext()`. | Use a `while (reader.hasNext())` loop. |
| `peek()` returns `null` and is cast | No events remaining. | Check for `null` first. |
| Calling `asStartElement()` on `Characters` | Mismatched event type. | Check `event.isStartElement()` before casting. |
| `getAttributeByName` returns `null` | Missing attribute or wrong `QName` namespace. | Check for `null`, namespace, and schema. |
| `getElementText()` throws an error | Not on `START_ELEMENT` or has a nested child. | Use only for small text-only elements; otherwise use an event loop. |
| `nextTag()` throws an error | Non-whitespace text/mixed content encountered. | Use full `nextEvent()`. |
| Filter keeps only `START_ELEMENT` then parses text | `CHARACTERS`/`END_ELEMENT` were hidden. | Do not treat a filtered reader as a full XML tree. |
| Parser still calls external URL | Factory did not disable DTD/entities/resolver. | Harden factory before creating reader; fail closed. |
| Assuming `SUPPORT_DTD=false` guarantees `DOCTYPE` always throws | Some providers skip DTDs silently. | Enforce/test `DOCTYPE` rejection policy separately. |
| File remains locked after `XMLEventReader.close()` | Closing the parser does not close the underlying input source. | Close `Reader`/`InputStream` separately. |
| Entire event stream kept in a `List` | Loses streaming and risks OOM. | Keep only small record/state; use bounded sinks. |
| Vietnamese/emoji data corrupted | Decoded with wrong charset or mishandled code units. | Use explicit UTF-8 at byte boundaries; run round-trip tests. |
| Hardcoding prefix `o` in comparisons | XML uses a different prefix for the same namespace. | Match `QName` URI + local part. |
| `createCharacters` writes broken XML via manual markup concat | Unescaped input and misused writer. | Use `EventFactory` + `EventWriter` APIs properly. |
| Missing namespace declarations | XML output uses an unbound prefix. | Add `createNamespace(prefix, URI)` in the appropriate scope. |
| Test counts orders successfully while XML violates schema | Demo does not validate full structure. | Check root/depth/schema/business constraints. |
| XSD validation fetches over the network | Validator/schema factory was not hardened. | Lock down external schema/DTD; allowlist trusted schemas. |

## 16. Pre-Production Testing Checklist

**Test 1 — Event types.** XML containing `START/END_DOCUMENT`, `START/END_ELEMENT`, `COMMENT`, `CHARACTERS`, `CDATA`, `PI`; verify classification per provider.

**Test 2 — Namespaces.** Replace prefix `o` with `x` while keeping the URI; parser produces identical business results.

**Test 3 — Attributes.** Missing `amount`, non-numeric value, overly long number, attribute in another namespace; code must fail cleanly in a controlled way.

**Test 4 — Unicode.** Vietnamese, CJK, emoji, XML escaping; parsed text matches expectations.

**Test 5 — Peek.** Two consecutive `peek()` calls do not consume the event; `nextEvent()` afterwards returns the previewed event.

**Test 6 — getElementText.** Text-only case works; nested child/mixed content throws per contract; large data is not accumulated unboundedly.

**Test 7 — nextTag.** Test on whitespace-only between tags and on non-whitespace text; ensure no data is lost.

**Test 8 — Filter.** Count filtered `START_ELEMENT`s; never call `getElementText()` on a stream where `CHARACTERS`/`END_ELEMENT` were dropped.

**Test 9 — Writer.** `XMLEventFactory`/`XMLEventWriter` generates XML with namespaces/escaping, parses it back, and verifies content.

**Test 10 — External entities.** DTD contains external file/HTTP references; confirm zero file/network access and payload rejection per policy.

**Test 11 — Standalone DOCTYPE.** If business policy bans all `DOCTYPE`s, test a `DOCTYPE` without any referenced entity; verify provider rejection behavior.

**Test 12 — Unsupported security setting.** Simulate or swap in a provider rejecting `ACCESS_EXTERNAL_DTD` or a required property; application **fails closed**.

**Test 13 — XML bombs.** Deeply/widely nested documents, huge text, many attributes/records; verify limits and bounded memory.

**Test 14 — I/O failure.** Source closed mid-read, timed out, or canceled; ensure reader/source cleanup and no retry on an already-consumed source.

**Test 15 — Provider upgrades.** Upgrade JDK or swap StAX implementation; re-run security and event-model tests.

**Test 16 — Integration.** Read from `SQLXML`, HTTP, and large files; verify connection/transaction/source lifecycle, GC/network/latency metrics, and no logging of raw sensitive payloads.

## 17. Advanced Exercises

1. **Namespace analysis:** given XML using two namespaces with the same local name `order`, count only elements belonging to `urn:demo:orders`.
2. **Attribute reading:** add `currency` to `order`, validate against an allowlist `VND`/`USD`, and use `BigDecimal` for totals without `double`.
3. **Safe statistics:** replace `getElementText()` with chunked `Characters` event processing, capping `customer` text at 1,024 Java `char` units.
4. **EventFilter:** create a filter returning both `START_ELEMENT` and `END_ELEMENT` for a namespace. Explain why keeping only start/end is still insufficient to reconstruct text data.
5. **Streaming transform:** use `XMLEventReader` and `XMLEventWriter` to strip comments from XML while preserving structure/names/namespaces; include a well-formed document test.
6. **Security test:** add a `DOCTYPE` without referencing an entity and verify whether the provider throws or skips; if policy forbids it, adjust to a verified rejection mechanism.
7. **Location diagnostics:** read `XMLEvent.getLocation()` when a required attribute is missing; log only line/column, never raw XML containing PII.
8. **JDBC source:** read `SQLXML.getCharacterStream()` from a test database (if supported by the driver) and pass it to `createXMLEventReader`; manage `SQLXML.free()` and transactions.
9. **Throughput test:** compare the event and cursor APIs on a sufficiently large file, measuring heap/GC/events/s without drawing performance conclusions from a tiny XML sample.

## 18. Review Questions

**Q1. What is the core difference between XMLEventReader and XMLStreamReader?**

`XMLEventReader` returns `XMLEvent` objects via `nextEvent()`, whereas `XMLStreamReader` advances a cursor via `next()` and reads data from the current state.

**Q2. Does `peek()` consume the event?**

No. It inspects the next event without advancing the iterator. It returns `null` if no events remain per the contract.

**Q3. Can `getElementText()` be used on every START_ELEMENT?**

No. It is intended for **text-only** elements of reasonable size; nested children can throw `XMLStreamException`, and huge text creates memory pressure.

**Q4. Can `nextTag()` skip arbitrary text between elements?**

No. It skips only insignificant events per the contract; encountering non-whitespace text or mixed content can throw an exception.

**Q5. How do you read the name and attributes of a StartElement?**

Use `event.asStartElement().getName()` to get the `QName`, and `getAttributeByName(QName)` for attributes; check for `null` and the correct namespace.

**Q6. Is `Characters.getData()` guaranteed to contain an element's entire text?**

No. A parser can split text across multiple `Characters`/`CDATA` events; for large text, multiple chunks must be handled.

**Q7. Does EventFilter automatically protect against XXE?**

No. A filter only selects events visible to the consumer. You must configure `XMLInputFactory` to block external DTDs/entities **before parsing**.

**Q8. Does `SUPPORT_DTD=false` prove every DOCTYPE will be rejected?**

No. Some providers do not process DTDs yet still accept a `DOCTYPE` declaration. You must test and enforce policy as required.

**Q9. Can you close XMLEventReader without closing InputStream?**

You should not. Per the Javadoc, `XMLEventReader.close()` does not automatically close the underlying input source; use try-with-resources for the source separately.

**Q10. How do XMLEventFactory and XMLInputFactory differ?**

`XMLEventFactory` creates event objects for writing/transforming. `XMLInputFactory` creates parsers/readers to read XML.

**Q11. Why does a writer need createNamespace?**

When output uses a prefix like `o:orders`, the prefix must be bound to a namespace URI via an `xmlns:o` declaration in a valid scope.

**Q12. Does keeping every XMLEvent still provide memory-efficient streaming?**

No. Event objects hold text/metadata and consume heap. Retain only minimal state and use limits/bounded sinks.

**Q13. Does Java 17 require adding a legacy StAX parser?**

No. `javax.xml.stream` is in the standard `java.xml` module. Use a third-party provider only with good reason and after auditing security and compatibility.

**Q14. Why use BigDecimal for amount?**

Because decimal monetary amounts require exact arithmetic; summing with `double` can introduce rounding errors. Production code must also bound precision, scale, and input size.

## 19. Modern Application Checklist

- Choose `XMLInputFactory.newDefaultFactory()` (JDK provider) or `newFactory()` under control.
- Set `IS_NAMESPACE_AWARE=true` and DTD/external entity policies **before** creating the event reader.
- Fail closed if a required security setting is unsupported by the parser/provider.
- Prefer `nextEvent()`, `peek()`, and `hasNext()` for the event-object model.
- Use `XMLEvent` predicates/`getEventType` before calling `asStartElement()`/`asCharacters()`.
- Read `QName` via namespace URI + local name, without hardcoding prefixes.
- Use `getElementText()` only for text-only, bounded fields; never on very large bodies.
- Use `nextTag()` only when genuinely processing element-only content.
- Handle `Characters`/`CDATA` that may span multiple events; never assume one per element.
- Separate `XMLEventReader`, `EventFilter`, and `XMLEventWriter` per their contracts; a filter is not a validator.
- Close the event reader **and** `Reader`/`InputStream`; do not share a stateful reader across threads.
- With JDBC/HTTP, keep the source/connection/response open until parsing finishes; clean up resources in the proper order.
- Enforce limits on bytes, depth, attributes, record count, text length, processing time, and concurrency.
- Test XXE/SSRF/DTD, Unicode, namespaces, malformed input, and provider upgrades.
- Do not log XML payloads containing PII/secrets, URLs with credentials, or arbitrary dynamic input.
- Use supported Java 17+ APIs; no legacy XML libraries are needed for basic or advanced StAX.

## 20. Official References

- [Java SE 17 — XMLEventReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): `nextEvent`, `peek`, `getElementText`, `nextTag`, `close`, and the event reader contract.
- [Java SE 17 — XMLEvent](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/events/XMLEvent.html): predicates, `getEventType`, `asStartElement`, `asCharacters`, `getLocation`.
- [Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): creating event readers from `Reader`/`InputStream`, `createFilteredReader`, security properties.
- [Java SE 17 — StartElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/events/StartElement.html): `QName`, attributes, namespaces.
- [Java SE 17 — EndElement](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/events/EndElement.html): closing tag and namespaces.
- [Java SE 17 — Characters](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/events/Characters.html): text, CDATA, whitespace.
- [Java SE 17 — EventFilter](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/EventFilter.html): filtering `XMLEvent`.
- [Java SE 17 — XMLEventFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventFactory.html): creating XML events.
- [Java SE 17 — XMLEventWriter](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventWriter.html): writing XML events.
- [Java SE 17 — XMLStreamException](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): parse errors and location.
- [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html): properties restricting external access.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): StAX hardening, XXE, and protecting against external resource access.
- [Java SE 25 — XMLEventReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): reference for current API behavior on newer JDKs.
