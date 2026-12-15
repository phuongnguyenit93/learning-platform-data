# XMLInputFactory and Creating XMLStreamReader in StAX (Java 17+)

## 1. The Problem and Role of XMLInputFactory

In Java, XML commonly appears in configuration, system integration, data import/export, and business documents. A simple approach is reading the XML into a `String` and building a DOM tree; however, for large documents, holding the entire XML and node tree in memory can consume significant heap. **StAX (Streaming API for XML)** lets an application read XML **event by event** rather than forcing DOM construction.

A common starting point:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
XMLStreamReader xml = factory.createXMLStreamReader(reader);
```

This is a **snippet**, not a standalone program: `reader` is an already-open `java.io.Reader`, requiring imports for `javax.xml.stream.XMLInputFactory` and `XMLStreamReader`. In real applications, **never pass untrusted XML to an unhardened factory**; section 5 and the complete example configure protections before calling `createXMLStreamReader`.

Distinguishing the two objects:

- **`XMLInputFactory`**: configuration/parser factory; selects the StAX implementation, sets properties (namespaces, DTD, entities, coalescing…), resolver/reporter, and then **creates** the reader.
- **`XMLStreamReader`**: a **cursor** pointing to one XML event at a time. The application calls `next()`, `getEventType()`, `getLocalName()`, `getText()`, `getAttributeValue()`, etc. to process sequentially.

StAX resides in the **`java.xml`** module, package **`javax.xml.stream`**, and continues to be supported on JDK 17+. Having `javax` in the package name **does not make StAX legacy**: it is the standard JAXP API still applicable on modern JDKs. You do not need to pull a legacy parser library into your project just to read XML with StAX.

Lesson objectives:
1. Know how to choose `newDefaultFactory()` or `newFactory()` as needed.
2. Understand `createXMLStreamReader` overloads for `Reader`, `InputStream`, encoding, and `Source`.
3. Enable **namespace-awareness**, disable DTD/external entities, and fail closed if security cannot be configured.
4. Iterate events with `hasNext()`, `next()`, `getEventType()`, `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`, etc.
5. Understand the contracts of `getElementText()`, `nextTag()`, `getTextCharacters()`, and `getLocation()`.
6. Close **both `XMLStreamReader` and the source** properly; handle malformed XML, encoding, namespaces, and resource limits.
7. Compile and run a Java 17+ demo handling Vietnamese XML, emoji, decimals, and testing external entity blocking.

## 2. Where Does the StAX Cursor Sit in the Pipeline?

```text
File / Network / Database / String
                  |
       InputStream (bytes) or Reader (chars)
                  |
             XMLInputFactory
            +-------------+
            | setProperty |
            | setResolver |
            +-------------+
                  |
        createXMLStreamReader(...)
                  |
            XMLStreamReader
                  |
     START_DOCUMENT -> START_ELEMENT
                  |
        ATTRIBUTE / CHARACTERS
                  |
          END_ELEMENT / ...
                  |
             END_DOCUMENT
                  |
     reader.close() + input.close()
```

`XMLStreamReader` is a **pull parser**: the application decides when to fetch the next event. Comparison:

| API | Model | When Suitable |
| --- | --- | --- |
| **StAX cursor** `XMLStreamReader` | Calls `next()` and reads current event. | Sequential processing of large documents, reading per order/record, extracting numbers. |
| **StAX event** `XMLEventReader` | Calls `nextEvent()` and receives an `XMLEvent` object. | Event pipelines, filtering, forwarding events. |
| DOM `DocumentBuilder` | Builds the full node tree. | Small/medium XML needing random queries or tree modification. |
| SAX `XMLReader` | Parser invokes callbacks on a handler. | Stream processing with callback-driven design. |
| `XMLStreamWriter` | Writes each XML event. | Generating large XML with proper escaping. |

**`XMLInputFactory` can create both `XMLStreamReader` and `XMLEventReader`**. For this topic we use the `XMLStreamReader` cursor branch. To produce XML output, use `XMLOutputFactory` — **not** `XMLInputFactory`.

## 3. Instantiating XMLInputFactory in Modern Java

### 3.1. `newDefaultFactory()`

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
```

Introduced in Java 9 and available on Java 17+, this method selects the **system-default StAX implementation built into the JDK**. It is a practical choice when you want a **JDK parser with relatively predictable behavior** and are not intentionally installing an external StAX provider dependency.

**Do not interpret "default" as "automatically immune to all XML attacks."** Even with the built-in implementation, you must still set DTD/external entity policies, resource limits, and fail closed when working with untrusted XML.

### 3.2. `newFactory()` and `newInstance()`

```java
XMLInputFactory factory = XMLInputFactory.newFactory();
```

`newFactory()` uses the **JAXP provider lookup** mechanism, which may select a provider configured by the application/module or a service provider. `newInstance()` is equivalent in factory lookup mechanics. If a system intentionally uses another parser (e.g., for specific behavior or performance), declare the appropriate dependency/provider and **re-verify all security properties**, not just API compilation.

| Creation Method | Meaning | Recommendation |
| --- | --- | --- |
| `XMLInputFactory.newDefaultFactory()` | JDK system-default built-in provider. | Simple, stable within a specific JDK; suits Java 17+ tutorials. |
| `XMLInputFactory.newFactory()` | Selects provider via factory lookup. | Use when plugin/provider deployment is needed with integration tests. |
| `XMLInputFactory.newInstance()` | Factory lookup call equivalent to `newFactory()`. | Still supported, but avoid mixing both in code. |

**Do not call `new XMLInputFactory()`**: the class constructor is `protected` and this is an abstract class; use static factory methods or a provider implementation.

### 3.3. When to Apply Configuration

Standard sequence:

```text
newDefaultFactory()
      |
setProperty / setXMLResolver / setXMLReporter
      |
createXMLStreamReader(...)
      |
read events
      |
close reader
```

Configure **before creating `XMLStreamReader`** so the reader inherits the exact policy. Do not create a reader and then mutate `XMLInputFactory` assuming an already-running reader will change behavior. Parser factories can be mutable and **should not be assumed thread-safe**; if reused across threads, check provider documentation or create a factory per scope per your performance design.

