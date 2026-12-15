# Choosing StAX When Bounded Memory and Sequential Reading Are Needed

## 1. The Problem: Large XML, Yet the Application Only Needs to Read Record by Record

Suppose a system receives an XML file containing hundreds of thousands of `<record>` elements, while the actual requirement is simply to **read sequentially, validate each record, and forward it to the next processing step**. Building the entire DOM tree in memory can incur heap overhead significantly larger than the XML file itself because the application retains nodes, attributes, text, parent–child links, and related objects.

**StAX** (*Streaming API for XML*) is Java's **pull parsing** API: the application controls when to pull the next event or element from the XML source. By holding data for only **the single element currently being processed**, you can drastically reduce the XML data retained on the application heap compared to DOM.

~~~text
XML File/InputStream/Reader
             |
             v
      XMLInputFactory
             |
             v
    XMLStreamReader (cursor)
             |
             | next() moves forward
             v
  START_ELEMENT -> CHARACTERS -> END_ELEMENT
             |
             v
  Validate + process 1 record -> write/emit onward
             |
             v
  Drop reference to old record, read next record
~~~

**Rule to remember:** StAX does not automatically guarantee "constant memory." Total memory still depends on **the parser implementation, event/text buffer sizes, XML depth, namespaces/DTDs, coalescing, and especially how the application accumulates data**. Calling `getElementText()` on an element holding several GB of text, or adding every record to an `ArrayList`, can still exhaust memory.

### Learning Objectives

After this lesson, you will know:

1. When to choose StAX over DOM, SAX, or object-mapping parsers.
2. How to distinguish StAX's `XMLStreamReader` (cursor) and `XMLEventReader` (event objects).
3. How to write a sequential parser using `XMLInputFactory.newFactory()`, `hasNext()`, `next()`, and `XMLStreamConstants`.
4. How to retain state for only one record while bounding field sizes, depth, and record count.
5. How to handle `CHARACTERS` split across chunks, XML namespaces, attributes, whitespace, and cursor state.
6. How to lock down DTDs, external entities, and external DTD access; **fail closed** if the parser does not support required security configuration.
7. How to close `XMLStreamReader`/`XMLEventReader` **and** `InputStream`/`Reader`; why closing the parser does not automatically close the source.
8. How to test a Java 17+ program on sequentially generated XML, including XXE and oversized-field cases.
9. How to evaluate performance and memory by measuring on the **real driver/parser and workload**, rather than claiming O(1) unconditionally.

## 2. StAX Remains a Current Java API

StAX resides in the **`java.xml`** module across these packages:

- `javax.xml.stream`: `XMLInputFactory`, `XMLStreamReader`, `XMLEventReader`, `XMLStreamConstants`, `XMLStreamException`, `XMLOutputFactory`, `XMLStreamWriter`.
- `javax.xml.stream.events`: `XMLEvent`, `StartElement`, `EndElement`, `Characters`, `Attribute`, etc.
- `javax.xml.namespace`: `QName` for comparing names with namespace URIs.
- `javax.xml.XMLConstants`: properties restricting XML external resource access.

StAX was introduced into Java SE in **Java 6** (Javadoc `Since: 1.6`) and **remains in Java SE 26**. The examples here compile with **`javac --release 17`**, using Java 17+ while keeping the focus on currently supported StAX — avoiding obsolete API patterns.

**The package name `javax.xml.stream` is correct** for Java SE's current StAX API. Do not mechanically rename it to `jakarta.xml.stream`; that is not the package the JDK uses.

An XML source can come from `Files.newInputStream(path)`, `Files.newBufferedReader(path, UTF_8)`, a bounded HTTP body stream, or another stream source. **You are not required to load the input into a `String` or `byte[]` before parsing.**

## 3. Comparing StAX, DOM, SAX, and Object Binding

| Criterion | DOM | SAX | StAX | XML-to-Object Binding |
| --- | --- | --- | --- | --- |
| Reading style | Builds document tree for arbitrary traversal | Parser **pushes** callbacks to handler | Application **pulls** events/cursor via `next()` | Typically builds object model; depends on binding |
| Choosing when to read next | After tree construction | Driven by parser; callback-based | **Driven by application loop** | Framework-dependent |
| Random access | Convenient: parent/children/siblings | Not convenient | Not convenient; typically forward-only | Convenient if object model is materialized |
| Application memory | Typically grows with total tree size | Can stay low if handler processes only current item | Can stay low if not accumulating | Can be large if building the entire graph |
| State management | Easy to query multiple positions | Callbacks must manage state | Application manages state cleanly in a loop | Schema/domain-driven |
| Process item by item and discard | Must avoid building all nodes | Suitable | **Very suitable** | May offer dedicated streaming APIs |
| Edit XML at arbitrary positions | Convenient in DOM | No | No — must write new output | Framework-dependent |
| Namespace-aware | Yes | Yes | Yes | Yes with proper mapping |
| XXE / resource limit controls | Must configure securely | Must configure securely | **Must configure securely** | Never assume secure by default |

### 3.1. When to Choose StAX?

Choose StAX when:

- The XML file is **large** and structured regularly enough to process from start to end.
- You only need to read `record`/`item` elements and skip irrelevant parts.
- You can process **each record independently** and write to a DB, send bounded batches, or aggregate.
- You want to pause reading when downstream slows down (application-controlled backpressure).
- You want to stop early once the needed element is found.
- You do not need arbitrary XPath queries across an entire retained tree.
- You can enforce depth/field-size, namespace, and input limits.

Import log example:

~~~text
<records>
    <record id="1"><name>Người 1</name></record>
    <record id="2"><name>Người 2</name></record>
    ...
    <record id="10000"><name>Người 10000</name></record>
</records>
~~~

If the application needs only `id` and `name` for each record, StAX can parse events for record 1, finish processing it, and proceed to record 2 **without retaining all 10,000 records**.

### 3.2. When Does DOM Make More Sense?

When documents are **small with clear size bounds**, require searching nodes repeatedly, backward traversal, tree edits, or complex tree/XPath operations. DOM can make code simpler and cheaper than hand-rolling a state machine. Do not pick StAX mechanically just because "streaming is better."

### 3.3. When Does SAX Make More Sense?

SAX (push) can also keep memory low and works very well when callback-driven processing fits your application or existing libraries. StAX shines when you want a **sequential loop at the call site** dictating when to read the next element; SAX shines when callback logic is easier to organize. There is no single universal performance winner; benchmark.

### 3.4. When Should You Not Pick Plain StAX Alone?

If business logic must look back across many nodes, join data between distant elements, or edit XML arbitrarily in place, you may need temporary indexing/spooling, DB staging, an object model, DOM for small subtrees, or another architecture. StAX can still serve as the initial reader, yet the **application pipeline's** memory determines the overall footprint.

## 4. Two Pull Parsing APIs: Cursor and Event

### 4.1. `XMLStreamReader` — Cursor API

`XMLInputFactory.createXMLStreamReader(...)` returns an `XMLStreamReader`. The parser holds a current position, with event type retrieved via `getEventType()` or the return value of `next()`. The API provides:

- `hasNext()`/`next()` to move forward.
- `getLocalName()`, `getNamespaceURI()`, `getName()` for element names.
- `getAttributeValue(namespaceURI, localName)` / `getAttributeCount()` for attributes at `START_ELEMENT`.
- `getTextCharacters()`, `getTextStart()`, `getTextLength()`, `getText()` for text at text events.
- `getLocation()` for line/column diagnostics.
- `nextTag()` to skip whitespace/comments in appropriate tag-only structures.
- `getElementText()` to read an element's text when its contract is met, **though it allocates a `String` for the entire element content**.

Cursor style usually performs fewer event-object allocations than the event API, yet **this alone does not guarantee it is faster across every parser and workload**.

### 4.2. `XMLEventReader` — Iterator/Event API

`XMLInputFactory.createXMLEventReader(...)` returns an `XMLEventReader`. `nextEvent()` yields event objects:

- `event.isStartElement()` / `event.asStartElement()`.
- `StartElement.getName()` (`QName`), `getAttributeByName(QName)`.
- `event.isCharacters()` / `event.asCharacters().getData()`.
- `event.isEndElement()` / `event.asEndElement()`.
- `peek()` to inspect the next event without advancing immediately.

The event API is handy when retaining an event briefly, forwarding events across steps, or building a more object-oriented pipeline. On the flip side it can allocate more objects, so **measure allocations and GC** if throughput or heap is critical.

### 4.3. Do Not Confuse "Pull" with "Loading the Whole File"

`next()` may trigger the parser to read additional bytes from the source and parse XML. It does not require loading the whole file into a `String`. Still, providers may use internal buffers, read ahead, or materialize certain constructs; thus "StAX = always O(1) total memory" is too strong a claim.

## 5. Event Model When Reading Sequentially

Given XML:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<records>
  <record id="7"><name>Xin chào</name></record>
</records>
~~~

The StAX loop receives (simplified):

~~~text
START_DOCUMENT
START_ELEMENT records
CHARACTERS whitespace
START_ELEMENT record [attribute id=7]
START_ELEMENT name
CHARACTERS "Xin chào"
END_ELEMENT name
END_ELEMENT record
CHARACTERS whitespace
END_ELEMENT records
END_DOCUMENT
~~~

The number of `CHARACTERS` events and whether `CDATA` is emitted separately depend on `XMLInputFactory.IS_COALESCING` and the provider. **One logical text node is not guaranteed to be a single event.** Correct code accumulates fragments *within bounds* or processes each fragment incrementally.

### 5.1. Call Getters Only on Valid Events

`getLocalName()` makes sense only on `START_ELEMENT`/`END_ELEMENT`; `getAttributeValue()` is normally used on `START_ELEMENT`; `getTextCharacters()` only on text-bearing events. Calling an accessor in the wrong state can throw `IllegalStateException`/`XMLStreamException` per contract.

### 5.2. Empty Elements Still Emit Two Events

`<name/>` is represented by StAX as `START_ELEMENT name` followed by `END_ELEMENT name`. Do not expect a dedicated `"EMPTY_ELEMENT"` event in the cursor API.

### 5.3. Namespaces: URI vs. Prefix

With:

~~~xml
<a:record xmlns:a="urn:example:records" id="1"/>
<b:record xmlns:b="urn:example:records" id="2"/>
~~~

