# Closing StAX Readers and I/O Sources in Java 17+: Ownership, Close, and Error Handling

## 1. Why Can Resources Remain Open After Reading XML?

**StAX (Streaming API for XML)** processes XML using a *pull* model: the application actively calls `XMLStreamReader.next()` or `XMLEventReader.nextEvent()` to receive the next event. A StAX reader is typically created from an `InputStream` or `Reader` opened by the application from a file, HTTP request, network stream, or another data layer.

There are **at least two distinct resources** here:

1. **The StAX reader**, such as `javax.xml.stream.XMLStreamReader` or `XMLEventReader`: holds parse state, buffers, and internal resources of the XML processor.
2. **The I/O source**, such as `java.io.InputStream`/`Reader`: holds a file descriptor, socket, ZIP entry, or data stream supplied by the application.

**The Java SE 25 Javadoc for both `XMLStreamReader.close()` and `XMLEventReader.close()` explicitly states: the method frees resources associated with the StAX reader, *without closing the underlying input source*.** Thus calling `xml.close()` **does not replace** `input.close()`/`reader.close()`. Conversely, closing only the `InputStream` without closing the StAX reader skips parser cleanup.

This is the most important contract of this lesson:

~~~text
Application creates and owns the I/O source
         │
         ├── InputStream / Reader       <-- application closes source
         │         │
         │         ▼
         └── XMLInputFactory
                     │
                     ▼
             XMLStreamReader / XMLEventReader
                     │
                     ├── next()/nextEvent()
                     └── close()         <-- application closes StAX reader

Closing order:
    (1) Stop reading and close the StAX reader
    (2) Close the underlying Reader/InputStream if the caller owns it
~~~

**Close in reverse order of creation**: the resource created later (StAX reader) closes first; the resource created earlier (I/O source) closes second. Uphold this rule on full reads, early exits, invalid XML, parser aborts due to exceptions, or downstream consumer failures.

Not every source is owned by the parsing method: `System.in`, a shared network stream, or a framework-managed stream may be a **borrowed resource**. If a method does not own the input, it should not close that source itself; caller/callee contracts must be explicit. When required to prevent a parser/provider from closing a borrowed source, a dedicated, tested **non-closing wrapper** may be needed.

These APIs remain current in Java SE, belonging to module `java.xml` and package `javax.xml.stream` in **Java 17+**. Do not switch to `jakarta.xml.stream` or an outdated standalone JSR 173 JAR when there is no specific requirement.

## 2. Reading the Javadoc Accurately: What Does `close()` Actually Guarantee?

| API | Close Method | Cleanup Responsibility | Guaranteed to Close Underlying I/O? |
| --- | --- | --- | --- |
| `XMLStreamReader` | `close()` | Cursor parser state and internal resources | **No**; Javadoc explicitly says it does not close the underlying input |
| `XMLEventReader` | `close()` | Event parser state and internal resources | **No**; Javadoc explicitly says it does not close the underlying input |
| `InputStream` | `close()` | Stream data and stream-managed I/O resources | Yes, per stream implementation |
| `Reader` | `close()` | Character source/decoder and reader-managed resources | Yes, per reader implementation |
| `XMLStreamWriter` | `close()` | XML writer state and internal resources | Javadoc explicitly says it **must not close the underlying output stream** |
| `OutputStream` / `Writer` | `close()` | Destination I/O managed by the writer or stream | Yes, per resource implementation |
| `XMLEventWriter` | `close()` | StAX event writer resources | Contract is not phrased identically to `XMLStreamWriter` regarding underlying output; manage ownership/test provider explicitly |

StAX `close()` can throw **`XMLStreamException`**, because the parser or provider must release resources. `InputStream.close()` and `Reader.close()` can throw **`IOException`** depending on the implementation. If both parsing and closing fail, preserve the primary parse error and record the close error—never silently swallow either one.

### Do the Two StAX Reader Interfaces Implement `AutoCloseable`?

No. In Java SE 17/25, **`XMLStreamReader` and `XMLEventReader` do not declare `extends AutoCloseable`**, even though both have a `close()` method. Consequently, the following **does not compile** if the variable type is `XMLStreamReader`:

~~~java
// Wrong: XMLStreamReader does not implement AutoCloseable.
// try (XMLStreamReader xml = factory.createXMLStreamReader(input)) {
//     // ...
// }
~~~

This is an **intentionally commented-out anti-pattern**, not runnable code. Java `try-with-resources` accepts only types implementing `AutoCloseable`. You have two modern options:

- Use **`try/finally`** to always call `xml.close()`, while wrapping the source in `try-with-resources`.
- Create **a small `AutoCloseable` adapter** wrapping the StAX reader so Java's `try-with-resources` closes both parser and source while preserving *suppressed exceptions*.

You do not need a legacy library just because StAX interfaces are not `AutoCloseable`. A tiny Java 17 adapter suffices.

### A Practical Nuance: Parsing Through EOF May Affect the Source Earlier

The contract states `XMLStreamReader.close()` and `XMLEventReader.close()` **do not close the input source**. However, do not turn that into an assumption that "the source is guaranteed to remain open until after `close()` regardless of parsing progress." In testing with **OpenJDK 24.0.2's built-in `XMLEventReader`**, when the application consumes **the entire document**, the implementation path may call `close()` on the source upon reaching the end of the event stream — *even before `reader.close()` is invoked*. When stopping **before EOF** in the runnable example in section 6, `XMLEventReader.close()` leaves the source open as described by the API.

This illustrates why applications need an **ownership protocol** rather than asserting "the source must still be open after reading to `END_DOCUMENT`" or relying on parser cleanup to close the source. Depending on the provider and read progress, the source might already be closed; a second `close()` call on many JDK streams is idempotent, yet **do not assume every borrowed stream shares identical semantics**.

**Practical rule:** if a method **owns the source**, it must close the source on all exit paths. If a method only **borrows the source** and the caller needs to continue using it, design an explicit non-closing boundary or read into a separate bounded stream per policy; never expect a generic parser to always leave a borrowed source open.