## 4. Overloads for Creating `XMLStreamReader`

`XMLInputFactory` has multiple overloads supporting character sources, byte sources, or JAXP sources.

| Overload | Input Data | When to Use |
| --- | --- | --- |
| `createXMLStreamReader(Reader)` | `Reader` with decoded characters. | `StringReader`, `Files.newBufferedReader(...)`, data decoded with an explicit charset. |
| `createXMLStreamReader(InputStream)` | Raw XML bytes. | File/network bytes with BOM/XML encoding declaration per XML specification. |
| `createXMLStreamReader(InputStream, String encoding)` | Bytes plus specified encoding. | When the actual source encoding is known and an explicit charset contract is needed. |
| `createXMLStreamReader(String systemId, InputStream)` | Bytes plus system ID. | When a valid source identifier is needed for location/relative reference policy. |
| `createXMLStreamReader(String systemId, Reader)` | Reader plus system ID. | When controlled base URI/tracing is needed. |
| `createXMLStreamReader(Source)` | JAXP `Source`. | `StreamSource` pipelines or provider-compatible sources. |

All of these overloads return `XMLStreamReader`. **Do not call `createXMLStreamReader(String)` passing raw XML text directly**, because there is **no** standard overload accepting a raw XML string. For an in-memory string, use `new StringReader(xmlText)`.

### 4.1. From String: `StringReader`

```java
String xmlText =
        "<note><title>Tiếng Việt &amp; XML</title></note>";

XMLInputFactory factory = secureFactory();
try (Reader input = new StringReader(xmlText)) {
    XMLStreamReader xml =
            factory.createXMLStreamReader(input);
    try {
        // Iterate xml events.
    } finally {
        xml.close();
    }
}
```

This is a **snippet**; `secureFactory()` is defined in full in section 8's program, requiring `java.io.Reader`, `StringReader`, and StAX imports. For XML already held completely in a `String`, `StringReader` does not save memory for the original input, though it still lets you process it as cursor events.

**Escaping note:** the XML string literal must use `&amp;` rather than a raw `&` in text; `XMLStreamReader` will return `Tiếng Việt & XML` after parsing.

### 4.2. From a UTF-8 File: `Files.newBufferedReader`

```java
Path path = Path.of("orders.xml");

XMLInputFactory factory = secureFactory();
try (Reader input =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    XMLStreamReader xml =
            factory.createXMLStreamReader(input);
    try {
        while (xml.hasNext()) {
            int event = xml.next();
            // Process each event.
        }
    } finally {
        xml.close();
    }
}
```

This is a **snippet**, requiring `java.nio.file.Files`, `Path`, `StandardCharsets`, `Reader`, and `XMLStreamReader`; `secureFactory` appears in the complete example below.

At the byte-to-char boundary, `Files.newBufferedReader(path, UTF_8)` decodes explicitly as UTF-8. **Once wrapped in a `Reader`, encoding has already been decided on the application side.** An XML declaration inside the content is not used to "re-decode" a `Reader`.

### 4.3. From `InputStream`: Letting the Parser Detect XML Encoding

```java
try (InputStream bytes = Files.newInputStream(Path.of("orders.xml"))) {
    XMLStreamReader xml =
            secureFactory().createXMLStreamReader(bytes);
    try {
        while (xml.hasNext()) {
            xml.next();
        }
    } finally {
        xml.close();
    }
}
```

This is a **snippet**. When given bytes, the StAX implementation applies the appropriate XML encoding/BOM/XML declaration rules. If you truly know the source encoding, you can specify it:

```java
XMLStreamReader xml =
        factory.createXMLStreamReader(inputStream, "UTF-8");
```

This is a **snippet** with a configured `factory` and open `InputStream inputStream`. Do not pass `"UTF-8"` if the source is actually UTF-16 or another encoding just to make code run; resolve mismatches between bytes, BOM, declaration, and charset.

**`InputStream` is a byte stream; `Reader` is a character stream.** A Java `char` is a UTF-16 code unit, whereas a Unicode code point outside the BMP such as an emoji typically takes two `char`s. Do not treat file byte count as `char` count, and do not equate `String.length()` with visible character count.

### 4.4. `systemId` and `Source`: Be Careful with Untrusted Inputs

`systemId` assists in identifying the source/base path for XML resource resolution depending on the parser. For example:

```java
XMLStreamReader xml = factory.createXMLStreamReader(
        "urn:demo:orders", inputReader);
```

This is a **snippet** with `factory` and `inputReader` supplied and controlled by the application; it does not automatically open a URL just because a `systemId` string is present. However, **base URI/`systemId` can affect external references if DTD/entity loading is enabled**. Never accept an untrusted URL as `systemId` and open network/file targets without a policy. Anti-external-entity settings must still be enabled as in section 5.

With JAXP `Source`:

```java
StreamSource source = new StreamSource(inputReader);
XMLStreamReader xml = factory.createXMLStreamReader(source);
```

This is a **snippet** requiring `import javax.xml.transform.stream.StreamSource`. Exact support for certain `Source` implementations may depend on the provider. If you already have a `Reader`, the `createXMLStreamReader(Reader)` overload is usually clearer and easier for resource management.

## 5. Crucial Configuration: Properties and Security

**Do not parse untrusted XML using a newly created factory without configuring it.** XML from APIs, file uploads, email, databases, or third parties can contain DTDs, external entities, or huge payloads. If the parser resolves references inappropriately, it can cause **XXE, SSRF, local file disclosure, or resource exhaustion**.

### 5.1. Recommended Configuration on Java 17+

