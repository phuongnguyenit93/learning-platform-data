# StreamFilter, EventFilter, and Filtering Data in Advanced StAX

## 1. From Full XML to a Selective Event Stream

StAX (*Streaming API for XML*) is the Java API suite for processing XML sequentially by events rather than always building a full DOM tree in memory. For large data, we often want to **see only relevant events**, such as paid `<order>` start elements, or strip comments and indentation-only whitespace.

In current Java, two small interfaces address this need:

- **`javax.xml.stream.StreamFilter`** receives an **`XMLStreamReader`** positioned at an event state and decides whether that state is exposed by a *filtered cursor reader*.
- **`javax.xml.stream.EventFilter`** receives an **`XMLEvent`** object and decides whether that event object is exposed by a *filtered event reader*.

Both work through the current overloads of `XMLInputFactory.createFilteredReader`. They **do not replace an XML parser**, **do not validate XML Schema**, **do not automatically extract complete subtrees**, and **do not guarantee that only selected bytes are parsed**. The underlying parser still has to read the data to determine which events satisfy the predicate.

The most important mindset:

> A filter selects which **events are visible to the consumer**; it does not automatically create a new XML document or guarantee that parent–child structure stays intact after certain events are hidden.

This article uses Java 17+ and the currently supported `java.xml` API, clearly distinguishing filter selection, data processing, security boundaries, and cases where XML structure must be preserved. The `StaxFilterDemo.java` example compiled with `javac --release 17` and ran successfully on JDK 24.

## 2. The Two StAX API Families

~~~text
XML bytes / characters
         |
         v
 XMLInputFactory
         |
         +--> XMLStreamReader (cursor)
         |          |
         |          +--> StreamFilter.accept(XMLStreamReader)
         |                       |
         |                       v
         |             filtered XMLStreamReader
         |
         +--> XMLEventReader (event objects)
                    |
                    +--> EventFilter.accept(XMLEvent)
                                 |
                                 v
                         filtered XMLEventReader
~~~

The cursor API and event API have practical differences:

| Aspect | `StreamFilter` | `EventFilter` |
| --- | --- | --- |
| Predicate input | `XMLStreamReader` | `XMLEvent` |
| Wrapped API | `XMLStreamReader` | `XMLEventReader` |
| Result type | Filtered `XMLStreamReader` | Filtered `XMLEventReader` |
| Typical reading style | `getEventType()`, `next()`, `getName()` | `nextEvent()`, `peek()`, `StartElement` |
| Attribute access | `getAttributeValue(...)` at `START_ELEMENT` | `start.getAttributeByName(QName)` |
| Data to retain | Current cursor state, easily overwritten on `next()` | Already-created event object |
| Common advantage | Fewer intermediate object layers, suited for low-level loops | Event objects are easy to pass through multiple processing steps |
| Watch out for | Filtered cursor may already stand on an accepted event upon creation | `peek()` does not consume; `hasNext()` may cause the provider to prepare events |
| Lifecycle | Close reader with `close()` and manage the source | Close event reader with `close()` and manage the source |

The words **Stream** and **Event** do not mean one is "content filtering" and the other is "XML tag filtering"; both filter **events**, differing only in their access model.

### 2.1. Exact Method Signatures

~~~java
XMLStreamReader createFilteredReader(
        XMLStreamReader reader,
        StreamFilter filter) throws XMLStreamException;

XMLEventReader createFilteredReader(
        XMLEventReader reader,
        EventFilter filter) throws XMLStreamException;
~~~

These are **illustrative signatures** from `XMLInputFactory`, not declarations to compile standalone. Note that the first overload returns **`XMLStreamReader`**, not `XMLEventReader`, even though some Javadoc renderings may have a mistaken return description sentence. The type signature is the authoritative source when writing code.

A setup snippet:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();

XMLStreamReader rawCursor =
        factory.createXMLStreamReader(sourceReader);
StreamFilter predicate = reader ->
        reader.getEventType() == XMLStreamConstants.START_ELEMENT;

XMLStreamReader filteredCursor =
        factory.createFilteredReader(rawCursor, predicate);
~~~

This is a snippet with `sourceReader` already open and `javax.xml.stream.*` imported. It selects `START_ELEMENT` on the cursor; **it has no `END_ELEMENT`/`CHARACTERS` in the filtered output**.

The event-reader counterpart:

~~~java
XMLEventReader rawEvents =
        factory.createXMLEventReader(sourceReader);
EventFilter predicate = XMLEvent::isStartElement;

XMLEventReader filteredEvents =
        factory.createFilteredReader(rawEvents, predicate);
~~~

These two snippets are **two independent usages**; do not reuse the same exhausted `Reader` for both without reopening it. Do not simultaneously advance `rawCursor`/`rawEvents` while the wrapper owns the read stream.

## 3. What Does the `StreamFilter` Interface Exactly Do?

Interface:

~~~java
@FunctionalInterface
public interface StreamFilter {
    boolean accept(XMLStreamReader reader);
}
~~~

The predicate is called with the **cursor positioned at an event**. It returns:

- `true`: the current event is exposed by the filtered reader to the consumer.
- `false`: the event is omitted from the wrapper's output; the underlying parser may still have read it.

A predicate taking only start elements:

~~~java
StreamFilter starts = reader ->
        reader.getEventType() == XMLStreamConstants.START_ELEMENT;
~~~

Inside `accept(...)`, **read only information about the current event**. Never call `reader.next()`, `nextTag()`, or `getElementText()` inside the predicate, because doing so **mutates cursor state beneath the wrapper**; the filter may skip events, call getters in an invalid state, or fail to uphold the `hasNext()` contract.

### 3.1. Selecting by QName Instead of Prefix

If you need `{urn:demo:orders}order` elements, write:

~~~java
QName ORDER = new QName("urn:demo:orders", "order");

StreamFilter onlyOrders = reader ->
        reader.getEventType() == XMLStreamConstants.START_ELEMENT
        && ORDER.equals(reader.getName());
~~~

This is a snippet. `QName.equals` compares **namespace URI + local part**, without relying on the lexical prefix. These two elements:

~~~xml
<o:order xmlns:o="urn:demo:orders"/>
<order xmlns="urn:demo:orders"/>
~~~

have the same expanded name `{urn:demo:orders}order`. Conversely:

~~~xml
<x:order xmlns:x="urn:demo:other"/>
~~~

is not selected. **Do not** compare only `reader.getLocalName().equals("order")` if multiple vocabularies share the local name `order`.

### 3.2. Filtering by Attribute as Well

Suppose the XML is:

~~~xml
<orders xmlns="urn:demo:orders">
  <order id="A" status="paid"/>
  <order id="B" status="pending"/>
