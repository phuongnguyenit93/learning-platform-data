# SQLXML: getSource, setResult, and JAXP Integration in Modern JDBC

## 1. Problem Statement: XML from a Database Is More Than Just a String

When a Java system stores XML documents in a database, the application often needs to read the data to extract elements, inspect structure, transform content, or write new documents. XML can be read as a `String`, but that approach easily produces large intermediate strings, multiple encode/decode passes, and scattered XML processing code. JDBC provides the **`java.sql.SQLXML`** interface and the **`getSource(Class<T>)`** / **`setResult(Class<T>)`** methods to integrate SQL XML data directly with **JAXP** — the Java API for XML Processing.

Two main directions:

- **Reading:** `ResultSet.getSQLXML(...)` → a readable `SQLXML` → `sqlxml.getSource(DOMSource.class)` or `StreamSource.class`/`SAXSource.class`/`StAXSource.class` → application analyzes/transforms XML.
- **Writing:** `Connection.createSQLXML()` → `xml.setResult(DOMResult.class)` or `StreamResult.class`/`SAXResult.class`/`StAXResult.class` → application builds XML document → `PreparedStatement.setSQLXML(index, xml)` → `executeUpdate()`.

**Two mandatory rules to remember:**

1. `Source` is an **input** for XML processing; `Result` is an **output destination**. `getSource` does not return a `Result` and `setResult` does not return a `Source`.
2. `SQLXML` has **single-read/single-write state** and a special resource lifecycle: it is not a String container you can reuse freely. After `free()`, it can no longer be read or written; with common JDBC drivers, XML access is also tied to the connection/transaction that created it.

Modern Java still supports SQLXML and JAXP: `SQLXML` belongs to the `java.sql` module, while `javax.xml.transform`, `javax.xml.parsers`, `javax.xml.stream`, `javax.xml.xpath`, and `org.w3c.dom` belong to `java.xml`. Do not change these packages to `jakarta.xml...`: these are Java SE APIs still in active use in **Java 17+**.

**Security plays a central role.** Untrusted XML may contain DTDs, external entities, or XSLT referencing external URLs, leading to **XXE**, SSRF, local file reads, or resource exhaustion. Calling `getSource(DOMSource.class)` and inspecting the DOM structure **does not prove the parser created by the JDBC driver was securely configured**. This lesson covers both the "convenient JAXP" path and the path of **configuring the parser yourself before parsing** when input is untrusted.

## 2. Classes and Packages to Distinguish

| Component | Package / Module | Role |
| --- | --- | --- |
| `SQLXML` | `java.sql` / `java.sql` | JDBC interface representing an SQL XML value |
| `Connection.createSQLXML()` | `java.sql.Connection` | Creates an empty SQLXML to **write** XML data |
| `ResultSet.getSQLXML(...)` | `java.sql.ResultSet` | Retrieves an existing SQLXML from an SQL column |
| `PreparedStatement.setSQLXML(i, xml)` | `java.sql.PreparedStatement` | Binds SQLXML to a SQL statement parameter |
| `Source` | `javax.xml.transform` / `java.xml` | Input abstraction for transform/XML processors |
| `Result` | `javax.xml.transform` / `java.xml` | Output destination abstraction for transform/XML processors |
| `DOMSource` / `DOMResult` | `javax.xml.transform.dom` | Connects to an in-memory DOM tree |
| `SAXSource` / `SAXResult` | `javax.xml.transform.sax` | Connects to a SAX callback stream |
| `StAXSource` / `StAXResult` | `javax.xml.transform.stax` | Connects to StAX event/stream APIs |
| `StreamSource` / `StreamResult` | `javax.xml.transform.stream` | Connects to `Reader`, `InputStream`, `Writer`, or `OutputStream` |
| `TransformerFactory` / `Transformer` | `javax.xml.transform` | Identity transform or XSLT |
| `DocumentBuilderFactory` | `javax.xml.parsers` | Configures DOM parser before parsing |
| `XMLInputFactory` | `javax.xml.stream` | Configures StAX pull parser |
| `XMLConstants` | `javax.xml` | Secure processing, external access restrictions |

**JAXP does not mean DOM alone.** DOM builds an in-memory tree, SAX reads via callbacks, StAX reads via pull events/streams, and XSLT/Transformer turns a `Source` into a `Result`. Choose based on data structure, random-access needs, and XML scale.

Pipeline example:

~~~text
                  JDBC / Database
                         |
               ResultSet.getSQLXML(...)
                         |
                  SQLXML (readable)
                         |
             getSource(DOMSource.class)
                         |
              DOM Document / XPath
                         |
                Transformer (JAXP)
                         |
                 DOMSource(Document)
                         |
                  StreamResult/DOMResult
                         |
                SQLXML.setResult(...)
                         |
             PreparedStatement.setSQLXML
                         |
                 Database SQL XML
~~~

**The diagram shows a conceptual flow; it does not mean you can call `getSource` and then `setResult` on the same SQLXML object.** Reading old data and writing new data typically use **two separate SQLXML objects** with independent states/lifecycles.

## 3. The `SQLXML.getSource(Class<T>)` API

Signature in Java SE 25:

~~~java
<T extends Source> T getSource(Class<T> sourceClass) throws SQLException;
~~~

The `sourceClass` parameter is the **class of the Source type you want to receive**. Minimum types required by Javadoc when a driver supports SQLXML:

~~~java
DOMSource    dom  = xml.getSource(DOMSource.class);
SAXSource    sax  = xml.getSource(SAXSource.class);
StAXSource   stax = xml.getSource(StAXSource.class);
StreamSource raw  = xml.getSource(StreamSource.class);
~~~

**The four lines above illustrate the overloads only** and **must not** be run sequentially on the **same** `xml` instance. Each line requires an SQLXML in an **unread readable** state, or a fresh lookup. The "read once" rule is not an optimization trick: it is SQLXML's **state contract**.

If `null` is passed to `getSource(null)`, JDBC may return a **vendor-chosen Source**. This is valid per the API, though you should not hard-cast to `DOMSource`/`StreamSource` without checking the runtime type. In apps requiring a specific type, pass `DOMSource.class` or the appropriate class.

### `DOMSource`

~~~java
SQLXML xml = rs.getSQLXML("payload_xml");
if (xml != null) {
    try {
        DOMSource source = xml.getSource(DOMSource.class);
        Document document = (Document) source.getNode();
        String root = document.getDocumentElement().getLocalName();
    } finally {
        xml.free();
    }
}
~~~

This is an **illustrative method snippet**, requiring `ResultSet rs` positioned on a valid row and imports `SQLXML`, `DOMSource`, `Document`. With a namespace-aware DOM, `getLocalName()` returns the local name; for XML without namespaces and certain other DOM sources, choose the appropriate call such as `getTagName()`.

**Benefits:** DOM suits lookups across many nodes, XPath, structural edits, or converting an existing tree to XML. **Limitations:** DOM typically requires memory proportional to the entire document and the driver may construct the Document **inside `getSource`**, before the app can apply parser security options.

### `SAXSource`