## 3. Basic Pattern: `try-with-resources` for Source, `finally` for StAX Reader

When opening a file with `Files.newInputStream`:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamReader;

static void parseFile(Path file) throws Exception {
    XMLInputFactory factory = secureInputFactory();

    try (InputStream source = Files.newInputStream(file)) {
        XMLStreamReader xml = factory.createXMLStreamReader(source);
        try {
            while (xml.hasNext()) {
                int event = xml.next();
                // Handle events while file/reader remain open.
            }
        } finally {
            xml.close(); // Clean up parser even on read error or early stop.
        }
    } // Clean up InputStream opened by this method.
}
~~~

**This is an illustrative snippet inside a class**, requiring `secureInputFactory()` implemented with the StAX security settings in section 9. It is not a standalone runnable file; declaring `throws Exception`, the example propagates `IOException`/`XMLStreamException` to the caller. `XMLStreamReader` cannot go directly in the resource list because it does not implement `AutoCloseable`.

**Strengths:** easy to follow, closes both layers, and creates the parser **inside** the source's `try` block. If `factory.createXMLStreamReader(source)` throws during initialization, there is no parser to close yet, and try-with-resources still closes the opened `source`.

**Limitation:** if `xml.next()` throws `XMLStreamException` and `xml.close()` inside `finally` throws another error, the close error can mask the original parse error under standard `finally` behavior. For operationally critical paths, use the adapter/try-with-resources pattern in the next section or preserve the primary exception manually with `addSuppressed`.

### Analogous Pattern for `XMLEventReader`

~~~java
try (InputStream source = Files.newInputStream(file)) {
    XMLEventReader events = secureInputFactory().createXMLEventReader(source);
    try {
        while (events.hasNext()) {
            XMLEvent event = events.nextEvent();
            // Do not retain references tied to the source after scope ends.
        }
    } finally {
        events.close();
    }
}
~~~

This is also an **in-method snippet** with an existing `file`, requiring imports for `java.io.InputStream`, `java.nio.file.Files`, `javax.xml.stream.XMLEventReader`, and `javax.xml.stream.events.XMLEvent`. Cleanup order remains **`events.close()` before `source.close()`**.

### `InputStream` or `Reader`?

Both work:

~~~java
// Bytes: XML parser handles BOM/declaration and XML encoding.
XMLStreamReader fromBytes = factory.createXMLStreamReader(inputStream);

// Characters: caller already decoded bytes before passing to parser.
XMLStreamReader fromChars = factory.createXMLStreamReader(reader);
~~~

These two lines are **API illustrations**; each requires an open source, and the parser must be closed afterward. If an XML file has an `encoding="UTF-8"` declaration while the application creates a `Reader` using a different charset, data can be corrupted before StAX receives it. Using `InputStream` lets the XML parser honor the encoding declaration and BOM. `Reader` fits when the source is already Unicode characters or the charset is explicitly chosen at the I/O layer.

**Never** mistake `StringReader` for streaming directly from disk: a Java `String` is already materialized in RAM. In section 6's runnable example, `StringReader` merely tests lifecycle independently of the filesystem; in real systems, use `FileInputStream`/`BufferedReader`/HTTP streams per ownership contract.

## 4. Less Error-Prone Pattern: Wrapping the StAX Reader in a Small `AutoCloseable`

Java `try-with-resources` provides three helpful guarantees:

1. **Closes resources in reverse order of declaration**.
2. If creating a later resource throws, earlier resources already initialized still close.
3. If both the `try` body and resource closing throw, the body exception remains **primary** and close errors become **suppressed exceptions** (accessible via `getSuppressed()`).

We can define an adapter:

~~~java
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

record CursorLease(XMLStreamReader reader) implements AutoCloseable {
    @Override
    public void close() throws XMLStreamException {
        reader.close();
    }
}
~~~

Both `record` and `AutoCloseable` work on Java 17. This is a **compilable type** inside an appropriate Java file, requiring imports for `XMLStreamException` and `XMLStreamReader`. The adapter does not own the underlying `InputStream`, only the parser; the input is managed by the enclosing scope.

Reading a file with **a single resource list**:

~~~java
try (InputStream source = Files.newInputStream(file);
     CursorLease cursor =
             new CursorLease(factory.createXMLStreamReader(source))) {
    while (cursor.reader().hasNext()) {
        cursor.reader().next();
        // Process needed events.
    }
}
// Java closes CursorLease first, then closes InputStream.
~~~

This is an **in-method snippet**, requiring a securely configured `factory`, `file`, and imports. If `createXMLStreamReader` throws, Java automatically closes `source` because the earlier resource declaration succeeded. If both parsing and parser closing fail, the close error is attached to `getSuppressed()` of the primary error.

### Adapter for `EventReader`

~~~java
record EventLease(XMLEventReader reader) implements AutoCloseable {
    @Override
    public void close() throws XMLStreamException {
        reader.close();
    }
}
~~~

This class needs only imports for `XMLEventReader` and `XMLStreamException` and is used identically. Never **blindly cast** `XMLEventReader` to `AutoCloseable`, because the interface does not promise to implement it and runtime may throw `ClassCastException`.

### An Adapter Doesn't Have to Be a Separate Class

To avoid extra adapter types, you can declare an **`AutoCloseable` resource with a method reference**:

~~~java
try (InputStream source = Files.newInputStream(file)) {
    XMLStreamReader reader = factory.createXMLStreamReader(source);
    try (AutoCloseable cleanup = reader::close) {
        while (reader.hasNext()) {
            reader.next();
        }
    }
}
~~~

This is an **in-method snippet**, not a standalone file. Because `cleanup` is typed as `AutoCloseable`, `cleanup.close()` declares `throws Exception`; the enclosing method must declare `throws Exception` or handle the checked exception appropriately. The method reference merely captures the cleanup action and does not make `XMLStreamReader` implement `AutoCloseable`. When the source is borrowed, omit the outer try-with-resources for the source and leave it to the caller, while still closing the parser.

