# StAXSource, StAXResult, and JAXP Integration

## 1. The Integration Problem Between Two XML Processing Worlds

StAX (*Streaming API for XML*) is a **pull-parsing** API: the Java program actively calls `next()` or `nextEvent()` to fetch each XML event. Meanwhile, other parts of JAXP (*Java API for XML Processing*) accept two common abstractions:

- `javax.xml.transform.Source`: an XML input source for transformation or validation.
- `javax.xml.transform.Result`: a destination receiving processed XML output.

When an application already reads XML with StAX, there is no need to convert the entire input into a `String` or build a DOM tree just to invoke JAXP. Java provides two adapters:

- **`StAXSource`** wraps an `XMLStreamReader` or `XMLEventReader` to supply a `Source` to `Transformer` and `Validator`.
- **`StAXResult`** wraps an `XMLStreamWriter` or `XMLEventWriter` to supply a `Result` to `Transformer` and compatible APIs.

Both classes reside in **`javax.xml.transform.stax`**, inside the **`java.xml` module**, since **Java 6 (Since: 1.6)** and **remain supported in Java SE 26**.

~~~text
XML input bytes/Reader
          |
          v
   XMLInputFactory
          |
          v
 XMLStreamReader / XMLEventReader
          |
          v
      StAXSource  ---------------------> Transformer or Validator
                                              |
                                              v
                                         StAXResult
                                              |
                                              v
                                   XMLStreamWriter / XMLEventWriter
                                              |
                                              v
                                         XML output
~~~

**Important distinction:** StAX adapters do not automatically guarantee constant-memory execution across the entire pipeline. A `Transformer` applying XSLT may build an internal tree, a `Validator` may retain schema state, and a `StringWriter` holds the entire XML output. Practical memory benefits depend on the **provider + stylesheet/schema + source/sink + application design**.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `StAXSource`, `StAXResult`, `StreamSource`, `StreamResult`, and `DOMSource`/`DOMResult`.
2. Use both constructors `StAXSource(XMLStreamReader)` and `StAXSource(XMLEventReader)`.
3. Use both constructors `StAXResult(XMLStreamWriter)` and `StAXResult(XMLEventWriter)`.
4. Respect the **`START_DOCUMENT` or `START_ELEMENT`** precondition of `StAXSource` and understand that a `Source` **can only be consumed once**.
5. Create an identity transformer and XSLT transformer, and check `StAXSource.FEATURE` and `StAXResult.FEATURE`.
6. Validate XSD using `Validator.validate(StAXSource)` or `Validator.validate(StAXSource, StAXResult)` without pairing incompatible `Source`/`Result` families.
7. Configure XXE/DTD/external-reference security on **`XMLInputFactory`, `TransformerFactory`, `SchemaFactory`, and `Validator`**.
8. Properly close StAX readers/writers **and** Java `InputStream`/`Reader`/`OutputStream`/`Writer`.
9. Run two standalone Java 17+ examples (transformation and schema validation), checking stdout, schema errors, and invalid API pairings.

## 2. Map of Current Applicable APIs

| API | Package | Role |
| --- | --- | --- |
| `XMLInputFactory` | `javax.xml.stream` | Creates StAX readers, configures parser |
| `XMLStreamReader` | `javax.xml.stream` | Cursor reader, inspects event at current position |
| `XMLEventReader` | `javax.xml.stream` | Iterator returning `XMLEvent` objects |
| `StAXSource` | `javax.xml.transform.stax` | Adapts a StAX reader into a JAXP `Source` |
| `TransformerFactory` | `javax.xml.transform` | Creates identity or XSLT transformers |
| `Transformer` | `javax.xml.transform` | `transform(Source, Result)` |
| `XMLOutputFactory` | `javax.xml.stream` | Creates StAX output writers |
| `XMLStreamWriter` | `javax.xml.stream` | Cursor-style writer |
| `XMLEventWriter` | `javax.xml.stream` | Writer accepting event objects |
| `StAXResult` | `javax.xml.transform.stax` | Adapts a StAX writer into a JAXP `Result` |
| `SchemaFactory` / `Schema` | `javax.xml.validation` | Compiles XSD schemas |
| `Validator` | `javax.xml.validation` | Validates XML documents against a schema |
| `XMLConstants` | `javax.xml` | Security and schema constants |
| `StreamSource`/`StreamResult` | `javax.xml.transform.stream` | `Source`/`Result` directly over streams |
| `DOMSource`/`DOMResult` | `javax.xml.transform.dom` | `Source`/`Result` backed by a DOM tree |

These are supported Java SE APIs. The `javax.xml.stream` package remains the standard name in modern JDKs—**do not** change it to `jakarta.xml.stream`.

### 2.1. StAX Adapters Are Not Always Necessary

If a `Transformer` simply needs to read directly from a file and write to another file, `new StreamSource(InputStream)` and `new StreamResult(OutputStream)` are usually enough and can still stream without calling `Files.readString`. `StAXSource` is particularly useful when you **already have a StAX reader** (or need to configure/control that parser) before handing data to JAXP.

If you need to modify/update many arbitrary nodes, DOM fits small/bounded documents even though it uses more heap. Do not force StAX into every scenario.

## 3. StAXSource: Adapting a Reader into a Source, Not Copying XML

Two constructors:

~~~java
StAXSource fromCursor = new StAXSource(xmlStreamReader);
StAXSource fromEvents = new StAXSource(xmlEventReader);
~~~