~~~java
SAXSource source = xml.getSource(SAXSource.class);
XMLReader reader = source.getXMLReader();
reader.setContentHandler(myContentHandler);
reader.parse(source.getInputSource());
~~~

This is an illustrative snippet requiring a still-readable `SQLXML xml` and an existing `ContentHandler`. SAX is **push/callback**: the handler receives `startElement`, `characters`, `endElement` and usually does not hold the whole document in RAM. The driver/JAXP may supply XMLReader and InputSource in an implementation-dependent way; check for nulls and consult driver docs if needed.

**Security:** configure the parser at the layer actually performing parsing, or prefer retrieving text/character stream and creating a hardened `XMLReader` first. If `getSource(SAXSource.class)` returns a pre-configured reader from the driver, do not assume it blocks DTD/XXE merely because you plan to attach a handler.

### `StAXSource`

~~~java
StAXSource source = xml.getSource(StAXSource.class);
XMLStreamReader stream = source.getXMLStreamReader();
// Process stream events; close XMLStreamReader when done if owned.
~~~

This is an illustrative snippet; the driver may return `XMLEventReader` instead of `XMLStreamReader` depending on the StAXSource kind; check the actual accessor and driver docs. StAX is a **pull parser**: the application calls `next()` and decides how to process events, making it suitable for large XML, yet **DTD/external entity policy** must still be configured before parsing untrusted documents.

### `StreamSource`

~~~java
StreamSource source = xml.getSource(StreamSource.class);
Reader reader = source.getReader();
// If driver provides a Reader: pass to a securely configured parser and close Reader.
~~~

`StreamSource` may carry a `Reader`, an `InputStream`, or a `systemId` depending on implementation. **Do not assume `getReader()` is always non-null.** If only `systemId` is present, a JAXP processor may attempt to open that URL; control schemes, resolvers, and external access policies. If only `InputStream` is present, parsing bytes directly requires proper XML encoding handling. For untrusted data with no usable stream channel, check official driver capabilities/fallbacks instead of letting a transformer fetch an uncontrolled URI.

### Conditional performance benefits

The `SQLXML` Javadoc notes that a database may store XML in an optimized form; using `getSource`/`setResult` **may** avoid steps that serialize to a text stream and re-parse. However, there is no guarantee every driver is faster with every Source/Result type. `DOMSource` can still consume large amounts of RAM; `StreamSource` and `StAXSource` can save memory if the driver truly streams. Measure on your real driver/DBMS, document sizes, and queries.

## 4. The `SQLXML.setResult(Class<T>)` API

Signature:

~~~java
<T extends Result> T setResult(Class<T> resultClass) throws SQLException;
~~~

Minimum `Result` types required by JDBC when a driver supports SQLXML:

~~~java
DOMResult    dom  = writableXml.setResult(DOMResult.class);
SAXResult    sax  = writableXml.setResult(SAXResult.class);
StAXResult   stax = writableXml.setResult(StAXResult.class);
StreamResult out  = writableXml.setResult(StreamResult.class);
~~~

**Warning:** The four calls here also **only illustrate individual choices** and must not be executed on the **same** `writableXml`. A writable SQLXML accepts **one write-channel selection**; after `setResult`, it transitions to not writable per the API, even though the application still needs to finish writing into the returned Result.

### `DOMResult`

~~~java
SQLXML newXml = connection.createSQLXML();
try {
    DOMResult result = newXml.setResult(DOMResult.class);
    result.setNode(document);
    // After completing DOM, bind newXml to PreparedStatement.
} finally {
    newXml.free();
}
~~~

This snippet is **illustrative only**: `connection`, `Document document`, and the actual JDBC statement must be set up, and you must **bind/execute before `free()`**—do not copy try/finally in a way that drops data. The driver might return a `DOMResult` with a pre-existing `Node`; in that case, do not assume calling `setNode` to replace the driver's target has identical semantics across vendors. Test the exact Result behavior returned by your driver.

In production code, a complete workflow must ensure:
1. Create SQLXML while connection is alive.
2. Select `setResult(DOMResult.class)` exactly once.
3. Populate a **well-formed XML Document** per driver contract.
4. Bind with `PreparedStatement.setSQLXML` and execute.
5. Call `free()` in `finally`, cleaning up Result/JAXP resources as needed.

### `SAXResult` and `StAXResult`

`SAXResult` has `getHandler()` returning a `ContentHandler` for receiving SAX events. `StAXResult` may hold an `XMLStreamWriter` or `XMLEventWriter` for writing XML events. Do not build a parser/serializer and wire it into a Result without checking which writer/handler it holds. For SAX, emit valid `startDocument/startElement/characters/endElement/endDocument` events; for StAX, complete/flush/close the writer per driver and ownership rules.

### `StreamResult`

~~~java
StreamResult sink = xml.setResult(StreamResult.class);
Transformer transform = safeTransformerFactory.newTransformer();
transform.transform(new DOMSource(document), sink);
if (sink.getWriter() != null) {
    sink.getWriter().close();
}
~~~

This is an **illustrative method snippet**, where `safeTransformerFactory` is a **securely configured** factory, `xml` is a writable SQLXML, and `document` is a Document. `StreamResult` may supply a `Writer`, an `OutputStream`, or a driver-provided output destination: handle whichever resource is actually present. The SQLXML Javadoc requires **all output streams to close before `execute()`**; follow the driver's flush/close sequence and never bind/execute with an unfinished output. Do not use `System.out` as the Result for an SQLXML meant for DB storage.

If `setResult(null)` is passed, the Result class is chosen by the vendor. For deterministic, testable code, prefer an explicit type.

## 5. Complete JDBC Flow: Reading Stored XML

A repository method reading SQL XML and converting it to DOM might look like:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;

public final class XmlReaderRepository {
    private final DataSource source;

    public XmlReaderRepository(DataSource source) {
        this.source = source;
    }

    public Document findDocument(long id) throws SQLException {
        String sql = "SELECT payload_xml FROM document_store WHERE id = ?";
        try (Connection connection = source.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) return null; // No row.
                SQLXML value = rows.getSQLXML(1);
                if (value == null) return null; // Row exists, SQL NULL.

                try {
                    DOMSource dom = value.getSource(DOMSource.class);
                    if (!(dom.getNode() instanceof Document document)) {
                        throw new SQLException("Driver did not return a Document node");
                    }
                    return document;
                } finally {
                    value.free();
                }
            }
        }
    }
}
~~~

This is a **Java 17 class that compiles** with the standard JDK, though it **does not run standalone**: it needs a real `DataSource`, a JDBC driver/database with an SQL XML column, SELECT permissions, and the corresponding `document_store` schema. The returned `Document` must be independent of the `SQLXML`/connection lifecycle per driver semantics; if the driver uses a lazily backed document, materialize/copy it while the connection is alive and test portability.