**The record adapter pattern** wins on type clarity, keeping `XMLStreamException` exact, and testing ownership; the method reference is a compact alternative when a codebase accepts `throws Exception` at the boundary.

## 5. Creation and Closing Order Across Multi-Layer I/O Pipelines

A pipeline can stack multiple layers:

~~~text
Files.newInputStream(path)     <- FileInputStream (file descriptor)
        │
        ▼
GZIPInputStream               <- decompression layer
        │
        ▼
InputStreamReader(UTF_8)       <- bytes -> Java chars (if any)
        │
        ▼
BufferedReader                <- buffer (if any)
        │
        ▼
XMLStreamReader               <- parser state
~~~

**Only the topmost I/O layer that the application actually owns needs to be closed in the proper scope to close wrapped layers down the chain**, provided each layer obeys delegate-closing contracts. Putting all layers in the same try-with-resources can trigger redundant delegate closes; avoid doing so if a source has special close semantics. Example with GZIP:

~~~java
try (InputStream gzip = new java.util.zip.GZIPInputStream(
        Files.newInputStream(file))) {
    XMLStreamReader xml = factory.createXMLStreamReader(gzip);
    try {
        while (xml.hasNext()) {
            xml.next();
        }
    } finally {
        xml.close();
    }
}
// gzip.close() closes the wrapped stream per GZIPInputStream contract.
~~~

This is an **in-method illustrative snippet** with `file`, `factory`, and checked exceptions handled or declared. If `GZIPInputStream`'s constructor throws after `Files.newInputStream(file)` already opened a stream, constructing it inline leaves cleanup on initialization failure unhandled. To protect the **construction failure path**, declare the raw stream as a resource first:

~~~java
try (InputStream raw = Files.newInputStream(file);
     InputStream gzip = new java.util.zip.GZIPInputStream(raw);
     CursorLease cursor = new CursorLease(
             factory.createXMLStreamReader(gzip))) {
    while (cursor.reader().hasNext()) {
        cursor.reader().next();
    }
}
// Closes: cursor -> gzip -> raw (raw may already have been closed by gzip).
~~~

**The second pattern guarantees the raw stream closes if the GZIP constructor or StAX parser fails.** `GZIPInputStream.close()` may already have closed `raw`; for standard Java file streams, repeated closing is generally idempotent, though for custom sources verify ownership to prevent unintended side effects from double-close.

### When Using HTTP Bodies, Sockets, ZIPs, or JDBC `SQLXML`

- **Java `HttpClient` with `BodyHandlers.ofInputStream()`:** the caller receives an `InputStream` for the HTTP response body and must close it when done. If a response/client framework defines its own resource owner, follow that API's lifecycle.
- **Sockets:** a reader may wrap socket input. Closing the source may close the connection or half-close it depending on the API. Only the socket owner should decide its lifetime; never close a shared connection after parsing one XML fragment.
- **ZIP/GZIP:** a single stream may represent an entire archive; close `ZipInputStream` once all ZIP work finishes. If the caller needs to iterate to the next entry, the parser must never close the underlying stream prematurely.
- **JDBC `SQLXML.getCharacterStream()`:** `SQLXML` is typically tied to a connection/transaction and has its own `free()`. Close the reader/stream, call `SQLXML.free()`, and manage JDBC `ResultSet`/`Statement`/`Connection` per owner; never cache the stream past the transaction.
- **Message queue / object storage SDKs:** a payload stream accompanies a response/message handle that the SDK may require closing or acking. StAX parser cleanup **does not replace** the SDK's ack/nack/transaction completion.

**Closing I/O can have effects beyond freeing memory**: on a network stream it can abort a request or stop the caller from reading further, so ownership is part of the **business/API contract**, not just a "performance optimization."

## 6. Complete Java 17+ Program: Tracking When Parser and I/O Sources Close

This pure-JDK example requires **no Maven, real files, database, or network**. We create sources that track `close()`:

- `TrackedReader` extends `StringReader` and records when it is closed.
- `TrackedInputStream` extends `ByteArrayInputStream` to track closing of the byte stream.
- `TrackedOutputStream` tracks XML output closing.
- `CursorLease`, `EventLease`, and `WriterLease` implement `AutoCloseable`, wrapping `close()` for the three StAX interfaces.
- `readCursor()` stops parsing early on the first item, closing the StAX cursor first and the `Reader` afterward.
- `readEvents()` also stops **before EOF** to demonstrate `XMLEventReader.close()` does not take over closing the `InputStream`.
- `readMalformed()` intentionally feeds invalid XML to the parser, proving errors do not leak the source.
- `writeOutput()` shows `XMLStreamWriter.close()` leaves `OutputStream` open while `writeCharacters` escapes XML text.
- The factory uses only modern APIs, forbidding DTDs/external entities and external DTD access.

This tests **OpenJDK 24.0.2's default StAX provider**, Java 17 compatible. Exact details across providers may vary, especially when parsing through EOF; however, I/O ownership responsibilities do not change.

Create the file **`StaxResourceDemo.java`** with the full code:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLEventReader;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;
import javax.xml.stream.events.XMLEvent;

public final class StaxResourceDemo {
    private static final String XML =
            "<items><item>A &amp; B</item><item>Ti\u1EBFng Vi\u1EC7t \uD83D\uDE00</item></items>";

    static final class TrackedReader extends StringReader {
        private boolean closed;
        TrackedReader(String value) { super(value); }
        @Override public void close() {
            closed = true;
            super.close();
        }
        boolean closed() { return closed; }
    }

    static final class TrackedInputStream extends ByteArrayInputStream {
        private boolean closed;
        TrackedInputStream(byte[] bytes) { super(bytes); }
        @Override public void close() throws IOException {
            closed = true;
            super.close();
        }
        boolean closed() { return closed; }
    }