**Snippet**, not a runnable file; you need `import javax.xml.transform.stax.StAXSource`, and readers created from `XMLInputFactory`.

### 3.1. State Preconditions

Per the Oracle Javadoc, the reader must be:

- Non-`null`.
- Positioned at **`XMLStreamConstants.START_DOCUMENT` or `START_ELEMENT`**.

A reader at `CHARACTERS`, `END_ELEMENT`, or `END_DOCUMENT` may cause the constructor to throw `IllegalStateException`. A `null` reader throws `IllegalArgumentException`. A reader freshly created from a factory for an XML document normally starts at `START_DOCUMENT`, making it ready to wrap immediately. To transform a subtree, position the reader at the corresponding `START_ELEMENT` and mind namespace/context.

~~~java
// Anti-example: the reader may advance to an invalid event.
XMLStreamReader reader = factory.createXMLStreamReader(input);
reader.next();
reader.next();
StAXSource source = new StAXSource(reader); // May throw IllegalStateException.
~~~

This is an **intentionally erroneous snippet**. Where two `next()` calls land depends on the input; do not treat this snippet as a test with fixed stdout.

### 3.2. StAXSource Is Single-Use

The Javadoc notes that `StAXSource` **is consumed during processing and is not reusable**. Calling `Transformer.transform` or `Validator.validate` advances the underlying reader, typically to `END_DOCUMENT`.

~~~java
// Wrong: a consumed Source does not rewind automatically.
transformer.transform(source, firstResult);
transformer.transform(source, secondResult);
~~~

**Anti-example:** reopen the source and create a **new reader + `StAXSource`** for the second transformation. Do not expect an arbitrary `InputStream` to support `mark`/`reset`; attempting to re-run from a cursor at `END_DOCUMENT` is invalid.

For a **validate-then-transform** workflow, you may need two safe file-read passes or a specialized combined validation/transformation pipeline, rather than reusing the `StAXSource` already consumed by `Validator`.

### 3.3. Getters and System ID

`getXMLStreamReader()` or `getXMLEventReader()` retrieves the wrapped reader of the matching kind; the other accessor may return `null`. `getSystemId()` may derive from the reader's location, whereas `StAXSource.setSystemId(...)` **is not a valid way** to customize a system ID like an ordinary `StreamSource`.

If the XML contains relative references, base/system IDs can affect resolution. For untrusted input, controlling **external-access properties and resolvers** is the primary safeguard.

## 4. StAXResult: Routing JAXP Output to a StAX Writer

Two constructors:

~~~java
StAXResult cursorOutput = new StAXResult(xmlStreamWriter);
StAXResult eventOutput = new StAXResult(xmlEventWriter);
~~~

**Snippet:** `StAXResult` does not create a writer or manage files itself. The writer is created via `XMLOutputFactory`, typically attached to an application-owned `OutputStream` or `Writer`.

Example:

~~~text
Transformer / Validator
      |
      v
StAXResult
      |
      v
XMLStreamWriter / XMLEventWriter
      |
      v
BufferedWriter, OutputStream, network sink, ...
~~~

The caller itself must **`flush()`/`close()` the writer** and **close the destination stream** per lifecycle rules; never assume closing a StAX writer closes its underlying stream.

### 4.1. XMLStreamWriter and XMLEventWriter

- `XMLStreamWriter` works via calls like `writeStartElement`, `writeCharacters`, `writeEndElement`, and `writeEndDocument`.
- `XMLEventWriter` receives `XMLEvent` objects, convenient if the pipeline uses the event API.
- Both work inside `StAXResult`. There is no universal rule that every `XMLStreamWriter` is faster than every `XMLEventWriter`: benchmark on your actual provider and data.

### 4.2. When to Use StreamResult Instead of StAXResult

If you do not need a StAX writer, `new StreamResult(outputStream)` is simpler. If you need custom event-layer processing, writer control, or already have a writer in the application, `StAXResult` is the right adapter.

**Compatibility note:** `Validator.validate(StAXSource, StreamResult)` **is invalid** even though both implement `Source`/`Result`. Section 6 explains the support table.

## 5. Transformer Integration: Identity and XSLT

### 5.1. Identity Transform

`TransformerFactory.newTransformer()` (without a stylesheet) creates an identity transformer:

~~~java
Transformer transformer = transformerFactory.newTransformer();
transformer.transform(new StAXSource(reader), new StAXResult(writer));
~~~

**Snippet:** `transformerFactory` must already have security configured, and `reader` and `writer` must be open. The transformer reads through `StAXSource` and writes output into `StAXResult`.

An identity transform preserves **XML structure and content per parser semantics**, yet does not guarantee byte-for-byte identical XML output. The serializer may alter quotes, XML declarations, namespace prefixes, whitespace, or empty-element syntax. For XML digital signatures, use proper canonicalization rather than an identity transform.

### 5.2. XSLT Transform

When an XSLT stylesheet is used, call `TransformerFactory.newTransformer(Source stylesheet)`, for instance an internal stylesheet from `StreamSource`, then pass `StAXSource` and `StAXResult` to `transform`:

~~~java
Transformer xslt = transformerFactory.newTransformer(
        new StreamSource(new StringReader(stylesheetXml)));
xslt.transform(new StAXSource(reader), new StAXResult(writer));
~~~