**Important on security:** `getSource(DOMSource.class)` fits when XML has already crossed a trust boundary and the driver configuration is verified; if XML can come from external parties, you need to **control the parser actually parsing the bytes**, typically via `getCharacterStream`/`getBinaryStream` with a hardened `DocumentBuilderFactory` or a driver-specific secure parsing contract. If the driver already parsed inside `getSource(DOMSource.class)`, checking DOCTYPE/DOM **afterward** may be too late to prevent XXE during parsing.

### SQL NULL differs from XML literals or an empty root

- `rows.next() == false`: **no row**, not the same as a row with SQL NULL.
- `rows.getSQLXML(...) == null`: row exists, column holds **SQL NULL**. Call `rows.wasNull()` right after the getter if confirmation is needed.
- XML text `<note/>`: a valid XML document with an empty root element, **not** SQL NULL.
- String `""`: **not a well-formed XML document** with a root element; the driver/DBMS may reject it—do not use it as "empty XML".
- `<note xsi:nil="true"/>`: XML data with an `xsi:nil` attribute per a schema/namespace; it **does not automatically become SQL NULL** in JDBC.

If the domain must distinguish no-row, SQL NULL, and empty XML document, use a structured result type (such as `Optional<Record>` with a nullable field or a sealed result) instead of returning `null` for both states.

## 6. Complete JDBC Flow: Writing `SQLXML` to the Database

One way to write using `setResult(StreamResult.class)` with a real JDBC connection:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;
import javax.xml.transform.Transformer;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import org.w3c.dom.Document;

public final class XmlWriterRepository {
    private final DataSource dataSource;

    public XmlWriterRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void insert(long id, Document document) throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            SQLXML value = connection.createSQLXML();
            try {
                StreamResult target = value.setResult(StreamResult.class);

                Transformer transform = XmlSecurity.safeTransformer();
                transform.transform(new DOMSource(document), target);

                if (target.getWriter() != null) target.getWriter().close();
                if (target.getOutputStream() != null) target.getOutputStream().close();

                String sql =
                        "INSERT INTO document_store (id, payload_xml) VALUES (?, ?)";
                try (PreparedStatement statement = connection.prepareStatement(sql)) {
                    statement.setLong(1, id);
                    statement.setSQLXML(2, value);
                    statement.executeUpdate();
                }
            } finally {
                value.free();
            }
        }
    }
}
~~~

**Illustrative class code**, requiring an `XmlSecurity.safeTransformer()` implemented per the security section below, a real JDBC driver/DBMS/schema, and lifecycle handling. It has no `main`; it is not a standalone runnable example. In apps using a transaction manager, do not manually commit or alter connection scope against the framework.

**Order matters:** `createSQLXML()` → `setResult()` → **complete and close output streams** → `setSQLXML()` → `executeUpdate()` → `free()`. Calling `free` before execute makes the object invalid. A driver may only detect malformed XML at `setSQLXML` or `executeUpdate` rather than immediately inside `setResult`.

**SQL type and driver:** `SQLXML` maps the SQL XML type; not every database/driver supports `Connection.createSQLXML` or XML column binding identically. PostgreSQL has its XML type and driver mappings; SQL Server has the `xml` type; other DBMSs have different naming/capabilities. Inspect `DatabaseMetaData`, driver version, SQL column type, feature support, and integration tests.

If `payload_xml` is SQL NULL, the explicit schema-aligned bind is:

~~~java
statement.setNull(2, java.sql.Types.SQLXML);
~~~

This is an illustrative snippet where `statement`'s second parameter is an SQL XML type. **Do not** use an empty `connection.createSQLXML()` assuming it equals SQL NULL: an unassigned XML can cause an error or invalid state. For applications using VARCHAR/CLOB columns storing XML text instead of an SQL XML type, the mapping/SQL type differs and `SQLXML` may not be supported.

## 7. `SQLXML` Lifecycle and State Machine — the Most Error-Prone Part

Java SE 25 Javadoc specifies **reading and writing XML content at most once** per SQLXML instance. Conceptual states:

~~~text
SQLXML from ResultSet: READABLE
      |
      +-- getSource() / getString() / getCharacterStream() / getBinaryStream()
      |          |
      |          v
      |      NOT READABLE
      |          |
      |          +--> free() --> FREED
      |
      +-- free() --> FREED

SQLXML from Connection.createSQLXML(): WRITABLE
      |
      +-- setResult() / setString() / setCharacterStream() / setBinaryStream()
      |          |
      |          v
      |      NOT WRITABLE (finish populating received Result/stream)
      |          |
      |          +--> setSQLXML + execute
      |          +--> free() --> FREED
      |
      +-- free() --> FREED
~~~

One getter call makes the object **not readable**; implementations may simultaneously make it **not writable**. One setter call makes the object **not writable**; implementations may simultaneously make it **not readable**. `free()` releases resources and renders the object **unreadable/unwritable**. Calling `free()` multiple times is a **no-op** per contract, while calling other methods after free throws `SQLException`.

| Operation | Valid/invalid |
| --- | --- |
| `xml.getSource(DOMSource.class)` exactly once | Valid if SQLXML is readable |
| Calling `xml.getString()` **after** `getSource()` | **Invalid per read-once state** |
| `xml.getSource(DOMSource.class)` then `getSource(StreamSource.class)` | **Invalid**; needs another XML object |
| `writable.setResult(StreamResult.class)` once, writing to returned Result | Valid write pattern |
| `writable.setResult(DOMResult.class)` a second time | **Invalid**; writable state already consumed |
| `writable.getString()` to "check" after `setResult` | **Not portable** and may violate state; test in a separate layer |
| `xml.free()` when finished | Releases resources; call in `finally` |
| Reading `xml.getSource` after `free()` | `SQLException` |
| Reading/sending SQLXML after connection/transaction ended | Not guaranteed; object may be a logical DB pointer |
| Sharing the same SQLXML across multiple threads | Incompatible with one-shot model; manage ownership |

**`SQLXML` does not implement `AutoCloseable`.** Thus it cannot be placed in try-with-resources like `Connection`; use `try/finally` and `free()`. Streams/Readers/Writers supplied by SQLXML **can be AutoCloseable** and must be closed per ownership, especially prior to JDBC `execute()`.

SQLXML is typically valid only within the **transaction duration** that created it; Javadoc notes drivers often store a logical pointer to XML rather than copying data. Do not cache SQLXML in a singleton, store it in an HTTP session, return it across a boundary after closing the connection, or process streams after commit without verifying driver behavior. If data must outlive the transaction, materialize content **safely and with size bounds** within the connection/transaction scope and convert to a DTO.

## 8. Standalone Java 17+ Program: Simulating `getSource` and `setResult`

To demonstrate **JAXP integration** without requiring learners to install a database, this program uses a `MemorySqlXml` class implementing `java.sql.SQLXML` for an **intentional subset** of the API:

- `getSource(DOMSource.class)` parses XML using a `DocumentBuilderFactory` with external access locked down and returns `DOMSource`.
- `getSource(StreamSource.class)` returns a `StreamSource` over `StringReader`; the caller controls the **secure parser**.
- `setResult(StreamResult.class)` returns a `StreamResult` backed by an in-memory writer; a JAXP identity transformer serializes DOM into it.
- `MemorySqlXml` enforces one-shot states and `free()`. Unimplemented APIs throw `SQLFeatureNotSupportedException`.
- Tests Unicode, XML escaping, DOM root, read-once/write-once, invalidation after free, and rejecting XML with an external-entity DTD.