```java
static XMLInputFactory secureFactory() {
    XMLInputFactory factory =
            XMLInputFactory.newDefaultFactory();

    factory.setProperty(
            XMLInputFactory.IS_NAMESPACE_AWARE, true);
    factory.setProperty(
            XMLInputFactory.SUPPORT_DTD, false);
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

This is a **method snippet**; the complete runnable program in section 8 provides imports and context. Requires `XMLInputFactory`, `XMLConstants`, and `XMLStreamException`.

**Line-by-line explanation:**
- `IS_NAMESPACE_AWARE=true`: makes the parser recognize namespace URIs/local names, helping distinguish elements with the same name in different namespaces.
- `SUPPORT_DTD=false`: requests disabling DTD processing support.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: instructs the parser not to resolve external parsed entities.
- `ACCESS_EXTERNAL_DTD=""`: restricts protocols for external DTD/entity access to the empty set in JAXP implementations supporting the standard property.
- `setXMLResolver(...)`: rejects every resolver request to external resources, adding a fail-closed layer.
- `XMLStreamReader` loop code can also actively reject `XMLStreamConstants.DTD` if that event appears.

**Distinguishing "do not process DTD" from "reject every DOCTYPE":** according to OWASP, `SUPPORT_DTD=false` **does not guarantee** that the parser immediately throws an exception upon encountering `<!DOCTYPE ...>`. An implementation may simply ignore DTD content. If business policy **forbids DOCTYPE completely**, you must test the specific parser's behavior or use verified input-level rejection for DOCTYPE rather than relying on a single property alone. The example in section 8 proves that a **payload with an external entity** is rejected on the tested JDK, **not** that every form of DOCTYPE is rejected identically.

**Do not mistakenly apply `XMLConstants.FEATURE_SECURE_PROCESSING` to StAX** the way you would with `DocumentBuilderFactory`. StAX has no universally specified equivalent property under that name; use StAX controls and appropriate parser-specific limits. If internal DTDs are genuinely needed, security is more complex: block external resolution, cap expansion, and test the implementation; avoid enabling DTD broadly.

### 5.2. Common Properties List

| `XMLInputFactory` Constant | Meaning | Note |
| --- | --- | --- |
| `IS_NAMESPACE_AWARE` | Enables/disables namespace awareness. | Should be enabled when XML uses namespaces. |
| `IS_COALESCING` | Requests merging adjacent `CHARACTERS` and `CDATA` into text events per contract. | May cause the parser to buffer more text; does not replace chunk handling. |
| `IS_REPLACING_ENTITY_REFERENCES` | Controls how entity references are replaced in the event stream. | **Does not** substitute for blocking external entities. |
| `SUPPORT_DTD` | Supports DTD processing. | Set to false when DTD is not needed. |
| `IS_SUPPORTING_EXTERNAL_ENTITIES` | Supports resolution of external parsed entities. | Set to false for untrusted input. |
| `IS_VALIDATING` | XML validation option (not supported by all implementations). | Do not assume the StAX parser automatically validates schemas. |
| `XMLConstants.ACCESS_EXTERNAL_DTD` | Protocol policy for external DTD/entity access. | Set to empty string when disallowed. |

**Do not assume every property/value is supported by every provider.** `setProperty(String, Object)` may throw `IllegalArgumentException` if the implementation cannot apply the requested value. For required protections, **fail closed**: never catch and continue parsing with a weaker configuration. `isPropertySupported(name)` checks a property name, but **does not prove a specific value was applied**; calling `setProperty` and testing behavior is the primary check.

`IS_REPLACING_ENTITY_REFERENCES=false` does not mean XXE is blocked, as external DTD/entity access is governed by other settings. Likewise, disabling namespace awareness makes matching `getLocalName()`/`getNamespaceURI()` unreliable in namespace-based code.

### 5.3. `XMLResolver` and `XMLReporter`

`XMLInputFactory.setXMLResolver(XMLResolver)` controls resource resolution. For instance, the resolver **throws an exception** whenever an external resource is requested. Returning `null` is not a uniform security policy across all providers, as some parsers may fall back to default resolution.

`setXMLReporter(XMLReporter)` installs a callback for **non-fatal XML issues** reported by the implementation; it does not replace exception handling. Log only sanitized fields; diagnostic messages/locations may contain data from untrusted documents. A reporter is not an XSD validator and does not guarantee all issues are reported as warnings.

### 5.4. Resource Limits Are Part of "Security"

A parser that fetches no external files can still be DoS'd if input contains millions of elements, excessive nesting depth, or a gigantic text element. You should add:
- Maximum document bytes (at the network/file/DB layer).
- Maximum number of elements, nesting depth, and attributes.
- Maximum content length per field; do not call unbounded `getElementText()` on huge payloads.
- CPU/time budgets, query/read timeouts, cancellation, and concurrency limits.
- JDK/provider processing limits if used; re-test them after upgrades.
- Backpressure when streaming to a queue/sink; avoid unbounded result lists.

The demo only caps the `order` count for illustration and is **not a complete security gateway**. Production code needs schema/root/depth/size validation and controlled testing with hostile XML.

## 6. `XMLStreamReader` Events

`XMLStreamReader` normally starts at `START_DOCUMENT`. After creating the reader, the loop:

```java
try {
    while (xml.hasNext()) {
        int event = xml.next();
        // Branch on event.
    }
} finally {
    xml.close();
}
```

This is a **snippet** with an already-created `XMLStreamReader xml`; the `Reader`/`InputStream` source must be closed separately in an enclosing scope.

`hasNext()` returns false when the cursor reaches `END_DOCUMENT`; `next()` advances to the next event or throws `XMLStreamException` on invalid XML. **Do not confuse `hasNext()` returning true with the XML being valid**: well-formedness errors may surface only as the parser reaches a later portion.

| `XMLStreamConstants` | Meaning | Typical Methods |
| --- | --- | --- |
| `START_DOCUMENT` | Beginning of document. | `getVersion()`, `getCharacterEncodingScheme()` depending on source. |
| `START_ELEMENT` | Beginning of element. | `getLocalName()`, `getNamespaceURI()`, `getAttributeValue()`. |
| `CHARACTERS` | Text inside element. | `getText()`, `getTextCharacters()`, `getTextLength()`. |
| `CDATA` | CDATA section (depends on coalescing). | Handle text per event contract. |
| `SPACE` | Whitespace event as classified by the parser. | Do not assume all whitespace is ignorable. |
| `END_ELEMENT` | End of element. | `getLocalName()`, `getNamespaceURI()`. |
| `COMMENT` | XML comment. | `getText()` if supported by event. |
| `PROCESSING_INSTRUCTION` | Processing instruction. | `getPITarget()`, `getPIData()`. |
| `DTD` | DTD event. | Reject when policy forbids DTD. |
| `ENTITY_REFERENCE` | Entity reference event per parser settings. | Do not resolve external entities automatically. |
| `END_DOCUMENT` | End of document. | Can stop once document is validly parsed. |

**Event constants vs. cursor API:** `XMLStreamReader.START_ELEMENT` is also accessible because the interface extends `XMLStreamConstants`, though using `XMLStreamConstants.START_ELEMENT` is usually clearer in lessons.

### 6.1. Reading Names, Namespaces, and Attributes

XML example:

```xml
<o:order xmlns:o="urn:demo:orders" id="A-01" amount="12.50">
    <o:customer>Hà Nội</o:customer>