**Snippet**; variables are caller-provided and resources must be managed. Use XSLT 1.0 in Java 17+ examples rather than assuming the JDK provider supports XSLT 2.0/3.0.

### 5.3. Checking Provider Features

The constants `StAXSource.FEATURE` and `StAXResult.FEATURE` work with:

~~~java
if (!transformerFactory.getFeature(StAXSource.FEATURE)
        || !transformerFactory.getFeature(StAXResult.FEATURE)) {
    throw new IllegalStateException("StAX adapters unsupported");
}
~~~

This is a snippet; XML transformation providers may be chosen via JAXP service discovery, dependencies, or system configuration. `getFeature(...)` returning `true` indicates **support for the input/output API types**, not a guarantee that a given XSLT will execute properly or meet memory SLAs.

### 5.4. XSLT Security: Beyond Secure Processing

XSLT can reference external stylesheets (`xsl:include`/`xsl:import`) or external documents (the `document()` function), or even vendor extensions. For untrusted XML/XSLT, configure:

- `transformerFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true)`.
- `setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "")` to block external DTDs.
- `setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "")` to block import/include/document access.
- `setURIResolver(...)` denying unexpected paths/URLs.
- Configure **`XMLInputFactory`** security before creating the StAX reader; do not wait until `Transformer` to block XXE.
- Cap total bytes, time, recursion/template complexity, and output; `FEATURE_SECURE_PROCESSING` does not guarantee heap or time bounds.
- If the provider rejects a required security property, **fail closed** rather than catching and ignoring it.

## 6. Validator Integration and Valid Source/Result Pairs

`javax.xml.validation.SchemaFactory` compiles a `Schema` from XSD, and `Schema.newValidator()` creates a `Validator`. `StAXSource` can serve as input:

~~~java
validator.validate(new StAXSource(reader)); // Validate only.
validator.validate(new StAXSource(reader), new StAXResult(writer));
~~~

These are **two alternatives**; never reuse the same reader after it has been consumed. The second form may contain XML **augmented** per schema/implementation and does not guarantee byte-for-byte preservation of serialized input.

### 6.1. Compatibility Matrix Defined by JAXP Validator

| Source | Compatible Result |
| --- | --- |
| `StreamSource` | `null` or `StreamResult` |
| `SAXSource` | `null` or `SAXResult` |
| `DOMSource` | `null` or `DOMResult` |
| **`StAXSource`** | **`null` or `StAXResult`** |

Key point: `Validator.validate(StAXSource, StreamResult)` must throw `IllegalArgumentException` rather than silently converting the output type. To convert from `StAXSource` to `StreamResult`, an **identity `Transformer`** is appropriate, not a `Validator` with a forbidden `Result` pair.

### 6.2. SchemaFactory Does Not Automatically Restrict All External References

Before compiling an XSD, configure:

~~~java
schemaFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
schemaFactory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
~~~

**Snippet:** `schemaFactory` is a `SchemaFactory`. Newly created `Validator` instances should also set appropriate external-access properties. If a schema requires vetted internal imports, use an `LSResourceResolver`/local catalog or strict allowlist, never `"all"` for external uploads.

### 6.3. Thread Safety

`Validator` is **not thread-safe or reentrant**; `SchemaFactory` is also not thread-safe. `Transformer`, readers, and writers carry mutable state and must not be shared concurrently without provider-specific guarantees. Typically create reader/writer/validator/transformer per request; compiled artifacts such as `Schema` or `Templates` may be managed/cached according to thread-safety and provider contracts.

### 6.4. Validation vs. Transformation

- Validation checks XML against an XSD (e.g., amounts must be positive).
- Transformation via XSLT can rename elements, drop/add fields, and reorder elements.
- XSD-valid input **does not guarantee** XSD-valid output after XSLT, and vice versa.
- If a workflow must **validate then transform**, open a fresh source on the second pass or use a tested combined pipeline; a consumed `StAXSource` does not rewind.

## 7. Layered Security and Resource Management

### 7.1. Securing StAX Input

A standard configuration for untrusted XML:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External entity denied");
});
~~~

**Snippet:** imports from `javax.xml.stream.*` and `javax.xml.XMLConstants`. These properties must be set **before creating readers**. `SUPPORT_DTD=false` and `IS_SUPPORTING_EXTERNAL_ENTITIES=false` disable DTD/entity processing per contract/provider; external access properties block protocols; the denying resolver adds another safeguard.

`setProperty` can throw `IllegalArgumentException` if a provider rejects a security property. When XXE protection is needed, **do not continue parsing if security configuration fails**.

### 7.2. Explicit DTD Rejection on the Cursor Path

The runnable example in Section 8 uses `StreamReaderDelegate`: on each `next()`, if the event is `DTD` or `ENTITY_REFERENCE`, it throws `XMLStreamException`. Use this alongside disabling external access to enforce a `DOCTYPE` denial policy rather than relying solely on the provider ignoring DTDs.

**Do not extrapolate to every provider:** the `XMLEventReader` XSLT demo blocks external entities/DTDs without installing an active event filter for every `DTD` event. When a "forbid every `DOCTYPE`" rule is needed on the event path, write an equivalent filter and test on the actual provider.

### 7.3. Resource Ownership