**There is no database, JDBC driver, SQL INSERT, or server.** The output tests the Java XML/JDBC-interface contract; it **does not** claim a real driver returns the exact same DOM node kind, supports all Source/Result types identically internally, or enforces the fake's security policy.

Create **`SqlXmlJaxpDemo.java`** with the full code:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.Result;
import javax.xml.transform.Source;
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.OutputKeys;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;
import javax.xml.transform.stream.StreamSource;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class SqlXmlJaxpDemo {
    static Document parseSafely(Reader source) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newDefaultNSInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override public void fatalError(SAXParseException e) throws SAXException {
                throw e;
            }
        });
        return builder.parse(new InputSource(source));
    }

    static Transformer identityTransformer() throws Exception {
        TransformerFactory factory = TransformerFactory.newDefaultInstance();
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");
        Transformer transformer = factory.newTransformer();
        transformer.setOutputProperty(OutputKeys.OMIT_XML_DECLARATION, "yes");
        return transformer;
    }

    static final class MemorySqlXml implements SQLXML {
        private final String input;
        private StringWriter output;
        private boolean used;
        private boolean freed;

        MemorySqlXml(String xml) { this.input = xml; }
        MemorySqlXml() { this(null); }

        private void require(boolean correctMode) throws SQLException {
            if (freed || used || !correctMode)
                throw new SQLException("SQLXML not in the required state");
            used = true;
        }

        @Override public <T extends Source> T getSource(Class<T> type)
                throws SQLException {
            if (type != DOMSource.class && type != StreamSource.class)
                throw new SQLFeatureNotSupportedException("Demo supports DOM/Stream only");
            require(input != null);
            try {
                if (type == DOMSource.class) {
                    try (StringReader reader = new StringReader(input)) {
                        return type.cast(new DOMSource(parseSafely(reader)));
                    }
                }
                return type.cast(new StreamSource(new StringReader(input)));
            } catch (Exception e) {
                throw new SQLException("Invalid XML", e);
            }
        }

        @Override public <T extends Result> T setResult(Class<T> type)
                throws SQLException {
            if (type != StreamResult.class)
                throw new SQLFeatureNotSupportedException("Demo supports StreamResult only");
            require(input == null);
            output = new StringWriter();
            return type.cast(new StreamResult(output));
        }

        String demoSnapshot() throws SQLException {
            if (freed || output == null)
                throw new SQLException("No writable XML or already freed");
            return output.toString();
        }

        @Override public void free() { freed = true; output = null; }
        @Override public InputStream getBinaryStream() throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
        @Override public OutputStream setBinaryStream() throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
        @Override public Reader getCharacterStream() throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
        @Override public Writer setCharacterStream() throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
        @Override public String getString() throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
        @Override public void setString(String value) throws SQLException {
            throw new SQLFeatureNotSupportedException();
        }
    }

    public static void main(String[] args) throws Exception {
        String xml = "<note lang=\"vi\">Ti\u1EBFng Vi\u1EC7t &amp; \uD83D\uDE00</note>";
        Document document;

        MemorySqlXml readable = new MemorySqlXml(xml);
        try {
            DOMSource source = readable.getSource(DOMSource.class);
            document = (Document) source.getNode();
            System.out.println("DOM root: " + document.getDocumentElement().getTagName());
            System.out.println("DOM attribute: " + document.getDocumentElement().getAttribute("lang"));
            System.out.println("DOM Unicode text exact: "
                    + "Ti\u1EBFng Vi\u1EC7t & \uD83D\uDE00".equals(
                            document.getDocumentElement().getTextContent()));
            boolean secondReadRejected = false;
            try {
                readable.getSource(StreamSource.class);
            } catch (SQLException e) {
                secondReadRejected = true;
            }
            System.out.println("second read rejected: " + secondReadRejected);
        } finally {
            readable.free();
        }

        MemorySqlXml streamSqlXml = new MemorySqlXml(xml);
        try {
            StreamSource source = streamSqlXml.getSource(StreamSource.class);
            try (Reader reader = source.getReader()) {
                Document parsed = parseSafely(reader);
                System.out.println("StreamSource root: "
                        + parsed.getDocumentElement().getTagName());
            }
        } finally {
            streamSqlXml.free();
        }

        MemorySqlXml writable = new MemorySqlXml();
        try {
            StreamResult result = writable.setResult(StreamResult.class);
            identityTransformer().transform(new DOMSource(document), result);
            if (result.getWriter() != null) result.getWriter().close();
            String serialized = writable.demoSnapshot();
            System.out.println("StreamResult escaped ampersand: "
                    + serialized.contains("&amp;"));
            try (StringReader reader = new StringReader(serialized)) {
                System.out.println("StreamResult parsed root: "
                        + parseSafely(reader).getDocumentElement().getTagName());
            }

            boolean secondWriteRejected = false;
            try {
                writable.setResult(StreamResult.class);
            } catch (SQLException e) {
                secondWriteRejected = true;
            }
            System.out.println("second write rejected: " + secondWriteRejected);
        } finally {
            writable.free();
        }

        boolean freeInvalidated = false;
        try {
            writable.setResult(StreamResult.class);
        } catch (SQLException e) {
            freeInvalidated = true;
        }
        System.out.println("free invalidates: " + freeInvalidated);

        String dangerous = "<!DOCTYPE note [<!ENTITY xxe SYSTEM "
                + "\"file:///blocked.txt\">]><note>&xxe;</note>";
        boolean doctypeRejected = false;
        try (StringReader reader = new StringReader(dangerous)) {
            parseSafely(reader);
        } catch (SAXException e) {
            doctypeRejected = true;
        }
        System.out.println("DOCTYPE blocked: " + doctypeRejected);
    }
}
~~~

Compile and run in the file's directory on JDK 17 or later:

~~~bash
javac --release 17 SqlXmlJaxpDemo.java
java SqlXmlJaxpDemo
~~~

**Exact stdout** verified on **OpenJDK 24.0.2**, using `javac --release 17`:

~~~text
DOM root: note
DOM attribute: vi
DOM Unicode text exact: true
second read rejected: true
StreamSource root: note
StreamResult escaped ampersand: true
StreamResult parsed root: note
second write rejected: true
free invalidates: true
DOCTYPE blocked: true
~~~

### Explaining Each Key Part