Both elements (within a valid root) share the **same expanded name** `{urn:example:records}record` despite differing prefixes. When a schema defines namespaces, use `getNamespaceURI()` + `getLocalName()` or `QName`; **never** compare only prefixes `a`/`b`. The runnable example in section 8 deliberately accepts **no namespace** per its own input contract; to support namespaces, update that validation rather than disabling namespace processing for "convenience."

## 6. StAX Memory Usage Is Governed by the Application Itself

A parser can read 10,000 records sequentially while the application still runs out of memory if:

~~~java
// Anti-example; conceptual snippet, not a standalone file.
List<Record> allRecords = new ArrayList<>();
while (reader.hasNext()) {
    // Parse record...
    allRecords.add(parsedRecord); // Retains everything until end of file.
}
~~~

This is an **illustrative snippet showing the wrong goal**. Even though StAX parses sequentially, `allRecords` grows the heap linearly with record count.

A memory-bounded pipeline will:

1. Hold **only the current record** or a batch with a clear maximum size.
2. Process/validate each record and emit it downstream (DB writer, bounded queue, sink).
3. Avoid retaining all events, nodes, or records.
4. Cap **field length**, nested element count, attribute count, total record count, and total document bytes for untrusted sources.
5. Constrain string builders and serialization buffers; inspect parser buffering if an element carries huge text.
6. Close streams and parsers properly even on exceptions.

**Application-level estimate:** state retained by your code can stay close to `O(depth + maxCurrentRecordSize + boundedBatchSize)`, **independent of the number of processed records**. Yet this is a bound on application-held state, **not** a hard guarantee on total JVM/JAXP provider heap.

### 6.1. Why `getElementText` Can Negate the Benefit

~~~java
// Assuming reader is at START_ELEMENT <payload>.
String payload = reader.getElementText();
~~~

This is a **snippet**, not runnable standalone. `getElementText()` returns the entire element's text in one `String`; an enormous field can allocate massive RAM. It suits fields **already known to be small and trusted**, and should not be called unconditionally on external XML.

In the complete example, the parser reads `getTextLength()` + `getTextCharacters()` and **checks the limit before appending**.

### 6.2. Coalescing and Memory

Setting `XMLInputFactory.IS_COALESCING` to `true` instructs the parser to combine adjacent text/CDATA segments into one `CHARACTERS` event. This simplifies text handling yet can cause the parser to **buffer larger text payloads**. The example sets `false` to keep fragments controllable. Still, do not treat `false` as an absolute buffer cap across every implementation.

### 6.3. Backpressure Must Live in the Pipeline

If downstream database writes slow down, the parser loop can simply **pause calling `next()`** until the current record finishes processing. When using queues and concurrency, queues must be **bounded**; an unbounded `LinkedBlockingQueue` lets the application pile up millions of records even though the parser reads sequentially.

## 7. StAX Security for Untrusted Input

**XXE (XML External Entity)** vulnerabilities can let a parser access local files or networks, or trigger entity expansion leading to data leaks or DoS if configured insecurely. Never leave unclear provider defaults enabled for uploaded XML.

With modern `XMLInputFactory`, the measures typically required are:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External entity resolution denied");
});
~~~

This is a **snippet** requiring imports from `javax.xml.stream.*` and `javax.xml.XMLConstants`. Configuration must be applied **before creating parsers**. Section 8's runnable example uses these measures and additionally **rejects `DTD` events** if emitted by the provider. Per Oracle Java SE 26, `ACCESS_EXTERNAL_DTD=""` grants no protocol permissions for external DTD/DTD entities; this is a current meaningful property, not a legacy API.

### 7.1. Fail Closed if the Provider Rejects Configuration

`XMLInputFactory.setProperty` can throw `IllegalArgumentException` if a property is unsupported. **Never catch and ignore** required security properties. For untrusted XML, if you cannot verify the parser is configured properly, **reject processing or choose a tested provider**.

Implementations differ in how they handle resolvers and DTDs. Test against the actual provider loaded in your runtime environment (classpath/module path) rather than only the default JDK.

### 7.2. Disabling DTD Does Not Replace Input Bounds

Blocking external entities does not bound:

- Total XML bytes.
- Record and element counts.
- Nesting depth.
- Attribute counts and attribute lengths.
- Size of each text field.
- Parsing CPU time, heap, I/O timeouts, and concurrency quotas.
- Post-parse data (DB constraints / business validation).

The complete example sets `MAX_DEPTH=8`, `MAX_NAME_UNITS=128`, and `MAX_RECORDS=20000`. **Those do not bound total input bytes**; in production add a byte-counting wrapper or an ingestion-layer size policy. `Files.size(path)` is reliable only for stable, access-controlled files, not for an unknown-length network `InputStream`.

### 7.3. Entity Expansion, External Schemas, and Validation

StAX is not an XSD validator by default. If business logic needs XML Schema validation, use `javax.xml.validation.SchemaFactory`/`Validator` or an equivalent pipeline configured with **restricted external DTD/schema access**, secure processing, and resource limits. `XMLConstants.ACCESS_EXTERNAL_SCHEMA` applies to the corresponding validation APIs; never mistake plain `XMLInputFactory` for automatic XSD validation.

