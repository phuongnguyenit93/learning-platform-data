# SQLXML: PreparedStatement.setSQLXML and ResultSet.getSQLXML

## Learning Objectives

In JDBC, **java.sql.SQLXML** is the Java-side representation for a database **SQL XML** value. It lets a program send and receive XML via **String**, **Reader/Writer**, **InputStream/OutputStream**, or **Source/Result** XML processing APIs. The two most important operations when working with SQL XML columns are:

- **PreparedStatement.setSQLXML(int parameterIndex, SQLXML xmlObject)**: binds an SQLXML value to a SQL statement parameter.
- **ResultSet.getSQLXML(int columnIndex)** or **getSQLXML(String columnLabel)**: retrieves the XML column value at the current row as an SQLXML.

To construct a new SQLXML, the application uses **Connection.createSQLXML()**, populates data using a **set...** method, and binds that object to a PreparedStatement. To read, the application obtains SQLXML from ResultSet, uses **one appropriate get... method**, and calls **free()** to release resources. What distinguishes it from an ordinary String is that **SQLXML has a lifecycle, single-read/write state, and may be a locator bound to a transaction/connection**.

After this lesson, you will be able to:

1. Distinguish the SQL **XML type**, **SQLXML**, **CLOB**, **String**, and driver XML resources.
2. Create SQLXML with **Connection.createSQLXML()**, write using **setString**, **setCharacterStream**, **setBinaryStream**, or **setResult**, and bind via **setSQLXML**.
3. Read XML via **ResultSet.getSQLXML**, **getString**, **getCharacterStream**, **getBinaryStream**, or **getSource**, always handling SQL NULL.
4. Understand the **read-once/write-once principle**, that streams must be closed before **execute**, and calling **free()** after use.
5. Distinguish JDBC interface boundaries from real **driver/database/version** support, especially column types and XML validation behavior.
6. Use a **securely configured StAX parser** when XML comes from untrusted sources; block DOCTYPE/external entities and prevent XXE.
7. Run a Java 17+ example with automated checks using an **in-memory JDBC test double**, employing exact API signatures without requiring a server or credentials.
8. Apply this to INSERT/SELECT methods using a real Connection and design integration tests against an authorized database.
9. Avoid common mistakes: freeing too early, reading SQLXML twice, keeping SQLXML after closing ResultSet, copying huge XML onto the heap, and confusing parser errors with SQLException.

**Scope:** The APIs presented remain supported on modern JDKs. The example was compiled and run on **OpenJDK 24.0.2** with **javac --release 17**. Differences between Java 17 and Java 26 regarding AutoCloseable are clearly noted so a new feature is not used in code that must compile with --release 17. Only currently applicable knowledge is used.

## 1. The Big Picture: SQL XML from Application to Database

Suppose a data table stores an XML record describing a note:

~~~xml
<note lang="vi"><body>Xin chào &amp; Đặng</body></note>
~~~

An illustrative SQL schema (exact syntax depends on the DBMS) might be:

~~~sql
CREATE TABLE messages (
    id BIGINT PRIMARY KEY,
    payload XML
);
~~~

**Portability warning:** The SQL XML type and syntax for column creation, XML indexing, namespaces, constraints, and SQL functions differ across database products. Do not assume the DDL above runs verbatim on every DBMS; consult your actual database's documentation.

Write processing flow:

~~~text
XML from application (String / Reader / Source)
                │
                ▼
      Connection.createSQLXML()
                │
     SQLXML.setString(...)
     or setCharacterStream(...)
     or setResult(...)
                │
                ▼
   PreparedStatement.setSQLXML(index, sqlxml)
                │
                ▼
        PreparedStatement.executeUpdate()
                │
                ▼
  Driver converts SQLXML into SQL XML column value
                │
                ▼
      SQLXML.free() after operation completes
~~~

Read processing flow:

~~~text
Connection.prepareStatement("SELECT ...")
                  │
                  ▼
            executeQuery()
                  │
                  ▼
         ResultSet.next() == true
                  │
                  ▼
       ResultSet.getSQLXML("payload")
                  │
                  ├── null if SQL NULL
                  │
                  ▼
      SQLXML.getCharacterStream()
       or getString(), getSource()
                  │
                  ▼
       Process XML and close Reader/stream
                  │
                  ▼
            SQLXML.free()
                  │
                  ▼
     Close ResultSet / PreparedStatement
~~~

**Key point:** a Java SQLXML object may hold a link to database-side data rather than already containing a Java String. Therefore it is not like DTO data that you can retain arbitrarily long.

## 2. How do SQLXML, SQL XML type, String, and CLOB differ?

| Type | Representation | Purpose |
| --- | --- | --- |
| **SQL XML** | Database data type | Stores an XML value with DBMS-specific semantics/capabilities |
| **java.sql.SQLXML** | JDBC interface | Bridge between SQL XML value and Java APIs |
| **String** | Character content on Java heap | Simple for small XML, but can consume significant memory |
| **Reader/Writer** | Character stream | Processes XML text incrementally with read/write control |
| **InputStream/OutputStream** | Byte stream | Suitable when handling explicitly defined XML encoding/binary sources |
| **Clob** | JDBC character LOB | Long character data, without inherent SQL XML type semantics |
| **DOMSource / StAXSource / SAXSource** | javax.xml.transform.Source | Feeds XML data to XML processing APIs |
| **DOMResult / StAXResult / SAXResult** | javax.xml.transform.Result | Receives XML data from parser/transformer into SQLXML |

**Do not equate CLOB and SQL XML.** A CLOB may contain XML-like text, but the database usually treats it as character text; an SQL XML type may have dedicated validation/querying/indexing. Conversely, if a DBMS does not support native SQL XML, a system might opt for CLOB/JSON or BLOB by data design, but that is no longer the same JDBC SQLXML contract.

For small XML documents, **SQLXML.setString(...)** is straightforward. For large XML, look into stream/Source/Result methods and measure how the driver actually handles them. **Stream-based APIs do not automatically guarantee the driver won't buffer the entire content.**

### 2.1. SQL NULL differs from an empty XML element

An XML column can be **SQL NULL**, distinct from a valid XML value like **<empty/>**. When reading:

~~~java
// Illustrative snippet when rs is positioned on a valid row.
SQLXML xml = rs.getSQLXML("payload");
if (xml == null) {
    // Column is SQL NULL; handle per application contract.
} else {
    try {
        // Read XML.
    } finally {
        xml.free();
    }
}
~~~

