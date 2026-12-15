# Processing Large XML Files Record by Record with StAX (Java 17+)

## 1. The Problem: An XML File Containing Tens of Thousands or Millions of Records

A system receives XML containing lists of orders, transactions, event logs, ERP exports, or inter-service exchange data. The file can be far larger than the memory budgeted for a single request. Each record is independent from a **parsing** standpoint; there is no need to build a full DOM `Document` or a massive `List<Order>`.

Example structure:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<o:orders xmlns:o="urn:demo:orders">
  <o:order id="o00001">
    <o:customer>Tiếng Việt 😀</o:customer>
    <o:amount currency="USD">125.50</o:amount>
  </o:order>
  <o:order id="o00002">
    <o:customer>Customer 2</o:customer>
    <o:amount currency="USD">78.00</o:amount>
  </o:order>
</o:orders>
~~~

**Goal:** read each `<o:order>` one by one, validate required fields, construct a Java `record`, hand it immediately to a consumer, and then **discard the processed object**. For large files, avoid accumulating all orders; retain only the current record, a few counters/limits, and the XML parser's buffers.

Java 17+ includes **StAX — Streaming API for XML** in the `java.xml` module, package `javax.xml.stream`. The application drives the reader via `XMLStreamReader.next()` and handles `START_ELEMENT`, `CHARACTERS`, and `END_ELEMENT`. This API remains present in Java SE 25 documentation; there is no need to add old "standalone StAX" JARs or switch packages to `jakarta.xml.stream`.

This article covers **Advanced StAX: record-by-record processing of large files**, not merely printing tag names. The focus is on **record boundaries, structural integrity, resources, security, performance, input limits, and atomicity of downstream operations**.

## 2. "Streaming" Has Three Layers, Not a Magical O(1) Guarantee

~~~text
File / InputStream (bytes)
       │    byte limit + timeout
       ▼
XMLInputFactory + XMLStreamReader (events)
       │    depth + events + characters limits
       ▼
Record parser (only one <order> at a time)
       │    validate fields + build Order
       ▼
OrderSink.accept(Order)
       │
       ├── Stats / O(1) aggregation
       ├── bounded batch (e.g., max 500 records)
       ├── JDBC batch / staging table
       └── bounded queue / downstream API
       │
       ▼
END_DOCUMENT → verify complete file, clean up resources
~~~

There are three kinds of memory:

1. **Input/parser buffers:** StAX uses internal buffers and may read ahead from `InputStream`. In practice, it is not guaranteed to read strictly 1 byte per event.
2. **Record state:** the application holds only `id`, `customer`, `amount`, `currency`, and a `StringBuilder` for the current field. With a max field length, application memory used to parse one record is bounded.
3. **Downstream state:** if `sink.accept()` appends every record to an `ArrayList`, you still hold all the data. For true streaming, the sink must process/flush in bounded batches or maintain small aggregate statistics.

Consequently, **application-layer memory complexity** can approach **O(XML depth + max field size + batch size)**, **not** O(entire file size). This is a conditional analysis; real code also involves parser buffers, caches, JIT/GC, and I/O resources.

### StAX vs. DOM and SAX

| Approach | Model | Suitable for Large Files? | Key Caveats |
| --- | --- | --- | --- |
| DOM | Loads full `Document` tree | Only if file fits in memory and XPath/random access is needed | Memory can exceed file size |
| SAX | Pushes callbacks | Yes, if the handler does not accumulate | Business logic scattered across callback state |
| **StAX** | **Pull:** application calls `next()` | **Yes**, convenient for record-by-record | Must maintain state/depth; do not skip nested XML |
| Unbounded `getElementText()` | Pull, yet builds a large `String` | **Unsafe** if a field can be huge | Limit text length or read per `CHARACTERS` |
| Per-record parsing yet storing a `List` of all records | Streamed parse, accumulating consumer | Fails bounded-memory goal | Switch to bounded batch or small-state sink |

Not every XML file is a flat list of simple records; if XML contains mixed content, entities, nested records, or complex namespaces, design the parser to match the actual schema rather than matching every tag with local name `order`.

## 3. Record Boundaries and State Machine

Choose a concrete domain structure:

~~~text
Depth 1: <orders xmlns="urn:demo:orders">
Depth 2:   <order id="o00001">
Depth 3:     <customer>...</customer>
Depth 3:     <amount currency="USD">125.50</amount>
Depth 2:   </order>
Depth 1: </orders>
~~~

Upon encountering `START_ELEMENT` at **depth 2**, the parser begins a new record, allowing only `order`. At **depth 3** `START_ELEMENT`, the parser creates a bounded `StringBuilder` for `customer` or `amount`. At depth 3 `END_ELEMENT`, the parser assigns the value into record state. At **depth 2** `END_ELEMENT`, the parser verifies all required fields are present, invokes `sink.accept(new Order(...))`, and **does not append the record to an unbounded `List`**.

**Read expanded XML names properly:** `XMLStreamReader.getLocalName()` must be paired with `getNamespaceURI()`. Two tags with the same local name in different namespaces can mean completely different things; prefixes like `o`/`x` are merely aliases for a URI. In this example, every element must belong to `urn:demo:orders`, while `id` and `currency` are unprefixed attributes and therefore have no namespace.

### Why Not Use `getElementText()` for Every Field?

`XMLStreamReader.getElementText()` is very convenient for **text-only elements**, but it **materializes the entire content into a `String`** and advances to `END_ELEMENT`. With untrusted input, a single field tens of MB long creates heap pressure before you can enforce a limit.

The demo code handles `CHARACTERS`, `CDATA`, `SPACE`, and:

~~~java
if (content.length() + reader.getTextLength() > MAX_FIELD_CHARS) {
    throw new XMLStreamException("Field too long");
}
content.append(reader.getTextCharacters(),
        reader.getTextStart(), reader.getTextLength());
~~~

This is an **illustrative snippet inside the event loop**; `content`, `reader`, and `MAX_FIELD_CHARS` are in scope, and `javax.xml.stream.XMLStreamException` is imported. By checking **before appending**, a field's buffer cannot grow past the application's threshold. The parser itself may already have read a chunk into its internal memory, so this is not an absolute guarantee of total JVM memory; combine it with a byte quota at the source.

Text can split across multiple events. **Never** assume a field always arrives as a single `CHARACTERS` event, and never parse an amount after the first event when further text events may follow. The demo finalizes a field only when encountering its matching **`END_ELEMENT`**.

### Depth Tracking by START/END_ELEMENT Count

~~~text
START_ELEMENT root      → depth = 1
START_ELEMENT order     → depth = 2
START_ELEMENT customer  → depth = 3
CHARACTERS              → depth unchanged
END_ELEMENT customer    → process value; depth = 2
END_ELEMENT order       → emit record; depth = 1
END_ELEMENT root        → rootClosed = true; depth = 0
END_DOCUMENT            → confirm end of file
~~~

