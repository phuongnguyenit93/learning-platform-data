# SQLXML: Reader, Writer, Streams, and Resource Closing Order in JDBC

## 1. Why Does Closing Order Determine Correctness?

`java.sql.SQLXML` is JDBC's abstraction of an **SQL XML value**. It may be a logical handle to a resource inside the database rather than a `String` in RAM. The API allows operations through `String`, `Reader`, `Writer`, `InputStream`, `OutputStream`, or XML APIs like DOM/StAX/SAX. If you open a write stream and execute when the stream is **not yet closed**, the XML may be incomplete; per current JavaDoc, XML-producing streams **must be closed before execute**, otherwise `SQLException` may occur.

This is the difference between "having called `write`" and "having **completed** an SQLXML value". A program must manage separately:

1. **Write side:** `Writer` or `OutputStream` from `setCharacterStream/setBinaryStream`, closed **before bind/execute**.
2. **Read side:** `Reader` or `InputStream` from `getCharacterStream/getBinaryStream`, closed **after finishing reading**, before freeing SQLXML.
3. **SQLXML object:** `free()` after the statement finishes using it or after the read stream ends.
4. **JDBC owners:** `ResultSet`, `PreparedStatement`, and `Connection` closed/returned to the pool when the corresponding work is complete.

Two brief diagrams:

~~~text
WRITE:
Connection.createSQLXML
  -> SQLXML.setCharacterStream
  -> Writer.write
  -> Writer.close
  -> PreparedStatement.setSQLXML
  -> PreparedStatement.executeUpdate
  -> SQLXML.free
  -> PreparedStatement.close
  -> Connection.close/return-to-pool

READ:
ResultSet.next
  -> ResultSet.getSQLXML
  -> SQLXML.getCharacterStream
  -> Reader.read / parser processes XML
  -> Reader.close
  -> SQLXML.free
  -> ResultSet.close
  -> PreparedStatement.close
  -> Connection.close/return-to-pool
~~~

**Version note:** `SQLXML` on **Java 17** does not inherit `AutoCloseable`, so placing `SQLXML` directly in `try-with-resources` does not compile under `javac --release 17`. Java SE 26 made `SQLXML extend AutoCloseable` and added `close()`. `free()` remains a current API that works on Java 17+, so this lesson uses `try/finally` with `free()` for compatibility.

## 2. Key APIs of SQLXML

| API | Input/output data | Purpose and lifecycle |
| --- | --- | --- |
| `Connection.createSQLXML()` | `SQLXML` | Creates an XML value for **writing** |
| `ResultSet.getSQLXML(index/label)` | `SQLXML` or `null` | Reads an XML column value; SQL NULL returns null |
| `SQLXML.setString(xml)` | Takes `String` | Writes once from existing content |
| `SQLXML.setCharacterStream()` | Returns `Writer` | Writes XML as Unicode characters; **close Writer before execute** |
| `SQLXML.setBinaryStream()` | Returns `OutputStream` | Writes XML as bytes; **close OutputStream before execute** |
| `SQLXML.setResult(...)` | Returns XML `Result` | DOM/SAX/StAX/Stream transformation; must complete before execute |
| `SQLXML.getString()` | Returns `String` | Reads XML once; may materialize the full document |
| `SQLXML.getCharacterStream()` | Returns `Reader` | Reads XML characters; close Reader before free |
| `SQLXML.getBinaryStream()` | Returns `InputStream` | Reads XML bytes per XML encoding rules |
| `SQLXML.getSource(...)` | Returns XML `Source` | Reads XML via DOM/SAX/StAX/Stream |
| `PreparedStatement.setSQLXML(...)` | Takes `SQLXML` | Binds XML value to a parameter |
| `SQLXML.free()` | Returns nothing | Releases XML/driver resources |
| `SQLXML.close()` | Returns nothing | Present in newer Java SE; do not use in code targeting Java 17 |

These methods are **standard JDBC APIs** currently in effect. Whether a driver/database supports real SQL XML or a specific `Source`/`Result` must be tested per driver. `SQLFeatureNotSupportedException` may appear for unsupported capabilities.

### 2.1. An SQLXML is not an infinitely readable/writable StringBuilder

Per JavaDoc, reading/writing XML via SQLXML has conceptual **readable** and **writable** states; reading/writing can happen at most once. Calling a read method such as `getString`, `getCharacterStream`, `getBinaryStream`, or `getSource` transitions state to **not readable**; similarly, a write method transitions state to **not writable**. Implementations may simultaneously restrict the remaining state.

Therefore avoid:

~~~java
String first = sqlxml.getString();
Reader second = sqlxml.getCharacterStream(); // not portable
~~~

This is an **anti-pattern**, not two guaranteed independent read paths. Pick one read path and, if content must be reused, move it into an application-owned representation within the valid scope. Never keep an SQLXML locator and try to read repeatedly after the transaction.

### 2.2. Reader/Writer is not synonymous with InputStream/OutputStream