When writing SQL NULL, use **PreparedStatement.setNull(index, java.sql.Types.SQLXML)** if the driver supports this type. Do not replace a semantically meaningful NULL with an empty XML string or an <empty/> element without explicitly defining that rule.

## 3. Key APIs

### 3.1. Connection.createSQLXML()

~~~java
SQLXML xml = connection.createSQLXML();
~~~

This method creates an SQLXML object **initially containing no data**. You must write using an appropriate set method before binding it to a statement. An uninitialized SQLXML must not be treated as a valid empty XML document.

~~~java
// Illustrative snippet.
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<note><body>Xin chào</body></note>");
    // Bind/execute while xml is still valid.
} finally {
    xml.free();
}
~~~

**Connection.createSQLXML()** can throw SQLException or **SQLFeatureNotSupportedException** if the driver does not support the XML type/method. A program compiling on the JDK does not prove its database supports SQL XML.

### 3.2. PreparedStatement.setSQLXML(...)

~~~java
preparedStatement.setSQLXML(2, xml);
~~~

**parameterIndex is 1-based**, not 0-based. The method takes an **SQLXML object**, not a String directly. On execute, the driver converts the data in SQLXML to the database-appropriate SQL XML parameter.

**Crucial point:** If you populate XML using **setCharacterStream()**, **setBinaryStream()**, or **setResult(...)**, you must finish writing and close those streams/Writers or complete the Result before calling **execute/executeUpdate/executeBatch**. Both the SQLXML Javadoc and PreparedStatement Javadoc explicitly state that SQLException may be thrown if the stream/Result is not yet closed/completed.

Using setString has no Writer to close, yet you still must not free the SQLXML before the statement has actually finished executing.

### 3.3. ResultSet.getSQLXML(...)

~~~java
SQLXML xmlByLabel = rs.getSQLXML("payload");
// Or:
SQLXML xmlByIndex = rs.getSQLXML(2);
~~~

These are **two ways to retrieve the column value**, not advice to call both and read both on a driver/row for the same large data. The column name in the getter can be the column label in SELECT; the index also starts at 1.

If the column is NULL, the getter returns null. If the column does not exist, the result set is closed, or the driver does not support the API, SQLException/SQLFeatureNotSupportedException may be thrown.

### 3.4. SQLXML.free()

~~~java
xml.free();
~~~

**free() releases the resources held by the SQLXML object**; it **does not perform a DELETE**, does not automatically rollback/commit, does not undo a successfully INSERTed XML value, and does not securely wipe all copies of XML from the Java heap. After free, other SQLXML methods are no longer valid and must report SQLException per the contract.

In **Java SE 17**, the **SQLXML interface does not extend AutoCloseable**, so **try (SQLXML xml = ...)** cannot be written when using **--release 17**. The compatible pattern is **try/finally** to call **free()**.

In **Java SE 26**, SQLXML **extends AutoCloseable** and has a default **close()**. When an application targets the newer API, try-with-resources directly on SQLXML is a supported option. However, this lesson uses free() so it runs on Java 17+.

## 4. Single-Read or Single-Write State of SQLXML

This is the **biggest difference** between SQLXML and Java String. The SQLXML documentation states that read/write methods may be executed **at most once** per SQLXML instance.

### 4.1. Different ways to read, not an independent chain of operations

Read methods:

~~~java
xml.getString();
xml.getCharacterStream();
xml.getBinaryStream();
xml.getSource(DOMSource.class);
xml.getSource(StAXSource.class);
xml.getSource(SAXSource.class);
~~~

**Choose one appropriate read method** for a given SQLXML object. After calling **getString** or **getCharacterStream**, the readable state transitions to **not readable**. Do not do the following:

~~~java
// WRONG: not a reliable contract.
String text = xml.getString();
Reader reader = xml.getCharacterStream(); // May throw SQLException.
~~~

If you need both to inspect structure and produce a small String, you can read once into a String and parse that String with XML APIs; however, bound the size. If multiple read passes are needed for a large XML, you can re-query within an appropriate transaction, or use an application-managed data source. **Do not assume every driver allows multiple get... calls on the same SQLXML.**

### 4.2. Write methods are also choose-one

Write methods:

~~~java
xml.setString("<note/>");
xml.setCharacterStream();
xml.setBinaryStream();
xml.setResult(DOMResult.class);
xml.setResult(StAXResult.class);
xml.setResult(SAXResult.class);
~~~

These are **alternatives**, not six sequential steps. A newly created SQLXML can accept **one setString** or **one Writer/Result retrieval for writing**, after which it is no longer writable per contract.

Incorrect example:

~~~java
// WRONG: rewriting the same SQLXML after setString.
xml.setString("<a/>");
xml.setString("<b/>");
~~~

If you want to set a new XML, ask **Connection.createSQLXML()** for a different SQLXML object and manage its own lifecycle.

### 4.3. Do not assume read-back right after writing

After calling **setString(...)**, the object transitions to not writable. The implementation **may simultaneously disallow reading back the data** on the very instance just written. Do not write integration tests expecting every driver to allow:

~~~java
// Not guaranteed portable.
SQLXML x = connection.createSQLXML();
x.setString("<a/>");
String same = x.getString();
~~~

The way to confirm the real result is to **execute INSERT/UPDATE**, then re-query to receive a fresh SQLXML from ResultSet. The test double in this lesson has a separate driver-internal path to simulate when the driver retrieves bound data, rather than using public getString on a newly written object.

### 4.4. State table

| Moment | What to do | What to avoid |
| --- | --- | --- |
| Right after createSQLXML | Choose one set... | Reading before XML is set |
| After setString or getting Writer | Complete content and bind/execute | Calling a second set... |
| After setCharacterStream | Write and close Writer before execute | Leaving Writer open at execute |
| After ResultSet.getSQLXML | Choose one get... | Calling multiple get... on the same instance |
| After getCharacterStream | Read/close Reader, free | Keeping stream beyond transaction |
| After free | Drop reference and clean scope | Continuing to call SQLXML methods |
| After transaction closes | Do not retain locator outside scope | Expecting object to remain usable |

**free() does not restore readable/writable states.** A freed object cannot be reused to read/write new data.

## 5. Choosing an XML Representation: String, Stream, or Source/Result

### 5.1. setString and getString

For small XML or structures built from controlled data:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<note lang=\"vi\"><body>Đặng</body></note>");
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO messages(id, payload) VALUES (?, ?)")) {
        ps.setInt(1, 100);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
~~~