</o:order>
```

When the cursor is at `START_ELEMENT` of `order`:
- `xml.getLocalName()`: `"order"`.
- `xml.getNamespaceURI()`: `"urn:demo:orders"`.
- `xml.getName()`: a `QName` containing namespace URI, local part, and prefix.
- `xml.getAttributeValue(null, "id")`: `"A-01"` because the `id` attribute **has no namespace**.
- `xml.getAttributeValue(null, "amount")`: `"12.50"`.

**Do not equate a namespace prefix with a namespace URI**: two different prefixes can point to the same namespace URI, and prefixes can change when XML is re-serialized. Check `namespaceURI + localName`, not just the string `"o:order"`. For elements without a namespace, some methods may return null or empty string per contract; robust code should handle that explicitly.

**Read attributes only at appropriate events**, primarily `START_ELEMENT`; do not call `getAttributeValue` at `CHARACTERS` or `END_DOCUMENT` and expect consistent behavior.

### 6.2. Text May Be Split Across Multiple Events

Example:

```xml
<note>Xin <![CDATA[chào]]> &amp; XML</note>
```

The parser may emit multiple `CHARACTERS`/`CDATA` events instead of a single string. To obtain complete text:
- For **small, text-only** fields: `getElementText()`.
- For **very large** text: process `CHARACTERS` chunks instead of accumulating everything into a `String`.
- With `IS_COALESCING=true`, the parser may merge events per contract, but that can also increase buffering. Do not rely on coalescing as a substitute for length limits.

When using `getTextCharacters()`, `getTextStart()`, and `getTextLength()`, process the data **before calling `next()`**, since the internal buffer may be reused for subsequent events:

```java
if (event == XMLStreamConstants.CHARACTERS
        || event == XMLStreamConstants.CDATA) {
    writer.write(
            xml.getTextCharacters(),
            xml.getTextStart(),
            xml.getTextLength());
}
```

This is a **snippet** with `Writer writer`, `int event`, and `XMLStreamReader xml`. It copies the `char`s of the current event to the writer; to produce complete XML output, you still need to handle start/end elements and proper escaping. **Do not treat this snippet as an XML serializer.**

### 6.3. `getElementText()` and `nextTag()`

`getElementText()` must only be called when the cursor is at **`START_ELEMENT`** of a **text-only** element (containing no child elements). It reads the text and stops at the **`END_ELEMENT`**.

```java
if (event == XMLStreamConstants.START_ELEMENT
        && "customer".equals(xml.getLocalName())) {
    String name = xml.getElementText();
    // Cursor is now at END_ELEMENT of customer.
}
```

This is a **snippet**. If `customer` has a nested child element, `getElementText()` throws `XMLStreamException`. If `customer` contains gigabytes of text, the method can also allocate an oversized `String`. The runnable example uses it for short customer names; long text should be read per `CHARACTERS` event with limits.

`nextTag()` skips certain whitespace/comments/processing instructions and expects the next event to be `START_ELEMENT` or `END_ELEMENT`. If it encounters non-whitespace text, it may throw `XMLStreamException`. Therefore, **do not use `nextTag()` to replace the entire `next()` loop in documents with mixed content**.

### 6.4. Location, Error Handling, and Error Position

When XML is malformed, StAX typically throws `XMLStreamException`. You can inspect location:

```java
try {
    while (xml.hasNext()) {
        xml.next();
    }
} catch (XMLStreamException e) {
    Location loc = e.getLocation();
    if (loc != null) {
        System.err.println(
                "line=" + loc.getLineNumber()
                + ",column=" + loc.getColumnNumber());
    }
    throw e;
}
```

This is a **snippet** inside a method declaring `throws XMLStreamException`, requiring `javax.xml.stream.Location`. Parser location may be best-effort/unknown depending on the source; do not assume location is always exact to the byte. Never log raw XML input or sensitive business values when reporting errors.

`XMLStreamReader.getLocation()` describes the current event's position, whereas `XMLStreamException.getLocation()` describes the error position when available; the two values are not always the same offset. For network data streams, line/column numbers do not automatically map to byte offsets.

## 7. Closing `XMLStreamReader` and the Input Source

**Common pitfall:** `XMLStreamReader.close()` frees parser resources **but per the Javadoc does not close the underlying input source**. Therefore you must **close both**:

```java
try (Reader input = Files.newBufferedReader(
        Path.of("orders.xml"), StandardCharsets.UTF_8)) {

    XMLStreamReader xml = secureFactory()
            .createXMLStreamReader(input);

    try {
        while (xml.hasNext()) {
            xml.next();
        }
    } finally {
        xml.close();
    }
}
```

This is a **snippet**, requiring imports for `Reader`, `Files`, `Path`, `StandardCharsets`, and StAX. `XMLStreamReader` does not extend `AutoCloseable`, so it cannot be placed directly in try-with-resources like `Reader`. `try/finally` closes the cursor, while try-with-resources closes the source.

Do not mix up the order:
1. Open the source.
2. Create the cursor from the configured factory.
3. Iterate/consume events.
4. Close `XMLStreamReader`.
5. Close `Reader`/`InputStream`.

If the parser throws an exception mid-stream, `finally` still closes the cursor. When reading from JDBC `SQLXML.getCharacterStream()`, keep `ResultSet`, transaction, and `SQLXML` valid throughout parsing; afterward close the reader, call `SQLXML.free()`, and only then close the statement/commit. Never return a cursor from a method after its source has already closed.

## 8. Complete Java 17+ Program: `XMLInputFactoryDemo.java`

This runnable example requires no database or libraries outside the JDK. It:
- Creates Vietnamese XML with namespaces, two orders, and two amounts.
- Reads the **same document** via `StringReader` and `ByteArrayInputStream` (UTF-8).
- Uses a hardened factory blocking external entities.
- Iterates `START_ELEMENT` events, verifies the namespace, reads the `amount` attribute, and sums using `BigDecimal`.
- Uses `getElementText()` on the small `customer` and `note` fields of the first order.
- Compares results across both Reader and InputStream paths.
- Submits a payload with `DOCTYPE` and an entity pointing to a dummy path, confirming that the **specific dangerous payload** is rejected.
- Closes the cursor in `finally` and the input source in try-with-resources.

### 8.1. Complete Source Code

Save **`XmlInputFactoryDemo.java`** as UTF-8:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.Reader;
import java.io.StringReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

public final class XmlInputFactoryDemo {
    private static final String NS = "urn:demo:orders";

    record Summary(int orders, BigDecimal total,
                   String firstCustomer, String firstNote) {}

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

    static Summary consume(XMLStreamReader xml) throws XMLStreamException {
        int orders = 0;
        BigDecimal total = BigDecimal.ZERO;
        String firstCustomer = "";
        String firstNote = "";
        try {
            while (xml.hasNext()) {
                int event = xml.next();
                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE not allowed");
                }
                if (event != XMLStreamConstants.START_ELEMENT) {
                    continue;
                }

                String name = xml.getLocalName();
                String ns = xml.getNamespaceURI();
                if (!NS.equals(ns)) {
                    throw new XMLStreamException("Unexpected namespace: " + ns);
                }
                if ("order".equals(name)) {
                    if (++orders > 1000) {
                        throw new XMLStreamException("Too many orders");
                    }
                    String amount = xml.getAttributeValue(null, "amount");
                    if (amount == null) {
                        throw new XMLStreamException("Missing amount");
                    }
                    total = total.add(new BigDecimal(amount));
                } else if ("customer".equals(name) && orders == 1) {
                    firstCustomer = xml.getElementText();
                } else if ("note".equals(name) && orders == 1) {
                    firstNote = xml.getElementText();
                }
            }
        } finally {
            xml.close();
        }
        return new Summary(orders, total, firstCustomer, firstNote);
    }

    public static void main(String[] args) throws Exception {
        String sample = """
                <?xml version="1.0" encoding="UTF-8"?>
                <o:orders xmlns:o="urn:demo:orders">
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
        Summary fromReader;
        try (Reader reader = new StringReader(sample)) {
            fromReader = consume(factory.createXMLStreamReader(reader));
        }

        Summary fromBytes;
        try (InputStream stream = new ByteArrayInputStream(
                sample.getBytes(StandardCharsets.UTF_8))) {
            fromBytes = consume(factory.createXMLStreamReader(stream));
        }

        String malicious = """
                <!DOCTYPE o:orders [
                  <!ENTITY secret SYSTEM "file:///not-for-reading">
                ]>
                <o:orders xmlns:o="urn:demo:orders">&secret;</o:orders>
                """;
        boolean externalEntityBlocked = false;
        try (Reader reader = new StringReader(malicious)) {
            try {
                consume(factory.createXMLStreamReader(reader));
            } catch (XMLStreamException expected) {
                externalEntityBlocked = true;
            }
        }

        System.out.println("readerOrders=" + fromReader.orders());
        System.out.println("readerTotal=" + fromReader.total());
        System.out.println("firstCustomer=" + fromReader.firstCustomer());
        System.out.println("firstNote=" + fromReader.firstNote());
        System.out.println("byteStreamSame=" + fromReader.equals(fromBytes));
        System.out.println("externalEntityBlocked=" + externalEntityBlocked);
    }
}
```