</orders>
~~~

To select start elements of `order` with `status="paid"`:

~~~java
StreamFilter paidOrders = reader ->
        reader.getEventType() == XMLStreamConstants.START_ELEMENT
        && ORDER.equals(reader.getName())
        && "paid".equals(
                reader.getAttributeValue("", "status"));
~~~

This is a snippet using the `QName ORDER` variable above. `getAttributeValue("", "status")` requires an **unnamespaced attribute**, suitable for an unprefixed `status`. In `XMLStreamReader.getAttributeValue(String namespaceURI, String localName)`, passing `null` as the namespace means **ignore namespace checking**; it does **not** always mean "only match a no-namespace attribute". Therefore, use `""` when intentionally looking up an unnamespaced attribute.

Attribute access is only valid when the reader is positioned at a suitable event, guarded here by the `START_ELEMENT` check and short-circuit `&&`.

## 4. What Does the `EventFilter` Interface Exactly Do?

Interface:

~~~java
@FunctionalInterface
public interface EventFilter {
    boolean accept(XMLEvent event);
}
~~~

Unlike a cursor filter, the predicate receives an `XMLEvent`. When it is a start element:

~~~java
EventFilter onlyPaidOrders = event -> {
    if (!event.isStartElement()) {
        return false;
    }

    StartElement start = event.asStartElement();
    if (!ORDER.equals(start.getName())) {
        return false;
    }

    Attribute status =
            start.getAttributeByName(new QName("", "status"));
    return status != null
            && "paid".equals(status.getValue());
};
~~~

This is a snippet. It requires importing `javax.xml.stream.EventFilter`, `javax.xml.stream.events.StartElement`, `Attribute`, and `QName`. `StartElement.getAttributeByName(QName)` lets you select an attribute using an explicit **expanded name**. An unprefixed attribute name does not inherit the element's default namespace.

With `XMLEventReader`, you use `hasNext()`, `peek()`, and `nextEvent()`:

~~~java
XMLEvent next = filteredEvents.peek();
if (next != null && next.isStartElement()) {
    QName name = next.asStartElement().getName();
}

while (filteredEvents.hasNext()) {
    XMLEvent accepted = filteredEvents.nextEvent();
    // Process the event that passed the predicate.
}
~~~

This is a snippet. `peek()` inspects the next event **without consuming** it; `nextEvent()` retrieves the event and advances the consumer. Use `nextEvent()` when you want the checked `XMLStreamException`; `XMLEventReader` also has `Iterator.next()`, but its error type and potential wrapping of checked exceptions make `nextEvent()` clearer for StAX processing.

### 4.1. An Event Object Is Not an Entire Subtree

A `StartElement` is **one event**; it does not automatically own all subsequent `CHARACTERS`, children, and `EndElement`s. If a filter accepts only `StartElement`s of paid orders, the filtered iterator **emits only the selected start events**, not the amount/title/comments beneath those orders.

To read `<amount>150</amount>` for order A, you need another approach:

- Filter in a structure-preserving way and perform stateful parsing, or
- Use a **reader without structural filtering**, track depth/parent path, and store only data from the selected branch.

The demo in Section 9 demonstrates the second approach via `paidAmounts()`.

## 5. Event Filtering vs. Subtree Filtering or Document Transformation

This is the biggest conceptual trap. Given:

~~~xml
<root>
  <order id="A"><amount>150</amount></order>
  <order id="B"><amount>200</amount></order>
</root>
~~~

A filter that accepts only `START_ELEMENT` of `order id="A"` gives you a **start event**, not the output:

~~~xml
<order id="A"><amount>150</amount></order>
~~~

Reason: the other events such as `START_ELEMENT amount`, `CHARACTERS 150`, `END_ELEMENT amount`, and `END_ELEMENT order` were rejected by the predicate.

**If you filter `START_ELEMENT` while dropping `END_ELEMENT`, the resulting "stream" is no longer a balanced event sequence capable of building complete XML.** Do not feed that sequence directly into `XMLEventWriter` or a parser expecting a complete event tree.

### 5.1. Four Distinct Problems

| Need | Right Strategy |
| --- | --- |
| Count/log start elements with matching attributes | `StreamFilter` or `EventFilter` selecting only start events |
| Strip comments/indentation whitespace while still processing the tree | Filter keeping all meaningful `START`/`END`/`CHARACTERS` |
| Extract the entire `order id="A"` subtree | Parse with **depth tracking**, or transform/copy all events in that branch |
| Transform an XML document into another document | Use an appropriate transformer/writer, preserving namespace bindings/proper `END_ELEMENT`s rather than picking isolated starts |

If you only need to query a small value and the XML is not overly large, reading the entire event stream with state handling is often simpler than a complex filter that easily breaks tree structure.

### 5.2. Do Not Use EventFilter to Automatically "Skip Subtrees"

A simple `EventFilter`:

~~~java
EventFilter keepPaidStarts = event ->
        event.isStartElement()
        && ORDER.equals(event.asStartElement().getName());
~~~

**Does not** make children and end tags of non-matching orders disappear according to a subtree rule. It only selects start events matching the `QName`.

If a filter holds mutable state like `insideSelected`/`depth` inside `accept(...)`, be very cautious: StAX providers may invoke the predicate for lookahead, `hasNext()`, or `peek()` in ways that do not correspond to "exactly once per event". **Do not place business side effects or counters dependent on how many times `accept` is called.** Use a parser loop that owns state, recording events in the order **consumed** by the consumer.

## 6. Preserving Structure: Stripping Comments and Whitespace in Context

A structure-preserving filter can retain:

- `START_DOCUMENT` and `END_DOCUMENT`.
- `START_ELEMENT` and `END_ELEMENT`.
- `CHARACTERS` with needed content.
- `CDATA` and specialized events required by the data or serializer.
- Namespace declarations/attributes residing on start elements; do not mistake them for standalone events.

Drop only event types confirmed unnecessary by business rules. For instance, you can drop `COMMENT` and **formatting-only** whitespace.

### 6.1. Cursor Filter

~~~java
StreamFilter keepStructure = reader -> {
    int type = reader.getEventType();
    return type != XMLStreamConstants.COMMENT
            && type != XMLStreamConstants.SPACE
            && !(type == XMLStreamConstants.CHARACTERS
                 && reader.isWhiteSpace());
};
~~~

This is a snippet. It preserves start/end tags and non-whitespace character data. `reader.isWhiteSpace()` should only be called on appropriate `CHARACTERS` events; `&&` ensures it is not called for the wrong type.

### 6.2. Event Filter