### 7.4. `XMLInputFactory` Across Multiple Providers

`XMLInputFactory.newFactory()` selects a provider based on the environment—either the JDK's built-in provider or a bundled third-party StAX library. Property support and performance may vary. In production, **test security properties and XXE attempts on the deployed provider**, audit libraries, and never blindly trust defaults.

## 8. Runnable Java 17+: Generate and Read 10,000 Records Without Building a DOM

The example `StaxBoundedReaderDemo.java` uses:

- `BufferedWriter` to write a 10,000-record UTF-8 file sequentially, **without building one giant XML `String` in memory**.
- `XMLStreamReader` stepping event by event via `reader.next()`.
- Keeping only `recordId`, `currentName`, a `StringBuilder` capped at 128 UTF-16 code units, `first`/`last`, and summary stats.
- Validating `depth`, `record count`, record name, and namespace.
- Rejecting `DTD`, blocking external entity resolution, and restricting external DTDs.
- Testing oversized names and unexpected nested markup.
- Closing the parser via `close()` in `finally`, closing the `InputStream` via try-with-resources, and deleting the temp file afterward.

**Scope limitation:** this illustrative parser accepts only the simplified schema `<records><record id="..."><name>...</name></record>...</records>` **without namespaces**. It is **not** a general-purpose XML schema validator; production code must adapt to the real schema.

### 8.1. File `StaxBoundedReaderDemo.java` (Standalone)

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import javax.xml.XMLConstants;
import javax.xml.stream.*;

public final class StaxBoundedReaderDemo {
    private static final int MAX_DEPTH = 8;
    private static final int MAX_NAME_UNITS = 128;
    private static final int MAX_RECORDS = 20_000;

    record Stats(int records, String first, String last, long nameUnits) {}