`Reader` and `Writer` operate on **Java characters** and do not take a charset per call. `InputStream` and `OutputStream` operate on **bytes**, with XML encoding governed by XML 1.0. If the XML has declaration `encoding="UTF-8"`, ensure bytes sent via `setBinaryStream` are actually UTF-8; do not rely arbitrarily on the platform-default charset.

Example of an XML value:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<note>Xin chào &amp; JDBC 🚀</note>
~~~

With `Reader`, the emoji character may be represented by two UTF-16 code units in Java; with `InputStream`, the emoji is encoded into multiple UTF-8 bytes. A database may serialize XML into different byte forms while preserving the same **meaningful XML content**.

## 3. Proper Writer Pattern on Java 17+

When you have an open `Connection connection` and an appropriate XML column:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    try (Writer writer = xml.setCharacterStream()) {
        writer.write("<note>Xin chào &amp; JDBC</note>");
    } // Writer closes before bind/execute

    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_documents(id, payload) VALUES (?, ?)")) {
        ps.setLong(1, 42L);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
~~~

**This is an integration snippet**, not a standalone program: it requires importing `java.sql.SQLXML`, `java.sql.PreparedStatement`, `java.io.Writer`, and a database with table `xml_documents(id,payload)`. If supported by the driver, steps happen in order:

- Create SQLXML on the connection.
- Obtain Writer via `setCharacterStream` and write the entire document.
- `try-with-resources` closes the Writer, even if `write` throws an exception.
- Only then bind SQLXML to `PreparedStatement` and execute.
- Free SQLXML **after execute completes**; close/return the connection per its broader owner.

**Do not free SQLXML right after `ps.setSQLXML` and before `executeUpdate`**, because the driver may consume the value only at execute. `setSQLXML` might not have transferred all XML to the server yet.

### 3.1. Closing Writer is not enough if data is incomplete

If `writer.write(...)` or `writer.close()` throws `IOException`, do not proceed to execute an incomplete XML. Invalid XML may also be detected by the driver at `setSQLXML` or `executeUpdate`. `flush()` **does not replace `close()`**: flush is not an end-of-stream signal.

Anti-pattern:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    try (Writer writer = xml.setCharacterStream()) {
        writer.write("<note>unfinished</note>");
        ps.setSQLXML(1, xml);
        ps.executeUpdate(); // executing while Writer is still open: wrong order
    }
} finally {
    xml.free();
}
~~~

This snippet demonstrates the bug. Place `setSQLXML`/`executeUpdate` calls **outside the Writer scope**. Per JDBC documentation, XML-writing streams must close before execute; an implementation may throw `SQLException` earlier right upon binding.

### 3.2. Why is finally needed for SQLXML?

`SQLXML.free()` releases XML resources even when bind/execute fails. On Java 17, SQLXML is not `AutoCloseable`, so use `finally`. On Java SE 26, `close()` is supported; nevertheless, `free()` remains the portable choice for code built with `--release 17`.

During cleanup in production, handle the possibility that `free()` itself throws `SQLException`. A bare `finally` can mask the primary exception if cleanup also errors; a helper managing suppressed exceptions or a framework resource lifecycle may be needed.

## 4. Proper Reader Order

When using a `ResultSet rs` positioned on a valid row:

~~~java
SQLXML xml = rs.getSQLXML("payload");
if (xml != null) {
    try {
        try (Reader reader = xml.getCharacterStream()) {
            // Read or parse XML while ResultSet remains open.
        } // Reader.close()
    } finally {
        xml.free();
    }
}
~~~

This is a snippet inside an open transaction/query. **The read stream must not be returned outside the scope if ResultSet/connection will close before the caller finishes using it.**

A full surrounding pattern:

~~~java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT payload FROM xml_documents WHERE id = ?")) {
    ps.setLong(1, 42L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            SQLXML xml = rs.getSQLXML(1);
            if (xml != null) {
                try {
                    try (Reader reader = xml.getCharacterStream()) {
                        // Process document.
                    }
                } finally {
                    xml.free();
                }
            }
        }
    }
}
~~~

When `ResultSet.getSQLXML(...)` returns `null`, the column holds SQL NULL; do not call `getCharacterStream()` or `free()` on null. If data is large, read sequentially via buffer or parser. `Reader.transferTo(StringWriter)` is convenient in demos but materializes the whole XML in RAM.

### 4.1. Reader must finish before ResultSet

Some JDBC drivers use a locator/cursor/transaction to serve XML data. If you close `ResultSet` or return the connection to the pool while Reader is still reading, remaining data may become inaccessible.

**Right:** Reader.close → SQLXML.free → ResultSet.close → Statement.close → Connection.close/return pool.

**Wrong:** closing ResultSet first, then passing Reader to another thread to continue using.

### 4.2. When to retrieve XML as String?

For very small XML:

~~~java
SQLXML xml = rs.getSQLXML(1);
if (xml != null) {
    try {
        String document = xml.getString(); // one read path
        // Process document.
    } finally {
        xml.free();
    }
}
~~~