~~~java
EventFilter keepStructure = event ->
        event.getEventType() != XMLStreamConstants.COMMENT
        && !(event.isCharacters()
             && event.asCharacters().isWhiteSpace());
~~~

This predicate serves the same purpose on `XMLEventReader`. It keeps start/end events and does not filter by element name.

**Condition for dropping whitespace:** Many XML formats use whitespace as meaningful data: mixed-content prose, `xml:space="preserve"`, code snippets, and text bodies. In such cases, **do not drop whitespace solely because `isWhiteSpace()==true`**. You must understand the XML vocabulary/schema. When unsure, **keep whitespace**. The demo uses XML with whitespace outside scalar fields, so stripping indentation whitespace remains valid for counting structure.

### 6.3. XML Text May Split Across Multiple Events

A single text string may arrive across multiple `CHARACTERS` events (CDATA boundaries, entity handling, parser buffers). Do not assume one `getText()` holds the entire content of `<title>...</title>`. You can use `getElementText()` when the current event is the start of a **text-only element** and the data has no nested child elements; this method **consumes** events up to the matching end tag.

Do not call `getElementText()` on a filtered reader that **keeps only `START_ELEMENT`**: character/end events have been hidden, so the method may lose content, fail, or advance the cursor unexpectedly. In the standalone example, `paidAmounts()` intentionally uses an **unfiltered cursor**, calling `getElementText()` only at the simple `<amount>` element.

### 6.4. `nextTag()` Also Has Preconditions

`nextTag()` skips events like whitespace/comments per the API and moves to `START_ELEMENT` or `END_ELEMENT`; however, it **does not treat meaningful text as an arbitrary child element**. If used on a stream containing only filtered start events, the logical tree is no longer balanced. Do not treat `nextTag`/`getElementText` as always-safe shortcuts after every kind of filter.

## 7. Cursor Pitfall: The First Accepted Event May Already Be the Current State

StAX `XMLStreamReader` differs from `XMLEventReader` in that the cursor **has a current state** immediately upon creation. When wrapping with `createFilteredReader(raw, filter)`, an implementation may **position the filtered cursor on the first matching event before the application calls `next()`**.

For example, with a filter accepting only `<order status="paid">` start elements: on the tested JDK 24, right after creating the wrapper:

~~~text
filtered.getEventType() == START_ELEMENT
~~~

and it is already on order A. If you immediately run:

~~~java
while (filtered.hasNext()) {
    filtered.next();
    process(filtered); // Wrong: may skip A!
}
~~~

then A is skipped and the output contains only C. This is **an easy bug to hit with a filtered cursor**.

### 7.1. Correct Pattern: Process the Current State if Appropriate

~~~java
if (filtered.getEventType()
        == XMLStreamConstants.START_ELEMENT) {
    processCurrentStart(filtered);
}

while (filtered.hasNext()) {
    int type = filtered.next();
    if (type == XMLStreamConstants.START_ELEMENT) {
        processCurrentStart(filtered);
    }
}
~~~

This is a snippet; `processCurrentStart(...)` is an application helper, not a built-in JDK method. In the complete program in Section 9, the actual handler is `ids.add(filtered.getAttributeValue("", "id"))`.

This pattern processes the current event once if the newly created filtered reader is already positioned on it, and then processes subsequent events after `next()`. **Always check `getEventType`**, and never assume the initial event is always `START_DOCUMENT` when using a wrapper.

By contrast, with `XMLEventReader`, `peek()` inspects the **next unconsumed event**, and `nextEvent()` consumes it. The demo verifies that `peek()` sees A and the `nextEvent()` loop still starts from A.

### 7.2. Filter Callbacks May Be Invoked During Positioning/Lookahead

Because the wrapper may advance to the first matching event in its constructor and perform lookahead in `hasNext()`/`peek()`, **do not increment business counters inside `accept(...)`**:

~~~java
StreamFilter wrong = reader -> {
    totalOrders++; // Wrong place: accept() call count is not consumed event count.
    return reader.isStartElement();
};
~~~

This is an **anti-pattern** with an illustrative `totalOrders` variable. If you need to count, increment **when the consumer reads the filtered event**; do not rely on how many times the StAX provider invokes the filter.

## 8. Namespaces and Attributes When Filtering Data

In XML:

~~~xml
<orders xmlns="urn:demo:orders"
        xmlns:other="urn:demo:other">
  <order id="A" status="paid"/>
  <other:order id="X" status="paid"/>
</orders>
~~~

both have local name `order` and `status="paid"`. Yet only the first element belongs to `urn:demo:orders`. A conservative filter should compare:

~~~java
QName wanted = new QName("urn:demo:orders", "order");

boolean match = reader.getEventType()
        == XMLStreamConstants.START_ELEMENT
        && wanted.equals(reader.getName())
        && "paid".equals(
                reader.getAttributeValue("", "status"));
~~~

This is a snippet. **Prefixes in XML are not identities**; `QName.equals` relies on namespace URI and local part. An element using prefix `o:order` or the default namespace can still have the same expanded name. Meanwhile, `other:order` from a different URI must be excluded.

With `EventFilter`, compare `StartElement.getName()` and retrieve `Attribute` via `getAttributeByName(new QName("", "status"))`. This also avoids the default-namespace pitfall: **the default namespace applies to unprefixed elements, not to unprefixed attributes**.

### 8.1. Attribute Filtering Beyond Simple String Comparison

If `status` might be `paid`, `PAID`, `paid `, or namespace-qualified, **do not arbitrarily trim or ignore case** when the schema specifies exact values. Filter strictly per the business contract, then validate values. If amounts are decimal, parse with `BigDecimal` when needed; do not use `double` for money and do not trust unvalidated data.

If XML has lexically repeated `id` attributes from multiple namespaces:

~~~xml
<order xmlns="urn:demo:orders"
       xmlns:m="urn:demo:meta"
       id="A"
       m:id="EXTERNAL-A"/>
~~~

then `getAttributeValue(null, "id")` acts as a namespace wildcard per contract; do not use it as a guaranteed way to fetch unqualified `id`. Use `getAttributeValue("", "id")` in the cursor API, or `getAttributeByName(new QName("", "id"))` in the event API.

## 9. Standalone Java 17+ Example: Filtering Orders by Namespace and Status

### 9.1. Scenario

`StaxFilterDemo.java` uses XML containing four elements with local name `order`:

- A: order namespace, `status="paid"`, amount `150`.
- B: order namespace, `status="pending"`, amount `200`.
- X: **other namespace**, `status="paid"`, amount `900`.
- C: order namespace, `status="paid"`, amount `300`.

Both filters must select only **A and C**. The program intentionally includes a `COMMENT` and indentation whitespace to test structural filters. Another method avoids the filtered reader to extract amounts using `getElementText()`, retrieving only the amounts of A and C.

