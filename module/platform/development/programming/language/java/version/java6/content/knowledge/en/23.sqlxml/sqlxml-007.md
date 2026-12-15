# Combining SQLXML with StAX for Large Data Processing in JDBC (Java 17+)

## 1. The Problem: Large XML Stored in a Database Column

A Java application may receive tens of thousands of records inside a single XML document stored in an **SQL XML column**: order batches, integration documents, data export logs, multilingual document collections, or inter-system exchange messages. Loading the entire document via `SQLXML.getString()` and building a `Document` (DOM) forces the application to keep a huge string and typically the entire XML tree on the heap. Under many concurrent requests, that can create significant memory and GC pressure.

**JDBC `SQLXML` + StAX** addresses part of this problem by:
1. Retrieving the XML value from the database via `ResultSet.getSQLXML(...)`.
2. Selecting solely **`SQLXML.getCharacterStream()`** to obtain a `java.io.Reader`.
3. Creating a StAX (Streaming API for XML) **`XMLStreamReader`** from the Reader.
4. Iterating sequentially over XML events and processing records with minimal state, without building a full DOM in the application.
5. Closing `XMLStreamReader`, `Reader`, calling `SQLXML.free()`, and ending `ResultSet`/transaction in proper order.

Illustration:

```text
Database: SQL XML column holding a large document
                   |
          JDBC ResultSet.getSQLXML(...)
                   |
          SQLXML.getCharacterStream()  [only one getter/instance]
                   |
            java.io.Reader
                   |
        XMLInputFactory (hardened)
                   |
             XMLStreamReader
                   |
  START_ELEMENT / CHARACTERS / END_ELEMENT
                   |
   Count/aggregate/dispatch each record to processor
                   |
 Close parser -> Close Reader -> SQLXML.free()
                   |
        Close ResultSet / Statement
                   |
             Commit / Close
```

This lesson focuses on **combining the two APIs, resource management, and XML security**, rather than just individual methods. It uses Java 17+ and APIs still supported today. Specifically:
- Do not assume every JDBC driver has a native XML type or supports `SQLXML`.
- Do not claim calling it "streaming" means O(1) memory at the driver/server.
- Do not let StAX parse external DTDs/entities under default configuration when XML is untrusted.
- Do not equate UTF-8 byte counts, Unicode code points, and Java UTF-16 `char`s.

## 2. Three Layers to Distinguish

| Layer | API | Responsibility | Limitations |
| --- | --- | --- | --- |
| SQL/JDBC | `Types.SQLXML`, `SQLXML`, `Connection.createSQLXML`, `ResultSet.getSQLXML` | Maps SQL XML data and manages connection/transaction lifecycle. | Depends on driver, schema, DBMS; JDBC does not define a secure XML parser for the app. |
| Java I/O | `Reader` / `Writer`, `InputStream` / `OutputStream` | Transfers character or byte data between source and sink. | Reader uses Java chars, not UTF-8 bytes; streams may depend on the driver. |
| StAX/JAXP | `XMLInputFactory`, `XMLStreamReader`, `XMLOutputFactory`, `XMLStreamWriter` | Pull parsing and event-driven streaming generation. | Does not automatically validate XSD, prevent XXE, or enforce size limits. |

**StAX is a streaming parser; SQLXML is a JDBC value mapping.** They do not replace each other. An XML file on disk can be processed by StAX without JDBC; conversely, JDBC can read XML via `getString()` or `getSource(...)` without StAX. The value of combining them is **reading database XML via Reader** with **incremental parsing** in the application.

On Java 17+, the relevant standard modules are:
- `java.sql` for JDBC `SQLXML`, `Connection`, `PreparedStatement`, `ResultSet`.
- `java.xml` for `javax.xml.stream` (StAX), `javax.xml.XMLConstants`, and JAXP.
- `java.base` for `Reader`, `Files`, `Path`, `StandardCharsets`.

No legacy external StAX library outside the JDK is needed merely to use `XMLInputFactory`. If you use a third-party parser provider for specific features/performance, verify which security properties that provider actually accepts.

## 3. SQLXML: Fetching Data from SQL and Reading Exactly Once

JDBC SQLXML represents an SQL `XML` value. Typically:

```java
SQLXML sqlxml = resultSet.getSQLXML("payload");

if (sqlxml != null) {
    try {
        try (Reader reader = sqlxml.getCharacterStream()) {
            // Feed reader into a securely configured StAX parser.
        }
    } finally {
        sqlxml.free();
    }
}
```

This is a **snippet**, not a standalone program: `resultSet` is positioned on a row, `payload` must be a driver-supported XML column, and imports `java.sql.SQLXML` and `java.io.Reader` are required.

### 3.1. One getter per instance

The `SQLXML` Javadoc specifies that content **can be read or written at most once on the same object**. Calling one of `getString()`, `getCharacterStream()`, `getBinaryStream()`, or `getSource(...)` transitions the instance from *readable* to *not readable*. To process large XML with StAX, select `getCharacterStream()` **once**:

```java
// Wrong: a second getter on the same SQLXML may throw SQLException.
SQLXML value = rs.getSQLXML("payload");
String asText = value.getString();
Reader again = value.getCharacterStream();
```

This is **intentionally wrong code** used to explain the lifecycle and should not be run in applications. If business logic requires multiple results, **aggregate all needed information in a single StAX parse pass**, or re-query per the driver and transaction contract. Never invoke multiple getters sequentially on the same SQLXML.

### 3.2. Transactions and free()

`SQLXML` is valid within the **transaction in which it was created**. Keep `ResultSet`/`Connection` open while parsing; once finished, close the XML parser, close the Reader, call `sqlxml.free()`, and only then advance the cursor/close ResultSet or commit/roll back.

`SQLXML` **does not implement `AutoCloseable`**, so `try (SQLXML value = ...)` cannot be used. Call `free()` in `finally`. `free()` renders SQLXML unreadable/unwritable and may throw `SQLException`. In production, if the parser has already thrown an error, consider recording cleanup errors as suppressed exceptions so the root cause is not masked.

### 3.3. SQL NULL, no row, empty XML

Three distinct states:
- `rs.next() == false`: query returned **no row**.
- `rs.getSQLXML("payload") == null`: row has an SQL **NULL** column.
- `rs.getSQLXML("payload") != null` and XML like `<orders/>`: **valid XML containing no order elements**.