1. `new MemorySqlXml(xml)` is a **simulated SQLXML in readable state**. It protects DOM parsing with JAXP settings. Real drivers may use different parser/streaming paths.
2. `getSource(DOMSource.class)` returns a DOM tree; root `note` has attribute `lang="vi"`. Actual read text is `Tiếng Việt & 😀`; entity `&amp;` has been parsed into `&`. Console prints booleans to avoid depending on terminal display encodings.
3. Attempting a second `getSource(StreamSource.class)` on the **same** object is rejected, illustrating read-once state.
4. **Another** `MemorySqlXml` produces a `StreamSource` with a Reader. The application invokes `parseSafely(reader)`, demonstrating you can configure the parser **before** processing the raw XML stream. A real driver's `StreamSource` might not always contain a Reader.
5. `new MemorySqlXml()` starts writable; `setResult(StreamResult.class)` returns the destination writer. A JAXP identity transformer writes the DOM to the writer.
6. The XML serializer escapes `&` in text to `&amp;`: verify by **XML semantics** rather than comparing bytes before/after transform. The serializer may add/omit the XML declaration, reorder attributes, or alter escaping while preserving equivalent XML content.
7. `demoSnapshot()` is a **fake-only method**, not a standard `SQLXML` interface method. It lets the lesson inspect written content **without violating the one-shot SQLXML contract** by calling `getString()` on an object just passed to `setResult`.
8. Calling `setResult` a second time is rejected; after `free()`, any further XML API call is rejected per the simulation. Real drivers add vendor-specific error/sqlstate details.
9. XML containing `DOCTYPE` with an external entity is rejected by the application-configured parser before any external resource access occurs. **Do not infer** that every `getSource(DOMSource.class)` of every driver automatically enforces this policy.

### Why simulate instead of "writing an XML JDBC driver"?

A real JDBC driver must support connections, prepareStatement, result metadata, SQL type mappings, DB wire protocols, transactions, and many other methods. This lesson tests only the two target APIs `getSource`/`setResult` together with JAXP components. To prove a real driver, run **integration tests** against a DB supporting SQLXML.

## 9. Secure JAXP Configuration: XXE, External DTD, XSLT, and Resource Limits

### 9.1. `FEATURE_SECURE_PROCESSING` is not enough without examining external access

Oracle JAXP Security Guide (Java 25) recommends:

- **Explicitly** enable `XMLConstants.FEATURE_SECURE_PROCESSING` on factories such as `DocumentBuilderFactory` and `TransformerFactory`.
- Set `XMLConstants.ACCESS_EXTERNAL_DTD`, `ACCESS_EXTERNAL_SCHEMA`, and `ACCESS_EXTERNAL_STYLESHEET` to **`""`** when no external protocol access is permitted.
- When business logic does not require DTDs, **disallow DTDs** completely. For DOM/SAX JDK parsers, feature `http://apache.org/xml/features/disallow-doctype-decl` can be used.
- Set **resource/processing limits** on document size, entity expansion, depth, attribute counts, XPath/XSLT complexity, and processing time.
- If a parser/Transformer does not support required security properties, **fail closed**: never silently ignore configuration errors and parse untrusted data.

Even though the JDK has many secure defaults, documentation notes external connections **are not necessarily disallowed if relying only on defaults**. Configuring factories explicitly is clearer. Also, resolvers/catalogs can actively supply resources that external access properties do not block: **control resolvers too**.

### 9.2. Creating a securely configured DOM parser

Excerpt from `parseSafely` in the runnable program:

~~~java
DocumentBuilderFactory factory = DocumentBuilderFactory.newDefaultNSInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

DocumentBuilder builder = factory.newDocumentBuilder();
Document doc = builder.parse(new InputSource(reader));
~~~

This is an **illustrative snippet** inside a method with `reader` permitted to throw checked exceptions; the full demo file includes a proper error handler so parser errors are not printed uncontrollably to the console. `newDefaultNSInstance()` uses the built-in default implementation with namespace processing enabled—helpful for avoiding arbitrary JAXP providers when the app wants the built-in JDK parser (Java 17+).

**Support note:** the disallow-doctype-decl feature uses a specific URI name and may not exist in **third-party parsers**. If the factory throws `ParserConfigurationException` or `IllegalArgumentException` when setting security properties, do not continue parsing untrusted XML with an improperly configured parser.

**Specifically:** this configuration only protects when **that configured DocumentBuilder actually parses the data**. If `getSource(DOMSource.class)` has already parsed beforehand, you cannot attach a DocumentBuilder after receiving `Document` to retroactively secure the prior parse.

### 9.3. Secure Transformer / XSLT

`TransformerFactory` can create an identity transform `newTransformer()` or an XSLT transform `newTransformer(stylesheetSource)`. When using untrusted input/XSLT:

~~~java
TransformerFactory factory = TransformerFactory.newDefaultInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

Transformer transform = factory.newTransformer();
transform.transform(source, result);
~~~

This is an illustrative snippet with `source` and `result` already present, requiring imports `TransformerFactory`, `Transformer`, `XMLConstants`; handle `TransformerException` and unsupported configuration. `newTransformer()` **without a stylesheet** performs an identity transform. `newTransformer(new StreamSource(xsltReader))` is real XSLT; control stylesheet sources, `xsl:include`, `xsl:import`, `document()`, and extension functions.

**Securing identity transforms matters too** when `source` is an unparsed `StreamSource`: the Transformer may invoke an internal parser. Apply factory security settings **before creating the transformer**; for environments with other JAXP providers, test against the production implementation.

If you install an application `URIResolver`, inspect whether it accesses files/networks outside an allowlist. Restricting `ACCESS_EXTERNAL_STYLESHEET` **does not automatically nullify data returned by a custom resolver**.

### 9.4. SAX and StAX

DOM has tree and memory overhead; SAX/StAX suit streaming yet are **not inherently secure**:

- For SAX, use a `SAXParserFactory`/`XMLReader` configured against external entities and DTDs; control `EntityResolver` if present.
- For StAX, set `XMLInputFactory.SUPPORT_DTD = false` and `XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES = false` when DTDs/external references are unneeded, plus external access settings if supported by the provider.
- **JAXP `FEATURE_SECURE_PROCESSING` does not apply to StAX factories the same way as DOM/SAX/Transformer**; use proper StAX properties and EAP/resolver policies.
- An XML source from `SQLXML.getSource(StAXSource.class)` may hold a stream reader **already created by the driver**; configuring a new `XMLInputFactory` **afterward does not secure the existing stream reader**. For full control, create your own StAX parser over a raw Reader/InputStream obtained from the driver.

Illustrative code creating the factory when the application owns the parser:

~~~java
XMLInputFactory inputFactory = XMLInputFactory.newFactory();
inputFactory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
inputFactory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
XMLStreamReader xmlReader = inputFactory.createXMLStreamReader(reader);
try {
    while (xmlReader.hasNext()) {
        xmlReader.next();
        // Limit event counts, depth, text length per policy.
    }
} finally {
    xmlReader.close();
}
~~~

This snippet requires `reader`, imports `javax.xml.stream.*`, and handling `XMLStreamException`. Different StAX providers have varying property support; test and fail closed when DTD/external access cannot be disabled, and add input size/depth limits. Do not treat `hasNext()` running as proof the XML was safely validated.

### 9.5. DOM Source/Result can still carry untrusted data