Factory:

- Enables namespace awareness.
- Disables DTD support for this data case.
- Disables external entities.
- Rejects external resources via resolver.

Security flags are a baseline and do not replace byte/depth/time limits and provider testing when input is untrusted.

### 9.2. Complete Code `StaxFilterDemo.java`

~~~java
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import javax.xml.namespace.QName;
import javax.xml.stream.EventFilter;
import javax.xml.stream.StreamFilter;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.events.Attribute;
import javax.xml.stream.events.StartElement;
import javax.xml.stream.events.XMLEvent;

public final class StaxFilterDemo {
    private static final String NS = "urn:demo:orders";
    private static final QName ORDER = new QName(NS, "order");
    private static final QName AMOUNT = new QName(NS, "amount");
    private static final QName ID = new QName("", "id");
    private static final QName STATUS = new QName("", "status");
    private static final String XML = """
            <orders xmlns="urn:demo:orders" xmlns:other="urn:demo:other">
              <order id="A" status="paid"><amount>150</amount></order>
              <order id="B" status="pending"><amount>200</amount></order>
              <other:order id="X" status="paid"><amount>900</amount></other:order>
              <!-- audit comment -->
              <order id="C" status="paid"><amount>300</amount></order>
            </orders>
            """;

    static XMLInputFactory secureFactory() throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External resource forbidden");
        });
        return factory;
    }

    static List<String> paidStream(XMLInputFactory factory)
            throws XMLStreamException {
        XMLStreamReader raw =
                factory.createXMLStreamReader(new StringReader(XML));
        StreamFilter onlyPaid = reader ->
                reader.getEventType() == XMLStreamConstants.START_ELEMENT
                && ORDER.equals(reader.getName())
                && "paid".equals(reader.getAttributeValue("", "status"));
        XMLStreamReader filtered =
                factory.createFilteredReader(raw, onlyPaid);
        try {
            List<String> ids = new ArrayList<>();
            boolean onAcceptedStart = filtered.getEventType()
                    == XMLStreamConstants.START_ELEMENT;
            System.out.println("StreamFilter initial accepted event: "
                    + onAcceptedStart);
            if (onAcceptedStart) {
                ids.add(filtered.getAttributeValue("", "id"));
            }
            while (filtered.hasNext()) {
                if (filtered.next() == XMLStreamConstants.START_ELEMENT) {
                    ids.add(filtered.getAttributeValue("", "id"));
                }
            }
            return ids;
        } finally {
            filtered.close();
        }
    }

    static List<String> paidEvents(XMLInputFactory factory)
            throws XMLStreamException {
        XMLEventReader raw =
                factory.createXMLEventReader(new StringReader(XML));
        EventFilter onlyPaid = event -> {
            if (!event.isStartElement()) return false;
            StartElement start = event.asStartElement();
            if (!ORDER.equals(start.getName())) return false;
            Attribute status = start.getAttributeByName(STATUS);
            return status != null && "paid".equals(status.getValue());
        };
        XMLEventReader filtered =
                factory.createFilteredReader(raw, onlyPaid);
        try {
            XMLEvent first = filtered.peek();
            Attribute firstId =
                    first.asStartElement().getAttributeByName(ID);
            System.out.println("EventFilter peek first: "
                    + firstId.getValue());
            List<String> ids = new ArrayList<>();
            while (filtered.hasNext()) {
                XMLEvent event = filtered.nextEvent();
                ids.add(event.asStartElement()
                        .getAttributeByName(ID).getValue());
            }
            System.out.println("EventFilter peek non-consuming: "
                    + (ids.size() == 2 && "A".equals(ids.get(0))));
            return ids;
        } finally {
            filtered.close();
        }
    }

    static int[] streamStructural(XMLInputFactory factory)
            throws XMLStreamException {
        XMLStreamReader raw =
                factory.createXMLStreamReader(new StringReader(XML));
        StreamFilter keepStructure = reader -> {
            int type = reader.getEventType();
            return type != XMLStreamConstants.COMMENT
                    && type != XMLStreamConstants.SPACE
                    && !(type == XMLStreamConstants.CHARACTERS
                         && reader.isWhiteSpace());
        };
        XMLStreamReader filtered =
                factory.createFilteredReader(raw, keepStructure);
        try {
            int start = 0;
            int end = 0;
            int comment = 0;
            if (filtered.getEventType() == XMLStreamConstants.START_ELEMENT)
                start++;
            if (filtered.getEventType() == XMLStreamConstants.END_ELEMENT)
                end++;
            while (filtered.hasNext()) {
                int type = filtered.next();
                if (type == XMLStreamConstants.START_ELEMENT) start++;
                if (type == XMLStreamConstants.END_ELEMENT) end++;
                if (type == XMLStreamConstants.COMMENT) comment++;
            }
            return new int[] {start, end, comment};
        } finally {
            filtered.close();
        }
    }

    static int[] eventStructural(XMLInputFactory factory)
            throws XMLStreamException {
        XMLEventReader raw =
                factory.createXMLEventReader(new StringReader(XML));
        EventFilter keepStructure = event ->
                event.getEventType() != XMLStreamConstants.COMMENT
                && !(event.isCharacters()
                     && event.asCharacters().isWhiteSpace());
        XMLEventReader filtered =
                factory.createFilteredReader(raw, keepStructure);
        try {
            int start = 0;
            int end = 0;
            int comment = 0;
            while (filtered.hasNext()) {
                XMLEvent event = filtered.nextEvent();
                if (event.isStartElement()) start++;
                if (event.isEndElement()) end++;
                if (event.getEventType() == XMLStreamConstants.COMMENT)
                    comment++;
            }
            return new int[] {start, end, comment};
        } finally {
            filtered.close();
        }
    }

    static List<String> paidAmounts(XMLInputFactory factory)
            throws XMLStreamException {
        XMLStreamReader reader =
                factory.createXMLStreamReader(new StringReader(XML));
        try {
            List<String> records = new ArrayList<>();
            String currentId = null;
            while (reader.hasNext()) {
                int type = reader.next();
                if (type == XMLStreamConstants.START_ELEMENT) {
                    if (ORDER.equals(reader.getName())) {
                        currentId = "paid".equals(
                                reader.getAttributeValue("", "status"))
                                ? reader.getAttributeValue("", "id")
                                : null;
                    } else if (AMOUNT.equals(reader.getName())
                            && currentId != null) {
                        records.add(currentId + "="
                                + reader.getElementText());
                    }
                } else if (type == XMLStreamConstants.END_ELEMENT
                        && ORDER.equals(reader.getName())) {
                    currentId = null;
                }
            }
            return records;
        } finally {
            reader.close();
        }
    }

    public static void main(String[] args) throws Exception {
        XMLInputFactory factory = secureFactory();
        List<String> streamIds = paidStream(factory);
        List<String> eventIds = paidEvents(factory);
        System.out.println("StreamFilter paid IDs: " + streamIds);
        System.out.println("EventFilter paid IDs: " + eventIds);
        System.out.println("Filters agree: " + streamIds.equals(eventIds));
        int[] cursor = streamStructural(factory);
        int[] event = eventStructural(factory);
        System.out.println("Cursor structural START/END/COMMENT: "
                + cursor[0] + "/" + cursor[1] + "/" + cursor[2]);
        System.out.println("Event structural START/END/COMMENT: "
                + event[0] + "/" + event[1] + "/" + event[2]);
        System.out.println("Unfiltered paid amount data: "
                + paidAmounts(factory));
        System.out.println("Foreign namespace ignored: "
                + !streamIds.contains("X"));
    }
}
~~~