    static final class TrackedOutputStream extends ByteArrayOutputStream {
        private boolean closed;
        @Override public void close() throws IOException {
            closed = true;
            super.close();
        }
        boolean closed() { return closed; }
    }

    // StAX API interfaces do not implement AutoCloseable in Java 17.
    // These small leases allow reverse-order try-with-resources cleanup.
    static final class CursorLease implements AutoCloseable {
        final XMLStreamReader reader;
        CursorLease(XMLStreamReader reader) { this.reader = reader; }
        @Override public void close() throws XMLStreamException { reader.close(); }
    }

    static final class EventLease implements AutoCloseable {
        final XMLEventReader reader;
        EventLease(XMLEventReader reader) { this.reader = reader; }
        @Override public void close() throws XMLStreamException { reader.close(); }
    }

    static final class WriterLease implements AutoCloseable {
        final XMLStreamWriter writer;
        WriterLease(XMLStreamWriter writer) { this.writer = writer; }
        @Override public void close() throws XMLStreamException { writer.close(); }
    }

    static XMLInputFactory secureFactory() {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External XML resource forbidden");
        });
        return factory;
    }

    static void readCursor() throws XMLStreamException {
        TrackedReader input = new TrackedReader(XML);
        try (input) {
            try (CursorLease lease = new CursorLease(
                    secureFactory().createXMLStreamReader(input))) {
                XMLStreamReader reader = lease.reader;
                while (reader.hasNext()) {
                    if (reader.next() == XMLStreamConstants.START_ELEMENT
                            && "item".equals(reader.getLocalName())) {
                        System.out.println("cursor first item: " + reader.getElementText());
                        break;
                    }
                }
            }
            System.out.println("cursor close leaves Reader open: " + !input.closed());
        }
        System.out.println("Reader closed after scope: " + input.closed());
    }

    static void readEvents() throws Exception {
        TrackedInputStream input = new TrackedInputStream(
                XML.getBytes(StandardCharsets.UTF_8));
        try (input) {
            try (EventLease lease = new EventLease(
                    secureFactory().createXMLEventReader(input))) {
                int consumed = 0;
                while (lease.reader.hasNext()) {
                    XMLEvent event = lease.reader.nextEvent();
                    if (event.isStartElement()
                            && "item".equals(event.asStartElement()
                                    .getName().getLocalPart())) {
                        consumed++;
                        break; // Stop before EOF; main purpose is close ownership.
                    }
                }
                System.out.println("event items consumed: " + consumed);
            }
            System.out.println("event close leaves InputStream open: " + !input.closed());
        }
        System.out.println("InputStream closed after scope: " + input.closed());
    }

    static void readMalformed() throws XMLStreamException {
        TrackedReader input = new TrackedReader("<items><item>broken</items>");
        boolean rejected = false;
        try (input) {
            try (CursorLease lease = new CursorLease(
                    secureFactory().createXMLStreamReader(input))) {
                while (lease.reader.hasNext()) {
                    lease.reader.next();
                }
            } catch (XMLStreamException malformed) {
                rejected = true;
            }
        }
        System.out.println("malformed XML rejected: " + rejected);
        System.out.println("malformed source closed: " + input.closed());
    }

    static void writeOutput() throws Exception {
        TrackedOutputStream output = new TrackedOutputStream();
        try (output) {
            try (WriterLease lease = new WriterLease(
                    XMLOutputFactory.newDefaultFactory()
                            .createXMLStreamWriter(output, "UTF-8"))) {
                XMLStreamWriter writer = lease.writer;
                writer.writeStartDocument("UTF-8", "1.0");
                writer.writeStartElement("items");
                writer.writeStartElement("item");
                writer.writeCharacters("A & B");
                writer.writeEndElement();
                writer.writeEndElement();
                writer.writeEndDocument();
                writer.flush();
            }
            System.out.println("writer close leaves OutputStream open: " + !output.closed());
            System.out.println("XML escaping valid: "
                    + output.toString(StandardCharsets.UTF_8).contains("A &amp; B"));
        }
        System.out.println("OutputStream closed after scope: " + output.closed());
    }

    public static void main(String[] args) throws Exception {
        readCursor();
        readEvents();
        readMalformed();
        writeOutput();
    }
}
~~~

Compile and run with JDK **17 or newer** in the file's directory:

~~~bash
javac --release 17 StaxResourceDemo.java
java StaxResourceDemo
~~~

**Exact stdout**, tested with **OpenJDK 24.0.2** using `--release 17`:

~~~text
cursor first item: A & B
cursor close leaves Reader open: true
Reader closed after scope: true
event items consumed: 1
event close leaves InputStream open: true
InputStream closed after scope: true
malformed XML rejected: true
malformed source closed: true
writer close leaves OutputStream open: true
XML escaping valid: true
OutputStream closed after scope: true
~~~

### Reading the Results Correctly

- `cursor first item: A & B`: the parser decodes `&amp;` to `&`. The demo stops early before EOF because the goal is proving cleanup when **not** reading to completion.
- `cursor close leaves Reader open: true`: right after closing the StAX cursor, the `StringReader` source remained open in the test. Upon exiting the source's scope, `Reader closed after scope: true`.
- `event items consumed: 1`: the event reader also stops at the first item rather than reading through `END_DOCUMENT`. `XMLEventReader.close()` does not close the `InputStream` in this test scenario; the **outer scope** closes the `InputStream`.
- If you modify the demo to read **to EOF**, the source state right before the outer close may differ because providers are allowed to manage buffers/decoders and may close the source upon reaching the end. Do not treat the intermediate boolean as a portable contract.
- `malformed XML rejected: true`: the parser detects invalid XML nesting. `malformed source closed: true` proves cleanup executes even when parsing throws.
- `writer close leaves OutputStream open: true`: the StAX writer closes first while the destination stream stays open so its bytes can still be inspected. `OutputStream closed after scope: true` confirms the caller owns and closes the output.
- `XML escaping valid: true`: the writer escapes `&` when writing XML text. Closing the I/O source must never substitute for finishing XML structure (omitting `writeEndElement` leaves broken output).
- `TrackedInputStream`, `TrackedReader`, and `TrackedOutputStream` are **testing classes**, not production utilities. They only record `close()` calls on Java objects; they do not verify external XML drivers or real network sockets.
- `finally` in Java closes both parser and source; try-with-resources adapters additionally preserve cleanup failures as suppressed exceptions if the body already failed.