### 8.2. Compile and Run Commands

Java 17+ supports **text blocks** (`"""`), `record`, and switch expressions; the sample uses text blocks and `record`:

```bash
javac -encoding UTF-8 XmlInputFactoryDemo.java
java XmlInputFactoryDemo
```

No `--enable-preview` or external libraries are needed on JDK 17+. `javax.xml.stream` belongs to `java.xml`, which is included in the JDK. Running on the default classpath already grants access to this standard module.

### 8.3. Verified Exact Stdout

```text
readerOrders=2
readerTotal=19.75
firstCustomer=Hà Nội
firstNote=Xin chào & 🌏
byteStreamSame=true
externalEntityBlocked=true
```

This output was **verified** by compiling `XmlInputFactoryDemo.java` and running it with the JDK in the test environment.

Explanation:
1. `readerOrders=2`: the parser visited two `<o:order>` elements.
2. `readerTotal=19.75`: `BigDecimal` adds `12.50` and `7.25` without `double` rounding errors.
3. `firstCustomer=Hà Nội`: Vietnamese diacritics are preserved after XML parsing.
4. `firstNote=Xin chào & 🌏`: `&amp;` is decoded to `&`, and the Unicode emoji is preserved.
5. `byteStreamSame=true`: the same XML read via `Reader` and `InputStream` yields equivalent summary data.
6. `externalEntityBlocked=true`: the payload containing an external entity is rejected without reading `file:///not-for-reading`.

**Demo limitations:** the `order` count is capped at 1,000 and the code checks the namespace, yet it does not fully bound document bytes, XML nesting depth, attribute lengths, digit count in `amount`, or total memory/CPU. Malformed or structurally invalid documents may still require schema and business-rule validation. `Long.parseLong`/`BigDecimal` on untrusted data must validate length and format before parsing; the demo uses `BigDecimal` because the simulated monetary data has fractional digits.