### 9.3. Compiling and Running

Save the source as **`StaxFilterDemo.java`** (matching the public class), then run:

~~~sh
javac --release 17 StaxFilterDemo.java
java StaxFilterDemo
~~~

Only JDK 17+ is needed; `javax.xml.stream` is a Java SE API in the `java.xml` module. No Maven, Gradle, JDBC driver, or database is required.

**Exact stdout**, compiled with `javac --release 17` and run on JDK 24:

~~~text
StreamFilter initial accepted event: true
EventFilter peek first: A
EventFilter peek non-consuming: true
StreamFilter paid IDs: [A, C]
EventFilter paid IDs: [A, C]
Filters agree: true
Cursor structural START/END/COMMENT: 9/9/0
Event structural START/END/COMMENT: 9/9/0
Unfiltered paid amount data: [A=150, C=300]
Foreign namespace ignored: true
~~~

The line `StreamFilter initial accepted event: true` describes **the tested implementation on JDK 24** and should not be treated as an invariant across every provider. The code handles both an initial `START_ELEMENT` current event and events from subsequent `next()` calls; thus A is not lost.

### 9.4. Explaining Each Output

**`[A, C]` in both approaches:** A and C both belong to `urn:demo:orders` and have status `paid`. B is excluded because it is `pending`. X is excluded because it belongs to `urn:demo:other`, despite having the same local name `order` and also being `paid`.

**`EventFilter peek first: A`:** before consuming, `peek` sees start event A. The `nextEvent()` loop still starts from A, proving `peek` is non-consuming.

**`9/9/0`:** the XML source has nine start elements and nine end elements; the structural filter keeps all pairs and drops `COMMENT`. The count is tracked by the consumer on the filtered output, not via side effects inside `accept()`.

**`[A=150, C=300]`:** `paidAmounts` does not use a start-only filtered reader. It tracks `currentId` upon encountering a matching `ORDER` and calls `getElementText()` only on the `AMOUNT` element belonging to a paid order.

**No claim of absolute streaming memory:** the example uses `StringReader` and collects IDs into a `List` because the document is short. In real systems, XML bytes can come from an `InputStream` and the consumer can write results immediately downstream instead of keeping everything in a `List`.

### 9.5. Why Not Read `amount` from a Filtered Reader That Keeps Only Order Starts?

Because the filtered cursor contains only the start events for A and C; the events for `<amount>`, `CHARACTERS 150/300`, and end tags were dropped. `getElementText()` requires a valid sequence of events for an element's content. Do not call it after stripping all child text and end events.

If you need data **from each subtree**, the better approach is an **unfiltered cursor** with state/depth, or a filter that drops only events genuinely irrelevant to structure and required content.

## 10. Extracting Structured Data Instead of Only Filtering Events

In `paidAmounts()` of the example:

~~~java
String currentId = null;

while (reader.hasNext()) {
    int type = reader.next();
    if (type == XMLStreamConstants.START_ELEMENT) {
        if (ORDER.equals(reader.getName())) {
            currentId = "paid".equals(
                    reader.getAttributeValue("", "status"))
                    ? reader.getAttributeValue("", "id")
                    : null;
        } else if (AMOUNT.equals(reader.getName())
                && currentId != null) {
            records.add(currentId + "="
                    + reader.getElementText());
        }
    } else if (type == XMLStreamConstants.END_ELEMENT
            && ORDER.equals(reader.getName())) {
        currentId = null;
    }
}
~~~

This is a **method excerpt** using `records`, `reader`, `ORDER`, and `AMOUNT` declared in the complete file. It suits the example schema: `order` is not nested inside `order`, and `amount` is a text-only child. Do not reuse it verbatim for XML with nested orders or `amount` at arbitrary positions; those cases require depth tracking and a stack representing parent/child relationships.

### 10.1. Proper Subtree Filtering Requires Depth Tracking

When entering a matching `<order>`:

~~~text
START order selected          depth = 1
  START customer              depth = 2
    CHARACTERS...             keep
  END customer                depth = 1
  START amount                depth = 2
    CHARACTERS...             keep
  END amount                  depth = 1
END order                     depth = 0, subtree complete
~~~

When not inside a selected subtree, skip **storing data** while still advancing the parser and tracking start/end tags to know where you are. If you need to copy an XML fragment:

- Begin writing with the `START_ELEMENT` of the selected root.
- Copy all meaningful `START_ELEMENT`/`END_ELEMENT`/`CHARACTERS`/`CDATA` inside.
- Copy attributes/namespace declarations required for well-formed output.
- When the selected root uses a prefix declared **on an uncopied ancestor**, re-declare that binding on the fragment root.
- Do not serialize events via manual string concatenation that skips escaping.
- Close the output writer in the proper scope and bound fragment size.

**Specifically:** a start-event-only `EventFilter` does not automatically collect or copy descendants like this.

### 10.2. Avoiding Holding the Entire XML in RAM

Even though StAX is streaming-oriented, code like `List<String> ids` still accumulates results in RAM. If the XML has millions of records:

- Process each accepted event as it arrives and write it to a bounded batch/output.
- Avoid building a whole-document `StringBuilder` unless business requirements demand it.
- Enforce max records, max characters, max attributes, max depth, and size/time limits.
- Apply backpressure and cancellation when downstream is slow.
- Keep the `InputStream` source open until the cursor/event reader finishes consuming it.
- If parent-child state is needed, use a small stack or counter rather than building a full DOM.

A filtered reader can reduce the number of **events processed by the application**, but does not guarantee the parser avoids allocations or skips reading omitted parts. For large documents, benchmark on the real runtime and provider.

## 11. Resource Lifecycle: Wrapper, Parser, and Source