An error-prone pattern is calling `nextTag()` or `getElementText()` inside the loop while still incrementing/decrementing `depth` as if consumed events were also delivered to the outer loop. When managing your own state machine, **process each `START`/`END` event exactly once**.

## 4. Data Sources: Byte Streams, Charsets, Quotas, and File Lifecycle

### Reading via InputStream to Honor XML Encoding

~~~java
try (InputStream input = Files.newInputStream(file)) {
    XMLStreamReader xml = secureFactory().createXMLStreamReader(input);
    try {
        while (xml.hasNext()) {
            int event = xml.next();
            // Parse...
        }
    } finally {
        xml.close();
    }
}
~~~

This is an **illustrative method snippet** assuming `Path file` and `secureFactory()`, requiring imports/checked exceptions. `XMLStreamReader.close()` **has no contract to close the underlying `InputStream`**; the application closes `input` via try-with-resources. From file bytes, the parser handles XML declarations/BOMs and encoding per the XML specification. If the application constructs a `Reader`, byte-to-character decoding has already happened beforehand, so the right charset must be chosen.

### Quotas Must Not Rely Only on `Files.size()` Before Opening

Enforce limits directly on the data stream. A file can change while being read; network/ZIP/GZIP streams can supply more data than initial metadata indicates. Use a **counting/bounded input stream**:

~~~java
static final class LimitedInputStream extends FilterInputStream {
    private final long limit;
    private long used;

    LimitedInputStream(InputStream source, long limit) {
        super(source);
        this.limit = limit;
    }

    private void count(long n) throws IOException {
        if (n > 0 && n > limit - used) {
            throw new IOException("XML byte limit exceeded");
        }
        used += n;
    }

    @Override public int read() throws IOException {
        int value = in.read();
        if (value >= 0) count(1);
        return value;
    }

    @Override public int read(byte[] bytes, int offset, int length)
            throws IOException {
        int n = in.read(bytes, offset, length);
        if (n > 0) count(n);
        return n;
    }
}
~~~

This is a **Java nested class** requiring imports `FilterInputStream`, `InputStream`, and `IOException`. If the parser reads past the quota, the wrapper throws an error and the caller must **abort parsing**. Note that this wrapper **counts after the delegate reads**: it prevents the application from processing over-quota data, though a single `read(byte[])` may have consumed bytes past the limit from the source. If business rules forbid **consuming past a physical boundary** (e.g., a stream framing multiple messages), cap the `read` length passed to the delegate or use a **framed/bounded stream** that limits before reading; do not use this wrapper as a message framer.

Beyond bytes, quotas should cover **XML event count**, **record count**, XML depth, attribute count, and characters per field. These limits guard against files small in bytes yet structurally complex, or data from decompressed sources.

### When the Source Is GZIP/ZIP

When parsing XML from `GZIPInputStream`, enforce limits on **both compressed bytes and decompressed bytes**. A limit on the compressed file does not stop a zip bomb: a tiny archive can decompress into a massive XML stream. With layered I/O streams, manage close ownership and stream-creation failures:

~~~java
try (InputStream raw = Files.newInputStream(file);
     InputStream gzip = new java.util.zip.GZIPInputStream(raw);
     InputStream limited = new LimitedInputStream(gzip, MAX_BYTES)) {
    XMLStreamReader xml = secureFactory().createXMLStreamReader(limited);
    try {
        // Parse one record at a time.
    } finally {
        xml.close();
    }
}
~~~

This is an in-method snippet requiring `file`, `MAX_BYTES`, `LimitedInputStream`, and the factory. If the source is uncompressed, **do not** wrap it in `GZIPInputStream`. Declaring `raw` first ensures Java still closes `raw` if the GZIP constructor fails; double-closing standard Java delegates is normally safe, though custom resources may require specific policies.

## 5. Blocking Untrusted XML Before Parsing

Large files can carry **DTDs**, external entities (XXE/SSRF), entity expansion, or deeply nested content. Choosing StAX does not make the parser automatically secure. Configure `XMLInputFactory` **before creating a reader**:

~~~java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External entity blocked");
});
~~~

This is an illustrative snippet with imports from `javax.xml.stream` and `javax.xml.XMLConstants`. `newDefaultFactory()` selects the JDK's built-in default implementation when avoiding provider lookup. If a project uses a non-JDK StAX provider or `newFactory()`, verify every security setting on the production version.

**Points to understand accurately:**

- `SUPPORT_DTD=false` instructs the provider not to process DTDs; if the application forbids DTDs altogether, also **reject `DTD` events** if the provider still emits them.
- `IS_SUPPORTING_EXTERNAL_ENTITIES=false` disables external entity resolution.
- `ACCESS_EXTERNAL_DTD=""` disables external DTD/entity protocols per the JAXP external-access policy.
- `XMLResolver` can return content from another source. In the demo, the resolver throws to deny any external request; **never** use a resolver that loads HTTP/file URLs from unvalidated input.
- `XMLConstants.FEATURE_SECURE_PROCESSING` applies to other JAXP factories, yet **has no equivalent mandatory FSP mechanism for StAX**; per the JAXP Security Guide, use StAX properties and external-access restrictions.
- Never catch `IllegalArgumentException` from an unsupported `setProperty` and ignore it; for untrusted XML, **fail closed** or change provider/configuration.
- Resource limits must also be enforced at the application layer. In runnable code, limits on max bytes, events, depth, records, and text fields reduce risk even when DTDs are disabled.

If parsing is bounded yet an error hits at record 100,001, 100,000 records may already have been delivered to the consumer; that is a downstream **atomicity** concern, not a StAX bug.

## 6. Runnable Program: Generating 10,000-Order XML and Reading Record by Record

The Java 17+ code below uses **only the standard JDK**, requiring no external libraries, DB, or network. It:
1. Generates a temporary XML file of 10,000 orders using `XMLStreamWriter`, with namespace declarations and UTF-8 encoding.
2. Opens the file via `Files.newInputStream()` wrapped in `LimitedInputStream`.
3. Iterates via `XMLStreamReader`; uses depths 1/2/3 and limits to build **one** `Order` at a time.
4. Invokes `OrderSink.accept` **right when closing `</order>`**. The demo only computes count/sum without retaining a list.
5. Verifies root/end document completeness and closes the StAX reader and input on every exit path.
6. Tests a DTD payload with an external entity and malformed nesting XML; both must be rejected.
7. Deletes the three temporary files in `finally`.

**No fixed heap numbers are claimed** because JVMs and providers differ in memory behavior; the program only proves application code does not place all orders into a `List`. It also does not simulate database transactions or consumer side effects.

Create **`LargeXmlOrdersDemo.java`** (filename matching `public class`):

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;

public final class LargeXmlOrdersDemo {
    private static final String NS = "urn:demo:orders";
    private static final long MAX_BYTES = 5_000_000;
    private static final long MAX_EVENTS = 500_000;
    private static final int MAX_RECORDS = 100_000;
    private static final int MAX_FIELD_CHARS = 120;
    private static final int MAX_DEPTH = 3;