### An Important Limitation of the Demo

`readCursor()` and `readEvents()` intentionally stop after the first item to highlight ownership and cleanup. When untrusted XML requires **the whole document to be well-formed**, stopping early means the rest has not been checked. In production, either parse and validate to the end before committing data, or design staging/transactions per business policy. Never trigger payments or irreversible changes after reading only the first item of unvalidated XML.

## 7. Early Stop, Parse Failures, and Request Cancellation: Cleanup Must Still Run

### Early Return or `break`

A helper method parsing one item and returning:

~~~java
static String firstTitle(XMLStreamReader xml) throws XMLStreamException {
    while (xml.hasNext()) {
        if (xml.next() == XMLStreamConstants.START_ELEMENT
                && "title".equals(xml.getLocalName())) {
            return xml.getElementText();
        }
    }
    return null;
}
~~~

This is a Java helper in a class. If the caller created `xml` inside a try-with-resources **adapter**, returning from the helper does not close the parser immediately; once the caller's scope exits, both parser and source close. Never put source-closing responsibility inside `firstTitle` if it receives a **borrowed parser** owned by the caller.

### Malformed XML

`xml.next()` can throw `XMLStreamException` when the document is not well-formed, a DTD is blocked, or the parser hits an I/O failure. Both parser and source must still close:

~~~text
Input source OPEN
     |
StAX parser created
     |
parse next() throws XMLStreamException
     |
try-with-resources adapter closes parser
     |
try-with-resources closes InputStream
     |
Exception propagates with close failures suppressed
~~~

Never catch `XMLStreamException` and return a "partially successful" object when business rules require document integrity. If the source is an HTTP upload, return a validation failure and close/cancel the body stream per framework rules; never leave connections or requests holding resources indefinitely.

### `close()` Can Also Fail

If both an XML parsing exception and `InputStream.close()` throw, try-with-resources preserves the primary error and attaches the close error to `Throwable.getSuppressed()`. When loggers inspect the chain, you can distinguish an invalid-XML parse error from a close failure. With a plain `finally`, the cleanup exception can mask the parse exception; this is why adapters pay off when managing multiple resources.

~~~java
static void logFailure(Exception ex) {
    System.err.println("Primary type: " + ex.getClass().getSimpleName());
    for (Throwable suppressed : ex.getSuppressed()) {
        System.err.println("Cleanup type: "
                + suppressed.getClass().getSimpleName());
    }
}
~~~

This is an illustrative method inside a class. Production needs controlled logging that avoids printing XML, URIs, tokens, or sensitive data. `getSuppressed()` may contain multiple errors (closing the StAX reader, closing the `InputStream`). Never write `catch (Exception e) { }` swallowing parse or close errors just to "ensure closing."

### Factory Fails When Creating Reader

Right:

~~~java
try (InputStream input = Files.newInputStream(file)) {
    XMLStreamReader xml = factory.createXMLStreamReader(input);
    try {
        // Parse...
    } finally {
        xml.close();
    }
}
~~~

Wrong:

~~~java
InputStream input = Files.newInputStream(file);
XMLStreamReader xml = factory.createXMLStreamReader(input);
// If factory throws XMLStreamException before entering try/finally,
// input may never be closed.
try {
    // Parse...
} finally {
    xml.close();
    input.close();
}
~~~

Both snippets are in-method illustrations requiring imports and checked exception handling. Whenever code acquires a resource **outside** a cleanup scope, a construction failure can leak that resource. Always create the StAX reader inside the scope already protecting the source.

### Cancellation / Interruption

When a request times out or a thread is interrupted, code can stop calling `next()`. Setting a timeout alone does not close a StAX reader automatically. Keep resource scopes tied to the request or worker task lifecycle. For blocked network I/O, you also need transport-level timeouts/cancellation; `XMLStreamReader.close()` **is not** a cancellation mechanism across all HTTP/socket providers.

**Never rely on `finalize()` or GC to close** files/sockets: GC makes no guarantee on when resources are released. Close I/O resources in explicit scopes with proper error handling.

## 8. Borrowed Streams: When NOT to Close the Source

Sometimes a parsing method merely **borrows** a `Reader` or `InputStream`:

- A CLI reads multiple commands from `System.in`.
- A framework keeps a stream open across multiple subdocuments or protocol layers.
- A `ZipInputStream` is positioned at the current entry while the caller needs to read the next entry.
- A multiplexed socket connection or server-framework-managed stream.
- A `Reader` shared within a larger task whose ownership belongs to the caller.

If a helper accepts an `InputStream` from a caller, establish an explicit contract:

~~~java
// Contract: helper closes the StAX parser it creates;
// it does not directly close the caller-supplied InputStream.
// The caller governs input's lifetime.
static void parseBorrowed(InputStream input) throws XMLStreamException {
    XMLStreamReader xml = secureInputFactory().createXMLStreamReader(input);
    try {
        while (xml.hasNext()) {
            xml.next();
        }
    } finally {
        xml.close();
    }
}
~~~

This is an illustrative snippet inside a class requiring `secureInputFactory()`. **Practical warning:** Javadoc for `close()` says it does not close the input source, yet some providers reaching EOF may close the I/O source during parsing. If the caller strictly needs the stream afterward, this helper signature alone cannot guarantee that across **every** provider.

### Non-Closing Wrapper When the Caller Must Keep the Stream

When closing the caller's `InputStream` is forbidden, wrap it to **block `close()` calls from reaching the underlying delegate**:

~~~java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