Do not treat SQL NULL as an empty XML document; do not fabricate an empty Reader to parse expecting StAX to treat it like `<orders/>`. The string `""` is normally not a well-formed XML document.

### 3.4. SQL XML columns are not portable across all DBMSs

`Types.SQLXML` is a JDBC type code; SQL DDL such as:

```sql
CREATE TABLE xml_documents (
    id BIGINT PRIMARY KEY,
    payload XML
);
```

is **illustrative**, not SQL that runs on every DBMS. XML types, mappings, performance, SQL CASTs, and support for `createSQLXML`/`getSQLXML`/`setSQLXML` vary across PostgreSQL, SQL Server, Oracle, and others. Some systems use `VARCHAR/CLOB` to store XML text; with that schema, standard `getCharacterStream` may be more appropriate than `getSQLXML`. Rely on vendor docs and integration tests.

To inspect the mapping:

```java
ResultSetMetaData meta = rs.getMetaData();
int jdbcTypeCode = meta.getColumnType(1);
String databaseTypeName = meta.getColumnTypeName(1);
boolean xmlType = jdbcTypeCode == java.sql.Types.SQLXML;
```

This is a **snippet**, requiring `import java.sql.ResultSetMetaData` and an open `ResultSet rs`. Metadata is only a hint; to trust that an SQLXML getter works, test it on the actual driver/version.

## 4. StAX: Iterating Pull Events Instead of DOM

Java StAX has two main styles:

| API | Name | Characteristics |
| --- | --- | --- |
| Cursor | `XMLStreamReader` | Calls `next()`, reads event type and properties of the current event; minimal object wrappers. |
| Iterator | `XMLEventReader` | Calls `nextEvent()` to receive `XMLEvent` objects; convenient for filters/pipelines. |
| Cursor writer | `XMLStreamWriter` | Builds XML via `writeStartElement`, `writeAttribute`, `writeCharacters`... |
| Event writer | `XMLEventWriter` | Writes `XMLEvent` objects; fits event-based pipelines. |

**`XMLStreamReader`** is usually the direct choice when merely scanning a large XML document and computing statistics or processing individual elements. It does not build a DOM tree; application state can consist simply of counters, depth, attributes of the current element, and a bounded buffer.

Commonly used events:

| `XMLStreamConstants` | Meaning | Usage |
| --- | --- | --- |
| `START_DOCUMENT` | Start of XML document. | Read XML metadata if needed. |
| `START_ELEMENT` | Start of an element. | Inspect `getLocalName()`, `getNamespaceURI()`, read attributes. |
| `CHARACTERS` | Text content. | Process `getTextCharacters()`, `getTextStart()`, `getTextLength()`, or `getText()` when text is small. |
| `CDATA` | CDATA content; depending on parser config, text may surface via other events. | Handle as text per contract. |
| `END_ELEMENT` | End of element. | Finalize record, reset state/buffers. |
| `DTD` | DTD declaration. | Reject per security policy when DTDs are unneeded. |
| `END_DOCUMENT` | End of XML document. | Complete pipeline. |

**Do not assume every `START_ELEMENT`/`END_ELEMENT` pair has exactly one `CHARACTERS` event.** Parsers are allowed to split text across multiple chunks; CDATA, entity references, and whitespace further alter the event sequence. When full element content is needed, handle multiple events, or use `getElementText()` only when the element is known to be small and text-only.

### 4.1. When should you not use getElementText()?

`XMLStreamReader.getElementText()` is convenient for small fields like `<customerId>42</customerId>` because it gathers the element's text content. However, if an element is `<body>...hundreds of MB...</body>`, collecting the text into a `String` defeats streaming. For large fields, process `CHARACTERS` chunk by chunk, writing straight to a `Writer` or another consumer while enforcing data bounds.

`getText()` also creates/returns a string for the current event; for large payloads with many events, `getTextCharacters()` or `getTextLength()` often reduces allocations. **The char array returned by `getTextCharacters()` has a lifetime bound to the current event**: process/copy before calling `next()`, and do not retain the internal array reference for asynchronous processing later.

### 4.2. Namespaces and attributes

When XML contains:

```xml
<o:order xmlns:o="urn:example:orders" id="7" amount="42">
  Test order
</o:order>
```

`getLocalName()` returns `order`, and `getNamespaceURI()` returns `urn:example:orders`. A proper parser should check the **pair of namespace URI and local name** if the document contains multiple namespaces with identical element names. `getAttributeValue(null, "amount")` accesses an attribute **with no namespace**; prefixed/namespaced attributes must pass the matching URI.

Do not rely on the namespace prefix `o` as an immutable identifier: prefixes are syntax, whereas the URI defines the expanded name. For untrusted XML, validate depth, root name/namespace, and required attributes before using them.

## 5. Securely Configuring XMLInputFactory Against XXE

**XML from the DB can still be untrusted.** An XML row may originate from uploads, partner imports, or legacy app data. If StAX resolves external DTDs/entities, the parser could read local files, access the network (SSRF), or suffer resource abuse.