    record Order(String id, String customer, BigDecimal amount, String currency) {}
    @FunctionalInterface interface OrderSink {
        void accept(Order value) throws Exception;
    }

    static final class Stats implements OrderSink {
        long processed;
        int unicodeRecords;
        BigDecimal total = BigDecimal.ZERO.setScale(2);
        @Override public void accept(Order order) {
            processed++;
            total = total.add(order.amount());
            if (order.customer().contains("\uD83D\uDE00")) unicodeRecords++;
        }
    }

    static final class LimitedInputStream extends FilterInputStream {
        private final long limit;
        private long used;
        LimitedInputStream(InputStream in, long limit) {
            super(in);
            this.limit = limit;
        }
        private void count(long n) throws IOException {
            if (n > 0 && (n > limit - used)) {
                throw new IOException("XML byte limit exceeded");
            }
            used += n;
        }
        @Override public int read() throws IOException {
            int value = in.read();
            if (value >= 0) count(1);
            return value;
        }
        @Override public int read(byte[] b, int offset, int length) throws IOException {
            int n = in.read(b, offset, length);
            if (n > 0) count(n);
            return n;
        }
    }

    static final class CursorLease implements AutoCloseable {
        final XMLStreamReader reader;
        CursorLease(XMLStreamReader reader) { this.reader = reader; }
        @Override public void close() throws XMLStreamException { reader.close(); }
    }

    static final class WriterLease implements AutoCloseable {
        final XMLStreamWriter writer;
        WriterLease(XMLStreamWriter writer) { this.writer = writer; }
        @Override public void close() throws XMLStreamException { writer.close(); }
    }

    static XMLInputFactory secureInputFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.IS_NAMESPACE_AWARE, true);
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External entity blocked");
        });
        return factory;
    }

    private static XMLStreamException invalid(String message, XMLStreamReader r) {
        return new XMLStreamException(message, r.getLocation());
    }

    static long streamOrders(Path file, OrderSink sink) throws Exception {
        XMLInputFactory factory = secureInputFactory();
        long records = 0;
        long events = 0;
        int depth = 0;
        boolean rootSeen = false;
        boolean rootClosed = false;

        String id = null;
        String customer = null;
        String currency = null;
        BigDecimal amount = null;
        String field = null;
        StringBuilder content = null;

        try (InputStream fileInput = Files.newInputStream(file);
             CursorLease lease = new CursorLease(factory.createXMLStreamReader(
                     new LimitedInputStream(fileInput, MAX_BYTES)))) {
            XMLStreamReader r = lease.reader;
            while (r.hasNext()) {
                if (++events > MAX_EVENTS) throw invalid("Too many XML events", r);
                int event = r.next();
                switch (event) {
                    case XMLStreamConstants.DTD, XMLStreamConstants.ENTITY_REFERENCE ->
                            throw invalid("DTD/entity references are not allowed", r);
                    case XMLStreamConstants.START_ELEMENT -> {
                        if (rootClosed || ++depth > MAX_DEPTH
                                || !NS.equals(r.getNamespaceURI())) {
                            throw invalid("Unexpected element/depth/namespace", r);
                        }
                        String name = r.getLocalName();
                        if (depth == 1) {
                            if (rootSeen || !"orders".equals(name)
                                    || r.getAttributeCount() != 0) {
                                throw invalid("Expected orders root", r);
                            }
                            rootSeen = true;
                        } else if (depth == 2) {
                            if (!"order".equals(name) || r.getAttributeCount() != 1) {
                                throw invalid("Expected order with one id", r);
                            }
                            id = r.getAttributeValue(null, "id");
                            if (id == null || !id.matches("o[0-9]{5}")) {
                                throw invalid("Invalid order id", r);
                            }
                            customer = null;
                            currency = null;
                            amount = null;
                        } else {
                            if (!"customer".equals(name) && !"amount".equals(name)) {
                                throw invalid("Unexpected order field", r);
                            }
                            if ("customer".equals(name)) {
                                if (customer != null || r.getAttributeCount() != 0) {
                                    throw invalid("Duplicate/invalid customer", r);
                                }
                            } else {
                                if (amount != null || r.getAttributeCount() != 1) {
                                    throw invalid("Duplicate/invalid amount", r);
                                }
                                currency = r.getAttributeValue(null, "currency");
                                if (!"USD".equals(currency)) {
                                    throw invalid("Unsupported currency", r);
                                }
                            }
                            field = name;
                            content = new StringBuilder();
                        }
                    }
                    case XMLStreamConstants.CHARACTERS,
                         XMLStreamConstants.CDATA,
                         XMLStreamConstants.SPACE -> {
                        if (depth == 3) {
                            if (content.length() + r.getTextLength() > MAX_FIELD_CHARS) {
                                throw invalid("Field too long", r);
                            }
                            content.append(r.getTextCharacters(),
                                    r.getTextStart(), r.getTextLength());
                        } else if (!r.isWhiteSpace()) {
                            throw invalid("Unexpected text outside fields", r);
                        }
                    }
                    case XMLStreamConstants.END_ELEMENT -> {
                        if (depth == 3) {
                            String value = content.toString();
                            if ("customer".equals(field)) {
                                if (value.isBlank()) throw invalid("Blank customer", r);
                                customer = value;
                            } else {
                                if (!value.matches("[0-9]{1,8}\\.[0-9]{2}")) {
                                    throw invalid("Invalid money format", r);
                                }
                                amount = new BigDecimal(value);
                            }
                            field = null;
                            content = null;
                        } else if (depth == 2) {
                            if (customer == null || amount == null || currency == null) {
                                throw invalid("Incomplete order", r);
                            }
                            if (++records > MAX_RECORDS) {
                                throw invalid("Too many records", r);
                            }
                            sink.accept(new Order(id, customer, amount, currency));
                        } else if (depth == 1) {
                            rootClosed = true;
                        } else {
                            throw invalid("Unexpected closing element", r);
                        }
                        depth--;
                    }
                    default -> {
                        // COMMENT and processing instructions are not domain records.
                    }
                }
            }
            if (!rootSeen || !rootClosed || depth != 0
                    || r.getEventType() != XMLStreamConstants.END_DOCUMENT) {
                throw invalid("Document incomplete", r);
            }
        }
        return records;
    }

    static void generate(Path file, int count) throws Exception {
        try (OutputStream out = Files.newOutputStream(file);
             WriterLease lease = new WriterLease(
                     XMLOutputFactory.newDefaultFactory()
                             .createXMLStreamWriter(out, "UTF-8"))) {
            XMLStreamWriter w = lease.writer;
            w.writeStartDocument("UTF-8", "1.0");
            w.setPrefix("o", NS);
            w.writeStartElement("o", "orders", NS);
            w.writeNamespace("o", NS);
            for (int i = 0; i < count; i++) {
                w.writeStartElement("o", "order", NS);
                w.writeAttribute("id", String.format(Locale.ROOT, "o%05d", i));
                w.writeStartElement("o", "customer", NS);
                w.writeCharacters(i == 5
                        ? "Ti\u1EBFng Vi\u1EC7t \uD83D\uDE00" : "Customer " + i);
                w.writeEndElement();
                w.writeStartElement("o", "amount", NS);
                w.writeAttribute("currency", "USD");
                w.writeCharacters(BigDecimal.valueOf(i).setScale(2).toPlainString());
                w.writeEndElement();
                w.writeEndElement();
            }
            w.writeEndElement();
            w.writeEndDocument();
            w.flush();
        }
    }

    public static void main(String[] args) throws Exception {
        Path input = Files.createTempFile("orders-demo-", ".xml");
        Path dangerous = Files.createTempFile("orders-xxe-", ".xml");
        Path malformed = Files.createTempFile("orders-bad-", ".xml");
        try {
            generate(input, 10_000);
            Stats stats = new Stats();
            long count = streamOrders(input, stats);
            System.out.println("processed orders: " + count);
            System.out.println("consumer calls: " + stats.processed);
            System.out.println("amount sum: " + stats.total.toPlainString());
            System.out.println("unicode records: " + stats.unicodeRecords);

            Files.writeString(dangerous, "<!DOCTYPE orders [<!ENTITY xxe "
                    + "SYSTEM \"file:///blocked.txt\">]>"
                    + "<orders xmlns=\"urn:demo:orders\">&xxe;</orders>",
                    StandardCharsets.UTF_8);
            boolean dtdRejected = false;
            try {
                streamOrders(dangerous, value -> {});
            } catch (XMLStreamException error) {
                dtdRejected = true;
            }
            System.out.println("DTD rejected: " + dtdRejected);

            Files.writeString(malformed,
                    "<orders xmlns=\"urn:demo:orders\"><order id=\"o00001\">"
                    + "<customer>A</customer></orders>", StandardCharsets.UTF_8);
            boolean malformedRejected = false;
            try {
                streamOrders(malformed, value -> {});
            } catch (XMLStreamException error) {
                malformedRejected = true;
            }
            System.out.println("malformed rejected: " + malformedRejected);
        } finally {
            Files.deleteIfExists(input);
            Files.deleteIfExists(dangerous);
            Files.deleteIfExists(malformed);
        }
    }
}
~~~