**Do not treat `externalEntityBlocked=true` as proof that every `DOCTYPE` is always rejected by the parser**: the test case also includes a referenced external entity. A `DOCTYPE` with no referenced entity may be handled differently depending on the StAX provider. If policy forbids all `DOCTYPE`s, test specifically and enforce that policy.

## 9. Bringing `XMLInputFactory` into Real Applications

### 9.1. Reading a Size-Bounded XML File

A simple pattern:

```java
Path inputFile = Path.of("import.xml");

// Limit bytes before parsing; not a complete DoS defense on its own.
long bytes = Files.size(inputFile);
if (bytes > 10_000_000L) {
    throw new IOException("XML file too large");
}

XMLInputFactory factory = XmlInputFactoryDemo.secureFactory();
try (Reader input = Files.newBufferedReader(
        inputFile, StandardCharsets.UTF_8)) {
    XmlInputFactoryDemo.Summary summary =
            XmlInputFactoryDemo.consume(
                    factory.createXMLStreamReader(input));
    System.out.println(summary.orders());
}
```

This is a **snippet** in the same default package as the demo class, requiring imports for `Path`, `Files`, `IOException`, `Reader`, and `StandardCharsets`. If placed in another package, the helpers `secureFactory`, `consume`, and nested `Summary` in the example currently have package-private access and will need appropriate visibility. **Do not call this snippet a standalone program.**

Checking `Files.size` before reading is valid only if the local file cannot be swapped between check and read; for network streams and mutable sources, **enforce limits directly in the reading stream** and check file permissions. Never trust unvalidated filenames/paths from users; prevent path traversal, restrict file types, and control storage locations.

### 9.2. `XMLStreamReader` from an HTTP/API Response

For an HTTP response body:
1. Validate the source, URL/host allowlist, TLS, and timeout.
2. Read the response as an `InputStream` or `Reader` with the charset/encoding matching the contract.
3. Pass the source into `secureFactory().createXMLStreamReader(...)`.
4. Process XML events according to the business schema.
5. Explicitly close `XMLStreamReader` and the response body/`InputStream`.
6. Enforce content-length/body-size limits and cancellation; do not let an unvalidated response trigger fetching external references.

**External entity protection does not replace SSRF protection in the HTTP client itself.** The fact that the XML parser does not open external DTDs does not mean the application is free to fetch user-supplied URLs. Those are two separate network access paths.

### 9.3. JDBC `SQLXML` Source

If data is stored in an SQL XML column and the driver supports it:

```java
SQLXML value = rs.getSQLXML("payload");
if (value != null) {
    try {
        try (Reader source = value.getCharacterStream()) {
            XMLStreamReader xml = secureFactory()
                    .createXMLStreamReader(source);
            try {
                while (xml.hasNext()) {
                    xml.next();
                }
            } finally {
                xml.close();
            }
        }
    } finally {
        value.free();
    }
}
```

This is a **snippet** with `ResultSet rs` and imports for `SQLXML`, `Reader`, and StAX; `secureFactory` is the helper from the sample program. `SQLXML` has a **read-once per instance** contract; after `getCharacterStream()`, do not call `getString()` on the same instance. Keep the `ResultSet`/transaction valid during parsing, and close the source and call `free()` before ending the transaction or returning the connection to the pool.

**Do not assume `SQLXML` + StAX definitely streams over the network.** The driver may have buffered the entire `SQLXML`; StAX only lets the application process events without requiring a DOM tree. Measure memory/network usage and JDBC driver behavior in a real environment.

## 10. `XMLInputFactory` vs. `XMLEventReader` vs. `XMLOutputFactory`

When learning StAX, it is easy to confuse three objects:

```java
XMLInputFactory inputFactory = XMLInputFactory.newDefaultFactory();
XMLEventReader events =
        inputFactory.createXMLEventReader(inputReader);
```

This is a **snippet**, requiring `import javax.xml.stream.XMLEventReader`. `XMLEventReader` exposes `nextEvent()` returning `XMLEvent` objects rather than sharing `XMLStreamReader`'s single-point cursor contract like `getLocalName()`.

Generating XML output:

```java
XMLOutputFactory outputFactory =
        XMLOutputFactory.newDefaultFactory();
XMLStreamWriter writer =
        outputFactory.createXMLStreamWriter(outputStream, "UTF-8");
```

This is also a **snippet**, requiring `XMLOutputFactory`, `XMLStreamWriter`, and `OutputStream outputStream`. `XMLStreamWriter` writes `writeStartDocument()`, `writeStartElement()`, `writeCharacters()`, `writeEndElement()`; do not use `XMLInputFactory` for writing.

### 10.1. When Is the Event Reader Needed?

- If you want to **filter/transform** events through a pipeline, `XMLEventReader` and `XMLEventWriter` can be convenient because each event is represented as an object.
- If you only need fast scanning and reading attributes/text, `XMLStreamReader` is usually more compact.
- Both are StAX; both require appropriate security settings.
- Do not store a list of all `XMLEvent` objects for huge documents if the goal is reducing memory.

## 11. Common Errors and Causes