An XML pipeline has at least:

~~~text
File/InputStream/Reader
       |
       v
raw XMLStreamReader or XMLEventReader
       |
       v
filtered reader
       |
       v
application consumer
~~~

A filter does not automatically close the input. When using a real file source:

~~~java
try (Reader source = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {

    XMLStreamReader raw =
            factory.createXMLStreamReader(source);
    XMLStreamReader filtered =
            factory.createFilteredReader(raw, filter);

    try {
        while (filtered.hasNext()) {
            filtered.next();
            // Consume accepted events.
        }
    } finally {
        filtered.close();
    }
}
~~~

This is a snippet assuming `path`, `factory`, and `filter` exist; it requires imports `java.io.Reader`, `java.nio.file.Files`, and `java.nio.charset.StandardCharsets`. When using a filtered reader, avoid advancing `raw` independently after wrapping it. **Close the wrapper and close the `Reader` source according to ownership**; `XMLStreamReader.close()` does not necessarily close the underlying Java `Reader`.

On Java 17, `XMLStreamReader` and `XMLEventReader` **have a `close()` method but do not implement `AutoCloseable`**. Therefore, do not place them directly in `try-with-resources` when targeting `--release 17`. Use `try/finally` for the StAX reader and `try-with-resources` for the underlying `Reader`/`InputStream`.

A provider might close the underlying raw reader when `wrapper.close()` runs, or require separate lifecycle management; do not reuse the raw reader after the wrapper finishes. If you build a custom wrapper, document clearly who owns the raw reader to prevent double-closes or leaks.

### 11.1. Why Input Encoding Matters

`StringReader` receives already-decoded Java characters. For XML `InputStream` bytes, the parser must process the XML declaration/encoding per XML rules. Do not take UTF-8 bytes and decode them with the platform-default charset before passing them to `StringReader` when the document declares a different encoding.

For external XML, create the `InputStream` from a source with timeout/size limits. For very large files, do not read the entire file into a `String` just to filter a few events; pass the stream directly into `XMLInputFactory` when appropriate.

## 12. Security: Filters Do Not Prevent XXE, DTD, or XML Bombs

A `StreamFilter` that only accepts `order` elements **does not mean** other parts are ignored before the XML parser processes them. If the XML contains DTDs/external entities or is oversized, the parser still has to interpret the document to emit events.

For untrusted XML:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External XML resource forbidden");
});
~~~

This is a snippet; this configuration is used in the full program. Java 17+ also provides JAXP external-access properties such as `XMLConstants.ACCESS_EXTERNAL_DTD` when supported by the provider. Do not ignore `IllegalArgumentException` when a required policy cannot be set.

In addition to configuration:

- Block or tightly control DTD and external entity resolution.
- Limit total input bytes/characters before and during parsing.
- Limit XML depth, attribute count, text lengths, and document events.
- Enforce timeouts/cancellation for reading the source and processing business data.
- Avoid leaking sensitive data in `XMLStreamException` messages/logs or logging raw untrusted XML verbatim.
- Test XXE/entity-expansion payloads on **the exact provider and configuration** running in production; fail closed if the policy cannot be guaranteed.

**Exact note:** `SUPPORT_DTD=false` instructs the parser not to support DTDs during processing, but should not be interpreted as a rule that every provider must throw an error on every `DOCTYPE`. If the application needs to **completely reject every `DOCTYPE`**, add a check/layer per the provider contract and write fail-closed tests.

## 13. Choosing StreamFilter or EventFilter in Application Design

### 13.1. Choose StreamFilter When

- You already have code handling `XMLStreamReader` via the cursor API.
- The predicate is simple: event type, `QName`, a few attributes.
- You want fewer event callbacks in the consumer.
- You want to access current reader properties without explicitly creating event objects in code.

Track the **current cursor state** right after creating the wrapper and avoid calling `next()` inside `accept(...)`. When parent/child tracking is needed, maintain application state outside the filter or use a plain reader.

### 13.2. Choose EventFilter When

- The pipeline uses `XMLEventReader`/`XMLEventWriter` and event objects.
- You need `peek()` to inspect the next event without consuming it.
- Using `StartElement.getName` and `Attribute` is convenient.
- You want to pass independent events between multiple processing layers.

Remember that event objects remain **individual units**, not subtrees. If the filter drops some `END_ELEMENT` or `START_ELEMENT` events, the output may no longer be a valid document for another writer to serialize.

### 13.3. When Not to Use a Filter Wrapper

Avoid using a filter wrapper when:

- You need to extract an **entire subtree** and all text/attributes with parent–child relationships.
- The XML has mixed content or meaningful whitespace.
- Filtering logic depends on **complex multi-event state** (needing a stack/depth/validation).
- You want to rewrite/copy XML into a valid document.
- You need schema validation, XSD, signature verification, or XML canonicalization.
- You want to block DTD/XXE before parsing (filters run too late).

In those cases, use an unfiltered reader combined with a state machine, SAX/StAX handler, validator, or appropriate XML transform/stream writer. A filter wrapper is an **event-selection tool**, not a solution for every XML processing step.

## 14. Clear Differences Between `peek()`, `nextEvent()`, and `next()`

| API | Reader | Meaning |
| --- | --- | --- |
| `XMLStreamReader.getEventType()` | Cursor | Reads current state without advancing |
| `XMLStreamReader.next()` | Cursor | Advances to the next event, returns `int` code |
| `XMLStreamReader.hasNext()` | Cursor | Whether another event exists (may throw `XMLStreamException`) |
| `XMLEventReader.peek()` | Event | Inspects next event without consuming, returns `XMLEvent` or `null` |
| `XMLEventReader.nextEvent()` | Event | Consumes and returns next event, with checked `XMLStreamException` |
| `XMLEventReader.hasNext()` | Event | Whether another event exists |
| `XMLEventReader.nextTag()` | Event | Skips certain event types to reach a start/end tag per API preconditions |

These differences directly affect filtering. **Do not copy a cursor loop to an event reader without adapting how the first/current event is handled.**

### 14.1. When a Filter Drops All Events

With a filter like:

~~~java
EventFilter none = event -> false;
~~~

when the wrapped reader has no accepted events, the consumer must **handle an empty result**. `peek()` can return `null`; `hasNext()` can be `false`. Never unconditionally call `peek().asStartElement()` or `nextEvent()` without confirming a matching event exists. Production code should always use null checks and boundary tests.

The demo knows for certain that A exists, which is why it calls `first.asStartElement()` after `peek()`; do not copy that assumption into code handling arbitrary XML.

### 14.2. Filters Do Not Replace XPath