Run inside the directory containing `LargeXmlOrdersDemo.java`:

~~~bash
javac --release 17 LargeXmlOrdersDemo.java
java LargeXmlOrdersDemo
~~~

**Exact stdout**, compiled/executed on **OpenJDK 24.0.2** with `--release 17`:

~~~text
processed orders: 10000
consumer calls: 10000
amount sum: 49995000.00
unicode records: 1
DTD rejected: true
malformed rejected: true
~~~

### What Was Verified?

- The program generates **10,000** records into a file, reads sequentially, and invokes the consumer once per complete `</order>`. `count` and `stats.processed` match.
- Each order `i` has `amount = i.00`, summing from 0 to 9,999 to **49,995,000.00** in decimal format without thousands separators (`49995000.00`).
- Exactly one customer contains `Tiếng Việt 😀`. Using Unicode escapes in Java source keeps the example independent of console/editor charsets; at runtime, the string remains Unicode.
- `writeCharacters(...)` automatically escapes XML text, `XMLStreamWriter` writes namespaced elements, and the parser reads them back.
- XML containing `DOCTYPE`/external entity is rejected. Catching `XMLStreamException` in the test **does not** prove the malicious file was "handled safely" across every StAX provider.
- Malformed tag nesting is rejected, even if earlier records may already have been passed to the consumer.
- Parsers and input/output streams are closed using `CursorLease`/`WriterLease` and try-with-resources; these serve as adapters because `XMLStreamReader`/`XMLStreamWriter` do not implement `AutoCloseable` in Java 17.
- The demo sends no records to a DB or network and builds no `List` holding all orders; `Stats` maintains **count, sum, and one Unicode counter**. It does not measure peak heap or prove O(1) provider memory.
- Three temporary files are deleted in `finally` afterwards. If temp-file creation fails before entering `try`, production systems should have a dedicated cleanup/staging directory mechanism; this is a streaming parser demo.

### Business Limits Intentionally Enforced in Code

| Limit | Demo Value | Meaning |
| --- | ---: | --- |
| Input bytes | 5,000,000 | Prevents reading past the demo file's threshold |
| XML events | 500,000 | Bounds parser steps |
| Total records | 100,000 | Prevents unbounded record counts |
| XML element depth | 3 | Permits only `orders/order/{customer,amount}` |
| Characters per field | 120 UTF-16 code units | Prevents unbounded text accumulation in `StringBuilder` |
| ID pattern | `o[0-9]{5}` | Domain-specific, not a general StAX rule |
| Currency | `USD` | Demo accepts only one currency |
| Money string | `[0-9]{1,8}\.[0-9]{2}` | Positive decimal, exactly two fractional digits |
| Element namespace | `urn:demo:orders` | Rejects tags with matching local name but wrong namespace |

The numbers in this table **are not StAX standards or production defaults**. Replace them with limits tailored to your schema, service resources, file sizes, data contracts, and target throughput.

### What to Consider When Scaling the Example to 1 Million Records?

- `MAX_RECORDS` is currently only 100,000; adjust per policy if 1,000,000 is genuinely needed.
- `MAX_BYTES` must scale accordingly, bounded by **memory limits, I/O budgets, disk quotas, and max request sizes**.
- ID pattern `o[0-9]{5}` cannot hold 1,000,000 IDs; update the schema/domain parser.
- `Stats` still holds O(1) application state, yet processing takes longer and requires **deadlines/cancellation**.
- Avoid `System.out.println` per record; per-record logging turns I/O into a bottleneck.
- Measure throughput, memory, GC, and downstream latency; never extrapolate identical speeds across orders of magnitude.
- If the file does not need to be generated ahead of time, reading directly from an `InputStream` without staging the whole file can make sense, provided trust policies, size limits, and failure recovery are in place.

## 7. Why Does Code Emit Only After `END_ELEMENT order`?

If `OrderSink.accept` were called immediately at `START_ELEMENT order`, you would not yet know whether `customer`/`amount` data is complete or valid. Calling after `customer` but before `amount` would deliver incomplete records to the consumer. Therefore:

~~~text
START <order>      → initialize new record state
  START <customer> → start text
  END </customer>  → validate text, assign customer
  START <amount>   → start text, read currency
  END </amount>    → validate number, assign amount
END </order>       → validate complete record, emit once
~~~

Even after record 10,000 is emitted, **the entire XML document is not necessarily valid** until the parser reaches `END_DOCUMENT`. A file with valid records at the beginning and a broken root tag at the end can cause StAX to surface an error after many calls to the sink.

**Distinguish two kinds of "valid":**