If the application receives a `Document` from another source, that source's parser may already have resolved external entities or expanded the document earlier. `DOMSource(document)` does not "sanitize" data automatically. Before feeding it into XSLT/XPath or saving SQLXML, establish a trust model, check doctype/schema/structure, and enforce resource bounds. Do not pass an untrusted XSLT stylesheet to `newTransformer(stylesheet)` expecting FSP to act as a complete sandbox.

## 10. XSLT, XPath, and Namespaces: Combining `getSource` Properly

### XPath with DOM

`DOMSource` is often useful for running XPath:

~~~java
DOMSource dom = sqlxml.getSource(DOMSource.class);
Document doc = (Document) dom.getNode();

XPathFactory factory = XPathFactory.newDefaultInstance();
factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
XPath xpath = factory.newXPath();

String title = xpath.evaluate("/note/title/text()", doc);
~~~

This is an **illustrative method snippet**, requiring a readable `sqlxml`, DOM/JAXP imports, and checked exceptions; use a safely parsed document. **Never** construct XPath expressions from user input by blind string concatenation, which can break semantics or cause XPath injection. Business values should be passed safely (e.g., via `XPathVariableResolver`) if dynamic filtering is allowed.

With XML namespaces:

~~~xml
<n:note xmlns:n="urn:demo:notes">
  <n:title>Xin chào</n:title>
</n:note>
~~~

XPath `/note/title` will **not** match if the document uses namespaces. A `NamespaceContext` is required mapping the prefix in the **expression** to URI `urn:demo:notes`, e.g., `/n:note/n:title`. The namespace prefix in the expression may differ from the literal prefix in XML as long as the namespace URI matches. Configure the DOM parser as namespace-aware before parsing; a `DOMSource` built by a driver may enable namespace processing per Javadoc, though driver testing is still needed.

### XSLT with `Source`/`Result`

With a reviewed stylesheet loaded from a safe source:

~~~java
TransformerFactory transformerFactory = TransformerFactory.newDefaultInstance();
transformerFactory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
transformerFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
transformerFactory.setAttribute(XMLConstants.ACCESS_EXTERNAL_STYLESHEET, "");

Transformer xslt = transformerFactory.newTransformer(
        new StreamSource(trustedStylesheetReader));
xslt.transform(sqlxml.getSource(StreamSource.class), outputResult);
~~~

This is an **illustrative method snippet** where `trustedStylesheetReader` and `outputResult` exist, `SQLXML sqlxml` is readable and must be `free()`d on time, and input/output streams must close per ownership. This is **real XSLT**, unlike `newTransformer()`'s identity transform. When documents carry systemId/URI references, do not assume XPath/XSLT will avoid external network access; security settings and resolver policies must be verified.

### Schema validation

`SchemaFactory` and `Validator` are part of JAXP, not direct methods on `SQLXML`. If business rules require XSD compliance, configure `SchemaFactory` with `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_SCHEMA=""`, and secure processing/limits, load the schema **from a trusted source**, create a `Validator`, and validate an appropriate `Source`.

Schema invalidity **differs** from non-well-formed XML. A syntactically valid XML document can still violate XSD, omit required elements, or break business rules. Do not treat `setResult` or `Transformer.transform` as schema validation; they merely write/transform representations unless you explicitly invoke a validator step.

## 11. Which Source/Result Should You Choose?

| Requirement | Suggested choice | Notes |
| --- | --- | --- |
| Need to read/update multiple nodes or run XPath | `DOMSource` and `DOMResult` | Can build full DOM tree, high RAM; ensure parser trust |
| Sequential processing of very large XML | `SAXSource`, `StAXSource`, or `StreamSource` | Avoids holding DOM; control stream lifecycle/depth/limits |
| Exporting document from existing DOM | `StreamResult` using driver-supplied `Writer/OutputStream` | Transformer serialization; close before execute |
| Writing a DOM node into SQLXML | `DOMResult` | Driver semantics for result node must be tested |
| Producer emits SAX events | `SAXResult` | Handler lifecycle, well-formed events |
| Producer uses `XMLStreamWriter` | `StAXResult` | Complete document, flush/close per writer contract |
| XSLT structural transformation | Any `Source` → JAXP `Transformer` → `Result` | Restrict stylesheet/external access |
| Reading raw text with parser control | `getCharacterStream` or `StreamSource` with Reader | Read once; parse with a hardened factory |
| Simple XML of a few KB, no structural work | `getString` or `setString` | Avoid unnecessary transformers; still validate/secure |
| Column is XML but DB/driver lacks SQLXML | Vendor XML APIs or verified text mapping | Do not force `SQLXML` on `SQLFeatureNotSupportedException` |

These are **selection guidelines**, not performance promises. Measure with real data: a 100 MB document can make DOM consume dramatically more memory; Stream APIs only save memory if the entire pipeline (driver, parser, output) truly streams.

### Encoding and XML declaration

JDBC `SQLXML.getCharacterStream`/`setCharacterStream` exchanges Java characters (Unicode) via `Reader`/`Writer`. With **binary streams**, XML encoding declarations/BOMs and XML 1.0 rules apply. Do not arbitrarily convert a `Reader` into `UTF-8` bytes while keeping a mismatched `encoding="UTF-16"` XML declaration.

`Transformer` has `OutputKeys.ENCODING`, `OMIT_XML_DECLARATION`, `INDENT`; serializers/drivers may produce a representation differing in spacing, quote style, entity escaping, or XML declaration while keeping equivalent XML content. Therefore round-trip tests should compare **XML structure/namespaces/text**, not merely byte-for-byte raw strings. If business rules require **XML canonicalization** for digital signatures, use a dedicated canonical XML/certificate/signature algorithm; an identity transform is **not canonicalization**.