This is a snippet, not a standalone command. `getString` can cause huge allocations for MB/GB documents. If streaming is needed, prefer Reader/StAX/SAX and verify the driver's real streaming capability.

## 5. Binary Stream: Complete Bytes Before Execute

The byte-writing path resembles Writer:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    byte[] bytes = """
            <?xml version="1.0" encoding="UTF-8"?>
            <note>Tiếng Việt</note>
            """.getBytes(StandardCharsets.UTF_8);

    try (OutputStream output = xml.setBinaryStream()) {
        output.write(bytes);
    }
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_documents(payload) VALUES (?)")) {
        ps.setSQLXML(1, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
~~~

This is a snippet requiring Java 17+, a JDBC driver, schema, and imports `java.io.OutputStream`, `StandardCharsets`. The XML declaration and bytes must be consistent: UTF-8 is used here. **Close OutputStream before bind/execute**, do not just call `flush`.

Read path:

~~~java
SQLXML xml = rs.getSQLXML(1);
if (xml != null) {
    try {
        try (InputStream input = xml.getBinaryStream()) {
            // Parse XML via an encoding-aware parser, or copy bytes.
        }
    } finally {
        xml.free();
    }
}
~~~

Note that the DB/driver may re-serialize XML into bytes different from the input; do not use `Arrays.equals` on original bytes and returned bytes as a guarantee of semantic equality in integration tests. For XML documents whose namespace/whitespace/encoding representations differ while being equivalent in content, inspect structure with a secure parser or canonicalization when appropriate.

## 6. Source/Result, XML Parsers, and Security

`SQLXML.getSource` and `setResult` let you work with `DOMSource`, `StAXSource`, `SAXSource`, `StreamSource`, `DOMResult`, `StAXResult`, `SAXResult`, and `StreamResult` depending on driver capabilities. Example:

~~~java
DOMSource source = xml.getSource(DOMSource.class);
Document document = (Document) source.getNode();
~~~

This is a snippet requiring imports `javax.xml.transform.dom.DOMSource` and `org.w3c.dom.Document`. For writing, `sqlxml.setResult(StAXResult.class)` can supply an `XMLStreamWriter`; you must end the document and complete the writer/output before execute.

Do not assume every `Result` has a `close()` method like Writer: `DOMResult` is a DOM node holder, while `StAXResult` contains a writer. Follow the completion protocol of the respective API and the driver documentation, ensuring **any stream opened for writing XML is closed before execute**.

If XML is untrusted, configure the parser against **XXE/external entities/DTD expansion**, and bound size, depth, and processing time. StAX example:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
~~~

This is a snippet. If the parser does not support required security properties, refuse processing or choose another safe provider; do not silently parse external entities. Do not treat passing data through `SQLXML` as protection against XXE.

### 6.1. Closing the StAX parser does not replace closing Reader

A sequence when parsing:

~~~text
rs.getSQLXML
  -> xml.getCharacterStream()
  -> XMLInputFactory.createXMLStreamReader(reader)
  -> parser.next() ...
  -> XMLStreamReader.close()
  -> Reader.close()
  -> SQLXML.free()
  -> ResultSet.close()
~~~

`XMLStreamReader.close()` cannot be assumed to automatically close an application-supplied Reader. If the Reader has separate ownership, use `try-with-resources` for the Reader outside the parser scope. SAX/DOM/Transformer have similar contracts for InputSource/StreamSource, output streams, and parser lifecycles.

## 7. Self-Contained Java 17+ Example: Strict Test Double Verifying Order

### 7.1. Testing mechanism

The JDK has the `java.sql.SQLXML` interface, but no XML database is guaranteed to be installed on every machine. To learn stream-closing principles and API state, `SqlXmlResourceDemo.java` creates a **strict in-memory test double**:

- `StrictXml` implements `SQLXML` while storing content only in Java memory.
- `setCharacterStream` and `setBinaryStream` return a Writer/OutputStream that records data and only marks complete **on close**.
- The `PreparedStatement` proxy rejects binding while the stream is still open; records bind/execute timestamps.
- The `ResultSet` proxy creates a read-only SQLXML allowing one read and blocking a second.
- `free` marks the object expired.
- Event logs clearly record the order `writer.close`, `sqlxml.bind`, `statement.execute`, `sqlxml.free`, `statement.close`; similarly for Reader and binary streams.

This is a **test double** of application logic; it **does not** connect to a database and does not claim production drivers internally mirror the proxy. It uses only Java SE 17+ and was compiled/run on JDK 24.

### 7.2. Complete Code: `SqlXmlResourceDemo.java`

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import javax.xml.transform.Result;
import javax.xml.transform.Source;

public class SqlXmlResourceDemo {
    private static final String XML =
            "<note>Xin ch\u00E0o &amp; JDBC \uD83D\uDE80</note>";

    static final class StrictXml implements SQLXML {
        private final List<String> events;
        private final boolean fromDatabase;
        private String content;
        private boolean writingStarted;
        private boolean writingDone;
        private boolean readDone;
        private boolean freed;

        StrictXml(List<String> events) {
            this.events = events;
            this.fromDatabase = false;
        }

        StrictXml(String content, List<String> events) {
            this.events = events;
            this.fromDatabase = true;
            this.content = content;
        }

        private void live() throws SQLException {
            if (freed) throw new SQLException("SQLXML freed");
        }

        private void mayWrite() throws SQLException {
            live();
            if (fromDatabase || writingStarted) {
                throw new SQLException("SQLXML not writable");
            }
            writingStarted = true;
        }

        private void mayRead() throws SQLException {
            live();
            if (!fromDatabase || readDone) {
                throw new SQLException("SQLXML not readable");
            }
            readDone = true;
        }

        boolean isComplete() {
            return !freed && writingDone;
        }

        String writtenValue() {
            return content;
        }

        @Override public Writer setCharacterStream() throws SQLException {
            mayWrite();
            StringBuilder buffer = new StringBuilder();
            return new Writer() {
                private boolean closed;
                private void ensureOpen() throws IOException {
                    if (closed) throw new IOException("Writer closed");
                }
                @Override public void write(char[] chars, int off, int len)
                        throws IOException {
                    ensureOpen();
                    buffer.append(chars, off, len);
                }
                @Override public void flush() throws IOException {
                    ensureOpen();
                }
                @Override public void close() {
                    if (!closed) {
                        closed = true;
                        content = buffer.toString();
                        writingDone = true;
                        events.add("writer.close");
                    }
                }
            };
        }

        @Override public OutputStream setBinaryStream() throws SQLException {
            mayWrite();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            return new OutputStream() {
                private boolean closed;
                private void ensureOpen() throws IOException {
                    if (closed) throw new IOException("OutputStream closed");
                }
                @Override public void write(int b) throws IOException {
                    ensureOpen();
                    bytes.write(b);
                }
                @Override public void write(byte[] b, int off, int len)
                        throws IOException {
                    ensureOpen();
                    bytes.write(b, off, len);
                }
                @Override public void close() {
                    if (!closed) {
                        closed = true;
                        content = bytes.toString(StandardCharsets.UTF_8);
                        writingDone = true;
                        events.add("output.close");
                    }
                }
            };
        }

        @Override public Reader getCharacterStream() throws SQLException {
            mayRead();
            return new StringReader(content) {
                private boolean closed;
                @Override public void close() {
                    if (!closed) {
                        closed = true;
                        events.add("reader.close");
                    }
                    super.close();
                }
            };
        }

        @Override public InputStream getBinaryStream() throws SQLException {
            mayRead();
            return new ByteArrayInputStream(content.getBytes(
                    StandardCharsets.UTF_8)) {
                private boolean closed;
                @Override public void close() throws IOException {
                    if (!closed) {
                        closed = true;
                        events.add("input.close");
                    }
                    super.close();
                }
            };
        }

        @Override public String getString() throws SQLException {
            mayRead();
            return content;
        }

        @Override public void setString(String value) throws SQLException {
            mayWrite();
            content = value;
            writingDone = true;
            events.add("setString");
        }

        @Override public <T extends Source> T getSource(Class<T> cls)
                throws SQLException {
            throw new SQLFeatureNotSupportedException("getSource");
        }

        @Override public <T extends Result> T setResult(Class<T> cls)
                throws SQLException {
            throw new SQLFeatureNotSupportedException("setResult");
        }

        @Override public void free() {
            if (!freed) {
                freed = true;
                events.add("sqlxml.free");
            }
        }
    }

    static PreparedStatement statement(List<String> events) {
        final String[] bound = {null};
        InvocationHandler handler = (proxy, method, args) -> {
            return switch (method.getName()) {
                case "setSQLXML" -> {
                    StrictXml xml = (StrictXml) args[1];
                    if (!xml.isComplete()) {
                        throw new SQLException("Close XML writer before bind");
                    }
                    bound[0] = xml.writtenValue();
                    events.add("sqlxml.bind");
                    yield null;
                }
                case "executeUpdate" -> {
                    if (bound[0] == null) {
                        throw new SQLException("No XML bound");
                    }
                    events.add("statement.execute");
                    yield 1;
                }
                case "close" -> {
                    events.add("statement.close");
                    yield null;
                }
                default -> throw new SQLFeatureNotSupportedException(
                        method.getName());
            };
        };
        return (PreparedStatement) Proxy.newProxyInstance(
                PreparedStatement.class.getClassLoader(),
                new Class<?>[] {PreparedStatement.class}, handler);
    }

    static ResultSet resultSet(String value, List<String> events) {
        final boolean[] advanced = {false};
        InvocationHandler handler = (proxy, method, args) -> {
            return switch (method.getName()) {
                case "next" -> !advanced[0] && (advanced[0] = true);
                case "getSQLXML" -> new StrictXml(value, events);
                case "close" -> {
                    events.add("resultset.close");
                    yield null;
                }
                default -> throw new SQLFeatureNotSupportedException(
                        method.getName());
            };
        };
        return (ResultSet) Proxy.newProxyInstance(
                ResultSet.class.getClassLoader(),
                new Class<?>[] {ResultSet.class}, handler);
    }

    public static void main(String[] args) throws Exception {
        List<String> writeEvents = new ArrayList<>();
        StrictXml forWrite = new StrictXml(writeEvents);
        try (PreparedStatement ps = statement(writeEvents)) {
            try {
                try (Writer writer = forWrite.setCharacterStream()) {
                    writer.write(XML);
                    try {
                        ps.setSQLXML(1, forWrite);
                        throw new AssertionError("Open Writer accepted");
                    } catch (SQLException expected) {
                        System.out.println(
                                "Open Writer before bind: rejected");
                    }
                }
                ps.setSQLXML(1, forWrite);
                System.out.println("Character bind complete: "
                        + forWrite.isComplete());
                System.out.println("Execute update count: "
                        + ps.executeUpdate());
            } finally {
                forWrite.free();
            }
        }
        System.out.println("Write close order: "
                + String.join(" > ", writeEvents));

        List<String> readEvents = new ArrayList<>();
        try (ResultSet rs = resultSet(XML, readEvents)) {
            if (!rs.next()) throw new AssertionError("No row");
            SQLXML fromDb = rs.getSQLXML(1);
            try {
                StringWriter text = new StringWriter();
                try (Reader reader = fromDb.getCharacterStream()) {
                    reader.transferTo(text);
                }
                System.out.println("Character Reader intact: "
                        + XML.equals(text.toString()));
                try {
                    fromDb.getString();
                    throw new AssertionError("Second read accepted");
                } catch (SQLException expected) {
                    System.out.println("Second read: rejected");
                }
            } finally {
                fromDb.free();
            }
            try {
                fromDb.getString();
                throw new AssertionError("Read after free accepted");
            } catch (SQLException expected) {
                System.out.println("Read after free: rejected");
            }
        }
        System.out.println("Read close order: "
                + String.join(" > ", readEvents));

        List<String> binaryEvents = new ArrayList<>();
        StrictXml binary = new StrictXml(binaryEvents);
        try (PreparedStatement ps = statement(binaryEvents)) {
            try {
                try (OutputStream output = binary.setBinaryStream()) {
                    output.write(XML.getBytes(StandardCharsets.UTF_8));
                }
                ps.setSQLXML(1, binary);
                ps.executeUpdate();
            } finally {
                binary.free();
            }
        }
        List<String> binaryReadEvents = new ArrayList<>();
        try (ResultSet rs = resultSet(XML, binaryReadEvents)) {
            if (!rs.next()) throw new AssertionError("No binary row");
            SQLXML fromDb = rs.getSQLXML(1);
            try {
                try (InputStream input = fromDb.getBinaryStream()) {
                    byte[] bytes = input.readAllBytes();
                    System.out.println("Binary UTF-8 intact: "
                            + Arrays.equals(bytes,
                                    XML.getBytes(StandardCharsets.UTF_8)));
                }
            } finally {
                fromDb.free();
            }
        }
        System.out.println("Binary write order: "
                + String.join(" > ", binaryEvents));
        System.out.println("Binary read order: "
                + String.join(" > ", binaryReadEvents));
        System.out.println("Test double only (no database): true");
    }
}
~~~

### 7.3. Run Command and Exact Output

Save under the exact name `SqlXmlResourceDemo.java` and run in the file's directory:

~~~sh
javac --release 17 SqlXmlResourceDemo.java
java SqlXmlResourceDemo
~~~

**Exact stdout** verified when compiled with `javac --release 17` and run on JDK 24:

~~~text
Open Writer before bind: rejected
Character bind complete: true
Execute update count: 1
Write close order: writer.close > sqlxml.bind > statement.execute > sqlxml.free > statement.close
Character Reader intact: true
Second read: rejected
Read after free: rejected
Read close order: reader.close > sqlxml.free > resultset.close
Binary UTF-8 intact: true
Binary write order: output.close > sqlxml.bind > statement.execute > sqlxml.free > statement.close
Binary read order: input.close > sqlxml.free > resultset.close
Test double only (no database): true
~~~

Each line conveys a specific meaning:

- `Open Writer before bind: rejected`: the strict test double rejects binding before Writer.close.
- `Write close order`: complete Writer before binding, executing, freeing SQLXML, and closing the statement.
- `Second read: rejected`: the SQLXML read path must not be assumed to allow replay.
- `Read after free: rejected`: SQLXML is no longer valid after free.
- `Binary UTF-8 intact: true`: UTF-8 bytes are preserved accurately **in the in-memory fixture**; this does not claim a real DB will serialize identical bytes.
- Event logs show Reader/InputStream closing before SQLXML.free and ResultSet.close.
- `Test double only` explicitly reminds that there is no driver/database round-trip in this program.

Unicode in the source is written with `\u00E0` and `\uD83D\uDE80` so compilers can read the file as ASCII; at runtime, those are the actual "à" character and 🚀 emoji. A separate Java 17 compilation confirmed both diacritics and supplementary code points.

## 8. Real JDBC Example with Protective Configuration: LiveSqlXmlProbe

If you have a database/driver supporting an SQL `XML` column, a real program can be written as follows. The program does not create the table; before running, table `xml_documents(id, payload)` must exist, where `id` accepts a string UUID and `payload` accepts an SQL XML value.

### 8.1. Complete Source: `LiveSqlXmlProbe.java`

~~~java
import java.io.Reader;
import java.io.StringWriter;
import java.io.Writer;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLXML;
import java.util.Properties;
import java.util.UUID;

public class LiveSqlXmlProbe {
    public static void main(String[] args) throws Exception {
        String url = System.getenv("JDBC_URL");
        if (url == null || url.isBlank()) {
            System.out.println(
                    "Set JDBC_URL and install a JDBC XML-capable driver.");
            return;
        }
        Properties props = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) props.setProperty("user", user);
        if (password != null) props.setProperty("password", password);

        try (Connection connection =
                     DriverManager.getConnection(url, props)) {
            String id = UUID.randomUUID().toString();
            SQLXML value = connection.createSQLXML();
            try {
                try (Writer writer = value.setCharacterStream()) {
                    writer.write("<note>Xin ch\u00E0o &amp; JDBC</note>");
                }

                try (PreparedStatement ps = connection.prepareStatement(
                        "INSERT INTO xml_documents(id, payload) VALUES (?, ?)")) {
                    ps.setString(1, id);
                    ps.setSQLXML(2, value);
                    ps.executeUpdate();
                }
            } finally {
                value.free();
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT payload FROM xml_documents WHERE id = ?")) {
                ps.setString(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.next()) {
                        SQLXML fromDb = rs.getSQLXML(1);
                        if (fromDb != null) {
                            try {
                                StringWriter output = new StringWriter();
                                try (Reader reader =
                                             fromDb.getCharacterStream()) {
                                    reader.transferTo(output);
                                }
                                System.out.println(
                                        "Read XML characters: "
                                        + output.toString().length());
                            } finally {
                                fromDb.free();
                            }
                        }
                    }
                }
            }
        }
    }
}
~~~