1. **One valid record:** valid namespace/path, required fields, data types, quotas, and domain validation.
2. **Entire valid file:** whole XML is well-formed, no disallowed DTDs, within file-level quotas, ending with a valid root and `END_DOCUMENT`.

If business rules require "accept the whole file or nothing," **StAX streaming does not provide transactions on its own**. You need staging, all-or-nothing checks, or an appropriate transaction boundary in the consumer.

## 8. Integrating Sinks with JDBC or Queues Without Bloating Heap

### Running Statistics: O(1) State

In the demo, `Stats.accept` performs only:

~~~java
processed++;
total = total.add(order.amount());
if (order.customer().contains("😀")) unicodeRecords++;
~~~

This snippet is inside the demo's `Stats` class, using `BigDecimal` without storing every record. If the system only needs counts or aggregates, do not collect `List<Order>` just to call `stream().reduce()` at the end when aggregate variables can be updated during parsing.

### Writing JDBC in Fixed Batches

A sink can retain **at most 500 records**, call `PreparedStatement.addBatch()/executeBatch()`, then `clearBatch()` and continue. Pattern:

~~~text
Parser: Order 1 → OrderSink → batch size 1
Parser: Order 2 → OrderSink → batch size 2
...
Parser: Order 500 → OrderSink → executeBatch; clearBatch
Parser: Order 501 → OrderSink → batch size 1
...
At END_DOCUMENT: flush final batch and commit per policy
~~~

**This is an architecture, not a runnable JDBC program**: it requires a real `DataSource`/connection, tables, and transaction manager. Watch out for:
- **Batch size** must be finite; validate every item before binding.
- **Transactions:** committing per batch means data may be **partially written** if a late record fails. Suitable only when contracts allow partial imports with checkpoint/recovery.
- If **all-or-nothing** is required, use an appropriately scoped transaction or a staging table + atomic publish. One long-running transaction over a huge file can cause long locks, log growth, or timeouts; design for your specific DB.
- **Idempotency keys:** if the consumer committed a few batches and the app retries from the start, prevent unintended duplicates/overwrites using unique import IDs + record keys, upsert policies, or a ledger.
- **Backpressure:** if the DB is slower than the parser, do not queue records unboundedly. Use a bounded queue, bounded blocking/suspension with deadlines, or synchronous sink processing so the parser slows down naturally.
- **Error flow:** `OrderSink.accept` in the demo declares `throws Exception`; if the sink fails, the parser stops and closes resources. Never catch and silently keep going after losing data.
- **Security:** use `PreparedStatement` parameters; never construct SQL from XML text via string concatenation.
- **Traceability:** record file/import IDs, record sequence, sanitized validation errors, and import status (`staging`/`committed`/`failed`).

### Stage Then Publish: Preserving Atomicity at the Application Layer

A safe pipeline for critical files:

~~~text
(1) Receive file into temp/object storage under size policies.
(2) Parse record-by-record with StAX.
(3) Write to staging with import_id and record_id,
    using bounded batch writes.
(4) On any XML/domain/size/DB error → mark FAILED,
    discard staging or retain per retention policy for investigation.
(5) Once END_DOCUMENT is reached and all records are valid →
    transactionally publish/make import visible; mark COMMITTED.
(6) Clean up/quarantine source, emit metrics and notifications.
~~~

This does not make staging automatically safe against concurrent writes: you still need unique keys, access controls, tenant isolation, transaction/lock isolation, and cleanup. Yet it separates the **long, failure-prone parsing phase** from the **moment data officially takes effect**, preventing accidental "first half of the file committed."

### Consumers Over Queues or HTTP

StAX does not apply backpressure to networks/queues automatically. If `sink.accept()` is synchronous with clear timeouts, the parser waits for the consumer before the next `next()` call—a simple self-throttling mechanism. If the sink turns asynchronous, the queue must be **bounded** with an error/cancel/retry policy; otherwise, buffers grow to millions of records even though the parser streams.

Do not send emails, payments, or external side effects per record before whole-file validity is confirmed if business rules require all-or-nothing. If incremental processing is mandatory, design **idempotent consumers, deduplication, and compensation**.

## 9. Handling Complex XML Schemas: Records Are Not Always 3 Levels Deep

In many real datasets, an `order` has nested `items`/`lineItem` elements, addresses, metadata, optional fields, or mixed content. The demo's "depth 3 is customer/amount" rule cannot handle that.

**Two design approaches:**

- **Path-based state machine/stack:** a stack holds qualified names, validating state transitions and depth; parses each sub-record and emits upon closing `</order>`.
- **Subtree-delegated parser:** upon hitting `START_ELEMENT order`, consume exact events up to its matching `END_ELEMENT` using a depth counter, returning a domain object (or streaming nested elements). To bound memory, do not build a DOM for a huge subtree.

Conceptual depth-counter helper example:

~~~java
static void skipElement(XMLStreamReader reader) throws XMLStreamException {
    if (reader.getEventType() != XMLStreamConstants.START_ELEMENT) {
        throw new XMLStreamException("Expected START_ELEMENT");
    }
    int nested = 1;
    while (nested > 0 && reader.hasNext()) {
        int event = reader.next();
        if (event == XMLStreamConstants.START_ELEMENT) nested++;
        else if (event == XMLStreamConstants.END_ELEMENT) nested--;
        else if (event == XMLStreamConstants.DTD) {
            throw new XMLStreamException("DTD is not allowed");
        }
    }
    if (nested != 0) throw new XMLStreamException("Incomplete element");
}
~~~

This is an **illustrative method** inside a class with a securely configured `XMLStreamReader`, not part of the order parser above. It only skips a subtree and **does not validate skipped element contents**. If policy forbids unknown elements, never call `skipElement` on unexpected tags; reject the input. If policy permits extensions, skipping can be useful provided **depth/event/byte limits also apply to skipped subtrees**, not only processed parts. After the method finishes, the reader stands on the skipped subtree's `END_ELEMENT`; the caller must understand cursor positioning so it neither re-processes nor skips an event.

### State Machine Pitfalls

1. Validating only local names without namespaces → accepts wrong schemas.
2. Incrementing depth when `getElementText()` already consumed `END_ELEMENT` without adjusting → state drifts.
3. Accepting duplicate `<amount>` elements and letting the latter overwrite the first → ambiguous data.
4. Checking only field presence without verifying order/multiplicity if required by schema.
5. Treating `<customer><![CDATA[abc]]></customer>` as completely different semantically from `<customer>abc</customer>`, when the text information is equivalent.
6. Assuming each `CHARACTERS` event completes a field; text can arrive across multiple events.
7. Using an unbounded `StringBuilder` to gather CDATA/text, breaking bounded memory.
8. Reading through expected records and ignoring a trailing XML suffix, failing to catch a malformed tail.
9. Failing to reset field state after emitting an order, leaking data across records.
10. Constructing `Order` at `START_ELEMENT` before validating nested fields.