**The code snippet requires a real Connection and XML table**, not a self-running program. Use PreparedStatement to bind XML rather than concatenating XML strings with user input into SQL literals. However, **setString** does not replace XML content escaping: special characters such as **&** and **<** in text must be properly serialized.

For example, the text **"Xin chào & Đặng"** in XML source must have **&amp;** or be handled by a valid XML writer/DOM/serializer.

### 5.2. setCharacterStream / getCharacterStream

If you have long XML data in character form, **Writer/Reader** is a clear choice:

~~~java
SQLXML xml = connection.createSQLXML();
try {
    try (Writer writer = xml.setCharacterStream()) {
        writer.write("<note><body>Xin chào</body></note>");
    } // Writer closed before execute.
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO messages(id, payload) VALUES (?, ?)")) {
        ps.setInt(1, 100);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
~~~

**Do not free before executeUpdate** because the driver may not have read the bound data yet. Also, **Writer.close() differs from SQLXML.free()**: close completes the write stream; free releases the SQLXML after the statement finishes.

When reading:

~~~java
SQLXML xml = rs.getSQLXML("payload");
if (xml != null) {
    try {
        try (Reader reader = xml.getCharacterStream()) {
            // Pass Reader to XML parser or process in chunks.
        }
    } finally {
        xml.free();
    }
}
~~~

The stream approach avoids forcing the application to call getString on large XML, though the JDBC driver/XML parser may still buffer depending on implementation. Benchmark with your driver.

### 5.3. setBinaryStream / getBinaryStream

These methods pass data via InputStream/OutputStream. XML bytes must have a valid encoding, and if the XML declaration includes **encoding=...**, it must match the byte representation.

~~~java
// Illustrative snippet, fileXml is a Path to a trusted XML file.
SQLXML xml = connection.createSQLXML();
try {
    try (InputStream in = Files.newInputStream(fileXml);
         OutputStream out = xml.setBinaryStream()) {
        in.transferTo(out);
    }
    // Bind to PreparedStatement and execute before free.
} finally {
    xml.free();
}
~~~

**The snippet above omits the PreparedStatement part to focus on the stream**; to write to the database, you must bind/execute before free. If XML is untrusted, validate structure, limit size, and configure parsers securely; do not think a byte stream protects against XXE or XML entity expansion.

### 5.4. getSource and setResult

SQLXML integrates with Java XML APIs:

| Method | Data direction | Example |
| --- | --- | --- |
| **getSource(DOMSource.class)** | SQLXML → DOM | Suitable for tree manipulation on moderately sized XML |
| **getSource(StAXSource.class)** | SQLXML → StAX stream | Suitable for event/stream processing as driver permits |
| **getSource(SAXSource.class)** | SQLXML → SAX events | Suitable for streaming callbacks |
| **setResult(DOMResult.class)** | DOM node → SQLXML | DOM output representation |
| **setResult(StAXResult.class)** | StAX writer → SQLXML | Writing XML via StAX |
| **setResult(SAXResult.class)** | SAX events → SQLXML | Writing XML via SAX |
| **getSource(StreamSource.class)** | SQLXML → XML Source via stream | Driver-support dependent |
| **setResult(StreamResult.class)** | XML Result via stream → SQLXML | Driver-support dependent |

The APIs **<T extends Source> T getSource(Class<T>)** and **<T extends Result> T setResult(Class<T>)** can throw **SQLFeatureNotSupportedException** if the requested Source/Result type is not supported by the driver.

**Some drivers can handle Source/Result more efficiently** by avoiding serializing to XML text and re-parsing in the application. However, because the parser/transformer may belong to the driver's implementation, **do not assume untrusted data is parsed with your desired anti-XXE settings**. If security policy requires explicitly forbidding DTDs/external entities, proactively control the parser and verify with the real driver.

## 6. Complete Java 17+ Example: JDBC SQLXML Test Double and Safe StAX

To have an example that **compiles and runs immediately** without installing a DBMS, this section uses a dynamic proxy implementing **minimal Connection/PreparedStatement/ResultSet**, and a **MemorySqlXml** class implementing SQLXML for the methods used in the lesson. It simulates a database with an **id → XML string** Map.

**This is a test double, not a production JDBC driver.** It verifies how the program invokes the right interfaces/overloads/lifecycle and helps illustrate one-shot scenarios. It **does not prove any database vendor supports SQL XML**, nor does it test SQL parsing, wire protocol, transaction locators, schema validation, or performance. In the test double, unused SQLXML methods deliberately throw SQLFeatureNotSupportedException; a real driver has a different full contract.

The program verifies:

1. **Connection.createSQLXML()** creates a writable object.
2. **setString()** fills XML with Vietnamese text and entity escaping.
3. **PreparedStatement.setSQLXML(...)** binds, **executeUpdate()** simulates storing.
4. **ResultSet.getSQLXML(...)** creates a new readable object, read via **Reader**.
5. A second public read on the same object is rejected.
6. **free()** renders the object unusable.
7. Retrieving a fresh SQLXML from ResultSet, parsing with **StAX** with DTD/external entities disabled.
8. Writing another XML using **setCharacterStream()** and closing Writer before execute.
9. An XML with **DOCTYPE** and an external entity is rejected by the safe parser.
10. Matching nine exact stdout lines for easy verification.

### 6.1. File SqlXmlDemo.java

~~~java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import java.util.HashMap;
import java.util.Map;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;
import javax.xml.transform.Result;
import javax.xml.transform.Source;

public final class SqlXmlDemo {
    private static final String XML =
            "<note lang=\"vi\"><body>Xin chào &amp; Đặng</body></note>";

    public static void main(String[] args) throws Exception {
        FakeJdbc db = new FakeJdbc();
        try (Connection conn = db.connection()) {
            SQLXML outgoing = conn.createSQLXML();
            try {
                outgoing.setString(XML);
                try (PreparedStatement ps = conn.prepareStatement(
                        "INSERT INTO messages(id, payload) VALUES (?, ?)")) {
                    ps.setInt(1, 7);
                    ps.setSQLXML(2, outgoing);
                    System.out.println("rowsInserted=" + ps.executeUpdate());
                }
            } finally {
                outgoing.free();
            }

            try (PreparedStatement ps = conn.prepareStatement(
                    "SELECT payload FROM messages WHERE id = ?")) {
                ps.setInt(1, 7);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) throw new AssertionError("Missing id=7");
                    SQLXML sqlxml = rs.getSQLXML("payload");
                    try {
                        String result;
                        try (Reader reader = sqlxml.getCharacterStream()) {
                            StringWriter buffer = new StringWriter();
                            reader.transferTo(buffer);
                            result = buffer.toString();
                        }
                        System.out.println("readerEquals=" + XML.equals(result));
                        boolean secondReadRejected = false;
                        try { sqlxml.getString(); }
                        catch (SQLException ok) { secondReadRejected = true; }
                        System.out.println("oneShotRead=" + secondReadRejected);
                    } finally {
                        sqlxml.free();
                    }
                    boolean afterFreeRejected = false;
                    try { sqlxml.getString(); }
                    catch (SQLException ok) { afterFreeRejected = true; }
                    System.out.println("afterFreeRejected=" + afterFreeRejected);
                }
            }

            try (PreparedStatement ps = conn.prepareStatement(
                    "SELECT payload FROM messages WHERE id = ?")) {
                ps.setInt(1, 7);
                try (ResultSet rs = ps.executeQuery()) {
                    rs.next();
                    SQLXML sqlxml = rs.getSQLXML("payload");
                    try {
                        try (Reader in = sqlxml.getCharacterStream()) {
                            String[] parts = parseSecure(in);
                            System.out.println("xmlRoot=" + parts[0]);
                            System.out.println("xmlBody=" + parts[1]);
                        }
                    } finally {
                        sqlxml.free();
                    }
                }
            }

            SQLXML fromWriter = conn.createSQLXML();
            try {
                try (Writer w = fromWriter.setCharacterStream()) {
                    w.write("<note><body>Stream writer</body></note>");
                }
                try (PreparedStatement ps = conn.prepareStatement(
                        "INSERT INTO messages(id, payload) VALUES (?, ?)")) {
                    ps.setInt(1, 8);
                    ps.setSQLXML(2, fromWriter);
                    System.out.println("writerRowsInserted=" + ps.executeUpdate());
                }
            } finally {
                fromWriter.free();
            }
            System.out.println("writerClosedBeforeExecute="
                    + db.rows.get(8).contains("Stream writer"));

            String bad = "<!DOCTYPE note [<!ENTITY xxe SYSTEM "
                    + "\"file:///somewhere/secret\">]><note>&xxe;</note>";
            boolean rejected = false;
            try { parseSecure(new StringReader(bad)); }
            catch (XMLStreamException expected) { rejected = true; }
            System.out.println("doctypeRejected=" + rejected);
        }
    }

    static String[] parseSecure(Reader reader) throws XMLStreamException {
        XMLInputFactory factory = XMLInputFactory.newFactory();
        factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
        factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
            throw new XMLStreamException("External XML entity blocked");
        });
        XMLStreamReader x = factory.createXMLStreamReader(reader);
        String root = "";
        StringBuilder body = new StringBuilder();
        boolean inBody = false;
        try {
            while (x.hasNext()) {
                int type = x.next();
                if (type == XMLStreamConstants.DTD) {
                    throw new XMLStreamException("DOCTYPE is not allowed");
                }
                if (type == XMLStreamConstants.START_ELEMENT) {
                    if (root.isEmpty()) root = x.getLocalName();
                    if ("body".equals(x.getLocalName())) inBody = true;
                }
                if (type == XMLStreamConstants.CHARACTERS && inBody) {
                    body.append(x.getText());
                }
                if (type == XMLStreamConstants.END_ELEMENT
                        && "body".equals(x.getLocalName())) inBody = false;
            }
            return new String[] {root, body.toString()};
        } finally {
            x.close();
        }
    }

    static final class FakeJdbc {
        final Map<Integer, String> rows = new HashMap<>();
        Connection connection() {
            return (Connection) Proxy.newProxyInstance(
                    SqlXmlDemo.class.getClassLoader(),
                    new Class<?>[] {Connection.class},
                    (p, m, a) -> {
                        switch (m.getName()) {
                            case "createSQLXML": return new MemorySqlXml(true, null);
                            case "prepareStatement": return statement((String)a[0]);
                            case "close": return null;
                            default: throw new SQLFeatureNotSupportedException(m.getName());
                        }
                    });
        }
        PreparedStatement statement(String sql) {
            final Object[] params = new Object[3];
            return (PreparedStatement) Proxy.newProxyInstance(
                    SqlXmlDemo.class.getClassLoader(),
                    new Class<?>[] {PreparedStatement.class},
                    (p, m, a) -> {
                        switch (m.getName()) {
                            case "setInt": params[(int)a[0]] = a[1]; return null;
                            case "setSQLXML": params[(int)a[0]] = a[1]; return null;
                            case "executeUpdate":
                                rows.put((int)params[1],
                                        ((MemorySqlXml)params[2]).driverRead());
                                return 1;
                            case "executeQuery": return result(rows.get((int)params[1]));
                            case "close": return null;
                            default: throw new SQLFeatureNotSupportedException(m.getName());
                        }
                    });
        }
        ResultSet result(String data) {
            final boolean[] advanced = {false};
            return (ResultSet) Proxy.newProxyInstance(
                    SqlXmlDemo.class.getClassLoader(),
                    new Class<?>[] {ResultSet.class},
                    (p, m, a) -> {
                        switch (m.getName()) {
                            case "next":
                                if (!advanced[0] && data != null) {
                                    advanced[0] = true; return true;
                                }
                                return false;
                            case "getSQLXML":
                                if (!advanced[0]) throw new SQLException("No row");
                                return data == null ? null : new MemorySqlXml(false, data);
                            case "close": return null;
                            default: throw new SQLFeatureNotSupportedException(m.getName());
                        }
                    });
        }
    }

    static final class MemorySqlXml implements SQLXML {
        private String data;
        private boolean freed;
        private boolean readAllowed;
        private boolean writeAllowed;
        private boolean writerOpen;
        MemorySqlXml(boolean newObject, String data) {
            this.data = data;
            this.writeAllowed = newObject;
            this.readAllowed = !newObject;
        }
        void ensureOpen() throws SQLException {
            if (freed) throw new SQLException("SQLXML freed");
        }
        String driverRead() throws SQLException {
            ensureOpen();
            if (writerOpen) throw new SQLException("Close writer before execute");
            if (data == null) throw new SQLException("Uninitialized SQLXML");
            return data;
        }
        private String consumeRead() throws SQLException {
            ensureOpen();
            if (!readAllowed) throw new SQLException("SQLXML read already used");
            readAllowed = false;
            return data;
        }
        @Override public String getString() throws SQLException {
            return consumeRead();
        }
        @Override public Reader getCharacterStream() throws SQLException {
            return new StringReader(consumeRead());
        }
        @Override public InputStream getBinaryStream() throws SQLException {
            return new ByteArrayInputStream(
                    consumeRead().getBytes(StandardCharsets.UTF_8));
        }
        @Override public void setString(String value) throws SQLException {
            ensureOpen();
            if (!writeAllowed) throw new SQLException("SQLXML write already used");
            this.data = value;
            writeAllowed = false;
        }
        @Override public Writer setCharacterStream() throws SQLException {
            ensureOpen();
            if (!writeAllowed) throw new SQLException("SQLXML write already used");
            writeAllowed = false;
            writerOpen = true;
            return new StringWriter() {
                @Override public void close() throws IOException {
                    super.close();
                    data = toString();
                    writerOpen = false;
                }
            };
        }
        @Override public java.io.OutputStream setBinaryStream() throws SQLException {
            throw new SQLFeatureNotSupportedException("Fake only");
        }
        @Override public <T extends Source> T getSource(Class<T> type) throws SQLException {
            throw new SQLFeatureNotSupportedException("Fake only");
        }
        @Override public <T extends Result> T setResult(Class<T> type) throws SQLException {
            throw new SQLFeatureNotSupportedException("Fake only");
        }
        @Override public void free() {
            freed = true;
            data = null;
        }
    }
}
~~~