### 8.2. Compilation and Testing Limitations

~~~sh
javac --release 17 LiveSqlXmlProbe.java
java LiveSqlXmlProbe
~~~

Compiled successfully on JDK 24. If **`JDBC_URL` is not configured**, exact stdout:

~~~text
Set JDBC_URL and install a JDBC XML-capable driver.
~~~

The guard branch has been run. No driver/database/XML schema was provided to perform real SQL, so **no live round-trip test is claimed**. When a driver is available, set `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` appropriately and add the JDBC driver JAR to the runtime classpath. Never hard-code credentials in source code or logs.

Sample Linux/macOS command:

~~~sh
java -cp ".:/path/to/driver.jar" LiveSqlXmlProbe
~~~

On Windows, the classpath separator is `;`, for example:

~~~text
java -cp ".;C:\drivers\driver.jar" LiveSqlXmlProbe
~~~

JAR paths are illustrative only. The DBMS may re-serialize XML (changing declarations, namespace prefixes, whitespace) and may not support all `SQLXML` methods. The program prints the **actual number of XML characters read**, avoiding any assumed stdout for an untested database.

## 9. Closing Order When Using Source/Result with StAX

When using a parser to process large XML:

~~~text
SQLXML.getCharacterStream
  -> XMLInputFactory.createXMLStreamReader(reader)
  -> XMLStreamReader.next() ...
  -> XMLStreamReader.close()
  -> Reader.close()
  -> SQLXML.free()
  -> ResultSet.close()