**A serious streaming StAX parser must be tied to an explicit schema/domain contract**, not just a loop matching tag names.

## 10. Errors, Diagnostics, and Clean Termination

Errors can arise across multiple boundaries:

| Error Source | Examples | Appropriate Response |
| --- | --- | --- |
| File I/O | Missing file, permissions, disk/network I/O | `IOException`, clean up source, report system error |
| XML syntax | Unclosed tag, duplicate root, illegal characters | `XMLStreamException`, do not publish partial import |
| XML security | DTD/external entities, byte/event/depth quotas | Reject input, do not continue parsing |
| Domain validation | Missing `customer`, negative/malformed amount | Report record/path, do not accept as success |
| Format conversion | `BigDecimal` fails to parse text | Validate regex/length before conversion; never use `double` for money |
| Backpressure | Slow DB, full queue, expired deadline | Wait/stop with bounds, release resources, retry per policy |
| Transaction/database | Constraint violation, batch error, commit uncertainty | Rollback/reconcile per DBMS, idempotency |
| Cleanup | `XMLStreamReader.close()` or source close failure | Preserve primary exception, attach suppressed cleanup errors |

In the example, `invalid(String, XMLStreamReader)` constructs an `XMLStreamException` with `Location` (line/column) from the parser. This is helpful for debugging, though it does **not** automatically include a record index, safe ID, or business error category. Production applications can track `file/import ID`, record sequence, and error category for reporting without logging XML payloads containing PII or access tokens.

### Why `CursorLease`?

`XMLStreamReader` has `close()` yet **does not implement `AutoCloseable`** in Java 17/25 interfaces. Hence:

~~~java
static final class CursorLease implements AutoCloseable {
    final XMLStreamReader reader;
    CursorLease(XMLStreamReader reader) { this.reader = reader; }
    @Override public void close() throws XMLStreamException { reader.close(); }
}
~~~

Then:

~~~java
try (InputStream raw = Files.newInputStream(file);
     CursorLease lease = new CursorLease(
             factory.createXMLStreamReader(raw))) {
    // Use lease.reader.
}
~~~

This is an in-method snippet. Java closes `CursorLease` **before** `InputStream` because resources close in reverse declaration order. If both parsing and closing throw, try-with-resources preserves the parse exception as primary and adds the cleanup exception to `getSuppressed()`. If the factory fails to create the reader, the already-opened input is still closed. Never shift file-closing responsibility onto `XMLStreamReader.close()`.

### Readers Can Read Ahead

After parsing the `START_ELEMENT` of the first record, the parser may already have prefetched bytes of subsequent records. If a source carries multiple concatenated XML documents or a framed protocol, do not "parse one record and hand the stream back for someone else to read" without **explicit length framing/bounded streams**. An XML parser is not a message framer, and standard XML allows only one document root.

### Never Swallow Exceptions and Report Success

~~~java
try {
    streamOrders(file, sink);
} catch (Exception error) {
    // Wrong: only logs and still reports import SUCCESS.
}
~~~

This is an illustrative anti-pattern. Reading 9,999 out of 10,000 records when the final record is malformed is still an import failure if the contract requires whole-file correctness. Retry policies must distinguish source errors, malformed XML (retrying verbatim will fail again), transient DB errors, and partial side effects. Never use blanket infinite retries.

## 11. Performance: Measure Properly and Optimize in the Right Place

### Why Per-Record Loops Are Usually Fast and Economical

- No full XML DOM retained.
- Restricts `Order` object allocation until a record has all fields.
- Retains only a few attributes and bounded text fields.
- The parser can process multiple events from `InputStream` via internal buffers.
- The consumer can aggregate in place or flush bounded batches.

Yet actual results depend on workload, JVM/provider, I/O, and the consumer. If over 50% of time is spent in DB writes, micro-optimizing `StringBuilder` helps little; conversely, complex XSD parsing can consume substantial CPU.

### Valuable Practices

| Technique | When Useful? | Caution |
| --- | --- | --- |
| `BufferedInputStream` | Small-chunk file/remote stream I/O | Provider may already buffer; measure before adding |
| `XMLStreamReader` over `XMLEventReader` | When fewer per-event objects are desired | Not guaranteed faster on every provider |
| `BigDecimal` for money | Avoids floating-point rounding inaccuracies | Validate scale/precision/currency |
| Retaining only one record | Files with very many records | Downstream must be bounded |
| Fixed batch size | Multi-row JDBC writes | Transactions, failure semantics, pool pressure |
| Source byte quota | Untrusted input | Measure bytes at the right layer (post-decompression if needed) |
| Max events/depth/text length | Guards against structurally malicious XML | Must also apply to unknown subtrees |
| Limiting per-record logging | Large files | Keep aggregate metrics and bounded error samples |
| Staging file/table | All-or-nothing or reprocessing needed | Disk/storage quotas, cleanup, and access controls |
| Backpressure/deadlines | Slow downstream | Avoid unbounded async queues |
| Reusing parser factory per provider contract | High throughput | Do not mutate factory concurrently unless proven thread-safe |

### Do Not Use DOM Just to "Conveniently Validate" Huge Files

If you only need to check 3 fields per record, DOM wastes RAM. However, if business rules require cross-record validation (unique IDs, cross-file totals, multi-record references), streaming may still require **a state set** (e.g., an ID set) or a database index. Memory is then no longer O(1) in record count; consider **external sorting or staging unique constraints** instead of holding millions of IDs in a heap `HashSet`.

If XSD validation is needed, `SchemaFactory`/`Validator` are separate JAXP components with their own security settings. StAX has no standard switch to automatically validate every record against an XSD. A streaming validation pipeline can use `StAXSource`/`Validator` if suitable, while still managing provider behavior and quotas. Never assume well-formed elements equal domain/schema validity.

### Appropriate Benchmarking

Test growing file sizes (e.g., 10k, 100k, 1M records) with consistent schemas and data on the real deployment JDK and StAX provider. Measure:
- Wall-clock time and records/second.
- Allocation rate, peak heap, and GC pauses.
- Bytes read and I/O throughput.
- Parser CPU vs. business validation vs. downstream sink.
- Queue depth, batch flush latency, and JDBC pool waits.
- End-to-end latency/deadlines and retry rates.

Do not treat the demo's stdout as a benchmark. Printing six summary lines does not reflect peak memory; verifying bounded memory requires inputs exceeding heap size in an **isolated test environment** compared against DOM/naive approaches.

## 12. Security and Correctness at the File Level

### XXE Is Not the Only Risk

Beyond external entities, watch out for:
- Deeply nested elements causing stack/state explosion.
- Excessive attributes/namespace declarations.
- Giant text nodes and Unicode edge cases.
- Decompression bombs when reading ZIP/GZIP.
- Too many records overloading DB/queues/logging.
- Missing root/version/namespace validation accepting wrong schemas.
- Trailing malformed XML after partial writes already occurred.
- Duplicate record IDs or order fields.
- SQL injection if consumers concatenate XML text into SQL instead of binding parameters.
- Forwarding to HTML/other XML without context-appropriate escaping, causing XSS or XML injection.