| Object | How to Close |
| --- | --- |
| Source `InputStream` or `Reader` | Caller uses try-with-resources |
| `XMLStreamReader` or `XMLEventReader` | Caller calls `close()` in `finally` |
| `StAXSource` | Adapter has no lifecycle closing the source for the caller |
| `Transformer`/`Validator` | Does not make `StAXSource` reusable |
| `XMLStreamWriter` or `XMLEventWriter` | Caller calls `flush()` then `close()` |
| `StAXResult` | Adapter does not close the writer |
| Destination `OutputStream` or `Writer` | Caller closes separately |

**Never assume** `XMLStreamReader.close()` closes the `InputStream` or `XMLStreamWriter.close()` closes the `OutputStream`. In the demo, sources and sinks use try-with-resources, while StAX readers/writers use `finally`. Production code should preserve primary and suppressed exceptions if both `transform` and cleanup throw.

### 7.4. Input/Output Limits

StAX/JAXP classes **do not enforce business quotas automatically**. XML uploads need max total bytes, max depth, attribute/event limits, entity-expansion limits, field lengths, CPU/time deadlines, concurrency caps, and bounded output. XSLT can generate output far larger than its input. When the destination is a file, use temp files, size checks, and safe atomic publishing so partial XML files are not left behind on exceptions.

## 8. Java 17+ Example: Identity + XSLT Using Both StAX Adapters

`StaxJaxpTransformDemo.java` is a standalone program:

- Identity: `XMLStreamReader → StAXSource → Transformer → StAXResult(XMLStreamWriter)`.
- XSLT 1.0: `XMLEventReader → StAXSource → Transformer → StAXResult(XMLEventWriter)`.
- Input parser and `TransformerFactory` enable security settings blocking DTDs/external references.
- `StAXSource.FEATURE`/`StAXResult.FEATURE` are verified.
- Output XML is re-parsed to compare meaningful data rather than hardcoding byte-for-byte serialization.
- The `DOCTYPE` test on the **identity cursor path** verifies an error without claiming identical behavior across every vendor/provider.

**Note:** `StringWriter`, `List<String>`, and `getElementText()` appear because the fixture has **two tiny records**. That **is not** a bounded-memory pattern for large files; Section 10 explains why.

### 8.1. File StaxJaxpTransformDemo.java

~~~java
import java.io.*;
import java.util.*;
import javax.xml.XMLConstants;
import javax.xml.stream.*;
import javax.xml.stream.util.StreamReaderDelegate;
import javax.xml.transform.*;
import javax.xml.transform.stax.*;
import javax.xml.transform.stream.*;

public final class StaxJaxpTransformDemo {
    private static final String INPUT =
            "<catalog><book code='A'><title>Xin &amp; chào</title></book>"
          + "<book code='B'><title>Java StAX</title></book></catalog>";

    private static final String XSLT = """
            <xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
                            version="1.0">
              <xsl:output method="xml" omit-xml-declaration="yes"/>
              <xsl:template match="/catalog">
                <summary>
                  <xsl:for-each select="book">
                    <item><xsl:value-of select="title"/></item>
                  </xsl:for-each>
                </summary>
              </xsl:template>
            </xsl:stylesheet>
            """;