### 6.2. Compile and Run Commands

With JDK 17 or higher, in the directory containing **SqlXmlDemo.java**:

~~~bash
javac -encoding UTF-8 --release 17 SqlXmlDemo.java
java SqlXmlDemo
~~~

Both commands also work on Windows PowerShell. The program requires no vendor JDBC driver, credentials, connection URL, SQL server, or dependencies outside the JDK; it deliberately uses fake JDBC interfaces for testing.

### 6.3. Exact, Verified Stdout

~~~text
rowsInserted=1
readerEquals=true
oneShotRead=true
afterFreeRejected=true
xmlRoot=note
xmlBody=Xin chào & Đặng
writerRowsInserted=1
writerClosedBeforeExecute=true
doctypeRejected=true
~~~

**Ran and verified all 9 lines accurately on OpenJDK 24.0.2**, compiled with **--release 17**.

### 6.4. Stdout Explanation

- **rowsInserted=1**: the fake PreparedStatement simulates saving one row from an SQLXML populated via setString. It is not a real DB INSERT.
- **readerEquals=true**: the XML bound in the fake is read back via SQLXML.getCharacterStream and compared verbatim, preserving Vietnamese diacritics and XML escaping.
- **oneShotRead=true**: the fake intentionally throws SQLException when calling getString a second time on the same SQLXML after getCharacterStream. This illustrates the API's one-shot state.
- **afterFreeRejected=true**: the fake rejects getString after free, reflecting the contract that the object is no longer valid.
- **xmlRoot=note**: the StAX parser reads the root element from XML.
- **xmlBody=Xin chào & Đặng**: the XML parser decodes **&amp;** into the **&** character and preserves Unicode.
- **writerRowsInserted=1**: the fake stores another XML written via setCharacterStream.
- **writerClosedBeforeExecute=true**: the writer is closed before execute; the fake verifies the writer has completed.
- **doctypeRejected=true**: the safe parser detects or rejects XML containing DOCTYPE/external entity; no system file is read.