    static XMLInputFactory secureFactory() {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        // Fail rather than silently continue if required security controls
        // are not supported by the provider.
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLInputFactory.IS_COALESCING, false);
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entity resolution denied");
        });
        return factory;
    }

    static Stats parse(InputStream input) throws XMLStreamException {
        XMLStreamReader reader = secureFactory().createXMLStreamReader(input);
        int depth = 0;
        int records = 0;
        boolean inRecord = false;
        String recordId = null;
        String currentName = null;
        String first = null;
        String last = null;
        long units = 0;
        StringBuilder name = null;
        try {
            while (reader.hasNext()) {
                int kind = reader.next();
                switch (kind) {
                    case XMLStreamConstants.DTD:
                        throw new XMLStreamException("DOCTYPE is forbidden");
                    case XMLStreamConstants.START_ELEMENT: {
                        depth++;
                        if (depth > MAX_DEPTH) {
                            throw new XMLStreamException("Depth limit exceeded");
                        }
                        String tag = reader.getLocalName();
                        if (reader.getNamespaceURI() != null
                                && !reader.getNamespaceURI().isEmpty()) {
                            throw new XMLStreamException("Unexpected namespace");
                        }
                        if (depth == 1 && "records".equals(tag)) {
                            // root
                        } else if (depth == 2 && "record".equals(tag)) {
                            if (inRecord) throw new XMLStreamException("Nested record");
                            recordId = reader.getAttributeValue(null, "id");
                            if (recordId == null || recordId.isBlank()) {
                                throw new XMLStreamException("Missing record id");
                            }
                            currentName = null;
                            inRecord = true;
                        } else if (depth == 3 && inRecord && "name".equals(tag)) {
                            if (name != null || currentName != null) {
                                throw new XMLStreamException("Duplicate name");
                            }
                            name = new StringBuilder();
                        } else {
                            throw new XMLStreamException("Unexpected element " + tag);
                        }
                        break;
                    }
                    case XMLStreamConstants.CDATA:
                    case XMLStreamConstants.CHARACTERS:
                    case XMLStreamConstants.SPACE: {
                        if (name != null) {
                            int length = reader.getTextLength();
                            if (length > MAX_NAME_UNITS - name.length()) {
                                throw new XMLStreamException("Name size limit exceeded");
                            }
                            name.append(reader.getTextCharacters(),
                                    reader.getTextStart(), length);
                        } else if (!reader.isWhiteSpace()) {
                            throw new XMLStreamException("Text outside name");
                        }
                        break;
                    }
                    case XMLStreamConstants.END_ELEMENT: {
                        String tag = reader.getLocalName();
                        if (depth == 3 && "name".equals(tag) && name != null) {
                            currentName = name.toString().trim();
                            name = null;
                        } else if (depth == 2 && "record".equals(tag)) {
                            if (!inRecord || currentName == null
                                    || currentName.isEmpty()) {
                                throw new XMLStreamException("Invalid record");
                            }
                            records++;
                            if (records > MAX_RECORDS) {
                                throw new XMLStreamException("Record limit exceeded");
                            }
                            if (records == 1) first = recordId + ":" + currentName;
                            last = recordId + ":" + currentName;
                            units += currentName.length();
                            inRecord = false;
                        }
                        depth--;
                        break;
                    }
                    default:
                        break;
                }
            }
            if (depth != 0 || inRecord || name != null) {
                throw new XMLStreamException("Incomplete XML");
            }
            return new Stats(records, first, last, units);
        } finally {
            reader.close();  // Does not guarantee closing the InputStream.
        }
    }

    static Stats parseString(String xml) throws Exception {
        try (InputStream input = new ByteArrayInputStream(
                xml.getBytes(StandardCharsets.UTF_8))) {
            return parse(input);
        }
    }

    static boolean rejected(String xml) throws Exception {
        try {
            parseString(xml);
            return false;
        } catch (XMLStreamException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("stax-records-", ".xml");
        try {
            try (BufferedWriter out = Files.newBufferedWriter(path,
                    StandardCharsets.UTF_8)) {
                out.write("<?xml version=\"1.0\" encoding=\"UTF-8\"?><records>");
                for (int i = 1; i <= 10_000; i++) {
                    out.write("<record id=\"" + i + "\"><name>Người "
                            + i + "</name></record>");
                }
                out.write("</records>");
            }

            Stats stats;
            try (InputStream input = Files.newInputStream(path)) {
                stats = parse(input);
            }

            if (stats.records() != 10_000
                    || !"1:Người 1".equals(stats.first())
                    || !"10000:Người 10000".equals(stats.last())) {
                throw new AssertionError("Unexpected stream result: " + stats);
            }
            System.out.println("records=" + stats.records());
            System.out.println("first=" + stats.first());
            System.out.println("last=" + stats.last());
            System.out.println("name-units=" + stats.nameUnits());

            String doctype = "<!DOCTYPE records [<!ENTITY secret "
                    + "SYSTEM 'file:///nonexistent-private-file'>]>"
                    + "<records><record id='1'><name>&secret;</name></record></records>";
            if (!rejected(doctype)) throw new AssertionError("DTD not blocked");
            System.out.println("doctype-blocked=true");

            String hugeName = "<records><record id='2'><name>"
                    + "x".repeat(129) + "</name></record></records>";
            if (!rejected(hugeName)) throw new AssertionError("Field limit failed");
            System.out.println("oversize-name-blocked=true");

            String nested = "<records><record id='1'><name>"
                    + "<deep>x</deep></name></record></records>";
            if (!rejected(nested)) throw new AssertionError("Unexpected element accepted");
            System.out.println("nested-element-blocked=true");
            System.out.println("tests=PASS");
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

### 8.2. Compile and Run

Save with exact name `StaxBoundedReaderDemo.java`, using JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 StaxBoundedReaderDemo.java
java StaxBoundedReaderDemo
~~~

**Exact stdout**, compiled and run on OpenJDK 24 with `--release 17`:

~~~text
records=10000
first=1:Người 1
last=10000:Người 10000
name-units=98894
doctype-blocked=true
oversize-name-blocked=true
nested-element-blocked=true
tests=PASS
~~~

### 8.3. Explaining the Results

- `records=10000`: the parser processes 10,000 `record` elements in a single sequential pass, without creating a DOM or a list of 10,000 records.
- `first=1:Người 1` and `last=10000:Người 10000`: the code keeps only **the first and last records as short strings** for illustration rather than retaining the full list.
- `name-units=98894`: total **UTF-16 code units** (`String.length()`) across the names; this is neither total UTF-8 bytes nor grapheme cluster count.
- `doctype-blocked=true`: input with `DOCTYPE`/external entity is rejected on the **tested JDK provider**. Never assume every other provider behaves identically without testing it.
- `oversize-name-blocked=true`: a 129-char name exceeds `MAX_NAME_UNITS=128` and is rejected before appending.
- `nested-element-blocked=true`: the simplified schema disallows `<deep>` inside `<name>`.
- `tests=PASS`: assertions completed and the temporary file was deleted in `finally`.

**Result boundary:** the code does not print actual heap usage. It **demonstrates a design that avoids retaining the entire object graph**, rather than **proving a strict absolute byte-heap ceiling** across every JVM and parser. To prove memory targets, benchmark against your real workload/provider and compare GC allocations.

### 8.4. Why Does the Code Avoid `getElementText`?

To enforce the limit **before accumulating**, the code reads each fragment via `getTextLength()` and `getTextCharacters()`, appending into a `StringBuilder` capped at 128 UTF-16 units. With `getElementText()`, the entire element text could materialize into a `String` before you ever get a chance to check its length.

### 8.5. Resource Ownership in the Example

`XMLStreamReader.close()` does not guarantee closing the supplied `InputStream`. The example uses:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    Stats stats = parse(input);
    // Use the summarized result.
}
~~~

This is a **snippet** requiring `path`, `parse`, and `Stats` from the full example. `parse` calls `reader.close()` itself; the caller still **closes the source via try-with-resources**. If using a `Reader` instead of an `InputStream`, close the `Reader` separately if you own it.

## 9. Runnable Java 17+: `XMLEventReader` When You Want Event Objects

In the previous program, the cursor API always tracks **a single current event position**. When code needs standalone event objects to dispatch to handlers or peek ahead with `peek()`, `XMLEventReader` is often easier to work with.

The example `StaxEventReaderDemo.java` still **builds no DOM** and retains only one `StringBuilder` for the current item. It uses a small XML input to highlight the differences between cursor and event APIs.

### 9.1. File `StaxEventReaderDemo.java` (Standalone)

~~~java
import java.io.*;
import javax.xml.XMLConstants;
import javax.xml.stream.*;
import javax.xml.stream.events.*;

public final class StaxEventReaderDemo {
    public static void main(String[] args) throws Exception {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entity denied");
        });

        String xml = "<r><item id='1'>Một</item><item id='2'>Hai</item></r>";
        try (StringReader source = new StringReader(xml)) {
            XMLEventReader events = factory.createXMLEventReader(source);
            try {
                String id = null;
                StringBuilder text = null;
                int count = 0;
                while (events.hasNext()) {
                    XMLEvent event = events.nextEvent();
                    if (event.isStartElement()) {
                        StartElement element = event.asStartElement();
                        if (element.getName().getLocalPart().equals("item")) {
                            Attribute attr = element.getAttributeByName(
                                    new javax.xml.namespace.QName("id"));
                            if (attr == null) throw new XMLStreamException("Missing id");
                            id = attr.getValue();
                            text = new StringBuilder();
                        }
                    } else if (event.isCharacters() && text != null) {
                        Characters characters = event.asCharacters();
                        if (characters.getData().length() > 64 - text.length()) {
                            throw new XMLStreamException("Item too long");
                        }
                        text.append(characters.getData());
                    } else if (event.isEndElement()) {
                        EndElement element = event.asEndElement();
                        if (element.getName().getLocalPart().equals("item")) {
                            if (id == null || text == null) {
                                throw new XMLStreamException("Missing item state");
                            }
                            System.out.println("event-item=" + id + ":" + text);
                            count++;
                            id = null;
                            text = null;
                        }
                    }
                }
                System.out.println("event-count=" + count);
            } finally {
                events.close();  // Close source separately.
            }
        }
    }
}
~~~