Byte/event/depth/field limits mitigate several risks, **but do not replace** authentication, authorization, per-tenant quotas, file lifecycle, and transaction/business validation.

### UTF-8, Unicode, and Encoding Declarations

StAX reads `InputStream`s and can decode XML per its declaration/BOM. The sample file is written with `XMLOutputFactory.createXMLStreamWriter(out, "UTF-8")` and `writeStartDocument("UTF-8","1.0")`, keeping declaration and output bytes consistent in the demo. Vietnamese characters and emoji flow through Java `String`; the application does not manually byte-encode or escape surrogate pairs inside XML content.

If an input file declares an encoding mismatching its bytes, the parser may fail or produce garbled characters depending on the provider; do not "fix" it by blindly treating every byte stream as `UTF-8` and ignoring the XML declaration. When passing a `Reader`, the caller already chose the charset, so the parser cannot deduce the original bytes.

### Monetary Types and Validation

In the example, `BigDecimal` is parsed from a string with exactly 2 decimal digits and currency `USD`. That is an illustrative domain policy, not mandatory XML money syntax. In real systems:
- Define scale per currency and business contract.
- Never use `double`/`float` for exact monetary amounts.
- Check negative values, huge numbers, exponent notation, locale, and rounding.
- Pass validated typed values downstream rather than raw user strings.
- Enforce total record counts and duplicate-ID checks in staging/DB constraints.

## 13. Testing with Large Files: Required Scenarios

| Test | Expected |
| --- | --- |
| Empty file | Fails due to missing valid root/XML declaration |
| `orders` root with right namespace | Parses records |
| Root with right local name, wrong namespace | Parser rejects |
| Prefix `o` changed to `x` with same URI | Parser still reads accurately |
| 0 valid records | Accepted or rejected per business policy |
| 10,000 records | Accurate count, no `List` accumulation |
| Exceeds max records | Rejects, cleans up resources |
| Field exceeds `MAX_FIELD_CHARS` | Rejects before appending past quota |
| XML depth greater than 3 | Rejects nested element |
| Multiple `CHARACTERS` events in one field | Concatenates accurately without losing text |
| CDATA in `customer` | Read as text per policy |
| Duplicate `customer`/`amount` | Rejects |
| Missing `amount`/`currency` | Rejects |
| Invalid money format / huge exponent | Rejects |
| Wrong namespace or unexpected element | Rejects |
| Non-whitespace text between records | Rejects |
| DTD/external entity | Blocked, zero filesystem/network access |
| Byte quota exceeded | Throws error and closes file stream |
| Event quota exceeded | Throws error without hanging |
| Missing end tag at end of XML | Fails whole file even if initial records were emitted |
| Consumer exception at record N | Stops immediately, cleans up, rolls back/stages per policy |
| Source `IOException` during read | Does not report import SUCCESS; closes resources |
| EOF after `END_DOCUMENT` | Proper file-completeness semantics |
| Vietnamese/emoji Unicode | `String` values preserve exact code points |
| Large file with heavy whitespace/comments | Event and byte quotas still apply |
| Non-closing borrowed stream | Caller retains ownership, yet check provider read-ahead |
| JDBC batch flush failure | No unintended partial publish |
| Retry after partial staging | Idempotency keys, proper cleanup/resume |
| Concurrent multi-file processing | Per-tenant quotas and pool limits; never share `XMLStreamReader` |
| Tiny compressed file expanding hugely | Decompressed byte limit triggers |

### Testing Errors "Near the End of the File" Is Especially Important

Do not test only XML malformed on byte 1: many bugs surface after thousands of records have already been emitted and the parser hits an unclosed root at the end. If the consumer has side effects, verify rollback, staging isolation, or compensation. In unit tests, an `OrderSink` can count invocations; in DB integration tests, verify **no data is published** after whole-file failure.

### Concurrency and Factory Lifecycle

`XMLStreamReader` holds cursor state and must never be shared across threads. `XMLInputFactory` has mutable properties; configure it before creating readers and never mutate it concurrently unless the provider guarantees thread safety. Each file should have an **independent reader/input scope** and explicit quotas. Do not scale parse workers to thousands of open file descriptors, threads, and DB connections even if per-parser memory is small.

## 14. Common Mistakes and How to Fix Them

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Using DOM for huge files without random-access need | Heap pressure/OOM | StAX/SAX streaming |
| Using StAX yet calling `List.add(record)` for all records | Memory still scales with input | Bounded consumer / staging |
| Assuming StAX blocks XXE by default | Arbitrary file read/SSRF risk | Disable DTD/external entities, EAP, and resolver policy |
| No input byte/event/depth limits | Parser or consumer DoS | End-to-end quotas from input to sink |
| Validating only records without reading to `END_DOCUMENT` | Malformed suffix goes undetected | Full-document validation |
| Emitting at `START_ELEMENT order` | Incomplete record | Emit after `END_ELEMENT` |
| Relying on `getLocalName` and ignoring namespace | Accepts wrong XML schema | Match namespace URI + local name |
| Allowing unknown nested elements without a depth cap | Unprotected parser | State machine + max depth |
| Using `getElementText` on unbounded fields | Builds massive `String` | Bounded `CHARACTERS` buffer |
| Assuming one field equals one `CHARACTERS` event | Drops text/CDATA data | Accumulate multiple events with quota |
| Not resetting state after each order | Cross-record data bleed | Allocate/reset state per record |
| Ignoring duplicate elements | Overwrites first value | Validate multiplicity |
| Using `double` for `amount` | Precision errors | `BigDecimal` + scale policy |
| Treating well-formed XML as business-valid | Missing field/schema checks | Separate domain/XSD validation |
| Putting `XMLStreamReader` directly in TWR | Interface is not `AutoCloseable` | Adapter or `finally` |
| Closing parser without closing `InputStream` | Resource leak | Scope both parser and source |
| Committing flushed batches despite malformed tail | Partial import | Staging/transaction policy |
| Unbounded async sink | Queue OOM | Bounded queue/backpressure |
| Retrying whole file after partial commits without idempotency | Duplicate orders | `import_id`/`record_id`, deduplication |
| Not distinguishing malformed XML from I/O errors | Wrong retry behavior | Clear error taxonomy |
| Excessive per-record logging | I/O bottleneck, PII exposure | Aggregate metrics + sampled sanitized diagnostics |
| Letting raw URL/`systemId` open external resources | XXE/SSRF | Block external access, resolver policy |
| Changing XML prefix and thinking schema changed | Misunderstood XML namespaces | Expanded names use URI/`localName` |
| Treating a 10,000-row demo as a production benchmark | Fails to measure memory/DB | Test real provider/DB/production workloads |
| Forgetting to raise ID/size quotas when scaling to 1M | Valid input rejected by old policy | Design realistic quotas and test them |