**Do not use the test double to conclude that a specific JDBC driver supports native SQL XML, enforces one-shot state, or executes/streams identically to the fake.** Those must be verified with integration tests.

### 6.5. Why doesn't the fake driver use real SQL?

**Connection**, **PreparedStatement**, and **ResultSet** have many methods. To create a standalone example without a database, the dynamic Proxy simulates only the exact methods the lesson needs to test; remaining methods deliberately throw **SQLFeatureNotSupportedException**. This is not how to build a real complete JDBC driver.

The fake Map also uses raw SQL strings as test labels, performs no SQL parsing, has no transactions/rollbacks, and does not enforce schemas, SQL NULL, SQL XML validation, or security permissions. In production, set up an authorized test database and use the official vendor driver.

## 7. Implementation Patterns with a Real JDBC Connection

Suppose the application has a securely configured **DataSource** and a table with an SQL XML column actually supported by the driver.

### 7.1. INSERT via createSQLXML + setSQLXML

~~~java
// Snippet: Connection conn and messages table are real.
SQLXML xml = conn.createSQLXML();
try {
    xml.setString("<note lang=\"vi\"><body>Xin chào</body></note>");

    try (PreparedStatement ps = conn.prepareStatement(
            "INSERT INTO messages(id, payload) VALUES (?, ?)")) {
        ps.setLong(1, 42L);
        ps.setSQLXML(2, xml);
        int rows = ps.executeUpdate();
        // Check rows per business contract.
    }
} finally {
    xml.free();
}
~~~

**Constraints:**

- **createSQLXML** must succeed; not every driver implements the XML type.
- XML must be valid per DBMS/column constraints. The driver may detect errors at setString, setSQLXML, or execute.
- The XML object must stay alive at least until after execute.
- Do not commit/close the Connection inside a helper if the caller manages the transaction.
- **free()** must run even if execute throws SQLException.
- If free also throws, preserve the primary exception and handle cleanup failure in production.
- Never concatenate XML user input into SQL strings; use bind parameters and a safe XML serializer.

### 7.2. SELECT via ResultSet.getSQLXML

~~~java
// Snippet: Connection conn is real.
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT payload FROM messages WHERE id = ?")) {
    ps.setLong(1, 42L);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            SQLXML xml = rs.getSQLXML("payload");
            if (xml != null) {
                try {
                    try (Reader reader = xml.getCharacterStream()) {
                        // Parse with safe StAX or stream to a sink.
                        // Do not retain reader beyond locator's transaction.
                    }
                } finally {
                    xml.free();
                }
            }
        }
    }
}
~~~

If the query returns no rows, the **rs.next()** branch is false. If the XML column is SQL NULL, getSQLXML returns null. An existing XML value that cannot be accessed due to permissions or errors can throw SQLException; do not turn every SQLException into null.

### 7.3. UPDATE and SQL NULL

~~~java
// Illustrative snippet with PreparedStatement having exactly two parameters.
try (PreparedStatement ps = conn.prepareStatement(
        "UPDATE messages SET payload = ? WHERE id = ?")) {
    ps.setNull(1, java.sql.Types.SQLXML);
    ps.setLong(2, 42L);
    ps.executeUpdate();
}
~~~