## 12. How Should JDBC/JAXP Errors Be Caught and Handled?

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Connection.createSQLXML()` throws error | Driver/database lacks SQLXML support or connection invalid | Check driver/version, metadata, and SQL type |
| `getSource(DOMSource.class)` throws `SQLException` | Malformed XML, already read state, driver parsing error | Do not read twice; inspect cause/SQLState and XML source |
| `getSource` does not support desired kind | Driver lacks feature or mapping differs | Check Javadoc/driver; try a vendor-supported API path |
| Second `setResult` fails | One-shot writable state | Create a new SQLXML for a new write |
| `getString` after `getSource` fails | One-shot readable state | Read via the received Source; do not call another getter |
| Using `SQLXML` after `free` throws `SQLException` | Already freed | Call `free` only at the very end |
| Reading SQLXML after transaction ends | Driver holds a logical pointer | Materialize inside transaction; do not return SQLXML across boundaries |
| `ResultSet.getSQLXML` returns `null` | Column is SQL NULL | Handle null separately; never call `getSource` on null |
| `StreamResult.getWriter() == null` | Driver supplied output stream/systemId instead of writer | Check actual output target; do not assume |
| `StreamSource.getReader() == null` | Driver supplied InputStream/systemId | Pick valid parser; control external access and encoding |
| Parser throws `SAXParseException` | Non-well-formed XML/DTD forbidden/limits | Return safe validation error; do not log entire payload |
| XSLT throws `TransformerException` | Broken stylesheet, external access blocked, or bad input | Check trusted stylesheet, error listener, resource limits |
| `XMLStreamException` | DTD/namespace/stream error | Configure StAX; close reader/stream |
| XML with `DOCTYPE` triggers outbound request | XXE/SSRF from unlocked parser | Configure parser **before parsing**; block DTD/external access |
| XML with many nested entities causes OOM | Entity expansion/large input | Max size, FSP, entity/depth/attribute limits |
| XML text differs from raw after transform | Serializer whitespace/escaping/encoding | Compare semantics; use separate process for canonical XML |
| XML in DB has wrong content | Schema/type/driver conversion | Integration test; verify real SQLXML support |

**Exception boundaries:** JDBC operations typically throw `SQLException` (including `SQLFeatureNotSupportedException`); JAXP parsers/transformers can throw `ParserConfigurationException`, `SAXException`, `TransformerException`, `XMLStreamException`, and `IOException`. Do not catch everything and return `null` or empty XML: parse errors differ from SQL NULL/no-row and must be distinguished in the application result type.

### Do not recklessly log XML payloads

XML may contain names, addresses, tokens, account numbers, or medical data. When a parser fails, log **error type, correlation ID, schema version, and line/column location when safe**, without printing the entire XML, credentials, or URIs with secrets. For untrusted XML, limit logging error strings that might leak local file URLs from an XML entity.

## 13. Security Risks and Resource Limits to Test

A secure pipeline should test at least:

1. **XXE file read:** input with `<!ENTITY xxe SYSTEM "file:///...">` must be rejected when policy does not require DTDs.
2. **SSRF external entity:** `http://127.0.0.1/...` URLs or metadata service URLs must not be contacted by the parser.
3. **XML entity expansion bomb:** nested entities must be blocked or bounded, preventing excessive JVM RAM/CPU consumption.
4. **Unnecessary DTDs:** reject `DOCTYPE` before expansion; do not rely solely on `setExpandEntityReferences(false)`.
5. **External XSLT includes/imports:** forbid external protocols when stylesheets are untrusted; control `URIResolver`.
6. **XSD schema imports:** forbid external schema retrieval or use a managed allowlist/local catalog.
7. **StAX parser:** `SUPPORT_DTD=false`, external entities off, limits on event count and max depth.
8. **JDBC driver parsing path:** if the driver builds DOM before the app sees it, inspect vendor-specific secure parser settings or switch to raw stream + hardened JAXP parser.
9. **Payload size:** enforce byte/character count limits from the HTTP layer, database column size, JDBC stream, and parser.
10. **Timeout/cancellation:** huge XML can impact thread pools, request deadlines, and connection pools; do not process unboundedly.
11. **Namespace/XPath:** validate expected namespace URIs and expressions; never concatenate arbitrary user text into XPath/XSLT.
12. **Complete Result:** producers must write a well-formed XML document and close writers/streams before JDBC execute.
13. **SQL security:** XML is also SQL data; use `PreparedStatement.setSQLXML` instead of concatenating XML content into SQL literals.
14. **Output security:** if XML is rendered in browsers, handle content types, escaping, CSP, and script policies at the web tier; JDBC SQLXML does not prevent XSS.
15. **Access control:** anyone reading XML documents in the database must be authorized per tenant/record; successful XML parsing does not grant access rights.

Setting global JAXP security properties can affect other components in the JVM; prefer configuring **factories/processors owned by the module** and deploying applications with a consistent policy. Never "temporarily disable" JVM-wide secure processing to let a broken XML slip through.

## 14. Testing with a Real JDBC Driver/Database

### Test matrix

| Case | Expectation |
| --- | --- |
| SQL NULL in XML column | `ResultSet.getSQLXML` returns null; do not call `getSource` |
| Small well-formed document | `getSource` returns an appropriate Source; root/namespace/text match |
| Document with Unicode `Tiếng Việt 😀` | Round-trip preserves code points and accurate XML text |
| XML with `&amp;`/CDATA/valid internal entities | Parses to accurate text; serialization bytes may differ |
| DOMSource | Can obtain Document/Node and process inside transaction |
| StreamSource | Has Reader/InputStream/systemId per driver; parser configured beforehand |
| SAXSource/StAXSource | API supported, accurate event sequence, parser restrictions tested |
| DOMResult | Binding/executing new XML accepted by driver |
| StreamResult | Write/close stream, `setSQLXML`/`executeUpdate` succeed |
| Calling `getSource` a second time | Typically throws SQLException per read-once contract |
| Calling `setResult` a second time | Typically throws SQLException per write-once contract |
| `free` after completion | No longer reusable; repeated free is a no-op |
| Incomplete XML | SQLException may occur at set or execute |
| DOCTYPE/XXE XML | Rejected per policy; no external network/file access |
| Large DTD/XSLT payload | Processing limits/resource governance take effect |
| SQLXML from closed transaction | App does not rely on reading after end |
| Multiple large docs concurrently | Does not exhaust heap, connection pool, or thread limits |
| Different driver/version | Integration tests catch differences |

Hypothetical SQL type example:

~~~sql
CREATE TABLE document_store (
    id BIGINT PRIMARY KEY,
    payload_xml XML
);
~~~

This DDL is **illustrative**; confirm the database supports the `XML` type and its exact syntax. Not all DBMSs have identical SQL XML types; some use text/CLOB, others have native XML with dedicated validation/indexing. Tests must run against the real schema/driver rather than "passing" merely because Java code compiles.

### Proper round-trip

1. Create `SQLXML` via `Connection.createSQLXML()`.
2. Write using **one** `setResult`, complete JAXP output, and close streams.
3. Bind `setSQLXML`, execute inside a test transaction, and `free` on time.
4. SELECT the row back using a **fresh SQLXML object** from `ResultSet.getSQLXML`.
5. Read **once** via `getSource` or `getCharacterStream` and a secure parser.
6. Assert root localName/namespace URI, attributes, text nodes, counts, Unicode code points, and schema validity—not just raw XML string equality.
7. Validate SQL NULL separately from an empty XML root and a non-existent row.
8. Clean up rows, connection, result set, and XML objects in `finally` / try-with-resources.
9. Run tests on the exact driver/JDK/DB versions deployed to production.
10. Measure memory/latency for DOM vs streams at realistic document sizes.

### Performance measurement

Compare memory/CPU cost of:
- `getString` then DOM parse;
- `getCharacterStream` and a hardened streaming parser;
- `getSource(DOMSource.class)`;
- `getSource(StAXSource.class)` or `StreamSource.class`;
- `setResult(StreamResult.class)` with a JAXP identity transform;
- `setResult(DOMResult.class)` when input is already a Document.