Create a dedicated factory for untrusted XML:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
factory.setXMLResolver((publicId, systemId, baseURI, namespace) -> {
    throw new XMLStreamException("External resource blocked");
});
```

This is a **method snippet**, requiring imports `javax.xml.stream.XMLInputFactory`, `javax.xml.stream.XMLStreamException`, and `javax.xml.XMLConstants`.

Defense layers:
1. `SUPPORT_DTD=false` instructs not to process DTDs.
2. `IS_SUPPORTING_EXTERNAL_ENTITIES=false` disables resolving external parsed entities.
3. `ACCESS_EXTERNAL_DTD=""` denies protocols for external DTDs/entities; JAXP 1.5+ contracts support this property.
4. `setXMLResolver` installs a **fail-closed** resolver in case the parser still tries to look up external resources.
5. Inside the `next()` loop, the application can also **reject any `DTD` event** encountered.

**Important note:** setting `SUPPORT_DTD=false` **does not force every StAX implementation to throw an error immediately upon seeing `<!DOCTYPE ...>`**; some parsers ignore the DTD and continue. If business policy requires *rejecting DOCTYPE outright*, add an explicit check or use a parser-appropriate DTD rejection mechanism. In the demo, beyond parser configuration, a branch explicitly throws `XMLStreamException` on receiving a `DTD` event. In some implementations, entity-declaring XML fails earlier; both represent **rejecting disallowed XML**.

**StAX has no `XMLConstants.FEATURE_SECURE_PROCESSING` configurable in the same way as DOM/SAX.** Do not mechanically copy `DocumentBuilderFactory` settings. Instead use the StAX properties above, resource limits, and runtime/provider policies. If a required protection is unsupported by the parser and `setProperty` throws `IllegalArgumentException`, **stop processing untrusted XML**—do not silently continue with a weaker parser.

### 5.1. Why newDefaultFactory()?

`XMLInputFactory.newDefaultFactory()` is available on Java 17+; it picks the JDK platform's default implementation rather than scanning arbitrarily via provider discovery. If you use `newFactory()` or a third-party StAX provider, test the security properties and limits of that chosen provider. On Java 17+, there is no need to pull in an unnecessary legacy StAX parser just for cursor parsing.

### 5.2. Limiting depth, record counts, text, and time

No single simple StAX setting stops every XML bomb/depth/memory attack. Production needs multiple layers:
- Bound **XML byte count** loaded/streamed from the database or transport layer.
- Bound **element count**, nesting depth, attribute count, and field value lengths.
- Bound **processed/written character count**; abort when budget is exceeded.
- Processing/query timeouts, cancellation, and concurrent parser limits.
- Appropriate JAXP/JDK limits; verify on the specific provider.
- When parsing untrusted XML, never point the parser at a user-supplied system ID URL without allowlisting/authorization.

The demo code sets a **10,000-record** limit to illustrate an element-count cap. That is **not** a complete DoS defense for all XML; in production add bounds before/during parsing, especially for a single huge text element or millions of attributes.

## 6. Complete Java 17+ Demo: Generating and Reading 10,000 XML Records

The demo requires no database and no external JARs. It illustrates the **StAX portion reused when paired with `SQLXML.getCharacterStream()`**:
- Generates 10,000 `<order>` elements into a **temporary UTF-8 file** via `XMLStreamWriter` (without building a huge XML `String`).
- Reads the file with `Files.newBufferedReader(..., UTF_8)`.
- Creates a hardened `XMLStreamReader`, iterates events, and reads `amount` from each order.
- Computes record count, amount sum, and total text length in Java `char` units.
- Tests malicious XML containing `DOCTYPE`/external entity and confirms rejection.
- Deletes the temporary file in `finally`.

This is a **streaming XML parsing test**, not proof that any JDBC driver streams without buffering.

### 6.1. File StaxStreamingDemo.java

```java
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.xml.XMLConstants;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.stream.XMLStreamWriter;

public final class StaxStreamingDemo {

    static record Stats(
            long records, long amountSum, long textUnits) {
    }