static InputStream nonClosing(InputStream borrowed) {
    return new FilterInputStream(borrowed) {
        @Override public void close() throws IOException {
            // Do not close the borrowed source; caller owns it.
        }
    };
}
~~~

This is a compilable Java helper. Usage:

~~~java
InputStream safeView = nonClosing(borrowedInput);
XMLStreamReader xml = secureInputFactory().createXMLStreamReader(safeView);
try {
    // Process XML per protocol.
} finally {
    xml.close();
}
// Do not close borrowedInput; caller closes when all work finishes.
~~~

This is an in-method snippet with `borrowedInput` provided by the caller. **Caveat:** the wrapper prevents `close` propagation only; it **does not** stop the parser from reading ahead or consuming bytes belonging to a subsequent document. Before parsing concatenated XML messages on a shared stream, enforce proper **framing** (length prefix, bounded stream, or protocol parser), because StAX may read past the point the caller intended. Never use a non-closing wrapper to hide cleanup responsibility; the ultimate owner must still close the source.

**Never** use `try (InputStream in = System.in)` if the application needs to read `stdin` after the method, because try-with-resources will close `System.in`. For borrowed resources, close the **parser** within scope, while only the owner closes the I/O source.

## 9. Security When Opening and Closing Readers: Not Just Cleanup

Properly closing resources prevents descriptor leaks, yet **does not defend against XXE**. For untrusted XML, configure the parser **before** calling `createXMLStreamReader` or `createXMLEventReader`.

~~~java
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamException;

static XMLInputFactory secureInputFactory() {
    XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
    factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
    factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
    factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
        throw new XMLStreamException("External resource not allowed");
    });
    return factory;
}
~~~

This is a valid Java 17+ method inside a class. `newDefaultFactory` picks the JDK's built-in default provider; if an app uses `newFactory` and provider discovery, test security properties on the **actual implementation**.

Four distinct responsibilities:

1. `SUPPORT_DTD=false`: requests the parser not to support DTD processing.
2. `IS_SUPPORTING_EXTERNAL_ENTITIES=false`: requests not resolving external parsed entities.
3. `ACCESS_EXTERNAL_DTD=""`: forbids external DTD/entity protocols per JAXP external-access policy.
4. `setXMLResolver(...)`: fails closed if the parser asks the application's resolver to fetch an external resource.

The JAXP Security Guide for Java SE 25 notes that StAX **does not use `FEATURE_SECURE_PROCESSING` in the same way DOM/SAX/Transformer do**; use StAX properties and external-access restrictions alongside resource limits. If a provider does not support a required security property and throws `IllegalArgumentException`, **never silently ignore it** and parse untrusted XML.

### Resource Limits Go Hand in Hand with Ownership

Close early when limits are exceeded:

- Limit **input bytes/characters**, element nesting depth, attribute count, and total element count.
- Avoid unbounded `getElementText()` on massive text nodes.
- Enforce **deadlines and I/O timeouts** when the source is HTTP/network; closing and cancellation belong to transport.
- Block DTD/entity expansion/XXE and cap parser processing work.
- Cap the number of records retained in RAM; StAX streaming does not help if code collects every item into an unbounded `List`.
- Separate parsing/validation from side effects; stopping early leaves the remainder unverified for well-formedness.

A system can **close all resources cleanly and still fall victim to an XML bomb before reaching `close()`**. Security and liveness must therefore be designed together.

## 10. Closing Writers and Output Destinations — Symmetric Rules with Subtle Differences

A StAX writer is not a reader, yet the **separate owner** principle is similar:

~~~java
try (OutputStream output = Files.newOutputStream(file)) {
    XMLStreamWriter xml = XMLOutputFactory.newDefaultFactory()
            .createXMLStreamWriter(output, "UTF-8");
    try {
        xml.writeStartDocument("UTF-8", "1.0");
        xml.writeStartElement("note");
        xml.writeCharacters("Tiếng Việt & XML");
        xml.writeEndElement();
        xml.writeEndDocument();
        xml.flush();
    } finally {
        xml.close();
    }
}
// File OutputStream is closed by the caller.
~~~

This is an in-method illustrative snippet; `file` must be provided, with imports for `OutputStream`/`Files`/`XMLOutputFactory`/`XMLStreamWriter`. Per Javadoc, `XMLStreamWriter.close()` **must not close the underlying output stream**; close `OutputStream` separately. `writeEndDocument()` finishes markup and `flush()` pushes writer buffers down to the output mechanism; **closing the stream never replaces completing the XML document**.

For `XMLEventWriter.close()`, documentation only specifies freeing writer resources without phrasing the exact "must not close underlying" rule of `XMLStreamWriter`. Therefore applications must still manage output ownership and test their chosen library/provider rather than assuming every writer implementation behaves identically across all EOF/close paths.

**Encoding:** when calling `XMLOutputFactory.createXMLStreamWriter(OutputStream, "UTF-8")`, output encoding is configured at the factory method. The `writer.writeStartDocument("UTF-8", "1.0")` argument is only the XML declaration; do not expect a `"UTF-8"` declaration to fix an `OutputStreamWriter` actually encoding with a different charset. With `Writer`-based output, the caller owns encoding characters into bytes.

## 11. Resource Ownership When Nesting Parsers, Transformers, and `SQLXML`

An application may combine StAX with processing layers:

~~~text
HTTP response / SQLXML / file / ZIP
        |
   InputStream / Reader  (explicit owner)
        |
 XMLInputFactory + StAX Reader
        |
   StAXSource / Transformer / Validator
        |
    DOMResult / StreamResult
        |
 OutputStream / Writer (explicit owner)
~~~

Each layer has its own contract. **`StAXSource`** is merely an adapter feeding an `XMLStreamReader` or `XMLEventReader` into a JAXP `Transformer`; it **does not give the input new resource ownership**. Know how far the `Transformer`/`Validator` consumes the reader, whether it closes anything, and keep parser/source scopes alive until processing finishes.

### Example with JDBC `SQLXML`