    static XMLInputFactory secureInputFactory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entity forbidden");
        });
        return f;
    }

    static TransformerFactory secureTransformerFactory() throws Exception {
        TransformerFactory factory = TransformerFactory.newInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        factory.setURIResolver((href, base) -> {
            throw new TransformerException("External stylesheet/document forbidden");
        });
        if (!factory.getFeature(StAXSource.FEATURE)
                || !factory.getFeature(StAXResult.FEATURE)) {
            throw new IllegalStateException("This transformer lacks StAX bridges");
        }
        return factory;
    }

    static XMLStreamReader rejectingDtdReader(XMLInputFactory f, Reader source)
            throws XMLStreamException {
        XMLStreamReader delegate = f.createXMLStreamReader(source);
        return new StreamReaderDelegate(delegate) {
            @Override public int next() throws XMLStreamException {
                int kind = super.next();
                if (kind == XMLStreamConstants.DTD
                        || kind == XMLStreamConstants.ENTITY_REFERENCE) {
                    throw new XMLStreamException("DOCTYPE/entities not permitted");
                }
                return kind;
            }
        };
    }

    static String identity(String input) throws Exception {
        XMLInputFactory inFactory = secureInputFactory();
        TransformerFactory transforms = secureTransformerFactory();
        try (StringReader source = new StringReader(input);
             StringWriter sink = new StringWriter()) {
            XMLStreamReader reader = rejectingDtdReader(inFactory, source);
            XMLStreamWriter writer = XMLOutputFactory.newFactory()
                    .createXMLStreamWriter(sink);
            try {
                Transformer t = transforms.newTransformer();
                t.transform(new StAXSource(reader), new StAXResult(writer));
                writer.flush();
                return sink.toString();
            } finally {
                writer.close();
                reader.close();
            }
        }
    }

    static String xslt(String input) throws Exception {
        XMLInputFactory inFactory = secureInputFactory();
        TransformerFactory transforms = secureTransformerFactory();
        try (StringReader source = new StringReader(input);
             StringReader stylesheet = new StringReader(XSLT);
             StringWriter sink = new StringWriter()) {
            XMLEventReader reader = inFactory.createXMLEventReader(source);
            XMLEventWriter writer = XMLOutputFactory.newFactory()
                    .createXMLEventWriter(sink);
            try {
                Transformer t = transforms.newTransformer(
                        new StreamSource(stylesheet));
                t.transform(new StAXSource(reader), new StAXResult(writer));
                writer.flush();
                return sink.toString();
            } finally {
                writer.close();
                reader.close();
            }
        }
    }

    static List<String> titles(String xml, String tag) throws Exception {
        List<String> result = new ArrayList<>();
        try (StringReader source = new StringReader(xml)) {
            XMLStreamReader reader =
                    secureInputFactory().createXMLStreamReader(source);
            try {
                while (reader.hasNext()) {
                    if (reader.next() == XMLStreamConstants.START_ELEMENT
                            && reader.getLocalName().equals(tag)) {
                        result.add(reader.getElementText());
                    }
                }
            } finally {
                reader.close();
            }
        }
        return result;
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        String identity = identity(INPUT);
        List<String> original = titles(identity, "title");
        check(original.equals(List.of("Xin & chào", "Java StAX")),
                "identity output mismatch: " + identity);
        System.out.println("identity-titles=" + original.size());
        System.out.println("identity-first=" + original.get(0));

        String transformed = xslt(INPUT);
        List<String> values = titles(transformed, "item");
        check(values.equals(List.of("Xin & chào", "Java StAX")),
                "XSLT output mismatch: " + transformed);
        System.out.println("xslt-items=" + values.size());
        System.out.println("xslt-second=" + values.get(1));

        String hostile = "<!DOCTYPE catalog [<!ENTITY secret "
                + "SYSTEM 'file:///not-allowed-secret'>]>"
                + "<catalog><book><title>&secret;</title></book></catalog>";
        boolean blocked = false;
        try {
            identity(hostile);
        } catch (TransformerException | XMLStreamException expected) {
            blocked = true;
        }
        check(blocked, "DOCTYPE should be rejected");
        System.out.println("doctype-blocked=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 8.2. Run Command and Exact Stdout

~~~bash
javac -encoding UTF-8 --release 17 StaxJaxpTransformDemo.java
java StaxJaxpTransformDemo
~~~

Compiled and executed successfully on **OpenJDK 24, target Java 17**, stdout:

~~~text
identity-titles=2
identity-first=Xin & chào
xslt-items=2
xslt-second=Java StAX
doctype-blocked=true
tests=PASS
~~~

Explanation: identity preserves both `title`s; `&amp;` in XML is decoded back to `&` when checking text. XSLT 1.0 converts `catalog/book/title` into `summary/item`; the event writer produces output that the parser reads back cleanly. The fixture's DTD/XXE payload is rejected on the tested JDK provider. **Do not treat this result as proof that every XSLT provider streams in O(1) memory.**

### 8.3. Why Not Print Raw XML Output?

XML serialization can differ in XML declarations, attribute quotes, or prefixes while having identical meaning. The demo compares re-parsed data, avoiding promising **byte-for-byte** output that identity transformations do not guarantee.

## 9. Java 17+ Example: XSD Validation from StAXSource to StAXResult

`StaxJaxpValidationDemo.java` demonstrates **`Validator` accepting StAX input**, XSD validation, and compatible output pairs:

- Uses `SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI)`.
- Enables `FEATURE_SECURE_PROCESSING` and blocks `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA`.
- `Validator.validate(StAXSource, StAXResult)` for valid XML.
- `Validator.validate(StAXSource)` (`null` `Result`) rejects `amount=-3` because of `xs:positiveInteger`.
- `Validator.validate(StAXSource, StreamResult)` is rejected due to an incompatible `Source`/`Result` pair.

### 9.1. File StaxJaxpValidationDemo.java

~~~java
import java.io.*;
import javax.xml.XMLConstants;
import javax.xml.stream.*;
import javax.xml.transform.*;
import javax.xml.transform.stax.*;
import javax.xml.transform.stream.*;
import javax.xml.validation.*;
import org.xml.sax.SAXException;

public final class StaxJaxpValidationDemo {
    private static final String XSD = """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
              <xs:element name="orders">
                <xs:complexType><xs:sequence>
                  <xs:element name="order" minOccurs="1" maxOccurs="unbounded">
                    <xs:complexType><xs:sequence>
                      <xs:element name="amount" type="xs:positiveInteger"/>
                    </xs:sequence>
                      <xs:attribute name="id" type="xs:string" use="required"/>
                    </xs:complexType>
                  </xs:element>
                </xs:sequence></xs:complexType>
              </xs:element>
            </xs:schema>
            """;
    private static final String VALID =
            "<orders><order id='A'><amount>12</amount></order>"
          + "<order id='B'><amount>7</amount></order></orders>";
    private static final String INVALID =
            "<orders><order id='A'><amount>-3</amount></order></orders>";

    static XMLInputFactory secureInputFactory() {
        XMLInputFactory f = XMLInputFactory.newFactory();
        f.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        f.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        f.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setXMLResolver((publicId, systemId, base, ns) -> {
            throw new XMLStreamException("External resource denied");
        });
        return f;
    }

    static Schema safeSchema() throws Exception {
        SchemaFactory factory =
                SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        try (StringReader schemaText = new StringReader(XSD)) {
            return factory.newSchema(new StreamSource(schemaText));
        }
    }

    static Validator newSafeValidator(Schema schema) throws Exception {
        Validator validator = schema.newValidator();
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        validator.setProperty(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return validator;
    }

    static String validateToStax(Schema schema, String xml) throws Exception {
        try (StringReader source = new StringReader(xml);
             StringWriter destination = new StringWriter()) {
            XMLStreamReader reader =
                    secureInputFactory().createXMLStreamReader(source);
            XMLStreamWriter writer = XMLOutputFactory.newFactory()
                    .createXMLStreamWriter(destination);
            try {
                newSafeValidator(schema).validate(
                        new StAXSource(reader), new StAXResult(writer));
                writer.flush();
                return destination.toString();
            } finally {
                writer.close();
                reader.close();
            }
        }
    }

    static boolean rejectsBadAmount(Schema schema) throws Exception {
        try (StringReader source = new StringReader(INVALID)) {
            XMLStreamReader reader =
                    secureInputFactory().createXMLStreamReader(source);
            try {
                newSafeValidator(schema).validate(new StAXSource(reader));
                return false;
            } catch (SAXException expected) {
                return true;
            } finally {
                reader.close();
            }
        }
    }

    static boolean rejectsMismatchedResult(Schema schema) throws Exception {
        try (StringReader source = new StringReader(VALID);
             StringWriter sink = new StringWriter()) {
            XMLStreamReader reader =
                    secureInputFactory().createXMLStreamReader(source);
            try {
                newSafeValidator(schema).validate(
                        new StAXSource(reader), new StreamResult(sink));
                return false;
            } catch (IllegalArgumentException expected) {
                return true;
            } finally {
                reader.close();
            }
        }
    }

    static int countOrders(String xml) throws Exception {
        int count = 0;
        try (StringReader source = new StringReader(xml)) {
            XMLStreamReader reader =
                    secureInputFactory().createXMLStreamReader(source);
            try {
                while (reader.hasNext()) {
                    if (reader.next() == XMLStreamConstants.START_ELEMENT
                            && reader.getLocalName().equals("order")) count++;
                }
            } finally {
                reader.close();
            }
        }
        return count;
    }

    public static void main(String[] args) throws Exception {
        Schema schema = safeSchema();
        String output = validateToStax(schema, VALID);
        int orders = countOrders(output);
        if (orders != 2) throw new AssertionError("validated output invalid: " + output);
        System.out.println("validated-orders=" + orders);
        if (!rejectsBadAmount(schema)) {
            throw new AssertionError("Schema must reject negative amount");
        }
        System.out.println("invalid-amount-rejected=true");
        if (!rejectsMismatchedResult(schema)) {
            throw new AssertionError("StAXSource to StreamResult must be rejected");
        }
        System.out.println("cross-result-rejected=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Run Command and Exact Stdout

~~~bash
javac -encoding UTF-8 --release 17 StaxJaxpValidationDemo.java
java StaxJaxpValidationDemo
~~~

Compiled and run on OpenJDK 24 with Java 17 target, stdout:

~~~text
validated-orders=2
invalid-amount-rejected=true
cross-result-rejected=true
tests=PASS
~~~

Meaning:
- `validated-orders=2`: the two-`order` XML input is XSD-valid and the validated output via `StAXResult` parses back cleanly.
- `invalid-amount-rejected=true`: `xs:positiveInteger` rejects negative values.
- `cross-result-rejected=true`: `StAXSource + StreamResult` is rejected by JAXP `Validator` per contract.
- `tests=PASS`: assertions passed on the tested JDK provider; this does not prove other providers or every schema yield identical performance.

**Note:** applications should validate output after XSLT if contracts require output to conform to an XSD as well. Valid input does not guarantee a stylesheet will not reshape it into schema-invalid output.

## 10. Memory Limits and Lifecycle: What Adapters Do Not Solve for You

### 10.1. XSLT Can Materialize a Tree

Even when the input is `StAXSource` and the output is `StAXResult`, a transformer needing XPath across multiple nodes, sorting/grouping, ancestor/descendant navigation, or cross-document references may build internal trees/buffers. **`StAXSource` does not promise O(1) heap for XSLT.**

For strict streaming requirements, consider processing records directly with **`XMLStreamReader` → `XMLStreamWriter`** or an XSLT provider with a verified streaming contract. Compare peak heap, GC allocations, CPU, and throughput on the same real XML and stylesheet.

### 10.2. Output Must Also Be Bounded

`StringWriter` and `ByteArrayOutputStream` retain **all output** in RAM; `DOMResult` retains a DOM tree. The demo uses `StringWriter` because the XML is small and needs assertions. For large data, write to a **bounded** file/`OutputStream`/queue with backpressure. Even streaming output does not eliminate internal buffering inside the transformer.

### 10.3. StreamSource Input Does Not Necessarily Read Everything Upfront

A `StreamSource(InputStream)` can be read sequentially by JAXP providers, though internal algorithm memory is not guaranteed. If you **do not need** an application-managed StAX reader, `StreamSource`/`StreamResult` can be simple enough. Never call `Files.readString` to build a massive `String` and then conclude "JAXP cannot stream."

### 10.4. Closing Properly

- The caller owns `InputStream`/`Reader` and must close them separately.
- `XMLStreamReader.close()`/`XMLEventReader.close()` are not required to close the supplied source.
- `XMLStreamWriter.close()`/`XMLEventWriter.close()` are not required to close the underlying `Writer`/`OutputStream`.
- `StAXSource`/`StAXResult` do not provide a try-with-resources ownership wrapper.
- Use `finally` for StAX readers/writers and try-with-resources for sources/sinks.
- If both transform/validate and cleanup throw, preserve primary and suppressed errors.
- A writer may need `flush()` before reading output or closing the sink.

### 10.5. XML File Output Can Be Partially Written

If `Transformer` fails mid-write to a file, the destination file may hold half-written XML. For important data, write to a temp file, verify completeness/XSD/size/checksum, and publish atomically if supported by the filesystem. Check path traversal, write permissions, symlinks, disk quotas, and cancellation.

## 11. Common Integration Errors

| Error | Cause | How to Handle |
| --- | --- | --- |
| `StAXSource` throws `IllegalStateException` | Reader at wrong event | Position at `START_DOCUMENT`/`START_ELEMENT` |
| `StAXSource` transformed twice | Reader already consumed | Create a new reader/source |
| `Validator` receives `StAXSource+StreamResult` | Incompatible `Result` pairing | Use `StAXResult` or an identity `Transformer` |
| Forgot to configure `XMLInputFactory` | XXE/DTD still active | Disable DTD/external access, deny resolver |
| Configured `Transformer` but not XSD | Schema imports may load URLs | Set `ACCESS_EXTERNAL_SCHEMA` on `SchemaFactory`/`Validator` |
| Enabled only `FEATURE_SECURE_PROCESSING` | Does not restrict all refs/quotas | Set explicit `ACCESS_EXTERNAL_*` and bounds |
| Caught and ignored unsupported security property | Provider parses unsafely | Fail closed or swap provider |
| XSLT calls `document()` on a URL | SSRF/file access risk | `ACCESS_EXTERNAL_STYLESHEET=""`, deny resolver |
| XML with DTD processed by event parser | Missing event-specific rejection | Filter/reject DTD, test provider |
| Closed StAX reader without closing `InputStream` | Leaks file/socket resources | Source try-with-resources |
| Closed StAX writer without closing `OutputStream` | Leaks/partial output | Sink try-with-resources, flush |
| Identity output differs in quotes/whitespace | Serialization not byte-identical | Compare XML semantics; canonicalize properly if needed |
| XSLT consumes high heap despite `StAXSource` | Transformer materializes tree | Benchmark; use direct StAX when appropriate |
| Output uses oversized `StringWriter` | Holds entire output in RAM | Stream to bounded sink |
| Validated input then reused `Source` to transform | `StAXSource` is single-use | Reopen input/create new reader |
| Shared one `Validator` across threads | `Validator` is not thread-safe | Create per request or pool properly |
| XML passes XSD but violates business rules | XSD does not cover domain logic | Additional business validation |
| Parser/provider changes after deploy | Different features/behavior | Integration tests per provider/version |

## 12. Practical Testing and QA Scenarios

| Test | Expected Result |
| --- | --- |
| `StAXSource` cursor `START_DOCUMENT` | `Transformer` processes properly |
| `StAXSource` event reader `START_DOCUMENT` | XSLT processes properly |
| `StAXSource` cursor `START_ELEMENT` subtree | Valid name/namespace/context |
| Reader at `CHARACTERS` or `END_DOCUMENT` | Precondition rejected |
| Consumed `StAXSource` reused | Fails; fresh reader required |
| `StAXResult` `XMLStreamWriter` | Re-parses as valid XML |
| `StAXResult` `XMLEventWriter` | Re-parses as valid XML |
| Identity transform | Preserves meaningful data |
| XSLT transform | Output structure matches |
| `getFeature` `SOURCE`/`RESULT` | Provider reports support |
| XSLT `import`/`include`/`document()` | External access blocked |
| XML `DOCTYPE`/entities | No unauthorized file/network reads |
| XSD `import`/`include` | `ACCESS_EXTERNAL_SCHEMA` enforced |
| `Validator` `StAXSource` + `null` | Valid/invalid detected |
| `Validator` `StAXSource` + `StAXResult` | Validated output correct |
| `Validator` `StAXSource` + `StreamResult` | `IllegalArgumentException` |
| Malformed XML | Exception with useful diagnostics |
| Unicode/emoji/namespaces | No character corruption or prefix confusion |
| Many elements / long text | Heap/GC/timeouts within budget |
| Sink failure mid-transform | No partial publish, resources closed |
| Provider version change | Compatibility/security not extrapolated from JDK demo |
| Concurrent requests | No shared mutable readers/validators |

### 12.1. Fair Performance Comparison

Use the same JDK/provider, XML/XSD/XSLT/output semantics, and measure warmup, peak heap, allocations, GC pauses, time/record, and native/temp disk. Large XSLT sorting/grouping may not achieve bounded memory even with StAX adapters; benchmark the pipeline itself rather than just counting `reader.next()` calls.

### 12.2. There Is No "XML Streaming = Always Safe"

StAX only provides a way to pull data. XXE, entity expansion, overly deep XML, unbounded input, output amplification, XSLT recursion, and path access still need controls. Enforce security policies at **every layer** and **fail closed** if a provider does not support a required property.

## 13. Self-Assessment Questions

**1.** What does `StAXSource` wrap?

**Answer:** An `XMLStreamReader` or `XMLEventReader` as a JAXP `Source`.

**2.** What does `StAXResult` wrap?

**Answer:** An `XMLStreamWriter` or `XMLEventWriter` as a JAXP `Result`.

**3.** Where do these adapters live, and are they obsolete?

**Answer:** `javax.xml.transform.stax`, module `java.xml`, since Java 6 and still supported in Java SE 26.

**4.** Which event must the reader be at when creating `StAXSource`?

**Answer:** `START_DOCUMENT` or `START_ELEMENT`, with a non-null reader.

**5.** Can the same `StAXSource` be used to validate and then transform?

**Answer:** No. The source is consumed; a new reader/source or a different pipeline is needed.

**6.** Does an identity `Transformer` guarantee identical bytes to the input XML?

**Answer:** No. The XML serializer may vary XML declarations, whitespace, quotes, or prefixes even with valid structure.

**7.** Does `Validator` accept `StAXSource` paired with `StreamResult`?

**Answer:** No. Use `null`/`StAXResult`, or use an identity `Transformer` to convert types.

**8.** Can `StAXResult` write to a file?

**Answer:** Yes, if the underlying `XMLStreamWriter`/`XMLEventWriter` was created over a file/stream sink, though the adapter does not manage files itself.

**9.** Does `StAXSource` guarantee O(1) memory for XSLT?

**Answer:** No. The `Transformer` may maintain internal trees/buffers; benchmarking is required.

**10.** Why set `ACCESS_EXTERNAL_STYLESHEET` with XSLT?

**Answer:** To block stylesheet imports/includes and external `document()` access, preventing file/network exposure.

**11.** Why set `ACCESS_EXTERNAL_SCHEMA` with XSD?

**Answer:** To block external schema references; do not confuse it with the stylesheet property.

**12.** Why is closing the StAX reader alone insufficient?

**Answer:** The caller must still close the source `InputStream`/`Reader`.

**13.** Why does the demo use `StringWriter`, while production should be careful?

**Answer:** `StringWriter` keeps the entire XML output on the heap; it is only suitable for small, bounded outputs.

**14.** Is `Validator` thread-safe?

**Answer:** No. Create a dedicated validator per request/operation.

### Practical Exercises

1. Run `StaxJaxpTransformDemo`, add a title with Vietnamese/emoji, and verify re-parsed data.
2. Replace the identity `XMLStreamReader` with `XMLEventReader` and compare constructors.
3. Write identity `Transformer` output through `StreamResult` instead of `StAXResult`, confirming both work with the `Transformer` provider.
4. Advance the reader to `CHARACTERS` before creating `StAXSource` and observe the exception.
5. Try using one `StAXSource` twice, then fix it by opening a fresh source.
6. Modify the XSLT 1.0 to filter books by attribute and verify the output.
7. Write a test where XSLT uses `document()` and ensure it is denied.
8. Run `StaxJaxpValidationDemo`, set amount to `-3` to confirm `SAXException`.
9. Test the `StAXSource`/`StreamResult` pair in `Validator` and observe `IllegalArgumentException`.
10. Add an XSD import from a URL in a test environment and confirm external access is blocked.
11. Design code reading XML from a large file and writing XML to a temp file without `StringWriter`.
12. Benchmark `StAXSource` + XSLT against a direct StAX reader→writer on large data.
13. Verify behavior and security when switching to another JAXP provider/version.
14. Write a validate → transform → validate-output workflow, each pass with its own reader.
15. Use checksums + atomic publishing to avoid half-written XML files when the output sink fails.

## 14. Official Documentation and References

- [Oracle Java SE 26 — StAXSource](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/stax/StAXSource.html): single-use, constructor preconditions, `FEATURE`.
- [Oracle Java SE 26 — StAXResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/stax/StAXResult.html): `XMLStreamWriter`/`XMLEventWriter` adapter.
- [Oracle Java SE 26 — package javax.xml.transform.stax](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/stax/package-summary.html): `Source`/`Result` mapping.
- [Oracle Java SE 26 — TransformerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/TransformerFactory.html): identity/XSLT, features, external access.
- [Oracle Java SE 26 — Transformer](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/Transformer.html): `transform(Source, Result)`.
- [Oracle Java SE 26 — Source](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/Source.html): input abstraction.
- [Oracle Java SE 26 — Result](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/transform/Result.html): output abstraction.
- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX parser security properties.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): cursor and `close`.
- [Oracle Java SE 26 — XMLEventReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): event reader.
- [Oracle Java SE 26 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): creating XML writers.
- [Oracle Java SE 26 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): writer contract.
- [Oracle Java SE 26 — XMLEventWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLEventWriter.html): event writer.
- [Oracle Java SE 26 — Validator](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/Validator.html): valid `Source`/`Result` pairings.
- [Oracle Java SE 26 — SchemaFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/validation/SchemaFactory.html): XSD compilation.
- [Oracle Java SE 26 — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): `FEATURE_SECURE_PROCESSING`, `ACCESS_EXTERNAL_*`.
- [Oracle Java SE 26 — java.xml module](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/module-summary.html): current APIs.
- [Oracle Java SE 17 — StAXSource](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/transform/stax/StAXSource.html): reference for `javac --release 17`.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): preventing XML XXE/SSRF.

**Key takeaway:** `StAXSource` adapts a **StAX reader** into a JAXP `Source`, and `StAXResult` adapts a JAXP `Result` into a **StAX writer**. These Java 6 APIs remain applicable, integrating identity/XSLT transformation and XSD validation without forcing applications to build a DOM. However, `StAXSource` is **consumed after one use**, `Validator` permits only `StAXSource+StAXResult` or a `null` `Result`, and **adapters do not guarantee O(1) memory for XSLT**. Always configure DTD/external access at every layer, bound input/output, and close both readers/writers and sources/sinks.