Do not claim the Source/Result path is always **zero-copy**. Javadoc only says it **may improve performance** because the database may have an optimized XML representation; actual efficiency depends on the driver. For small XML of a few KB, simplicity and safety can outweigh a few microseconds.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "SQLXML is like String, you can call getSource many times." | SQLXML has one-shot readable state |
| "`getSource` returns a Result to save XML." | `getSource` reads; `setResult` creates a write destination |
| "`setResult` can write multiple documents in a row." | Only one write-channel selection; create a new SQLXML for other data |
| "After `setResult`, call `getString` right away to verify." | Not portable; state may disallow reading |
| "`SQLXML` implements AutoCloseable." | No; call `free()` in `finally` |
| "`free` commits XML to the DB." | No; persist via `setSQLXML + execute` |
| "Just closing Connection lets you use SQLXML later." | SQLXML is typically bound to transaction/driver resources |
| "If getSQLXML is null, the XML root is empty." | SQL NULL differs from a well-formed `<note/>` document |
| "`getSource(DOMSource.class)` is definitely safe against XXE." | Driver may parse before app configures security |
| "JAXP blocks all external entities by default." | You must configure and test FSP/EAP/DTD policy |
| "FSP always makes StAX safe." | StAX needs separate config; FSP does not apply like DOM/SAX |
| "`StreamSource.getReader` always exists." | InputStream/systemId may be provided instead |
| "`StreamResult.getWriter` always exists." | May be OutputStream or systemId per driver |
| "`DOMSource` carries no memory risk." | DOM can construct the entire large XML tree |
| "XSLT never reads URLs." | Stylesheet include/import and document() can access resources |
| "Identity transform produces canonical XML." | Serializers may change whitespace/escaping; canonicalization is distinct |
| "Using SQLXML removes the need for PreparedStatement." | Still bind with `setSQLXML`; never concatenate XML literals into SQL |
| "Java 17 must migrate `javax.xml.transform` to Jakarta." | Java SE JAXP still uses `javax.xml.*` |
| "Having an XML type means every driver supports getSource/setResult." | Check JDBC feature support/driver version |
| "Well-formed XML means schema and business rules are valid." | Separate XSD/domain validation is required |
| "A parser failure can be turned into empty XML." | Errors must be distinguished from null/empty documents |
| "Testing with a fake alone is enough." | Fakes do not verify DB encoding, SQL types, driver parsing, or performance |

## 16. Self-Check Questions

1. **What does `SQLXML.getSource` return?** A `Source` used as input for XML processing, of the specific type requested by the caller.
2. **What does `SQLXML.setResult` return?** A `Result` acting as the destination for writing XML data into SQLXML.
3. **What are the four standard Source classes?** `DOMSource`, `SAXSource`, `StAXSource`, `StreamSource`.
4. **What are the four corresponding Result classes?** `DOMResult`, `SAXResult`, `StAXResult`, `StreamResult`.
5. **Does `getSource(null)` always return DOMSource?** No, the vendor may choose another Source.
6. **Can `getSource` and `getString` be called sequentially on the same SQLXML?** No, per the read-once contract.
7. **Can `setResult` be called twice on the same SQLXML?** No, per the write-once contract.
8. **Does `free()` make SQLXML AutoCloseable?** No; it is a separate cleanup method requiring `finally`.
9. **When using StreamResult to write to the DB, what must happen before execute?** Complete the transform, flush/close all associated output streams.
10. **If XML is simply `<note/>`, is that SQL NULL?** No, that is a valid XML document.
11. **Why can't a DOMSource from the driver be assumed automatically XXE-safe?** The driver may have already parsed the document before the app attaches parser security.
12. **How does JAXP defend against XXE?** Configure parser/Transformer FSP, reject DTDs when unneeded, restrict external DTD/schema/stylesheet, enforce resource limits.
13. **Why does StAX need its own policy?** FSP does not apply like DOM/SAX; `SUPPORT_DTD`/external-entity settings and limits are required.
14. **Is `StreamSource.getReader()` always non-null?** No, it may use InputStream or systemId.
15. **What does `TransformerFactory.newTransformer()` do without a stylesheet?** An identity transform.
16. **When using XSLT, what issues must be prevented?** External includes/imports, document(), resolvers, extension functions, and resource limits.
17. **What does XPath with XML namespaces require?** Namespace-aware parsing and a NamespaceContext mapping prefixes to URIs.
18. **Does identity serialization guarantee raw XML bytes remain unchanged?** No; compare XML structure rather than bytes if semantics are the requirement.
19. **Why shouldn't SQLXML be cached past a transaction?** It may be a logical DB pointer valid within the transaction per contract.
20. **What if the database XML type is unsupported by the driver?** Check metadata/vendor docs, select a supported mapping, and test against the real DB; do not force SQLXML.
21. **What does a fake SQLXML demo prove?** The simulated Java/JAXP contract; it does not prove a real driver or DB.
22. **When should you pick DOM versus SAX/StAX?** DOM for tree access/updates; SAX/StAX for sequential/streaming processing of large data.
23. **How does `SAXResult` receive data?** ContentHandler SAX events, not an XMLReader parsing input.
24. **Which writer can `StAXResult` contain?** `XMLStreamWriter` or `XMLEventWriter`, depending on implementation.
25. **If XSD validation succeeds, is business validation complete?** No; domain rules and security policies are still needed.
26. **What is the proper resource boundary when writing SQLXML?** Create/assign/execute/free within the transaction and close streams per the driver contract.

## 17. Current Official References

- [Java SE 25 — java.sql.SQLXML](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLXML.html): single-read/write state, `getSource`, `setResult`, `getString`, `free`, supported Source/Result classes.
- [Java SE 25 — java.sql.Connection](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/Connection.html): `createSQLXML` and Connection management.
- [Java SE 25 — java.sql.ResultSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML`, SQL NULL handling.
- [Java SE 25 — java.sql.PreparedStatement](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML`, `setNull`, parameter binding.
- [Java SE 25 — javax.xml.transform.TransformerFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/transform/TransformerFactory.html): `newTransformer`/`newTemplates`, identity transformation, FSP, external access.
- [Java SE 25 — javax.xml.parsers.DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): secure DOM parser configuration, namespace processing.
- [Java SE 25 — javax.xml.stream.XMLInputFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX parser properties, DTD and external-entity handling.
- [Java SE 25 — javax.xml.XMLConstants](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/XMLConstants.html): secure-processing and ACCESS_EXTERNAL properties.
- [Java SE 25 — JAXP Security Guide](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): FSP, EAP, DTD restrictions, parser limits, resolver/catalog, and current recommendations.
- [Java SE 25 — javax.xml.xpath.XPathFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.xml/javax/xml/xpath/XPathFactory.html): XPath engine and secure-processing.
- [JDBC Driver for SQL Server — SQLXML Interface](https://learn.microsoft.com/en-us/sql/connect/jdbc/sqlxml-interface): example of one vendor's SQLXML implementation and XML object states; always verify against the driver you use.

**Takeaway:** `SQLXML.getSource` opens a **read-once** channel into JAXP; `SQLXML.setResult` opens a **write-once** channel from JAXP. Pick DOM/SAX/StAX/Stream per requirements, ensure streams complete before JDBC execute, call `free()` within the transaction lifecycle, and configure XML security **before actual parsing/transforming**. For untrusted XML, never assume a JDBC-driver-created parser is safe; prefer the raw stream path with a hardened JAXP factory or verify driver security via integration tests.