~~~java
SQLXML sqlxml = rs.getSQLXML("payload");
if (sqlxml != null) {
    try {
        try (Reader characters = sqlxml.getCharacterStream()) {
            XMLStreamReader xml = secureInputFactory()
                    .createXMLStreamReader(characters);
            try {
                while (xml.hasNext()) {
                    xml.next();
                }
            } finally {
                xml.close();
            }
        }
    } finally {
        sqlxml.free();
    }
}
~~~

This is an **in-method illustrative snippet** with `ResultSet rs` positioned on a valid row, requiring imports for `java.sql.SQLXML`/`java.io.Reader`/`XMLStreamReader` and `SQLException`/I/O/`XMLStreamException` handling. `SQLXML` has one-shot state: after `getCharacterStream()`, do not call `getSource()`/`getString()` on the same instance. `SQLXML.free()` releases `SQLXML`-specific resources and **does not close the JDBC connection/transaction**. `SQLXML` does not implement `AutoCloseable`; use `finally`.

Cleanup order is: **StAX reader → character stream → `SQLXML.free()` → JDBC `ResultSet`/`Statement`/`Connection`** per owner, within the transaction that produced the source. If `getCharacterStream` returns `null`/unsupported or the driver uses another logical pointer, verify and follow driver documentation. Never carry a reader or `SQLXML` outside a closed transaction scope and keep parsing.

### When a Framework Owns the Source

A framework may pass an `InputStream` and expect your callback to return **without closing** the source. In that case, the helper must honor the contract—closing the parser it created without closing the framework stream if the framework reuses it. If the framework API explicitly requires the callback **to close** the resource, follow that documentation. There is no universal rule that "receiving an `InputStream` always means you close it" without knowing ownership.

## 12. Common Mistakes and Misconceptions

| Misconception | Real Problem | Fix |
| --- | --- | --- |
| "`XMLStreamReader.close()` also closes the file." | Javadoc gives no such guarantee; file descriptors can leak | Close `InputStream`/`Reader` independently |
| "`XMLEventReader.close()` definitely closes the HTTP body." | No portable guarantee | Caller manages body/source scope |
| "Closing only `InputStream` is enough." | Parser holds its own buffers/resources | Close the StAX reader too |
| "Any closing order works." | Parser may need source during cleanup | Close parser first, source second |
| "`Reader` is `AutoCloseable`, so `XMLStreamReader` is too." | Different interfaces | Use `finally` or an `AutoCloseable` adapter |
| "`try (XMLStreamReader xml = ...)` compiles." | `XMLStreamReader` does not implement `AutoCloseable` | Wrap in `CursorLease`/`AutoCloseable` |
| "Stopping via `break` needs no `close`." | Parser and I/O still need cleanup | Scope cleanup across early exits too |
| "Malformed XML auto-closes all streams." | Not guaranteed across providers/error paths | Clean up with `try/finally` or TWR |
| "If `factory.createXMLStreamReader` throws, input auto-closes." | False if input was opened outside the scope | Open input in try-with-resources before creating reader |
| "`finally` always preserves the original parse exception." | Cleanup exception can mask primary error | Use TWR adapter + suppressed exceptions |
| "A resource at EOF is guaranteed still open." | Provider may close source at EOF | Do not rely on intermediate state |
| "`Parser.close()` can cancel any network read." | Timeouts/cancellation belong to transport and provider | Set dedicated deadlines and I/O timeouts |
| "`System.in` can go in try-with-resources like a file." | Closes shared `stdin` | Define ownership and borrowed boundaries |
| "A non-closing wrapper prevents read-ahead." | It only stops `close` propagation | Enforce framing/bounded streams per protocol |
| "Closing GZIP wrapper handles constructor failures." | Raw stream leaks if constructor throws before `try` | Declare raw stream first in TWR |
| "Closing XML stream means the XML is valid." | Early stop never checked the suffix | Validate the full document before committing if needed |
| "`XMLStreamWriter.close()` closes `OutputStream`." | Javadoc requires not closing destination source | Close output separately |
| "Just closing the writer guarantees well-formed XML." | Closing tags may still be missing | Call `writeEndElement`/`writeEndDocument` and test round-trip |
| "Close never fails." | `XMLStreamException`/`IOException` can still happen | Propagate, log suppressed metadata |
| "Proper closing alone prevents XXE." | XXE happens **during parsing**, before cleanup | Harden factory, limit resources |
| "All providers share identical EOF semantics." | Implementation differences | Test real JDK/provider and enforce clear ownership |

## 13. Checklist and Testing

### Implementation Checklist

1. **Who owns the input source?** Opened by caller (owned) or supplied by framework (borrowed)?
2. **What is the source?** `FileInputStream`, `Reader`, `BufferedReader`, network body, ZIP, `SQLXML` stream?
3. **Who owns the StAX reader?** Whichever module calls `createXMLStreamReader`/`createXMLEventReader` is usually responsible for closing it.
4. **Is the parser created inside the source's scope?** Ensure construction failures cannot leak the source.
5. **What is the close order?** StAX reader first, I/O source second.
6. **Do early stops and parse failures clean up?** Test `break`, `return`, malformed XML, and consumer exceptions.
7. **Are close failures handled?** Preserve primary exceptions and suppressed errors.
8. **Must a borrowed source stay open?** If so, define the contract, check read-ahead/provider behavior, and use a wrapper if needed.
9. **Is there a DTD/XXE policy?** Configure before parsing, block external access, set a policy resolver.
10. **Are there input size/depth/time limits?** Resource limits do not replace cleanup.
11. **Is an output writer used?** Flush/finish XML, close writer, then close output stream.
12. **Tested on the real JDK/provider?** Do not rely on incidental parser behavior at EOF.
13. **Using `SQLXML`/HTTP responses?** Include source-specific lifecycle cleanup required by that API.
14. **Avoiding committing invalid partial XML?** Define early-stop semantics and validation boundaries.

### Test Matrix