## 15. Practical Implementation Checklist

1. **Define schema/root/namespace** and what constitutes a complete record.
2. **Choose `XMLStreamReader`** for direct pull-loop and state-machine control; choose `XMLEventReader` when event objects are needed.
3. **Protect the source as soon as it opens:** byte limits, I/O timeouts, compressed/uncompressed quotas.
4. **Configure `XMLInputFactory`** before creating readers, blocking DTDs/external entities/URL resolution.
5. **Track depth, events, record counts**, and length/attribute quotas.
6. **Validate record fields before emitting**, avoiding unbounded `getElementText`.
7. **Emit each record once** into `OrderSink` with bounded memory.
8. **Design the downstream contract:** synchronous with backpressure, bounded batches, idempotency, transactions, or staging.
9. **Read through `END_DOCUMENT`** before declaring "file import successful."
10. **Close reader then input** on success/error/cancellation; preserve suppressed errors.
11. **Never share mutable readers across threads**, isolating scope per file.
12. **Observe throughput/memory/GC**, file bytes, errors, record counts, and downstream waits.
13. **Test malformed tails, XXE, nested XML, huge text, duplicate fields, Unicode, and quotas.**
14. **Never log raw XML**; sanitize error locations and file/import IDs.
15. **Review across JDK/provider upgrades** because StAX property support and parser buffering can change.

## 16. Self-Check Questions

1. **Why is StAX suited for multi-record files?** Because callers process each XML event/record without building a full-file DOM.
2. **Does StAX guarantee O(1) memory on its own?** No; parser buffers, text fields, and downstream collections can grow memory.
3. **When should an order be emitted?** After `END_ELEMENT order`, once every field has been validated.
4. **Why count depth?** To identify exact record and field boundaries and block invalid nested structures.
5. **What is the risk of `getElementText()` on untrusted files?** It materializes the entire text field into a `String` before the app can enforce limits.
6. **Can field text arrive across multiple events?** Yes, so append in chunks under a quota.
7. **Why check both namespace URI and `localName`?** Prefix or local name alone does not uniquely identify element semantics.
8. **Why use `InputStream` instead of `Reader` when letting the parser handle XML encoding declarations?** `InputStream` preserves raw bytes so the parser decodes per XML rules.
9. **Where should stream byte quotas be placed?** On the stream being read; for compressed sources, bound decompressed bytes too.
10. **Does a byte quota alone stop all XML bombs?** No; event, depth, attribute, field-length limits, and deadlines are still required.
11. **Which StAX settings defend against XXE?** Disable DTDs and external entities, restrict `ACCESS_EXTERNAL_DTD`, and set a policy-enforcing `XMLResolver`.
12. **Does StAX have `FEATURE_SECURE_PROCESSING` like DOM?** Not in the same way; use StAX properties and EAP.
13. **Why is `XMLStreamReader.close()` insufficient to close a file?** The Javadoc does not promise closing the underlying `InputStream`.
14. **Can `XMLStreamReader` go directly into try-with-resources?** Not per its interface; use an `AutoCloseable` adapter or `finally`.
15. **Why does `streamOrders` use `OrderSink` instead of `List<Order>`?** So downstream decides bounded handling without retaining all records.
16. **In the demo, what is the total amount of the 10,000 orders?** `49995000.00`, because amount is `i.00` for `i` from 0 to 9,999.
17. **When XML fails near the end, are already-emitted initial records safe to commit?** Not automatically; staging/transaction policies are required.
18. **If the consumer throws an error, what must the parser do?** Stop and clean up source/parser, letting the caller handle transaction/error policy.
19. **Why is `MAX_RECORDS` needed when `MAX_BYTES` already exists?** A small file can pack very many tiny records.
20. **If input contains an element with matching `localName` but a different namespace, should it be accepted?** No, if the schema requires a fixed namespace.
21. **Does `XMLStreamWriter` automatically escape `&` in text?** Yes, via `writeCharacters`.
22. **What should happen if a record has amount `1E999999`?** Validate format/precision before calling `BigDecimal`, preventing unbounded values.
23. **Why bound queue sizes with an async consumer?** An unbounded queue defeats streaming.
24. **Do differing XML prefixes with the same URI/`localName` share schema semantics?** They can be equivalent per XML namespace rules.
25. **When should a staging table be chosen?** When partial publication must be prevented even across long parsing/batching phases.
26. **Should raw XML be logged on parse errors?** No, it may contain PII/secrets; log sanitized metadata.
27. **How do you know the whole XML document was syntactically valid?** Continue parsing until `END_DOCUMENT` and verify error/limit checks.
28. **Does StAX perform XSD validation itself?** No; `SchemaFactory`/`Validator` or a separate validation pipeline is required.
29. **What changes for 1 million orders?** Quotas, ID format, throughput/deadlines, staging/batch capacity, and tests.
30. **What does a single 10,000-row unit test prove?** That application parse/aggregation logic works; it does not prove production memory, performance, or DB transactions.

## 17. Current Official References

- [Java SE 25 — javax.xml.stream package](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/package-summary.html): StAX cursor/event readers, writers, and `XMLStreamException` in the `java.xml` module.
- [Java SE 25 — XMLStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): `next`, `hasNext`, `getTextCharacters`, `getTextLength`, `getElementText`, `getNamespaceURI`, `getAttributeValue`, and `close`.
- [Java SE 25 — XMLInputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): creating StAX readers; `SUPPORT_DTD`, `IS_SUPPORTING_EXTERNAL_ENTITIES`, `IS_NAMESPACE_AWARE`.
- [Java SE 25 — XMLStreamConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamConstants.html): `START_ELEMENT`, `END_ELEMENT`, `CHARACTERS`, `CDATA`, `DTD`, `END_DOCUMENT`.
- [Java SE 25 — XMLStreamException](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): XML errors and `Location` when available.
- [Java SE 25 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html) and [XMLStreamWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): writing XML record-by-record with namespaces and UTF-8.
- [Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): StAX external-access restrictions, DTD policies, processing limits, and resolver security.
- [Java SE 25 — java.io.FilterInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FilterInputStream.html): wrapping streams with counting/limiting behavior.
- [Java SE 25 — java.nio.file.Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newInputStream`, `newOutputStream`, file lifecycle, and temporary files.
- [Java SE 25 — java.math.BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimal parsing and arithmetic for monetary logic.
- [W3C — Namespaces in XML 1.0](https://www.w3.org/TR/xml-names/): distinguishing `localName`, namespace URI, and prefix.

**Conclusion:** For very large XML files, success does not come from mechanically replacing `DocumentBuilder.parse` with `XMLStreamReader.next`. **Structure the parser as a state machine around record boundaries**, keep each field bounded, validate before emitting to the consumer, enforce I/O/DTD/depth/event/record limits, close parsers and sources with explicit ownership, and design a **staging/backpressure/transaction policy** so a late-file error never leaves earlier records committed as an unintended partial import.