| Issue | Common Cause | Resolution |
| --- | --- | --- |
| `XMLStreamException` when parsing | Malformed XML: missing closing tag, bad escaping, invalid namespace… | Check well-formedness, location, and validation. |
| `XMLStreamException` from external entity | Parser blocked external resource per policy. | Keep fail-closed behavior; do not enable DTD "to make it work." |
| `IllegalArgumentException` on `setProperty` | Provider does not support the property name or value. | Verify provider and fail if this is a required security setting. |
| `FactoryConfigurationError` when using `newFactory()` | JAXP provider lookup/configuration error. | Check service/provider deployment; use built-in when appropriate. |
| `getElementText()` throws | Not positioned at `START_ELEMENT` or element has child elements. | Call only on text-only elements; use an event loop for mixed/nested content. |
| `nextTag()` throws | Non-whitespace text appears between tags. | Use `next()` if mixed content must be handled. |
| `getAttributeValue` returns null | Attribute does not exist or wrong namespace URI. | Check required attributes/namespace and report a clear error. |
| Garbled Vietnamese/emoji | File decoded with wrong charset or XML declaration conflicts with bytes. | Use `Reader`/UTF-8 explicitly and test Unicode round-trip. |
| `Reader` remains open after `xml.close()` | `XMLStreamReader.close` does not close the input source. | Close the source separately with try-with-resources. |
| Very high heap growth | Calling `getElementText()` on a huge field or collecting all records in a `List`. | Process text events in chunks and bound fields/lists. |
| Missing prefixed XML elements | Code checks only `getLocalName()` without URI. | Match `namespaceURI + localName`; prefixes can change. |
| `NoSuchElementException` reported | Calling `next()` after `END_DOCUMENT` / no more events. | Check `hasNext()` and stop properly. |
| Slow parsing / high memory | Driver/network buffering, entity expansion, or overly deep XML. | Profile the full stack, harden, and add limits. |
| Comments/CDATA produce wrong output | Parser splits text across events; code reads only one event. | Handle `CHARACTERS`/`CDATA` per contract. |
| Code compiles but `java.xml` missing in custom runtime image | `jlink` image lacks the required module. | Include `java.xml` in the runtime image and test. |
| Non-JDK provider behaves differently | `newFactory()` selects a third-party provider. | Audit the provider and test properties and behavior. |

### 11.1. Malformed XML and Location Messages

An XML parser must read up to the point of failure before knowing the input is not well-formed; thus exceptions may occur when creating the reader or later during `next()`/`getElementText()`. `getLocation()` helps investigation, though it does not make diagnostics safe automatically if you log the entire document. Never place raw user XML into logs or HTTP responses when the document may contain sensitive data.

### 11.2. XML Encoding Is Not SQL Encoding

StAX can parse XML from a `Reader`, file, or HTTP. JDBC/`SQLXML` is just one possible source; database character encoding and HTTP/file byte encoding must be handled at the proper boundary. **No `XMLInputFactory` property can automatically repair data already mis-decoded before the parser sees it.**

## 12. Application Design: Streaming, Bounded Memory, and Thread Safety

**StAX cursor reduces the need to materialize a tree in the application**, yet does not guarantee O(1) memory for the whole pipeline. Points to consider:

1. **Byte source**: an HTTP client/driver may buffer before returning an `InputStream`.
2. **Parser buffers**: a long text event, namespace maps, or DTD processing can consume memory.
3. **Business state**: collecting all records into a `List` negates the streaming benefit.
4. **Downstream**: an unbounded queue or huge batch causes memory pressure.
5. **Concurrency**: many concurrent readers can raise CPU/heap even if each uses a small buffer.
6. **Factory/threading**: do not assume mutable `XMLInputFactory` is thread-safe; stateful parser cursors must not be shared across threads either.
7. **Resource lifetime**: with JDBC, an active `XMLStreamReader` can hold open a connection/transaction for a long time; with HTTP, it keeps the response body open.
8. **Timeouts/cancellation**: close the input source when a request/job is cancelled to release underlying network/file resources.

If XML is only a few KB and requires querying many fields out of order, DOM can sometimes be simpler. Choose StAX for sequential access, large documents, or memory savings — alongside separate business schema validation.

## 13. How to Test `XMLInputFactory`/`XMLStreamReader`

### 13.1. Unit Tests Without Network/Database

- Basic XML with root/children and attributes.
- XML containing Vietnamese characters, emoji, `&amp;`, `&lt;`, and non-BMP Unicode.
- XML with namespace prefixes and default namespaces, checking URI/local name.
- Text split into multiple events, CDATA, and whitespace.
- `getElementText()` on text-only elements and nested child cases (must throw).
- `nextTag()` with whitespace and with non-whitespace text.
- `InputStream` UTF-8 vs. `Reader` UTF-8 with identical content yielding identical semantic data.
- SQL NULL is outside the parser: if reading from a DB, handle null before creating `XMLStreamReader`.
- Malformed documents throw `XMLStreamException` without constructing incomplete domain objects.

### 13.2. Security Tests

- XML with `DOCTYPE`/internal and external DTD/entities, ensuring external resources **are not accessed**.
- XML with entities pointing to `file://`/`http://`; monitor requests and verify blocking in the test environment.
- Provider `setProperty` rejecting a security setting: the application must **fail closed**.
- Deeply nested/many-element/very long/many-attribute XML: apply explicit limits and stop cleanly.
- Documents with invalid business schema names/namespaces/attributes: reject in a controlled way.
- Never use real documents containing PII/credentials in test logs.
- If the app must **forbid any DOCTYPE**, test a DOCTYPE without entities and enforce rejection independently of `SUPPORT_DTD=false`.

### 13.3. Integration Tests

- Upgrading the JDK or swapping JAXP/StAX providers: re-test security configuration and event behavior.
- When using `SQLXML`, test against the real JDBC driver/DBMS and transaction/cursor lifecycle.
- When using HTTP, test timeouts, max response bytes, TLS, cancellation, and closing.
- When processing very large streams, measure peak heap, GC, throughput, latency, queue depth, and file descriptors.
- When schema validation is required, test via a separately hardened validator (StAX well-formedness does not mean XSD validity).
- When using transforms/XSLT, lock down external stylesheets/DTDs on `TransformerFactory` separately; StAX security settings do not carry over to transformers.

### 13.4. Checking Output and Meaningful Assertions

The demo in section 8 uses a `Summary` record with value-based `equals`, so `byteStreamSame=true` compares the extracted result fields, **not the raw bytes of the two sources**. If integrity for sensitive data or signed values is required, define the right comparison contract: byte equality, canonical XML, or semantic equality. Using `String.equals` between two XML serializations can fail even for equivalent structures due to whitespace, attribute order, or prefixes.

## 14. Frequently Asked Questions

**Q1. Are `XMLInputFactory` and `XMLStreamReader` different?**