A predicate `ORDER.equals(start.getName())` inspects only the current event and some attributes; it cannot directly express XPath queries like "`/orders/order[status='paid']/amount`" with child conditions. If requirements depend on siblings/ancestors/descendants, the parser needs state or an XPath engine with appropriate performance limits.

## 15. Tricky Cases: CDATA, Comments, Whitespace, Entities

### 15.1. Whitespace Can Be Meaningful

With:

~~~xml
<p>Hello <em>world</em> !</p>
~~~

the spaces before/after `<em>` can be display-significant. A filter dropping whitespace-only `CHARACTERS` can alter the text read by the consumer, especially in narrative/document-oriented XML.

Conversely, for structured data XML:

~~~xml
<orders>
  <order id="A"/>
  <order id="B"/>
</orders>
~~~

newlines/indentation may be pure formatting. Rely on the vocabulary/schema and `xml:space` rather than a global assumption.

### 15.2. CDATA Is Data, Not a Comment

CDATA:

~~~xml
<message><![CDATA[<b>không phải tag thật</b>]]></message>
~~~

is character content. Depending on `XMLInputFactory.IS_COALESCING` and the provider, the data may be reported via `CHARACTERS`/`CDATA` events or merged. If a filter keeps only `CHARACTERS` without considering `CDATA` and coalescing, you may lose content.

A filter aiming to "keep only text" should rely on `reader.isCharacters()`/`XMLEvent.isCharacters()`, along with understanding CDATA and parser features, rather than hardcoding a single integer constant and assuming all text is captured.

### 15.3. Comments and Processing Instructions

`COMMENT` is not element data in many business documents, though some XML tools use comments for annotations. `PROCESSING_INSTRUCTION` can carry control directives per the vocabulary. **Drop them only if the schema and application requirements allow it.**

### 15.4. Entity References and DTDs

If the parser processes entity references, `ENTITY_REFERENCE` events or character replacements depend on parser settings. However, **never enable external entity resolution just to simplify filtering**. XXE/DTD protection is always configured **before creating the raw reader**, not after events have been parsed.

## 16. Correctness: Do Not Confuse Event Acceptance with Business Outcome

An XML record may contain:

~~~xml
<order id="A" status="paid">
  <amount currency="USD">150</amount>
  <refund>20</refund>
</order>
~~~

A filter checking only `status="paid"` selects order A's start event. Yet the **correct business outcome** still depends on `amount`, `refund`, `currency`, signatures, schema, ID uniqueness, and other rules.

Therefore:

1. Keep filters simple to narrow target events.
2. Have the consumer inspect required attributes/children.
3. Validate types, ranges, required fields, duplicate IDs, and structural constraints.
4. Update business state only once the record is valid.
5. When writing to databases/queues, use appropriate transactions/idempotency.

Do not let `accept(...)` write to a database or call external APIs. The provider may call the predicate multiple times or during lookahead; a side effect like charging money inside `accept()` could be executed repeatedly.

## 17. Complexity and Performance

A StAX filter does not automatically turn an N-event document into O(K) work in the parser when only K events are accepted. **To know which events match, the underlying parser must still read through the other events.** XML traversal complexity generally remains tied to input size, even if the consumer handles fewer events.

Practical optimizations:

- Put cheap predicates first, e.g., check event type before `QName`, then read attributes.
- Reuse constant `QName` instances created once rather than allocating new ones per element.
- Avoid regex/string allocations inside `accept(...)`.
- Avoid retaining entire event objects when only a few scalar fields are needed.
- Avoid predicates with side effects or call-count-dependent state.
- Consider the cursor API if event objects are unnecessary; benchmark on the real JDK/provider.
- To stop parsing early once K records are collected, the consumer can stop, **close the reader/source properly**, and only do so if business rules do not require validating the entire XML.
- For untrusted XML, read/validate the entire input or fail closed per security requirements; stopping early can overlook invalid data near the end of the document.

Do not claim a filter is always faster than an unfiltered cursor + `if`. Adding a wrapper can introduce overhead; choose based on readability and profiling.

## 18. Tests Needed Before Production Deployment

| Test | Scenario | Expectation |
| --- | --- | --- |
| `StreamFilter` selects matching starts | `order status=paid` | Only matching records received |
| `EventFilter` selects matching starts | Same XML | Same IDs as cursor |
| Initial cursor accepted | JDK provider positions cursor on first match | First element is not lost |
| `EventReader` `peek` | Call `peek` before `nextEvent` | `peek` does not consume |
| Prefix rewrite | Change namespace alias | Output unchanged |
| Namespace collision | `other:order` also `paid` | Not selected |
| Unnamespaced attribute | Unprefixed `status` | Correct `QName`/no-ns lookup |
| Missing `status` | `<order id="A"/>` | No `NullPointerException` |
| Comments and indentation | XML with `COMMENT`/`SPACE` | Structural filter strips if policy allows |
| Meaningful whitespace | Mixed content | Not stripped blindly |
| CDATA | CDATA content | Meaningful text not lost |
| Entity refs/DTD | External entities | Blocked by security policy |
| No matches | Only pending orders | Filtered reader yields empty result safely |
| Malformed XML | Missing end tag | `XMLStreamException`, cleanup runs |
| Subtree extraction | Nested children | Depth tracking preserves parent/content |
| `START`/`END` balance | Structural filter | Event pairs remain balanced |
| Filter with side effects | `accept` logs/mutates | Anti-pattern avoided; done only in consumer |
| Large input | Multiple MB | Size/depth/time budgets enforced |
| Canceled/partial parse | Stop mid-stream | Parser/source closed |
| Provider compatibility | JDK built-in and another provider | Recheck initial state/peek/whitespace/coalescing |
| Java 17 | `javac --release 17` | All APIs compile; closed in `finally` |

Do not test with an XML sample containing only a single matching element and assume the pipeline is right. Test at least **two accepted records** to catch first-event-skipping bugs, add a foreign namespace, and include both accepted and rejected statuses.