An SQL NULL is different from empty XML text. Only use **setNull** if the business contract requires clearing the XML column to NULL, and verify the driver/server supports the corresponding type.

### 7.4. Closing in the right order

~~~text
Borrow Connection / begin transaction per application owner
                    │
                    ▼
              createSQLXML
                    │
                    ▼
                set... XML
                    │
                    ▼
             PreparedStatement
                    │
                    ▼
                 setSQLXML
                    │
                    ▼
              executeUpdate()
                    │
                    ▼
            close PreparedStatement
                    │
                    ▼
                 SQLXML.free()
                    │
                    ▼
       commit/rollback per transaction owner
                    │
                    ▼
       return Connection to pool
~~~

When reading, keep **ResultSet + Connection + transaction** valid for the entire duration you are processing the SQLXML stream/Source. Close the stream first, free SQLXML, and then close ResultSet/statement according to ownership.

### 7.5. Why not return SQLXML from a service method?

If a method returns an SQLXML object and then closes the Connection or transaction before the caller uses it, the object can become an **invalid locator**. Better options:

- Parse/copy the data within the live connection scope and return a DTO detached from the JDBC object.
- For large XML, stream to a controlled sink or staging file while the connection remains valid.
- If data must be retained longer, store it in an application-owned format/safe storage and free SQLXML.
- Do not cache SQLXML objects across requests or across Connection pool borrows.

## 8. Safe XML Parsing: Preventing XXE, DTD, and Entity Expansion

SQLXML is a container/bridge; **it does not automatically ensure XML is trustworthy**. XML from the DB might have been written by users, external partners, or ETL jobs. If a parser resolves external entities, there is a risk of **XML External Entity (XXE)**, reading local files, accessing internal networks, or causing resource exhaustion.

For untrusted XML:

1. **Reject DOCTYPE/DTD** if business logic does not need it.
2. **Do not resolve external entities**.
3. Do not let the parser access arbitrary filesystems/networks.
4. Bound XML size and complexity (element count, depth, text length, attributes).
5. Restrict XSLT imports/document() and external stylesheet access if transformations are used.
6. With DOM, note that memory scales with tree size; for large XML, StAX/SAX generally make memory easier to control, though bounds are still required.
7. Securely configure the XML factories **you control yourself**. Do not assume driver.getSource(DOMSource.class) uses the same parser-security policy.

### 8.1. StAX with DTD disabled and a resolver rejecting external entities

The **parseSecure** method in the complete program in section 6 illustrates:

~~~java
// Illustrative snippet; full parseSecure is in section 6.
XMLInputFactory factory = XMLInputFactory.newFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);
factory.setXMLResolver((publicId, systemId, baseUri, namespace) -> {
    throw new XMLStreamException("External XML entity blocked");
});

XMLStreamReader reader = factory.createXMLStreamReader(xmlCharacters);
try {
    while (reader.hasNext()) {
        int type = reader.next();
        if (type == XMLStreamConstants.DTD) {
            throw new XMLStreamException("DOCTYPE is not allowed");
        }
        // Read elements/characters per contract.
    }
} finally {
    reader.close();
}
~~~

**xmlCharacters** must be a Reader provided by the caller. In a real application, ensure the runtime XMLInputFactory implementation supports the requested security properties. If it does not, **fail closed**—do not silently ignore the configuration.

The demo also rejects the DTD event instead of relying solely on default parser configuration. A parser may throw XMLStreamException rather than emitting an event when DOCTYPE/DTD is disallowed; both count as rejecting the disallowed payload.

### 8.2. When using DOM/Transformer

For DocumentBuilderFactory, disable DOCTYPE/external entities and external DTD/schema access per your JAXP implementation's contract. For TransformerFactory, examine **XMLConstants.ACCESS_EXTERNAL_DTD**, **ACCESS_EXTERNAL_STYLESHEET**, and **FEATURE_SECURE_PROCESSING**. **Do not set properties blindly** and ignore ParserConfigurationException or IllegalArgumentException when unsupported at runtime.

Do not use a default-configured XML parser in production for arbitrary user XML merely because the data resides in an SQL XML column.

### 8.3. XML escaping and Unicode

Example:

~~~xml
<note lang="vi"><body>Xin chào &amp; Đặng</body></note>
~~~

The XML text contains **&amp;**. When parsed, the text value becomes **Xin chào & Đặng**. Vietnamese Unicode is preserved if encoding and database conversion are accurate.

In real XML text, do not build it by string concatenation from user inputs unless you escape **<**, **&**, and quotes appropriate for attribute/text context. Use a DOM/StAX writer or a suitable XML serializer with size limits and validation.

## 9. Streams, Charsets, and Memory

### 9.1. getCharacterStream differs from getBinaryStream

**getCharacterStream()** returns a **Reader** serving Java characters. If you need Vietnamese text content, Reader is the clear path without manually decoding using the machine's default charset.

**getBinaryStream()** returns an **InputStream** containing XML bytes in the encoding provided by the driver/representation. If you need to parse XML bytes, let the XML parser handle the declaration/encoding per the XML specification, or explicitly define input encoding if the parser API requires it.

**Do not use new String(bytes)** without passing a Charset when byte encoding is not guaranteed. In application code where you manage UTF-8 files yourself, use StandardCharsets.UTF_8.

### 9.2. Avoid getString for very large XML

If an XML document is hundreds of MB, **getString()** can materialize the XML on the heap. Nor should you call **readAllBytes()** when the goal is only to scan a few XML events. Choose Reader/StAX streaming and bound bytes/chars/elements, keeping in mind **the driver may buffer**.

**Do not treat a stream API as a promise of O(1) RAM.** Some drivers may materialize XML when retrieving SQLXML, or XMLSource may build a DOM tree. Measure heap, network throughput, and transaction duration with the driver/server in use.

### 9.3. Application-level limits

The system should bound:

- Total XML bytes/characters accepted.
- Number of elements, depth, and number of attributes.
- Ingest rate and processing time.
- Connection/statement timeout and transaction lifetime.
- Number of concurrent XML processing streams.
- Response/export size if XML is downloaded by clients.

If a client cancels a request mid-export, close streams, free SQLXML, clean up temporary outputs, and handle the transaction/Connection per pool policy.