### 9.2. Run Commands and Stdout

~~~bash
javac -encoding UTF-8 --release 17 StaxEventReaderDemo.java
java StaxEventReaderDemo
~~~

**Exact stdout**, run on OpenJDK 24 with `--release 17`:

~~~text
event-item=1:Một
event-item=2:Hai
event-count=2
~~~

### 9.3. Should You Choose Cursor or Event?

- To parse many records in a tight loop with fewer event-object allocations: **start with `XMLStreamReader`**, and measure in practice.
- To work with `StartElement`, `Attribute`, and `Characters` and split pipelines by event types: **`XMLEventReader`**.
- Both can stream sequentially without holding the entire document.
- **Do not pick `XMLEventReader` thinking "events stay in memory automatically."** Each `nextEvent()` returns the next event; memory grows mainly when your code keeps all events in a collection.
- In the event example, text is capped at 64 code units; for complex schemas, enforce depth and record-count limits just like the cursor example.

## 10. Integrating StAX into a Real File-Import Pipeline

A real program typically receives a path or upload and validates before starting. Diagram:

~~~text
Untrusted upload/file/network input
             |
             v
Check auth, content length/quota, file access, max bytes
             |
             v
Open InputStream (bounded)
             |
             v
XMLInputFactory configured XXE/DTD security
             |
             v
XMLStreamReader
             |
             +-- read event, validate schema subset
             |
             +-- complete one <record>
             |
             +-- validate fields, types, IDs, business rules
             |
             +-- write to bounded batch/transactional sink
             |
             +-- release record state
             |
             +-- next()
             |
             v
Close parser and InputStream
             |
             v
Finalize transaction/outbox/result/report
~~~

### 10.1. Never Allow Unbounded Streams

For untrusted sources, `MAX_RECORDS` alone is not enough: a single element containing enormous comments/PIs/whitespace can still burn bytes and time. Enforce **max total bytes**, time budgets, and limits on event/attribute counts. Wrap `InputStream` in a counting/limiting stream or enforce caps at the ingestion layer, keeping parser read-ahead and content encoding in mind.

**Never treat `InputStream.available()` as the total XML length**: it does not mean "total remaining bytes of the entire source."

### 10.2. Processing Records in Bounded Batches

If the sink is JDBC:

- Prepare a `PreparedStatement` and bind the current record's parameters instead of accumulating all records.
- Keep only a **small bounded batch** if `executeBatch` fits, clearing/executing before accepting the next batch.
- Use proper transaction boundaries and error policies: huge files may require checkpoints/idempotency, and partial commits must be understood.
- If the parser fails mid-file, never report "import succeeded" for the entire file when only part was saved.
- Never allow DTDs or external entities to access server files or networks.
- Track XML errors with line/column (when available) and record index for diagnostics; avoid logging sensitive document content.

### 10.3. Transactions and Rollback

StAX only parses XML; it does not manage DB transactions. If importing must be **atomic for the entire file**, a DB transaction must span the whole import, though overly long transactions risk locks and log growth. If partial progress is permitted, use checkpoints, deduplication keys, and an API reporting partial status accurately. Decide based on business constraints rather than the parser.

### 10.4. Early Stop and Skipping

A pull parser's advantage is being able to stop when a target record ID is found or a business limit is reached. However:

- If stopping early, you cannot claim "the whole XML is well-formed" without **reading to the end**.
- If skipping an element simply by calling `next()`, you must still track depth properly to know when you exit the subtree.
- There is no random access just because `XMLEventReader` has `peek()`; `peek()` only inspects the next event per contract.

## 11. Common StAX Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using DOM for huge XML when only sequential reads are needed | Retains entire object graph | Consider StAX/SAX and a streaming pipeline |
| Using StAX yet calling `List.add(record)` for every record | Application still holds all objects | Process immediately, bounded batch/queue |
| Calling `getElementText()` on unbounded payloads | Materializes a huge `String` | Read text fragments with limits |
| Assuming one text element = one `CHARACTERS` event | Parser may split into chunks | Append/stream fragments in order |
| Calling `getText()` at `START_ELEMENT` | Invalid event state | Check `XMLStreamConstants` first |
| Matching names by prefix instead of namespace URI | Prefix is an unstable alias | Match URI + `localName`/`QName` |
| Disabling namespace processing to skip checks | Easy to misread schema | Keep namespace-aware true and validate explicitly |
| Not disabling DTD/external entities | XXE/SSRF/local file exposure | Set security properties before parsing |
| Catching `IllegalArgumentException` on security properties and ignoring | Parser may stay insecure | Fail closed / use tested provider |
| Disabling DTD while allowing unlimited file sizes | Still vulnerable to size/depth/CPU DoS | Bound input bytes/events/fields |
| Setting `IS_COALESCING=true` assuming zero buffering | Parser may merge huge text | Benchmark and cap long fields |
| Closing `XMLStreamReader` without closing `InputStream` | Source may remain open | Use separate try-with-resources for source |
| Not closing on parse exceptions | Leaks file/network resources | `finally` for parser, try-with-resources for source |
| Returning `XMLStreamReader` past `InputStream` scope | Parser depends on a closed source | Process within the same lifecycle |
| Comparing outputs by exact whitespace despite varied input | Whitespace/CDATA/normalization may differ | Define a normalization contract |
| Assuming `XMLInputFactory.newFactory` always picks JDK provider | Classpath may contain another provider | Test actual provider/version |
| Running one tiny test and claiming fixed heap | No large benchmark run | Measure heap/GC/throughput on real workload |
| Skipping record schema validation | Well-formed XML may violate business rules | Validate tags/attrs/types/ordering |
| Stopping after the first record yet reporting whole file valid | Remainder was never parsed | Read through `END_DOCUMENT` if validity is needed |

## 12. Testing Properly for Bounded-Memory Needs

The two programs above verify **application logic and API usage**, not actual heap allocations. To make production decisions:

| Test | Goal |
| --- | --- |
| Small schema-valid file | Parser produces accurate counts and fields |
| 10,000 / 100,000 records | Confirm no full object graph is built |
| Text split across multiple `CHARACTERS` | Fragments concatenate accurately |
| CDATA inside `name` | No text dropped |
| Empty elements | State machine stays accurate |
| Different namespace URIs/prefixes | `QName` matching honors schema |
| DTD/external entity | No unintended file/network access |
| Invalid XML | Throws `XMLStreamException` with relevant location |
| Deep nesting | Rejected beyond `MAX_DEPTH` |
| Oversized field | Never appends past max |
| Too many records | Stops at `MAX_RECORDS` |
| Too many bytes/events/attributes | Actual quotas enforced |
| Unicode and emoji | No character loss |
| Slow downstream | Bounded queue does not bloat heap |
| Partial DB failure | Transaction/checkpoint/idempotency behave properly |
| File closing | No leaked file handles/streams |
| Provider swap | Security settings and parsing remain correct |
| DOM vs. StAX vs. SAX | End-to-end benchmark on identical workload |

### 12.1. How to Benchmark Properly

- Use **the same file**, encoding, schema, validation, and output semantics.
- Warm up JVM and parser, run multiple iterations to avoid JIT and filesystem-cache bias.
- Measure **peak heap, allocations/op, GC pauses, native/temp memory, and throughput (records/sec)**, not just wall-clock time.
- Benchmark **parser + business processing + sink** together rather than isolating the XML reader when the DB is the bottleneck.
- Measure `IS_COALESCING` options, input buffer sizes, and batch sizes.
- Test on the real provider, real JDK version, and real container memory limits.
- Never load the whole XML input into a `String` before benchmarking streaming, as that hides source-streaming costs.

### 12.2. The Nature of "Bounded Memory"

Retaining at most one record of size R, depth D, and batch size B bounds application state roughly by R/D/B; yet internal parsers and `InputStream` sources can buffer, XML entities/DTDs can expand data, and downstream layers can retain state. Hence **layered defenses** and real measurements are required for reliable SLAs.

## 13. Self-Assessment Questions

**1.** Is StAX a push or pull parser?

**Answer:** Pull: the application actively calls `next()`/`nextEvent()` to retrieve the next event.

**2.** When XML is huge and needs only start-to-end record reading, is DOM or StAX usually better?

**Answer:** StAX (or SAX) is typically better if the application does not accumulate all records; still benchmark and bound state.

**3.** How do `XMLStreamReader` and `XMLEventReader` differ?

**Answer:** The cursor API reads current event state via getters, usually with fewer event objects; the event API returns `XMLEvent` objects suited for pipeline processing and `peek()`.