    static Stats parse(Reader source) throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(
                XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setProperty(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setXMLResolver(
                (publicId, systemId, baseURI, namespace) -> {
                    throw new XMLStreamException(
                            "External resource blocked");
                });

        XMLStreamReader xml = factory.createXMLStreamReader(source);
        long records = 0;
        long amountSum = 0;
        long textUnits = 0;
        boolean insideRecord = false;

        try {
            while (xml.hasNext()) {
                int event = xml.next();

                if (event == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE not allowed");
                }

                if (event == XMLStreamConstants.START_ELEMENT
                        && xml.getLocalName().equals("order")) {
                    insideRecord = true;
                    records++;

                    if (records > 10000) {
                        throw new XMLStreamException("Too many orders");
                    }

                    amountSum += Long.parseLong(
                            xml.getAttributeValue(null, "amount"));

                } else if (insideRecord && (
                        event == XMLStreamConstants.CHARACTERS
                        || event == XMLStreamConstants.CDATA)) {
                    textUnits += xml.getTextLength();

                } else if (event == XMLStreamConstants.END_ELEMENT
                        && xml.getLocalName().equals("order")) {
                    insideRecord = false;
                }
            }
        } finally {
            xml.close();
        }

        return new Stats(records, amountSum, textUnits);
    }

    static void generate(Path file) throws Exception {
        XMLOutputFactory factory =
                XMLOutputFactory.newDefaultFactory();

        try (OutputStream bytes = Files.newOutputStream(file)) {
            XMLStreamWriter xml =
                    factory.createXMLStreamWriter(bytes, "UTF-8");

            try {
                xml.writeStartDocument("UTF-8", "1.0");
                xml.writeStartElement("orders");

                for (int i = 1; i <= 10000; i++) {
                    xml.writeStartElement("order");
                    xml.writeAttribute("id", Integer.toString(i));
                    xml.writeAttribute("amount",
                            Integer.toString(i % 7));
                    xml.writeCharacters("Đơn hàng " + i + " 🌏");
                    xml.writeEndElement();
                }

                xml.writeEndElement();
                xml.writeEndDocument();
                xml.flush();
            } finally {
                xml.close();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile(
                "xml-orders-", ".xml");

        Stats result;
        boolean dtdBlocked = false;
        boolean deleted;

        try {
            generate(file);

            try (Reader input = Files.newBufferedReader(
                    file, StandardCharsets.UTF_8)) {
                result = parse(input);
            }

            String hostile =
                    "<!DOCTYPE orders [<!ENTITY x "
                    + "SYSTEM 'file:///etc/passwd'>]>"
                    + "<orders>&x;</orders>";

            try (Reader input = new StringReader(hostile)) {
                try {
                    parse(input);
                } catch (XMLStreamException expected) {
                    dtdBlocked = true;
                }
            }

        } finally {
            deleted = Files.deleteIfExists(file);
        }

        System.out.println("records=" + result.records());
        System.out.println("amountSum=" + result.amountSum());
        System.out.println("textUnits=" + result.textUnits());
        System.out.println("doctypeRejected=" + dtdBlocked);
        System.out.println("temporaryFileDeleted=" + deleted);
    }
}
```

### 6.2. Running with JDK 17+

Create a UTF-8 file and run:

```bash
javac -encoding UTF-8 StaxStreamingDemo.java
java StaxStreamingDemo
```

**Exact stdout verified by compiling and running:**

```text
records=10000
amountSum=29998
textUnits=158894
doctypeRejected=true
temporaryFileDeleted=true
```

**Interpreting the output:**
- `records=10000`: exact 10,000 `<order>` elements emitted by the writer.
- `amountSum=29998`: sum of `i % 7` for `i` from 1 to 10,000.
- `textUnits=158894`: total Java `char` units in the orders' text; includes an outside-BMP emoji, so it does not equal Unicode code points or UTF-8 bytes.
- `doctypeRejected=true`: parser rejected input with DOCTYPE and an external entity. The program **does not read the system file** named in the test XML string.
- `temporaryFileDeleted=true`: temporary file successfully deleted at program end.

### 6.3. Why doesn't the demo use getElementText()?

Each order has text `Đơn hàng N 🌏`. The example **does not** use `getElementText()`; it simply adds `xml.getTextLength()` from `CHARACTERS`/`CDATA` events while `insideRecord` is true, thus avoiding accumulating a large `String` for all records. `getTextLength()` counts character length in the event (`char` units), not bytes. This is a good technique when only statistics are needed; if each record's content must be saved, event text can be written directly to a bounded sink.

**Demo limitations:** it only recognizes the local name `order` and does not validate root/namespace/schema or complex nested structures. `Long.parseLong` can throw `NumberFormatException` if the amount attribute is non-numeric. In production, also check namespaces, root/depth, attribute presence/size, data types, negative/positive values, overflow, and the supplier's XML contract. The 10,000-record limit is an educational example; do not treat it as a comprehensive anti-DoS solution.

### 6.4. Why use XMLStreamWriter to generate data?

`XMLOutputFactory` + `XMLStreamWriter` writes XML events straight to an `OutputStream`. It automatically escapes content per XML syntax when needed (e.g., via `writeCharacters`), avoiding building giant XML strings through `String` concatenation. When done, call `writeEndDocument`, `flush`, `close`, and then close the outer `OutputStream`; do not assume `XMLStreamWriter.close()` closes the underlying source/destination stream.

When data is structured from the application, using a StAX writer is much safer than concatenating `"<order>" + userText + "</order>"`: unescaped concatenation can produce malformed XML or unintended XML markup injection.

## 7. Pairing SQLXML with StAX: Real JDBC Program

Now we reuse **`StaxStreamingDemo.parse(Reader)`** from the compiled example to read an SQL XML column via JDBC. The second file is **`JdbcSqlXmlStaxExport.java`**, placed in the same directory as `StaxStreamingDemo.java`.

**Conditions for real execution:** an SQLXML-capable JDBC driver, a database connection, an `xml_documents` table with a driver-mapped XML column `payload`, a row with the specified `id`, and SELECT permissions. If the database uses text/LOB instead of XML, adjust getters/bindings for the driver. The program **compiles** with only the JDK; there is no fixed stdout across all databases.

### 7.1. File JdbcSqlXmlStaxExport.java

```java
import java.io.Reader;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLXML;
import java.util.Properties;

public final class JdbcSqlXmlStaxExport {

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java JdbcSqlXmlStaxExport <jdbc-url> <id>");
            return;
        }

        long id = Long.parseLong(args[1]);

        Properties login = new Properties();
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");
        if (user != null) {
            login.setProperty("user", user);
        }
        if (password != null) {
            login.setProperty("password", password);
        }

        try (Connection connection =
                     DriverManager.getConnection(args[0], login)) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps =
                        connection.prepareStatement(
                            "SELECT payload FROM xml_documents "
                            + "WHERE id = ?")) {

                    ps.setLong(1, id);

                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Row not found: " + id);
                        }

                        SQLXML value = rs.getSQLXML("payload");

                        if (value == null) {
                            System.out.println("xmlIsNull=true");
                        } else {
                            try {
                                try (Reader source =
                                        value.getCharacterStream()) {
                                    StaxStreamingDemo.Stats stats =
                                            StaxStreamingDemo.parse(source);

                                    System.out.println(
                                            "records=" + stats.records());
                                    System.out.println(
                                            "amountSum=" + stats.amountSum());
                                }
                            } finally {
                                value.free();
                            }
                        }
                    }
                }

                connection.commit();

            } catch (Exception failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

For this program to run, **`StaxStreamingDemo.java` from section 6 must also be present** in the same default package or on the compiled classpath. `StaxStreamingDemo.Stats` is a package-private nested record, sufficient for sharing between two classes in the same package. If placing in real project packages/modules, design proper visibility/APIs and update imports accordingly.

### 7.2. Compiling and Running

Compile with Java 17+:

```bash
javac -encoding UTF-8 StaxStreamingDemo.java JdbcSqlXmlStaxExport.java
```

On Linux/macOS with a hypothetical driver JAR named `driver.jar`:

```bash
java -cp ".:driver.jar" JdbcSqlXmlStaxExport "$JDBC_URL" 1001
```

On Windows PowerShell:

```powershell
java -cp '.;driver.jar' JdbcSqlXmlStaxExport $env:JDBC_URL 1001
```

`driver.jar` is a **placeholder for the vendor's real dependency**, not a JDK-provided JAR. `JDBC_URL` is the connection URL for the test database; avoid embedding passwords in URLs/process arguments. The demo reads `DB_USER`/`DB_PASSWORD` from the environment if set. For production, prefer a secret manager, datasource/pool, and TLS per organizational policy.

### 7.3. Lifecycle in the Code

1. The program opens a connection and calls `setAutoCommit(false)` so SQLXML is read within an active transaction.
2. PreparedStatement uses a parameterized query rather than concatenating user `id` into SQL text.
3. `rs.next()` distinguishes missing rows; `rs.getSQLXML(...) == null` distinguishes SQL NULL.
4. For non-null SQLXML, call `getCharacterStream()` only once. This Reader may depend on the cursor/transaction.
5. `StaxStreamingDemo.parse(source)` creates a hardened StAX parser and scans once without building a DOM.
6. Method `parse` closes `XMLStreamReader` in `finally`, yet **does not close the Reader**.
7. `try (Reader source = ...)` closes the Reader; `finally { value.free(); }` frees SQLXML.
8. ResultSet and PreparedStatement close after parsing completes; only then `commit()`.
9. If parse/XMLStreamException/JDBC exception occurs, catch runs `rollback()`; if rollback also errors, it is added to suppressed exceptions before rethrowing the cause.

**Do not treat a simple SELECT call as a guarantee that SQLXML survives past commit.** We intentionally read and free before ending the transaction. Never pass `SQLXML`, `Reader`, or `XMLStreamReader` to another thread after returning the connection to the pool.

### 7.4. Why isn't there a fixed stdout for the JDBC demo?

On a database containing a row with valid `orders/order` XML structure, the program can print `records` and `amountSum`. However, if the row is missing, the column is null, the XML schema differs, the driver lacks `getSQLXML`, or the connection fails, the output/exception differs. **There is no basis to claim this program ran on a real DB** without being given a driver, schema, and credentials.

Both **`StaxStreamingDemo.java` and `JdbcSqlXmlStaxExport.java` were compiled** on a modern JDK; only the database-free demo was executed to verify stdout. This clearly separates Java syntax checks from JDBC integration tests.

## 8. When to Use getSource(StAXSource.class) Instead of Reader?

JDBC `SQLXML.getSource(Class<T>)` supports `Source` forms for SAX/DOM/StAX/Stream per contract. Example:

```java
StAXSource source = sqlxml.getSource(StAXSource.class);
```

This is a **snippet**, requiring `import javax.xml.transform.stax.StAXSource` and an existing readable `SQLXML sqlxml`. `StAXSource` wraps a StAX stream/event reader supplied by the implementation.

**Key difference when XML is untrusted:**
- Via `getSource(StAXSource.class)`, the parser/reader may be constructed by the JDBC driver/JAXP provider, so the application **cannot necessarily control security properties**.
- Via `getCharacterStream()`, the application creates a hardened `XMLInputFactory` itself before parsing.
- Because `SQLXML` is read once, **do not call `getSource` and then `getCharacterStream`** on the same instance to "try both".
- For trusted data and an audited driver, `getSource(StAXSource.class)` can be convenient or efficient. For XML from untrusted sources, **Reader + explicitly configured parser** is typically preferred.

`StAXSource` is not `XMLInputFactory`. Receiving a `StAXSource` limits you to working with the reader/events wrapped inside it; you cannot necessarily swap the factory/provider or retroactively enable security features once parsing has begun.

## 9. Writing Large XML: SQLXML.setCharacterStream + XMLStreamWriter

StAX is not just for reading; you can also **generate XML event by event and write it into SQLXML**. Logical flow:

```text
Records/objects from application
            |
        XMLStreamWriter
            |
         java.io.Writer
            |
    SQLXML.setCharacterStream()
            |
     [close XMLStreamWriter and Writer]
            |
    PreparedStatement.setSQLXML(...)
            |
       executeUpdate()
            |
         SQLXML.free()
```

Core snippet:

```java
SQLXML value = connection.createSQLXML();

try {
    try (Writer target = value.setCharacterStream()) {
        XMLStreamWriter xmlWriter =
                XMLOutputFactory.newDefaultFactory()
                        .createXMLStreamWriter(target);

        try {
            xmlWriter.writeStartDocument();
            xmlWriter.writeStartElement("orders");

            for (Order order : orders) {
                xmlWriter.writeStartElement("order");
                xmlWriter.writeAttribute(
                        "id", Long.toString(order.id()));
                xmlWriter.writeCharacters(order.description());
                xmlWriter.writeEndElement();
            }

            xmlWriter.writeEndElement();
            xmlWriter.writeEndDocument();
            xmlWriter.flush();
        } finally {
            xmlWriter.close();
        }
    }

    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE xml_documents SET payload = ? WHERE id = ?")) {
        ps.setSQLXML(1, value);
        ps.setLong(2, documentId);
        ps.executeUpdate();
    }
} finally {
    value.free();
}
```

This is an **integration snippet**, not a standalone program: it requires `Connection connection`, `long documentId`, an application-defined `Order` type, `Iterable<Order> orders`, and imports `java.sql.SQLXML`, `java.sql.PreparedStatement`, `java.io.Writer`, `javax.xml.stream.XMLOutputFactory`, `XMLStreamWriter`. You cannot copy and compile the code without first creating the Order model and SQL table.

**Mandatory points:**
- `Connection.createSQLXML()` creates a writable value; call **one** setter `setCharacterStream()` on the instance.
- `XMLStreamWriter.writeCharacters` escapes text content per XML syntax; do not manually concatenate unescaped XML strings.
- `XMLStreamWriter.close()` does not automatically close the underlying `Writer`; use try-with-resources for `Writer`.
- **Must close the SQLXML write output stream before `executeUpdate()`.** Javadoc requires output streams to be closed before statement execution, otherwise `SQLException` may be thrown.
- SQLXML is valid only within the transaction; call `free()` in `finally` after execute.
- Even though the app does not create a huge XML String, the driver may buffer content in RAM or temporary storage before sending to the DB. Benchmark with real setups.

For XML needing bytes with a special encoding declaration, `setBinaryStream()` is an alternative API; bytes must match the XML encoding. For Java Unicode text, `setCharacterStream()` + StAX writer is usually easier to control.

## 10. Streaming Parse Without Holding All Records

A common strategy: keep state upon entering `<order>`, process fields in a single pass, and dispatch results to a consumer. For example, if each order is small:

```java
// Java pseudocode, not a standalone program.
// Inside XMLStreamReader.next() loop:

if (event == XMLStreamConstants.START_ELEMENT
        && xml.getLocalName().equals("order")) {
    currentId = xml.getAttributeValue(null, "id");
    // Initialize state for one record.
} else if (event == XMLStreamConstants.CHARACTERS) {
    // Consume character chunk; accumulate only if field has bounds.
} else if (event == XMLStreamConstants.END_ELEMENT
        && xml.getLocalName().equals("order")) {
    // Validate record and send to sink/downstream.
}
```

**This is pseudocode**, containing undeclared variables (`event`, `xml`, `currentId`, sink) to illustrate the state machine; it is not complete Java code.

When formats are complex, track an **XML stack/depth** so an `<order>` element in an unexpected location is not misread. Handle namespaced elements via `getNamespaceURI()` + `getLocalName()`. Do not use `getElementText()` on unbounded fields; do not collect all records into a `List` before processing if the goal is reducing memory.

### 10.1. Dispatching downstream does not eliminate backpressure

If sending each record to a queue/service:
- Bound queue length and concurrency; **never** create an unbounded queue for a large XML source.
- If downstream is slow, pause reading or use a bounded buffer instead of continuing to drain the DB stream uncontrollably.
- Holding a JDBC connection during parsing can cause **pool starvation**. For huge datasets, design a separate batch/offline job or split documents into appropriately sized units.
- Do not share `XMLStreamReader` across threads: parsers/cursors must not be considered thread-safe. You can dispatch **independent records detached from the stream**, provided memory/ordering are controlled.
- For other DB write side effects, design transaction boundaries/idempotency; do not assume distributed processing is atomic merely because the input is one XML document.

### 10.2. When accurate monetary totals are needed

The demo sums `amount` as `long` because it is a **test integer**. When data represents currency with decimals:
- Parse per XML contract using `BigDecimal`; never use `double` for summing money.
- Use `Currency` or domain-appropriate currency metadata.
- Bound digit count/scale and check for overflow, negative values, and precision.
- Never trust an arbitrary `amount` attribute from XML input just because StAX could read the string.

## 11. Character Length, Encoding, and XML Declaration

In the demo, `textUnits=158894` comes from `XMLStreamReader.getTextLength()`. This is the **count of Java `char` units in text events**, not:
- UTF-8 file byte count.
- Unicode code point count.
- Grapheme cluster count (user-perceived characters).
- Bytes transferred by JDBC over the network.

For instance, the emoji `🌏` is one code point but typically occupies **two Java UTF-16 code units**. Vietnamese diacritics, CJK, and emoji have differing UTF-8 byte lengths. `Reader` works with characters; `InputStream` works with bytes.

### 11.1. XML prolog and encoding

The StAX reader accepts a **`Reader`** that has already decoded characters. If the XML source is a UTF-8 file, `Files.newBufferedReader(path, StandardCharsets.UTF_8)` specifies the charset; whereas `SQLXML.getCharacterStream()` returns a Unicode character stream provided by the driver. With `XMLStreamReader` wrapping a Reader, parsing operates on decoded characters without re-interpreting bytes via the XML prolog.

If XML starts from an **`InputStream`**, the parser may use the XML encoding declaration/BOM to detect the charset per the XML specification. Do not assume every XML binary stream is always UTF-8 if the declaration specifies a different encoding.

**Stay consistent:** when emitting XML bytes via a UTF-8 writer, the XML declaration must not declare a different encoding. If byte-for-byte preservation of XML serialization is a legal/digital-signature requirement, SQL XML mapping may not preserve encoding/attribute ordering/namespace prefixes after DB processing; design storage and signatures around a specific contract.

### 11.2. XML escaping and data preservation

`XMLStreamWriter.writeCharacters("A & B")` writes the exact XML representation `A &amp; B`; the parser returns text content `A & B`. Do not confuse this serialization difference with data modification.

The database may re-serialize XML with different attribute ordering, whitespace, namespace prefixes, or declarations while remaining equivalent in **structure/semantics**. If the product requires exact XML comparison, decide on canonical XML or an appropriate domain-specific structural comparison, rather than assuming `String.equals` between two XML serializations must be true.

## 12. DOM, SAX, StAX: Choosing Processing Style by Size and Business Needs

| Approach | Benefits | Trade-offs |
| --- | --- | --- |
| `SQLXML.getString` then DOM | Easy access to any node; convenient XPath. | Materializes string and tree; heavy heap cost for large XML. |
| `getCharacterStream` + StAX cursor | Single-pass event processing; can keep small state. | Must manage state, namespaces, validation, and resource lifetime. |
| `getCharacterStream` + SAX | Streaming callbacks; fits parser pipelines. | Control logic lives in handlers, which can be harder to follow. |
| `SQLXML.getSource(StAXSource.class)` | Accesses driver-supplied StAX source. | Hard to verify parser hardening control when source is untrusted. |
| Server-side XML query/index | Reduces XML transferred to app if DB supports it. | SQL and performance are vendor-dependent; may consume server resources. |

**StAX is not always better than DOM.** For small documents requiring XPath across many parts, DOM can be simpler and fast enough. StAX shines when documents are large, only one pass is needed, or records must be transformed/exported without holding the entire tree.

**Large XML does not necessarily belong inside a single row.** If individual orders inside a huge XML document are queried frequently, consider a relational schema (order rows), DBMS JSON/XML indexes, or file/object storage alongside metadata in the database. Physical design is a separate data modeling problem; `SQLXML + StAX` is an access method, not an automatic data-model optimizer.

## 13. Error Handling and Rollback

Key error categories:

| Scenario | Exception/symptom | Handling |
| --- | --- | --- |
| JDBC driver lacks SQLXML support | `SQLFeatureNotSupportedException`. | Check driver and column type; use a tested alternative mapping, no blind fallback. |
| SQL column is NULL | `getSQLXML(...) == null`. | Distinguish from empty document / missing row. |
| SQLXML read twice or already freed | `SQLException` per object state. | One getter/instance; free after parsing. |
| Connection/transaction closed before parsing | Driver stream error or `SQLException`. | Keep Reader, SQLXML, ResultSet, connection valid. |
| Malformed XML | `XMLStreamException`, possibly with line/column location. | Report error cleanly; do not log sensitive XML payloads. |
| DOCTYPE/external entity | `XMLStreamException` from security policy. | Fail closed; never switch to a weaker parser "to get it parsed". |
| Missing/invalid amount | `NumberFormatException` or null attribute. | Validate schema/attributes and domain rules; do not parse carelessly. |
| Document too large/deep | Size/depth/time limits exceeded. | Stop parsing, roll back/cancel, and clean up resources. |
| Memory grows despite StAX | Driver buffering, a single huge text event, or app collecting records. | Heap profiling, bounded buffers, change driver/mapping/chunking. |
| `XMLStreamReader.close()` called but DB stream still open | Parser.close does not have to close source Reader. | Close Reader separately via try-with-resources. |
| `SQLXML.free()` masks original parse error | Cleanup also throws `SQLException`. | Preserve original error via suppressed exceptions where needed. |
| Output writer fails mid-write | I/O/network failure. | Temp file + cleanup or idempotent output; do not assume DB rollback rolls back files. |
| Pool exhausted | Connection held too long while parsing large document. | Bound concurrency/timeout; use separate batch processing. |

### 13.1. Catching specialized exceptions in proper order

`SQLFeatureNotSupportedException` is a subclass of `SQLException`, so if both appear in the same try block, put the subclass first:

```java
try {
    SQLXML xml = connection.createSQLXML();
    try {
        xml.setString("<orders/>");
        // Bind/execute if the database actually supports it.
    } finally {
        xml.free();
    }
} catch (SQLFeatureNotSupportedException unsupported) {
    // Choose a driver/vendor-verified approach.
} catch (SQLException sqlError) {
    // Other JDBC errors.
}
```

This is a **snippet**, not a complete program; it requires imports `java.sql.SQLXML`, `SQLException`, `SQLFeatureNotSupportedException`, and `Connection connection`. When StAX parses in a JDBC pipeline, `XMLStreamException` is not a subclass of `SQLException`: classify XML input errors separately from database errors. If conversion exceptions are wrapped by JDBC, inspect `getCause()` and `getNextException()` under safe logging policies.

### 13.2. Transactions do not replace resource cleanup

If `connection.setAutoCommit(false)`, you can roll back SQL work when parsing fails. However, rollback does not automatically close every Reader/SQLXML or delete partially written output files. Manage separately:
- Java resources via try-with-resources/finally.
- DB state via commit/rollback.
- File output via temp files/atomic renames when appropriate.
- Job processing state and retry/idempotency per business logic.

Do not retry the same consumed `Reader` after an error. To retry a JDBC stream, **re-open the source/re-read a fresh SQLXML instance** within a valid transaction.

## 14. Performance: Where Is Streaming Happening, Where Is Buffering?

### 14.1. Application side

An `XMLStreamReader` normally does not build a DOM for the entire document. If code retains only counters and current-record state, application-held memory can stay small relative to the whole XML. For tens of thousands of orders, avoiding large `String`/`List` allocations also eases GC.

### 14.2. JDBC driver and database side

There is no universal guarantee that `SQLXML.getCharacterStream()` fetches data chunk-by-chunk over the network. The driver may:
- Materialize SQLXML in memory before returning a Reader.
- Buffer part or all of the XML.
- Use server-side XML value/LOB streaming if supported.
- Hold transactions/cursors open longer while the app parses.
- Re-serialize XML before sending to Java, increasing CPU/IO cost.

Measure on the **exact DBMS, JDBC driver, JDK, XML size, and query plan**. A good app-side StAX strategy does not guarantee optimal behavior at every tier.

### 14.3. Valuable metrics

Monitor:
- Peak heap and GC pauses during XML export/read.
- Time-to-first-event, total latency, and throughput in records/s.
- Count of held connections and connection hold duration.
- Network traffic, DB CPU, I/O, and temporary storage.
- Queue/downstream depth, failed record counts, and DTD-blocked counts.
- Overly deep/large documents rejected and reasons.

Avoid **logging entire XML payloads** or entity values merely for performance measurement; payloads may contain PII, secrets, or customer data.

### 14.4. Do not carelessly reuse parsers/Readers

`XMLStreamReader` is a stateful cursor and must not be shared across requests/threads. `XMLInputFactory` may also have state/provider-specific thread-safety behavior; if reusing it, verify documentation, or instantiate the factory per appropriate scope and cache tested immutable configurations. A JDBC `Reader` may live only for the current transaction; never pass it to an asynchronous job after the method/connection has closed.

## 15. Scenarios for Generating XML Directly in DB and Transforming XML

If the goal is **transforming** large XML into another XML, you can read with StAX and write with `XMLStreamWriter` without materializing DOM:
1. Read the current event.
2. Validate elements/attributes against the schema.
3. Write a corresponding or controlled-modified event.
4. Block DTD/external references and bound payload size.
5. Close the output writer before binding the new SQLXML to a statement.

When transforming namespaces/encodings or adding elements, ensure output remains well-formed and preserves semantics. For XSLT requirements, `Transformer` can run over a hardened SAX/StAX source, restricting external stylesheets/DTDs via JAXP separately. Do not feed a `StAXSource` with an uncontrolled parser into a transformer assuming it is safe.

If you only need to extract a few fields for analytics, **do not rewrite the entire XML** unnecessarily. StAX event processing + database/batch sink is more appropriate.

## 16. Integration Tests Needed Before Production

**Test 1 — Driver/column mapping:** verify native XML type/`Types.SQLXML`, `getSQLXML`, `createSQLXML`, and `setSQLXML` on the real driver; do not assume one DDL fits every database.

**Test 2 — Unicode and namespaces:** XML with Vietnamese, CJK, emoji, XML escapes (`&amp;`), and namespace prefixes; verify information/semantics after round-trip.

**Test 3 — SQL NULL:** a row with SQL NULL returns null SQLXML; a missing row differs from `<orders/>` XML.

**Test 4 — Single-use SQLXML:** only one getter per instance, calling `free` at the end. Keep the parser within the transaction; do not use after commit.

**Test 5 — Multiple CHARACTERS events:** supply text with CDATA, whitespace, and varied encodings; the parser must not assume each element emits exactly one text event.

**Test 6 — XXE/SSRF:** feed DOCTYPE, file/http external entities, and parser configuration failures; no unauthorized file/network access may occur.

**Test 7 — XML bombs:** very deep XML, huge attribute counts, long text, entity expansion; confirm limits hold and do not crash the JVM.

**Test 8 — Errors:** malformed XML, non-numeric amount, missing namespace/root, schema mismatch; distinguish `XMLStreamException` from SQLExceptions.

**Test 9 — Large XML:** compare getString+DOM with Reader+StAX for memory, GC, CPU, network, and connection-pool occupancy.

**Test 10 — Slow downstream:** simulate a slow consumer/full queue; verify backpressure/bounded memory, timeouts, and cancellation work.

**Test 11 — Writer closure:** when writing XML via `SQLXML.setCharacterStream`, verify `XMLStreamWriter` and Writer close before `PreparedStatement.executeUpdate`.

**Test 12 — Transaction failure:** throw an exception mid-parse, roll back SQL, close/free all resources, and handle retries with a fresh source and idempotency.

**Test 13 — Serialization differences:** the DB may alter whitespace/attribute order/prefixes. Compare using appropriate XML semantics/canonicalization policies.

**Test 14 — Pool reuse:** after reading large XML, the connection returned to the pool retains no unclosed cursor/Reader/SQLXML and is not held indefinitely.

**Test 15 — Parser provider upgrade:** when changing StAX provider/JDK, re-run security/property compatibility tests; do not assume every parser behaves identically.

## 17. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Right approach |
| --- | --- | --- |
| `sqlxml.getString()` then `getCharacterStream()` | SQLXML is read twice. | Pick one getter; parse in one pass. |
| `try (SQLXML x = ...)` | Won't compile because SQLXML is not AutoCloseable. | `try/finally` with `free()`. |
| Closing JDBC ResultSet before StAX parse | Reader may become invalid. | Finish reading within transaction/cursor scope. |
| Calling only `XMLStreamReader.close()` | Underlying Reader may stay open. | Close Reader separately. |
| Disabling only `SUPPORT_DTD` assuming DOCTYPE always fails | Some parsers skip DTD and keep parsing. | Combine disabling external entities, resolver, and DTD-rejection policy. |
| Not configuring external entities | XXE/SSRF risk. | Harden XMLInputFactory and fail closed. |
| Calling `getElementText()` on unbounded fields | Materializes a large String. | Process CHARACTERS chunks. |
| Keeping a `List` of all records after parsing | Loses bounded-memory benefit. | Use bounded sinks/batches/queues. |
| Assuming `getCharacterStream` guarantees zero-copy | Driver may buffer. | Benchmark the real driver/DBMS. |
| Using XML prefix as a fixed identifier | Mishandles namespaces. | Check namespace URI + local name. |
| Using `getTextLength()` as UTF-8 byte count | Wrong unit. | Distinguish char units/bytes/codepoints. |
| Forgetting to close writer after `writeCharacters` | Stream incomplete before SQL execute. | Close XMLStreamWriter and Writer before execute. |
| Building SQL by concatenating ID/XML text | SQL injection/escaping issues. | PreparedStatement bind params. |
| Parsing monetary amount with double | Precision errors. | BigDecimal + validation. |
| Retrying on an already consumed Reader | Stream EOF, missing data. | Open a fresh source/SQLXML. |
| Concluding XML behavior from a single driver | Vendor behaviors differ. | Integration test the exact stack. |

## 18. Review Questions

**Question 1.** Why combine `SQLXML.getCharacterStream()` with StAX for very large XML?

**Answer:** It lets the application process XML event by event, avoiding forcing a `String`/DOM tree for the entire XML. However, the driver/server may still buffer internally; real measurement is needed.

**Question 2.** Can you call `getSource(StAXSource.class)` and then `getCharacterStream()` on the same SQLXML?

**Answer:** No. One SQLXML instance can be read at most once. Choose one getter depending on the level of parser control desired.

**Question 3.** Does `XMLStreamReader.close()` automatically close the underlying JDBC `Reader`?

**Answer:** Do not assume so. The StAX contract does not require the parser to close its input stream; use try-with-resources for the Reader separately.

**Question 4.** Does `SUPPORT_DTD=false` guarantee every DOCTYPE makes the parser throw immediately?

**Answer:** No. Some implementations skip DTDs; enforcing a DOCTYPE ban requires combining policy/DTD-event rejection or provider-specific mechanisms, in addition to blocking external entities.

**Question 5.** Why is `getElementText()` unsuitable for hundreds of MB of content?

**Answer:** The method collects element text into a String, losing application-tier streaming benefits. Processing bounded CHARACTERS chunks is more appropriate.

**Question 6.** After `getSQLXML` returns null, should you parse it with StAX?

**Answer:** No. That is SQL NULL; distinguish it from an empty XML document and from no row.

**Question 7.** Which unit does `getTextLength` measure?

**Answer:** Text event length in Java `char` units; not UTF-8 bytes or Unicode code points.

**Question 8.** To write large XML into SQLXML using StAX, what must be closed before `executeUpdate()`?

**Answer:** Finish/close `XMLStreamWriter` and the Writer returned from `SQLXML.setCharacterStream()` before binding/executing. Finally call `SQLXML.free()`.

**Question 9.** Can a StAX parser alone verify business XSD compliance?

**Answer:** No. Pull parsing only ensures XML is well-formed per the parser; XSD/contract validation is a separate step needing a secure schema/validator.

**Question 10.** Why must `SQLXML + StAX` be tested separately on a real driver?

**Answer:** SQL XML types/mappings, buffering, transactions, and stream lifetimes are driver/DBMS-specific; the standalone StAX demo does not verify them.

## 19. Deployment Checklist

1. Verify the DB column maps to SQL XML and the JDBC driver supports `SQLXML`.
2. Keep `ResultSet`/transaction open throughout parsing; call `SQLXML.getCharacterStream()` only once.
3. Build a secure `XMLInputFactory`: disable DTD/external entities, block external DTD access, fail-closed resolver.
4. If policy forbids DOCTYPE, **enforce rejection** rather than merely hoping `SUPPORT_DTD=false` throws.
5. Loop `XMLStreamReader.next()` by event/state without building full DOM/String/records.
6. For large text, process `getTextCharacters`/`getTextLength` in chunks and enforce bounds.
7. Validate XML namespaces, root, depth, attribute/data types, and domain schema.
8. Do not treat StAX as an XSD validator by default.
9. Close parser, Reader, call SQLXML.free, and only then close ResultSet/commit/return connection.
10. Use PreparedStatement to bind SQL parameters; never concatenate XML/IDs from input into SQL.
11. Protect resources: size, depth, timeout, concurrency, downstream queues, and connection pools.
12. Measure memory/GC/latency on the real driver; do not assume system-wide streaming.
13. When writing XML: create SQLXML, use StAX writer, **close output before execute**, free afterward.
14. Test malformed XML, SQL NULL, Unicode, namespaces, XXE, unsupported driver features, rollback, and retry.
15. Apply supported Java 17+ knowledge; no legacy XML parsers/JDBC APIs needed.

## 20. Official and Security References

- [Java SE 17 — SQLXML](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): single-read/write, transaction validity, streams, `getSource`, and `free()`.
- [Java SE 17 — Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): `createSQLXML` and transactions.
- [Java SE 17 — ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML` and row/stream scope.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML`, bind, and execute.
- [Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX security properties and factory.
- [Java SE 17 — XMLStreamReader](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): event cursor, `getTextCharacters`, `getTextLength`, and `close`.
- [Java SE 17 — XMLOutputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLOutputFactory.html): writer factory.
- [Java SE 17 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): creating XML via events.
- [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html): `ACCESS_EXTERNAL_DTD`.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): StAX anti-XXE, external entities, resolver.
- [Java SE 25 — SQLXML](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLXML.html): API supported in modern JDKs.