| Scenario | Expected Invariant |
| --- | --- |
| Well-formed XML read completely | Both parser and source cleaned up by owner |
| Stop at first item | Both parser and source still cleaned up |
| Malformed XML mid-stream | Appropriate exception; no leaked source |
| DTD blocked | No file/network read; cleanup still runs |
| Factory fails creating parser | Previously opened source still closes |
| `Parser.close()` throws `XMLStreamException` | Caller receives/logs error; source still closes |
| `InputStream.close()` throws `IOException` | Cleanup exception retained without masking parse error |
| `XMLStreamReader.close()` on owned source | Do not rely on it to close `InputStream` |
| `XMLEventReader` through EOF | Do not assert source remains open right before outer cleanup |
| Borrowed `System.in` | Helper does not close `System.in` |
| Non-closing borrowed wrapper | Caller retains close ownership; does not block read-ahead |
| GZIP/ZIP/multipart source | Proper ownership and close chains |
| `SQLXML` character stream | StAX reader, character `Reader`, `SQLXML.free()`, and JDBC resources all cleaned up |
| `XMLStreamWriter` output | Writer closes; output stream closed by caller |
| Exceptions closing both parser and stream | Primary error + suppressed errors preserved |
| 10,000 file-input iterations | No continuous growth in open file descriptors/sockets |

### How to Measure Leaks

Do not look solely at `System.gc()` or heap charts. For files/networks, track open file handles/descriptors, active HTTP sockets, pool pending requests, I/O timings, and memory buffers. In unit tests, `TrackedReader`/`TrackedInputStream` like the demo work well. In integration tests, use temp files, socket endpoints, or HTTP mocks to measure real cleanup. Keep high-iteration leak tests in isolated environments; never spam external services to test leaks.

## 14. Self-Check Questions

1. **Does `XMLStreamReader.close()` close the underlying `InputStream` per Javadoc?** No.
2. **Does `XMLEventReader.close()` guarantee closing the underlying `Reader`?** No.
3. **Then who closes the I/O source?** The source owner, usually the method that opened it.
4. **Who closes the StAX reader?** The component that created/owns the parser, once processing finishes.
5. **What is the safe close order?** StAX parser first, I/O source second.
6. **Can `XMLStreamReader` be placed directly in try-with-resources?** No, the interface does not implement `AutoCloseable`.
7. **What is a clean pattern that preserves suppressed exceptions?** Wrap the parser in an `AutoCloseable` adapter and use try-with-resources.
8. **What happens if `createXMLStreamReader` throws?** When the source is opened in TWR, Java still closes the source.
9. **What happens if `xml.next()` throws `XMLStreamException`?** Parser and source cleanup still executes via `try/finally` or TWR.
10. **If parser close also fails, what happens to the parse exception?** TWR keeps the parse error as primary and close failures as suppressed.
11. **Should `System.in` be closed after each XML snippet?** No if `stdin` is still needed; respect ownership.
12. **What does a non-closing wrapper protect against?** Prevents `close` from propagating to a borrowed stream; does not prevent parser read-ahead.
13. **Does reading to EOF prove the source is still open?** No; a provider may close the source upon finishing.
14. **Does StAX automatically block DTD/XXE?** Never assume so; configure a secure `InputFactory`.
15. **Can parsing the first item prove the whole document is valid?** No.
16. **Does `XMLStreamWriter.close()` close the underlying `OutputStream`?** No, per Javadoc.
17. **If the source is a GZIP wrapper, does closing it close the raw stream?** Per `GZIPInputStream` contract yes, yet still guard construction failures via a separate TWR raw resource.
18. **If the source is JDBC `SQLXML`, what additional cleanup is needed?** Reader/stream, `SQLXML.free()`, and JDBC transaction/resources per owner.
19. **Can a `Reader`/`Stream` be re-parsed after StAX close?** Never assume so; the provider may have consumed or closed the source, and stream position has advanced.
20. **Why not use GC/`finalize` instead of `close`?** There is no guarantee on when file/socket handles are freed.
21. **Can huge XML inputs still OOM despite proper closing?** Yes, if parsing/memory expansion occurs before close or the app accumulates data.
22. **Which exit paths should be tested?** EOF, `break`, `return`, factory failure, malformed XML, close failure, and cancellation.

## 15. Current Official Documentation

- [Java SE 25 — XMLStreamReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): `close()` does not close underlying input source, cursor events, `next()`/`hasNext()`.
- [Java SE 25 — XMLEventReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLEventReader.html): `close()` does not close underlying input source, `nextEvent()`/`peek()`.
- [Java SE 25 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): `close()` must not close underlying output, `flush()`, and XML structure.
- [Java SE 25 — XMLEventWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLEventWriter.html): close/flush contracts of the event writer.
- [Java SE 25 — XMLInputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): creating StAX readers from `InputStream`/`Reader`, DTD, and external entity policies.
- [Java SE 25 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): creating StAX writers from `OutputStream`/`Writer`.
- [Java SE 25 — XMLStreamException](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLStreamException.html): parse and cleanup failures, location information.
- [Java SE 25 — AutoCloseable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract and try-with-resources construct.
- [Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): StAX does not use FSP like DOM/SAX, security properties, external access, and resource limits.
- [Java SE 25 — java.sql.SQLXML](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLXML.html): `SQLXML` one-shot behavior and `free()` when XML comes from JDBC.
- [Java SE 25 — java.util.zip.GZIPInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/GZIPInputStream.html): cleanup of layered compression streams.

**Conclusion:** `XMLStreamReader.close()` and `XMLEventReader.close()` release **StAX parser** resources and do not replace closing the **`InputStream`/`Reader` you own**. Open the source in a protected scope, create the parser inside it, close the parser first and the source second (preferring an `AutoCloseable` adapter + try-with-resources to retain suppressed errors). Never close a borrowed stream by mistake, never rely on one provider's EOF behavior, and always combine cleanup with DTD/XXE restrictions, timeouts, and resource limits.