**4.** Can you assume an element's text is always one `CHARACTERS` event?

**Answer:** No. Parsers may split text chunks; concatenate within bounds or process incrementally.

**5.** Why can `getElementText()` cause an OOM?

**Answer:** It returns the entire element text as a `String`; if the element is huge, code may materialize data beyond memory limits.

**6.** Is `IS_COALESCING=true` always better?

**Answer:** No. It merges text events for simpler code, yet can increase buffering on long text. Choose and measure per workload.

**7.** Does `reader.close()` definitely close the initial `InputStream`?

**Answer:** Do not assume so. The application owning the `InputStream` must close it separately via try-with-resources.

**8.** Why is comparing XML namespace URIs more important than prefixes?

**Answer:** Prefixes can change while the expanded name `{URI}localName` retains identical meaning.

**9.** Is merely setting `SUPPORT_DTD=false` and accepting unlimited XML sizes safe?

**Answer:** No. You must also restrict external access, bytes, depth, fields, events, and compute time.

**10.** What if a provider throws `IllegalArgumentException` when setting a required security property?

**Answer:** Fail closed or pick a verified provider. Never continue parsing untrusted XML with a weaker setup.

**11.** Why does `StaxBoundedReaderDemo` enforce `MAX_NAME_UNITS`?

**Answer:** To reject oversized text fields from untrusted sources before `StringBuilder` exceeds limits, avoiding `getElementText` on unbounded fields.

**12.** Once the parser finishes the first record, can it guarantee the whole XML is well-formed?

**Answer:** No. Verifying the entire file requires parsing to the end, unless the contract permits early stopping without full validation.

**13.** Do `records=10000` and `name-units=98894` prove a fixed maximum heap?

**Answer:** No. They verify fixture data and logic; memory must be measured separately.

**14.** Why does importing to a DB with StAX still require transactions and idempotency?

**Answer:** The parser only turns XML into events; it does not govern DB transaction effects, partial failures, retries, or duplicate records.

### Practice Exercises

1. Run `StaxBoundedReaderDemo`, change record count to 15,000, and verify stats.
2. Change it to 20,001 records and confirm `MAX_RECORDS` blocks the input.
3. Create a 129-char name and explain why it is rejected **before appending**.
4. Add validation ensuring `id` contains digits only, has at most 20 digits, and does not overflow `long`.
5. Create XML with namespaces and update the parser to match URI + `localName` rather than rejecting all namespaces.
6. Test CDATA: `<name>Xin <![CDATA[chào]]></name>`, confirming fragments concatenate properly.
7. Generate a file with extra whitespace in various places; define whether text should be preserved or trimmed per business contract.
8. Add a total-byte limit using a counting `InputStream` for unknown-length inputs.
9. Write an output sink consuming each record immediately without creating a `List` for the whole file.
10. Benchmark heap/GC with 10K, 100K, and 1M records across StAX, SAX, and DOM (with safe limits).
11. Test a non-JDK provider if your app bundles a third-party library, verifying XXE controls.
12. Replace `XMLStreamReader` with `XMLEventReader` and compare reading attributes and text.
13. Create XML with a mismatched closing tag and verify `XMLStreamException.getLocation()` if supplied by the parser.
14. Design an importer supporting checkpoints and idempotency when the DB commits per batch.

## 14. Current Official References

- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): properties, `newFactory`, creating stream/event readers, DTD, and external DTD access.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): forward-only pull cursor, event states, text fragments, `getElementText`, `close`.
- [Oracle Java SE 26 — XMLEventReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): event pull reader, `nextEvent`, `peek`, `close`.
- [Oracle Java SE 26 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, `DTD`, and event types.
- [Oracle Java SE 26 — XMLStreamException](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): parse exceptions and `getLocation`.
- [Oracle Java SE 26 — XMLEvent](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/XMLEvent.html): event objects.
- [Oracle Java SE 26 — StartElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/StartElement.html): `QName` and attributes.
- [Oracle Java SE 26 — Characters](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/Characters.html): character events.
- [Oracle Java SE 26 — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): namespace URI + local part.
- [Oracle Java SE 26 — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): `ACCESS_EXTERNAL_DTD`/external access semantics.
- [Oracle Java SE 26 — java.xml module](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/module-summary.html): JAXP/StAX/XML security.
- [Oracle Java SE 26 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): creating streaming XML writers when generating new output.
- [Oracle Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): accurate reference for `javac --release 17`.
- [Oracle Java Tutorials — Using StAX](https://docs.oracle.com/javase/tutorial/jaxp/stax/using.html): introduction to cursor/event processing (older tutorial; cross-check Java 26 Javadoc for current APIs).
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): recommendations for blocking DTD/external entities in StAX and secure XML parsing.

**Remember:** When XML is large and the task only requires **sequential reading**, StAX is a sound choice because the application can **drive the next event and drop old state after each record**. Still, memory depends on the parser, text fragments, XML depth, record accumulation, and downstream; **bound input and state, lock down DTD/XXE, close both reader and source, and measure on real workloads**. Never use unbounded `getElementText()` or `List` accumulation and claim memory-bounded streaming.