~~~

A snippet:

~~~java
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

SQLXML xml = rs.getSQLXML(1);
if (xml != null) {
    try {
        try (Reader reader = xml.getCharacterStream()) {
            XMLStreamReader parser =
                    factory.createXMLStreamReader(reader);
            try {
                while (parser.hasNext()) {
                    parser.next();
                }
            } finally {
                parser.close();
            }
        }
    } finally {
        xml.free();
    }
}
~~~

This is a snippet in a context with `ResultSet rs` and `javax.xml.stream` imports. In real execution, add size/depth/processing-time limits; do not use an unhardened XMLInputFactory on untrusted XML. If the parser provider does not support required security properties, **fail closed**.

StAX `parser.close` does not necessarily close the input Reader, so close **both** according to ownership. If using SAX/DOM/Transformer, check the corresponding API contract and avoid closing ResultSet while the parser is still reading.

## 10. Error Handling When Streams and SQLXML Both Fail

| Stage | Possible errors | How to handle |
| --- | --- | --- |
| `Connection.createSQLXML` | `SQLFeatureNotSupportedException`, connection error | Check driver and SQL XML type |
| `setCharacterStream/setBinaryStream` | State not writable, driver error | Stop operation and clean up |
| `Writer.write/OutputStream.write` | `IOException` | Do not bind incomplete XML |
| `Writer.close/OutputStream.close` | Finalize/flush failure | Do not execute; release resources |
| `PreparedStatement.setSQLXML` | Writer unclosed, type mismatch | Ensure proper order and schema |
| `executeUpdate` | Invalid XML, DB/transaction error | Handle `SQLException`, roll back if needed |
| `ResultSet.getSQLXML` | SQL NULL or driver error | Check for null |
| `getCharacterStream/getBinaryStream` | SQLXML already read, already freed, not readable | Respect one-shot state |
| `Reader.read/InputStream.read` | `IOException`/parse error | Close stream and free in finally |
| `SQLXML.free` | Cleanup `SQLException` | Log/suppress properly to avoid masking cause |