Yes. `XMLInputFactory` is the factory that configures and creates parsers; `XMLStreamReader` is the cursor traversing events of a specific XML input.

**Q2. Does Java 17 require installing `javax.xml.stream` via Maven?**

No, in a standard JDK runtime the `java.xml` module provides it. Only add a dependency if the project intentionally uses a vetted third-party StAX provider. If using a custom `jlink` image, ensure the module is included.

**Q3. How do `newDefaultFactory()` and `newFactory()` differ?**

`newDefaultFactory()` selects the built-in JDK provider; `newFactory()` uses JAXP lookup and may pick another implementation via provider registration/configuration. Both require hardening.

**Q4. Can XML text already in a `String` be passed directly into `createXMLStreamReader`?**

There is no standard overload accepting a raw XML `String`. Use `new StringReader(xmlText)` or an `InputStream` of bytes with an explicit encoding.

**Q5. Why isn't `xml.close()` enough?**

Per Javadoc, `XMLStreamReader.close()` does not close the underlying input source. You must close the `Reader` or `InputStream` separately.

**Q6. Does `SUPPORT_DTD=false` guarantee the parser throws on every `DOCTYPE`?**

No. It disables DTD processing, but some providers may skip over a `DOCTYPE` without throwing. To forbid `DOCTYPE` completely, enforce a policy and test the provider.

**Q7. Does `IS_REPLACING_ENTITY_REFERENCES=false` prevent XXE on its own?**

No. You must disable `SUPPORT_DTD` and `IS_SUPPORTING_EXTERNAL_ENTITIES`, restrict `ACCESS_EXTERNAL_DTD`, add a denying resolver, and set appropriate limits.

**Q8. When should `getElementText()` be used?**

When `XMLStreamReader` is positioned at `START_ELEMENT` of a bounded text-only field. The method consumes content up to `END_ELEMENT`; do not use it with nested elements or huge fields.

**Q9. Can `nextTag()` replace the `next()` loop in mixed-content XML?**

No. It skips whitespace/comments/PIs expecting a tag; encountering non-whitespace text may throw `XMLStreamException`.

**Q10. How do you reliably identify element names when a document uses namespaces?**

Compare `getNamespaceURI()` and `getLocalName()`, without assuming fixed prefixes.

**Q11. Does reading with StAX guarantee O(1) memory?**

Not for the whole application. The parser can stream events, while the source, driver, business state, and sink can still buffer data; profile on real workloads.

**Q12. If code encounters `XMLStreamException`, should it retry the entire parser?**

Not automatically. If input is malformed or rejected by security policy, retrying identically is pointless. For transient I/O errors, reopen the source and evaluate idempotency/timeouts per workflow.

**Q13. Can `XMLInputFactory.IS_VALIDATING=true` replace XSD validation?**

Do not rely on it. Validation support in StAX is provider-dependent; satisfy schema requirements using a hardened `SchemaFactory`/`Validator` or an appropriate vendor solution.

**Q14. Why does the demo use `BigDecimal` instead of `double`?**

Because `amount` is a decimal value representing simulated currency, `BigDecimal` avoids binary floating-point rounding error when summing. Production code must also validate scale, precision, sign, currency, and input length.

## 15. Java 17+ Implementation Checklist

1. **Choose the right factory:** `newDefaultFactory()` for the built-in JDK provider, `newFactory()` when controlled implementation lookup is required.
2. **Configure before creating the parser:** namespaces, DTD disabled, external entities disabled, empty external DTD access, and a denying resolver.
3. **Fail closed** if a required security setting cannot be applied.
4. **Pick the right source:** `Reader` for already-decoded characters, `InputStream` for XML bytes, explicit encoding when mandated by contract.
5. **Never pass a raw XML `String` directly to the factory**; use `StringReader`.
6. **Never fetch XML from untrusted user-supplied URLs** just because a method accepts `systemId`.
7. **Traverse events in valid state:** `hasNext()`, `next()`, `getEventType()`, `START_ELEMENT`, `CHARACTERS`, `END_ELEMENT`.
8. **Read attributes and namespaces on the proper event**, distinguishing namespace URI from prefix.
9. **Use `getElementText()` only for small text-only fields** and remember the cursor moves to `END_ELEMENT` afterward.
10. **Handle multi-event/chunked text**; avoid buffering large documents into unbounded `String`s or `List`s.
11. **Close parser and input source separately**, in proper order and across all exception paths.
12. **Set size/depth/element-count/time limits**, along with backpressure and concurrency caps.
13. **Test XXE/SSRF/XML bombs** and explicit `DOCTYPE` rejection policies when required.
14. **Verify Unicode/encoding**, including Vietnamese, emoji, BOM, declarations, and XML escaping.
15. **Do not confuse StAX parsing with XSD validation** or with DOM/XSLT hardening.
16. **When reading from JDBC `SQLXML`**, keep cursor/transaction valid and free `SQLXML` within its lifecycle.
17. **Test against the actual JDK/implementation** before production, especially when changing providers.
18. **Prefer currently supported APIs** in `java.xml` on Java 17+; avoid obsolete/legacy guides.

## 16. Official Documentation Sources

- [Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): `newDefaultFactory()`, `newFactory()`, parser creation overloads, properties, and resolver.
- [Java SE 17 — XMLStreamReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): cursor events, `next`, `getElementText`, `nextTag`, `getTextCharacters`, `close`.
- [Java SE 17 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): event types.
- [Java SE 17 — XMLStreamException](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): parsing errors and location.
- [Java SE 17 — XMLResolver](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLResolver.html): external entity resolution control.
- [Java SE 17 — XMLEventReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): comparing event API with cursor.
- [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html): `ACCESS_EXTERNAL_DTD` and JAXP security constants.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): creating file `Reader`/`InputStream` with explicit encoding.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): configuring StAX against XXE/SSRF; warning that `SUPPORT_DTD=false` does not automatically throw on every `DOCTYPE`.
- [Java SE 25 — XMLInputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): verifying the API remains supported in modern JDKs.