## 10. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| **SQLFeatureNotSupportedException** on createSQLXML | Driver/DBMS does not support SQL XML API/type | Check driver version and SQL XML schema support |
| **SQLException** at setSQLXML | Wrong parameter index, incomplete XML object, or driver error | Check 1-based index; close writer/stream before execute |
| **SQLException** at executeUpdate | Invalid XML, column constraints, unclosed Result/Writer | Inspect SQLState/vendor code and log appropriate cause |
| **SQLException** when reading SQLXML a 2nd time | SQLXML is one-shot readable | Pick one get... per instance; re-query when needed |
| **SQLException** after free | Object has already been freed | Do not keep SQLXML outside scope; create/fetch a fresh object |
| **NullPointerException** at getCharacterStream | SQL column is NULL → getSQLXML returned null | Check for null before opening stream |
| Corrupted diacritics or encoding errors | Mixing up byte/char streams or charsets | Use Reader for text; establish byte charset |
| **XMLStreamException** while parsing | Non-well-formed XML, DOCTYPE forbidden, external entities blocked | Validate XML and security policy; do not relax blindly |
| XXE or file/network access during parsing | Parser allows external entities/DTDs | Disable DTD/entities, deny external access, limit XML complexity |
| Slow XML parser/transformer or OOM | Large XML, DOM tree, or entity expansion | Limit sizes and use StAX/SAX where appropriate |
| Reader/OutputStream unclosed at execute | Driver reads incomplete data | Close Writer/stream/Result before execute |
| XML readable in transaction but fails after commit | SQLXML may be a database locator | Finish reading before transaction ends |
| Test passes on fake but fails on DB | Test double is not a real driver | Run integration tests on real DBMS + driver |
| XML as String but column is CLOB | Schema/type is not SQL XML | Check SQL type mapping and driver docs |
| Same XML but different serialized text | Namespace order/whitespace/DB/parser serialization | Compare XML semantics when needed; do not always compare bytes |
| Connection closed while SQLXML still held | Locator no longer has a valid session | Read/write/free within Connection scope |
| Does free erase data? | Confusing free with DELETE | free only releases object resources; SQL state follows transaction |
| try(SQLXML ...) won't compile with --release 17 | Java 17 SQLXML is not AutoCloseable | Use finally/free, or change to a supported target API |
| Unsupported parser configuration | Different XMLInputFactory implementation | Fail closed and test XML security properties |

### 10.1. Step-by-step diagnosis

1. Check that the database has an SQL XML type and the driver supports SQLXML.
2. Verify statement parameter index, column label, and SQL schema.
3. Verify XML well-formedness and encoding; do not concatenate unescaped user text directly.
4. Check whether SQLXML was set once before binding.
5. If using Writer/Result, verify it was closed/completed before execute.
6. When reading, verify whether SQLXML from ResultSet already had getString/getSource/getCharacterStream called on it.
7. Check SQL NULL and confirm ResultSet row/connection/transaction remain valid.
8. Inspect SQLState, SQLException chain, and vendor code, without logging sensitive XML.
9. If the parser fails, separate security rules, well-formedness, and database serialization issues.
10. If data changed, check the product's XML canonicalization/whitespace/namespace/encoding policy.
11. If memory is high, measure JDBC driver buffering and parser memory, not only app-allocated byte[].
12. If using a pool, ensure SQLXML does not escape its transaction/borrow scope.

## 11. XML Equality: Strings Are Not Always Structure

The database may store XML in an optimized representation, and the serializer may adjust spacing, encoding declarations, or attribute ordering per implementation. Thus:

~~~xml
<note lang="vi"><body>Xin chào</body></note>
~~~

and

~~~xml
<note lang='vi'>
    <body>Xin chào</body>
</note>
~~~

are different byte strings yet can carry the same structural information (depending on whether text-node whitespace is significant). **Do not always use String.equals** to conclude an XML value is wrong after a DB round-trip.

When testing:

- Data requiring exact byte-for-byte preservation: explicitly define XML canonicalization, encoding, and storage policy.
- Structural XML data: parse XML safely and compare element/namespace/attribute/text semantics per the product contract.
- Whitespace can be significant in text nodes or mixed content; do not blindly trim all text without a data contract.
- Namespace prefixes can change in serialization while expanded namespace names retain their meaning; when testing with XPath, establish the proper namespace context.
- The XML declaration may be regenerated or omitted by the driver/serializer; do not treat it as business data if the contract does not require preserving it.

**The test double in this lesson** intentionally stores the String verbatim for easy verification, but it does not simulate normalization/serialization of a real database.

## 12. SQLXML and Connection Pooling / Transaction Boundaries

SQLXML can be a locator tied to the transaction that created the object. Therefore:

1. **Do not return SQLXML** from a repository method that has already closed ResultSet/Connection.
2. **Do not cache SQLXML** by id in a singleton.
3. **Do not use one SQLXML object across multiple threads** without a thread-safety/ownership contract from the driver.
4. **Do not call free() before executeUpdate()** on a bound SQLXML that the driver still needs.
5. Once done reading the stream, close Reader/InputStream and then free SQLXML.
6. When streaming XML to an HTTP response, consider how long the DB Connection is held; if responses are slow, staging storage may be used per policy.
7. With pools, **Connection.close()** typically only returns a logical handle; that does not allow retaining an SQLXML locator indefinitely.
8. If cleanup fails when the Connection is already broken, record the error/evict the connection per pool API.

### 12.1. What if free() also throws SQLException?

**free()** can throw SQLException. When the main operation has already failed and finally throws too, the code can mask the primary error unless handled carefully. In production applications, preserve the **primary failure** and attach the cleanup failure as **suppressed** or log the cleanup event separately; if the session may be broken, pool policy must address it.

Try-with-resources automatically manages suppressed exceptions for **PreparedStatement, ResultSet, Reader/Writer** that it owns. Because **SQLXML on Java 17 does not implement AutoCloseable**, you must explicitly design the equivalent when handling multiple cleanup errors.

### 12.2. Transactions do not control external I/O outside the DB

If you read XML from the DB and write it to a file, a DB rollback does not automatically delete the created file. If you upload XML from a file and INSERT it, the source file does not disappear upon commit or free. Design synchronization for external resources, staging/temp files, and retry policies separately.

## 13. Integration Testing with a Real JDBC Driver

You do not need a production DB connection to learn the API. However, before using it in a system with real data, test:

| Case | What to verify |
| --- | --- |
| createSQLXML | Driver supports it; SQLXML is initially writable |
| setString and setSQLXML | INSERT/UPDATE succeeds with well-formed XML |
| ResultSet.getSQLXML | SELECT returns data; SQL NULL → null |
| getString | Small XML parses/serializes as expected |
| getCharacterStream | Vietnamese Unicode and entity escaping are preserved |
| getBinaryStream | XML encoding bytes match parser expectations |
| setCharacterStream | Writer closed before execute; complete data |
| setBinaryStream | OutputStream closed before execute; valid bytes/encoding |
| getSource(DOM/StAX/SAX) | Driver supports the requested Source type |
| setResult(DOM/StAX/SAX) | Driver supports the requested Result type and flushes/closes properly |
| One-shot state | Calling get/set a second time is not assumed to succeed |
| free() | Releases locator and prevents reuse |
| SQL XML schema | Actual constraints and XML indexes/query semantics |
| Invalid XML | When SQLException occurs: set, bind, or execute |
| Transaction | Locator remains valid across the required read/write scope |
| Parser security | DOCTYPE/XXE cannot bypass policy |
| Large XML | Memory, round trips, latency, buffering, quota |
| Concurrency | No improper sharing of SQLXML/Connection lifecycles |
| Pool reuse | No unclosed XML streams/locators left behind |
| DB migration | Driver/version and XML type mapping re-tested |

### 13.1. Useful test data example

~~~xml
<message lang="vi">
  <title>Đăng nhập</title>
  <body>Xin chào &amp; Đặng</body>
  <emoji>😀</emoji>
</message>
~~~

Also test XML with **namespaces**, attributes, CDATA, empty elements, and mixed content when business logic uses them. Data with Vietnamese diacritics, emoji, and **&amp;** helps catch charset/escaping bugs.

### 13.2. Do not assume support just because the JDK has the API

**java.sql.SQLXML** is a Java SE interface, but it does not create an XML type in the database. Vendor drivers must implement transfer/loading and the server must have an appropriate representation. Some implementations may use CLOB/driver-specific XML handling or lack support for certain Source/Result methods.

Run integration tests on the actual **driver + DBMS version**, not only unit tests with MemorySqlXml. If SQL XML functionality is critical, check vendor release notes when upgrading drivers/servers.

## 14. Practice Exercises

1. Replace the input XML with another Vietnamese paragraph, keeping **&amp;** in the right place, and verify readerEquals and xmlBody.
2. In the fake, call **getString()** a second time on the same SQLXML instead of using a new instance; observe SQLException.
3. Call **free()** before executeUpdate in the test double; explain why the driver can no longer read SQLXML and why this is a lifecycle bug.
4. Call **setCharacterStream()** but intentionally omit closing the Writer before execute; observe the fake rejecting the operation.
5. Try calling setString and then setString again; explain why writer state allows only one call.
6. Add XML with nested elements, namespaces, and attributes; use StAX to read localName/namespaceURI.
7. Try non-well-formed XML, such as **<note><body></note>**, verifying XMLStreamException when parsing.
8. Try XML containing DOCTYPE and an external entity while keeping the policy forbidding DTD/XXE; never switch to an insecure parser.
9. Add an SQL NULL case in an integration test against a test database, distinguishing null from a valid empty XML document.
10. Compare DOMSource and StAXSource for the same small XML on a supporting JDBC driver, measuring memory/latency.
11. Use Writer from setCharacterStream to write large XML while checking size limits; avoid building a huge String upfront.
12. Design a helper insertXml(Connection,id,Reader) with clear ownership of Reader and SQLXML; ensure the stream closes before execute.
13. Write a query that fetches XML and parses content within the same transaction, freeing before returning a DTO; never return SQLXML.
14. Try Java 26 SQLXML directly with try-with-resources and explain why it fails to compile under --release 17.
15. Build an XML canonicalization test when business logic requires structural equality, distinguishing significant whitespace.
16. Add metrics for SQLXML cleanup, parser errors, and payload size without logging full XML containing sensitive data.

## 15. Production Checklist

- [ ] Database and JDBC driver actually support the SQL XML type and setSQLXML/getSQLXML.
- [ ] SQL XML columns and JDBC parameter/column labels are configured accurately.
- [ ] Call Connection.createSQLXML before setting and binding.
- [ ] Use only one write method (setString/setCharacterStream/setBinaryStream/setResult) per SQLXML instance.
- [ ] Close Writer/OutputStream/complete Result before execute.
- [ ] Do not free SQLXML before the statement finishes executing.
- [ ] When reading, check for SQL NULL and fetch the exact column label/index.
- [ ] Use only one read method (getString/getCharacterStream/getBinaryStream/getSource) per SQLXML instance.
- [ ] Close Reader/InputStream then free SQLXML while transaction/Connection remain valid.
- [ ] Do not return/cache SQLXML locators outside the JDBC scope.
- [ ] On Java 17, use finally + free; with Java 26, consider AutoCloseable when target API permits.
- [ ] Never build unescaped XML from user input; use XML serializers/writers.
- [ ] Block DOCTYPE, external entities, and bound XML complexity when parsing untrusted input.
- [ ] Do not assume every getSource/setResult is supported by the driver.
- [ ] For large XML, do not default to getString/DOM; measure driver/parser buffering and memory.
- [ ] Avoid logging XML containing PII/secrets; maintain proper access/retention policies.
- [ ] Handle SQLException, SQLFeatureNotSupportedException, XMLStreamException, IOException individually by context.
- [ ] Cleanup errors must not mask primary failures; define a pool connection invalidation policy.
- [ ] Integration test against the exact driver/server versions, transaction settings, and XML schemas.
- [ ] When testing XML equality, know when to compare semantics instead of String bytes.

## Conclusion

**PreparedStatement.setSQLXML** and **ResultSet.getSQLXML** form a typed bridge between SQL XML columns and Java XML APIs. When writing, you **createSQLXML → pick one set... → bind → execute → free**. When reading, you **getSQLXML → pick one get... → use/close stream → free**. **SQLXML is a stateful object with a bounded lifecycle**, not a String that can be read or written indefinitely.

The API remains supported on modern JDKs, though database drivers vary in XML type, Source/Result support, buffering, and transaction-locator behavior. With untrusted input, using the SQL XML type **does not replace parser security**: block XXE/DTD, escape properly, and enforce limits. Compile examples with **Java 17+**, explicitly call **free()**, and verify against your real JDBC driver before production deployment.

**Official, current references:**

- [SQLXML — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html)
- [SQLXML — Java SE 26 (AutoCloseable and close)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html)
- [Connection — Java SE 26 (createSQLXML)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html)
- [PreparedStatement — Java SE 26 (setSQLXML)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html)
- [ResultSet — Java SE 26 (getSQLXML)](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html)
- [XMLInputFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html)
- [XMLStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamReader.html)
- [XMLConstants — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html)