With `try-with-resources`, if code inside try throws an exception and `close` also errors, Java provides **suppressed exceptions**. When calling `SQLXML.free` in `finally` on Java 17, if free also throws while an operation is failing, design a logging/suppressed-exception helper so the primary error is not masked in production.

Do not catch `IOException` and continue calling `setSQLXML/execute` as if nothing happened. At that point the document may be only partially written or improperly closed.

## 11. Transactions, Connection Pools, and XML Ownership

`SQLXML` may be a logical locator valid within the **transaction that created it**. Do not cache SQLXML as an entity field or pass an SQLXML Reader to another thread after the transaction has closed.

In an application using a pool:

~~~text
Borrow Connection
  -> create/get SQLXML
  -> write XML + close Writer or read XML + close Reader
  -> execute/consume XML
  -> SQLXML.free()
  -> close ResultSet/Statement
  -> commit/rollback per transaction policy
  -> return Connection to pool
~~~

When `Connection.close()` runs on a pooled handle, it typically **returns it to the pool** rather than necessarily closing the physical socket. However, child resources like XML locators/Readers/ResultSets still need thorough cleanup before returning the connection. Avoid accessing an SQLXML from one request after the connection has been reallocated by the pool to another request.

Do not share the same mutable SQLXML across multiple threads; its readable/writable state is not a thread-safe structure.