## 19. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Plain `while(hasNext){next();...}` on a filtered cursor | May skip the first accepted event | Check `getEventType()` right after wrapping |
| Calling `next()` inside `StreamFilter.accept` | Corrupts cursor state | Predicate must only read the current event |
| Incrementing business counters inside `accept` | Wrong count due to lookahead/repeated calls | Count in the consumer when consuming |
| Comparing prefix `o` instead of `QName` | Changing prefix breaks matching | Compare URI + local part |
| Comparing only local name `order` | Mixes in foreign vocabularies | Compare expanded `QName` |
| Assuming `getAttributeValue(null,"status")` means no-ns | `null` is a wildcard | Use `""` or `QName` |
| Start-only `EventFilter` then calling `getElementText` | Missing `CHARACTERS`/`END_ELEMENT` | Use unfiltered/stateful parser |
| Assuming root filter automatically fetches all children | Lost subtree | Use depth tracking/balanced event copying |
| Dropping all whitespace in mixed-content XML | Content changes | Preserve whitespace per schema |
| Dropping all `CDATA` because type differs from `CHARACTERS` | Text loss | Account for `isCharacters` and parser settings |
| Assuming `peek()` is always non-null | NPE when no matches exist | Check `null`/`hasNext` |
| Not closing StAX reader | Leaks parser resources | `close()` in `finally` |
| Thinking Java 17 StAX readers are `AutoCloseable` | Fails to compile in try-with-resources | Use `finally` for StAX readers |
| Thinking closing the parser closes the Java `Reader` | May leak input | Close the source in its own scope |
| Using default `XMLInputFactory` for untrusted XML | XXE/DTD/memory risks | Harden before parsing, set resource limits |
| Thinking a filter rejecting events stops the parser from reading them | Wrong security/CPU assumptions | Filtering is consumer-level, not a byte firewall |
| Writing accepted starts to `XMLEventWriter` to build XML | Unbalanced output | Copy full selected subtrees + namespaces |
| Hardcoding XML attributes without validation | Invalid business data | Schema/range/required-field validation |
| Comparing raw XML strings for equivalence | Prefixes/namespaces/serialization differ | Validate XML structure/expanded names |
| Reusing an already-consumed `Reader` for two parsers | Second parser sees no data | Create a new `Reader`/re-read input |
| Swallowing `XMLStreamException` | Hides malformed XML | Propagate/log with redacted location |

## 20. Self-Check Questions

**Q1.** What does `StreamFilter` receive and return?

**Answer:** An `XMLStreamReader` positioned at the current event; `accept` returns a boolean deciding whether that event is exposed by the filtered cursor reader.

**Q2.** What does `EventFilter` receive?

**Answer:** An `XMLEvent` object; `accept` returns `true`/`false`. The wrapper is a filtered `XMLEventReader`.

**Q3.** How do the two overloads of `XMLInputFactory.createFilteredReader` differ?

**Answer:** `XMLStreamReader + StreamFilter -> XMLStreamReader`; `XMLEventReader + EventFilter -> XMLEventReader`.

**Q4.** Why must you not call `reader.next()` inside `StreamFilter.accept`?

**Answer:** The predicate may inspect only the current event. Advancing the cursor mutates the parser/wrapper's state, causing skipped events and broken semantics.

**Q5.** Why must you check `filtered.getEventType()` immediately after wrapping a cursor?

**Answer:** An implementation may already position the cursor on the first accepted event. Calling `next()` immediately would skip that event. The program verified this behavior on JDK 24.

**Q6.** Does `XMLEventReader.peek()` consume the event?

**Answer:** No. Subsequent `nextEvent()` still returns the peeked event, provided no other consumer mutates the reader.

**Q7.** Does an `EventFilter` accepting only order A's `StartElement` extract all of subtree A?

**Answer:** No. It receives only that start event, not descendants, text, or end tags.

**Q8.** Why is `other:order status="paid"` not accepted by the order `QName` filter?

**Answer:** Because the namespace URI differs despite sharing local name `order` and `status`. `QName.equals` checks URI + local part.

**Q9.** Should you call `getElementText()` on a start-only filtered reader?

**Answer:** No. The text/end events required by the method may have been hidden by the filter; use an unfiltered parser or a filter preserving structure and text.

**Q10.** Does `StreamFilter` replace XML Schema validation?

**Answer:** No. It filters events produced by the parser; it does not verify the full schema, parent–child relationships, or business constraints.

**Q11.** Why distinguish comments from CDATA?

**Answer:** Comments are typically metadata that can be dropped as needed; CDATA contains meaningful character data. Do not use an overly narrow whitelist that loses text.

**Q12.** Why not count how many times `accept` is called?

**Answer:** The provider may invoke the predicate while locating the first accepted event or during `hasNext`/`peek` lookahead, so `accept` call count does not equal consumed events.

**Q13.** When is it safe to remove whitespace-only events?

**Answer:** When the vocabulary/schema confirms they are insignificant formatting. In mixed content or `xml:space`, whitespace can be data and must be kept.

**Q14.** Can `XMLStreamReader` be used directly in try-with-resources on Java 17?

**Answer:** No. The interface has `close()` but does not implement `AutoCloseable` in Java 17; use `finally` and manage the underlying `Reader`/`InputStream` source separately.

**Q15.** Does a filter selecting only a few events prevent XXE or skip reading bytes for rejected parts?

**Answer:** No. The parser processes input before the filter decides visibility; you must harden `XMLInputFactory`, deny external resolvers, and set resource limits.

**Q16.** When should you use a plain cursor with depth tracking?

**Answer:** When you need the full subtree, parent–child relationships, nested elements, or multiple fields of a record. A start-only `EventFilter` is insufficient.

**Q17.** Why do structural filters keep matching `START_ELEMENT` and `END_ELEMENT`?

**Answer:** Because consumers/writers need open/close pairs to understand the XML tree; dropping one side can produce an event stream that is no longer well-formed.

**Q18.** What should you do when a filtered `EventReader` has zero accepted events?

**Answer:** Check `peek()==null`/`hasNext()==false` before calling `nextEvent`/`asStartElement`; treat it as a valid empty result if business logic permits.

**Key takeaway:** `StreamFilter` and `EventFilter` are both **StAX event filters**. Use `StreamFilter` when working with `XMLStreamReader`, and `EventFilter` when using `XMLEventReader`. Filters do not automatically copy subtrees or replace parser validation. With a cursor filter, **check the current event right after creating the wrapper** so you do not skip the first accepted event. With an event filter, `peek` looks ahead without consuming. Compare `QName(namespace URI, local part)`, preserve `START`/`END` structure and required text, avoid side effects in `accept`, and harden `XMLInputFactory` before reading untrusted input.

### Current Official Documentation

- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): both `createFilteredReader` overloads, parser configuration.
- [Oracle Java SE 26 — StreamFilter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/StreamFilter.html): `accept(XMLStreamReader)`.
- [Oracle Java SE 26 — EventFilter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/EventFilter.html): `accept(XMLEvent)`.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): cursor methods, event state, `getElementText`, `nextTag`.
- [Oracle Java SE 26 — XMLEventReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): `peek`, `nextEvent`, `close`.
- [Oracle Java SE 26 — StartElement](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/events/StartElement.html): `getName`, `getAttributeByName`.
- [Oracle Java SE 26 — QName](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/namespace/QName.html): comparing expanded names.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XXE and configuring StAX safely.