### 11.1. When returning XML in an HTTP response

Do not do:

~~~java
Reader stream = xml.getCharacterStream();
xml.free();
return stream; // Reader may already be invalidated
~~~

This is an **anti-pattern**. If HTTP streaming requires keeping the DB connection alive throughout transmission, enforce clear lifecycle/timeout/backpressure rules. A simpler approach for small XML is materializing a valid representation within the JDBC scope and closing DB resources before sending the response. For large XML, build a streaming pipeline with cross-request ownership and cancellation handling rather than returning an orphaned JDBC Reader.

## 12. Performance: Streams Do Not Automatically Guarantee No Buffering

Using `getCharacterStream` does not inherently prove the driver streams end-to-end. A driver might materialize the XML first and then return a Reader over the buffer. Conversely, `getSource`/`setResult` may allow the driver to optimize without serializing and re-parsing.

When optimizing, measure:

- Memory peak and GC for small/large XML.
- Latency of `createSQLXML`, `setSQLXML`, `execute`, and the XML parser.
- Byte counts/network round trips.
- Backpressure: how long a slow XML parse holds a connection pool slot.
- Behavior when closing Reader early or canceling a request.
- Actual streaming capability and database XML re-serialization.
- DOM tree overhead compared to SAX/StAX event-based processing.

For very large data, avoid `Reader.transferTo(StringWriter)` on the hot path unless you have a memory budget; use a writer/file or event processor as needed. The demo test uses `StringWriter` to assert exactness on a short document, not as a performance pattern for multi-GB XML.

## 13. Pre-Production Testing Matrix

| Test | What is needed? | Assertion |
| --- | --- | --- |
| Writer closes in right order | Unit test double | `writer.close` before bind/execute |
| Bind while Writer is open | Strict mock/driver integration | Rejected or disallowed in code path |
| Binary OutputStream closes | Unit/integration | `output.close` before execute |
| Reader and SQLXML free | Unit/integration | Reader closes before `free` and ResultSet |
| InputStream and SQLXML free | Unit/integration | InputStream closes before `free` |
| Read same XML object twice | Unit/integration | Do not rely on replay; handle `SQLException` |
| Use XML after free | Unit/integration | No further access; driver may throw `SQLException` |
| SQL NULL | DB integration | `ResultSet.getSQLXML` returns null |
| Invalid XML | DB integration | Error detected at appropriate stage |
| Vietnamese characters, emoji | Java17/DB | No Unicode loss; consistent encoding |
| Binary XML declaration charset mismatch | Parser/DB | Validation rejects inconsistent data |
| Untrusted XML | Hardened parser | DTD/external entities rejected |
| Multi-MB XML | Driver/database | Memory/latency within limits |
| Java17 build | JDK17 API | Uses `free`, does not require `SQLXML.close` |
| Java26 build | JDK26 API | Can use AutoCloseable when runtime permits |
| Pool/transaction | DB integration | No leaked Reader, ResultSet, SQLXML, or connection |

Do not test killing connections in production. Use integration/CI environments with dedicated drivers, databases, and schemas to test real error/transaction semantics.

## 14. Common Mistakes to Remember

1. **Calling execute while Writer is open:** violates ordering; close Writer first.
2. **Calling flush thinking XML is complete:** flush does not replace close.
3. **Freeing SQLXML before execute:** driver may not have finished using the value.
4. **Closing ResultSet before Reader:** Reader may depend on cursor/transaction.
5. **Returning a JDBC Reader from a method that closed the connection:** creates a dangling resource.
6. **Re-reading the same SQLXML with another getter:** one-read state is not guaranteed.
7. **Putting `SQLXML` in try-with-resources with `--release 17`:** will not compile; use finally/free.
8. **Closing only XMLStreamReader without closing the source Reader:** risks a resource leak.
9. **Using getString for huge XML:** memory/GC spikes.
10. **Confusing bytes with characters:** causes XML declaration/encoding bugs.
11. **Using a default parser for external XML:** risks XXE/DTD expansion.
12. **Treating raw XML string equality as semantic equality:** DB may re-serialize.
13. **Swallowing IOException on write or close:** incomplete XML gets sent anyway.
14. **Forgetting cleanup in exception branches:** leaks cursor/LOB resources.
15. **Assuming SQLXML exists in every DBMS:** driver may not support SQL XML.
16. **Mock succeeds so concluding real DB supports it:** integration tests are mandatory.
17. **Retaining an XML locator across transactions:** object may become invalid.
18. **Closing the connection before consuming XML:** data/Reader may break.

## 15. Self-Check Questions and Exercises

**Question 1.** When using `SQLXML.setCharacterStream()`, should Writer be closed before or after `PreparedStatement.executeUpdate()`?

**Answer:** **Before**; ideally finish the Writer scope before calling `setSQLXML` or `executeUpdate`.

**Question 2.** Can `SQLXML.free()` replace `Writer.close()`?

**Answer:** No. Writer.close finalizes the write stream; SQLXML.free releases the whole object.

**Question 3.** What is the proper reading order from ResultSet?

**Answer:** `ResultSet.getSQLXML` → `SQLXML.getCharacterStream` → finish reading → `Reader.close` → `SQLXML.free` → `ResultSet.close`.

**Question 4.** Are `sqlxml.getString()` followed by `sqlxml.getBinaryStream()` portable?

**Answer:** No. Per state rules, SQLXML can be read at most once; pick one read path.

**Question 5.** Does `XMLStreamReader.close()` guarantee closing the source Reader?

**Answer:** Do not rely on it. Close the parser and Reader separately, then free SQLXML.

**Question 6.** On Java 17, can you write `try (SQLXML x = connection.createSQLXML())`?

**Answer:** No; Java 17 SQLXML is not `AutoCloseable`. Use `try/finally { x.free(); }`. Newer Java has `SQLXML.close()` when the target release supports it.

**Question 7.** Does `setBinaryStream` need to obey the XML encoding declaration?

**Answer:** Yes. Bytes must match XML encoding standards; do not encode/write using the platform default charset.

**Question 8.** If XML was written via Writer and `execute` throws SQLException, what should you do?

**Answer:** Close the stream and SQLXML, handle transaction/rollback, and record SQLState/vendor code; do not continue using incomplete XML or assume the DB saved successfully.

**Question 9.** Does `getCharacterStream` always use less memory than `getString`?

**Answer:** Not guaranteed, as the driver may buffer. Measure and pick a suitable parser/driver strategy.

**Question 10.** Why doesn't the strict mock prove PostgreSQL/SQL Server/Oracle behave identically?

**Answer:** The strict mock only records Java events in memory; real drivers have their own storage/transaction/parser semantics. You must run integration tests with the actual schema and version.

**Question 11.** If an HTTP response needs to stream XML data after the Connection would return to the pool, what should you do?

**Answer:** Never return a Reader directly from a freed SQLXML. Design a streaming scope keeping the connection valid until completion, or materialize an independent output within the JDBC scope.

**Question 12.** Is it safe to parse user-supplied XML using default DOM/StAX settings?

**Answer:** No. Block DTDs/external entities, bound size/depth/time, and fail closed when the parser does not meet security policy.

**Takeaway:** **Writing SQLXML:** close Writer/OutputStream → bind `setSQLXML` → execute → `SQLXML.free()`. **Reading SQLXML:** close Reader/InputStream → `SQLXML.free()` → close ResultSet/Statement/Connection. Respect single-read/write state, handle cleanup errors, and use `free()` for Java 17+ compatibility. When XML comes from external sources, harden the XML parser, and run dedicated integration tests for the driver/database.

### Official Documentation (Current Java SE)

- [Oracle Java SE 26 — SQLXML](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): one-read/one-write state, streams must close before execute, free and close.
- [Oracle Java SE 17 — SQLXML](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): Java 17 API using free().
- [Oracle Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): setSQLXML and completed Writer/OutputStream/Result requirements.
- [Oracle Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): getSQLXML, ResultSet lifetime.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): createSQLXML and connection resources.
- [Oracle Java SE 26 — XMLInputFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX properties.
- [Oracle Java SE 26 — XMLStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html): parser and close.
