# SQLXML and XML Column Mapping in JDBC (Java 17+)

## 1. Problem and Objectives

A relational database can store structured XML data: invoices, messages exchanged with other systems, configurations, forms, business documents, or metadata. When the DBMS supports the SQL `XML` type, JDBC provides **`java.sql.SQLXML`** to map between **XML column values in the database** and Java's XML processing APIs.

Conceptual example:

```text
SQL column of type XML
          |
          | ResultSet.getSQLXML("payload")
          v
      java.sql.SQLXML
          |
          +-- getString()           -> XML string
          +-- getCharacterStream()  -> Reader
          +-- getBinaryStream()     -> InputStream
          +-- getSource(...)        -> DOM/SAX/StAX/Stream Source

Java creates a value to write:
Connection.createSQLXML()
          |
          +-- setString(xmlText)
          +-- setCharacterStream() -> Writer
          +-- setBinaryStream()    -> OutputStream
          +-- setResult(...)       -> DOM/SAX/StAX/Stream Result
          |
PreparedStatement.setSQLXML(index, value)
          |
          v
      SQL XML column
```

`SQLXML` is an **interface in the `java.sql` module**, not a utility class you instantiate with `new SQLXML()`. It helps the JDBC driver transfer XML data across different representations. **Actual support depends on the JDBC driver, database version, and column type.** Some systems use a dedicated XML column type, while others only have text/CLOB/JSON. Do not assume every DBMS accepts the same `CREATE TABLE ... XML` statement.

After this lesson, you will understand:
1. The relationship between SQL `XML`, `java.sql.Types.SQLXML`, and `java.sql.SQLXML`.
2. How to create, bind, read, and free an SQLXML object.
3. Why **reading/writing XML per SQLXML instance happens at most once** according to the API contract.
4. When to use `String`, character/binary streams, `Source`, or `Result`; how to combine DOM, SAX, and StAX.
5. Transaction lifecycle, SQL NULL, driver support, updatable ResultSets, and large resources.
6. XXE, SSRF, and entity expansion risks and how to configure Java 17+ parsers securely.
7. A standalone Java 17+ example that has been run and verified, along with a compiled JDBC integration program.

**Special Note:** only use knowledge and APIs that are still supported today. All examples rely on Java 17+; do not use JAXB as a library built into modern JDKs, and do not instruct XML parsers to leave external entities enabled by default.

## 2. How do SQL XML, JDBC SQLXML, and XML text differ?

| Component | Role | Notes |
| --- | --- | --- |
| SQL `XML` column type | An SQL data type for representing XML values. | DDL, validation, storage, and XML querying are **vendor-specific**. |
| `Types.SQLXML` | JDBC type code constant in `java.sql.Types`. | Does not imply every DBMS natively has a column named `SQLXML`. |
| `java.sql.SQLXML` | Interface mapping an SQL XML value in Java. | Object bound to connection/transaction; requires `free()`. |
| `Connection.createSQLXML()` | Creates an empty SQLXML for the application to write XML. | May throw `SQLFeatureNotSupportedException`. |
| `PreparedStatement.setSQLXML` | Binds an SQLXML value to an SQL parameter. | Parameter index starts at **1**. |
| `ResultSet.getSQLXML` | Retrieves an XML column as an SQLXML object. | Returns `null` if the value is SQL NULL; driver may not support it. |
| `getString()/setString()` | Reads/writes XML serialization using Java strings. | For large XML, incurs string materialization cost. |
| `getSource()/setResult()` | Exchanges XML via JAXP Source/Result. | Must consider parser/transformer security and resources. |

**Illustrative** DDL example for a DBMS with an SQL XML type:

```sql
CREATE TABLE xml_documents (
    id BIGINT PRIMARY KEY,
    payload XML
);
```

This is **not portable DDL**: how an XML column is defined in Oracle, PostgreSQL, SQL Server, and other DBMSs may differ or there may not even be a native XML column. Before implementing, read the DBMS documentation and check the JDBC driver. **Do not use `VARCHAR/CLOB` columns and `getSQLXML` by default** if the driver does not advertise that mapping; choose driver-supported text/CLOB APIs matching the actual schema.

### 2.1. Checking mapping via JDBC metadata

A snippet when you already have a `ResultSet rs` whose first column is an XML payload:

```java
ResultSetMetaData meta = rs.getMetaData();

int typeCode = meta.getColumnType(1);
String vendorName = meta.getColumnTypeName(1);

boolean reportedAsXml =
        (typeCode == java.sql.Types.SQLXML);
```

This is a **snippet** requiring imports for `java.sql.ResultSetMetaData` and `java.sql.ResultSet`. `getColumnType(...)` uses the JDBC type code, while `getColumnTypeName(...)` gives the database-specific column type name. You can inspect `DatabaseMetaData.getTypeInfo()` to see which data types the driver advertises.

**Metadata does not prove every SQLXML operation works:** `getSQLXML`, `createSQLXML`, and `setSQLXML` must still be tested directly against the target driver/schema/version.

## 3. SQLXML Lifecycle: the Most Important Part

According to the Java SE 17 Javadoc:
- An `SQLXML` is typically a **logical handle/representation** for the XML value, not necessarily holding all data in RAM.
- The object is valid within the **transaction in which it was created**.
- Reading XML via `getString`, `getSource`, `getBinaryStream`, or `getCharacterStream` transitions the state **readable → not readable**.
- Writing XML via `setString`, `setResult`, `setBinaryStream`, or `setCharacterStream` transitions the state **writable → not writable**.
- Reading or writing on the **same instance happens at most once** per the contract; implementations may also change both readable and writable states after a single operation.
- `free()` releases resources, making the instance **unreadable and unwritable**. Calling `free()` multiple times is a no-op per the API.

Simple diagram:

```text
Create empty SQLXML via Connection.createSQLXML()
                  |
             writable
                  |
          setString(xmlText)   <-- write ONCE
                  |
          not writable
                  |
      PreparedStatement.setSQLXML(...)
                  |
          executeUpdate()
                  |
               free()
                  |
              invalid

Get SQLXML from ResultSet.getSQLXML(...)
                  |
              readable
                  |
          getCharacterStream() <-- read ONCE
                  |
             not readable
                  |
         use and close Reader
                  |
               free()
                  |
              invalid
```

**Do not do the following on a single instance:**

```java
SQLXML value = rs.getSQLXML("payload");
String xml = value.getString();
Reader reader = value.getCharacterStream(); // Invalid per contract!
```

This is an **intentionally wrong example** and must not be put into an application: `getString()` has already consumed the instance's read capability. If you need multiple representations, read/parse the data **once** and convert the resulting Java object; or re-query/re-fetch if the driver contract permits, rather than arbitrarily calling multiple getters on the same `SQLXML`.

**`SQLXML` does not implement `AutoCloseable`.** You cannot use `try (SQLXML xml = ...)`. You must call `free()` in `finally`. For `Reader`/`Writer` obtained from SQLXML, use `try-with-resources` for the stream and ensure the stream is closed before `free()` or before executing as required.

## 4. Writing XML to the Database with createSQLXML and setSQLXML

Common flow:

```java
SQLXML xml = connection.createSQLXML();

try {
    xml.setString("<note><title>Hello</title></note>");

    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_documents (id, payload) VALUES (?, ?)")) {
        ps.setLong(1, id);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

This is a **snippet** when `Connection connection` is open, `long id` is a valid key, and the table exists; requires importing `java.sql.SQLXML` and `java.sql.PreparedStatement`. The driver converts `SQLXML` into SQL `XML` when executing the statement.

**Key points:**
1. `createSQLXML()` returns an **empty, writable** SQLXML.
2. `setString` passes the XML serialization into the object; the content must be valid XML according to the database/driver.
3. `ps.setSQLXML(2, xml)` binds the second parameter; parameter index starts at 1.
4. `ps.executeUpdate()` executes the SQL statement; XML may only be validated at execution time.
5. `xml.free()` releases resources even if the statement fails.

**Do not call `xml.free()` before `executeUpdate()`**: the driver needing to read the content at execution time can cause binding to fail. Furthermore, do not retain `SQLXML` across commit/rollback or pass it to another connection, because Javadoc only guarantees the lifecycle within the transaction in which it was created.

### 4.1. Writing large data with Writer instead of materializing String

`SQLXML.setCharacterStream()` returns a `Writer` for writing XML serialization. When data resides in a UTF-8 file or is generated as a stream:

```java
SQLXML xml = connection.createSQLXML();

try {
    try (Writer writer = xml.setCharacterStream();
         Reader source = Files.newBufferedReader(
                 inputPath, StandardCharsets.UTF_8)) {
        source.transferTo(writer);
    }

    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE xml_documents SET payload = ? WHERE id = ?")) {
        ps.setSQLXML(1, xml);
        ps.setLong(2, id);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

This is a **snippet**, assuming `Connection connection`, `Path inputPath`, `long id`, and imports `java.io.Writer`, `java.io.Reader`, `Files`, `StandardCharsets`, `SQLXML`, `PreparedStatement`. The XML type must be supported by the driver.

**Mandatory order:** **close the Writer before binding/executing**; Javadoc requires the write stream to be completed/closed before `execute()`, otherwise `SQLException` may be thrown. `Reader.transferTo` counts Java `char` units transferred, not UTF-8 bytes. This `Writer` is a character stream for XML, so do not confuse it with a binary stream.

This API can support large data without creating a `String` in the business layer, **but the driver may buffer internally**. Do not promise O(1) memory across the whole system before measuring with the actual driver.

### 4.2. Writing binary XML

`SQLXML.setBinaryStream()` returns an `OutputStream`. Bytes of the XML stream are interpreted according to XML encoding rules (XML 1.0 Appendix F and any encoding declaration if present). With an existing UTF-8 source, ensure the XML prolog/encoding matches the bytes.

Do not call `String.getBytes()` using the default charset and pass it into a binary stream, because the OS/JVM default encoding is not a data contract. When possible, use `setString`/`setCharacterStream` when the source is Unicode text and only use binary stream when you control the XML byte encoding.

## 5. Reading XML from ResultSet

After a query returning an SQL XML column:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT payload FROM xml_documents WHERE id = ?")) {

    ps.setLong(1, id);

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new SQLException("Document not found: " + id);
        }

        SQLXML xml = rs.getSQLXML("payload");

        if (xml == null) {
            // SQL NULL - handle differently from an empty XML document.
        } else {
            try {
                try (Reader reader = xml.getCharacterStream()) {
                    reader.transferTo(outputWriter);
                }
            } finally {
                xml.free();
            }
        }
    }
}
```

This is a **snippet**, with `Connection connection`, `long id`, an open `Writer outputWriter`, and appropriate JDBC/Reader imports. The `PreparedStatement`, `ResultSet`, and Reader resources must have clear lifecycles.

**Read once:** `xml.getCharacterStream()` consumes the instance's read capability; do not call `xml.getString()` afterward. If you only need a small XML, you can choose `getString()` directly instead of Reader; just do not call both on the same object.

**SQL NULL:** `rs.getSQLXML(...)` returns `null` if the column contains SQL NULL. Unlike SQL NULL, an empty XML element such as `<note/>` is still a valid XML value, not `null`. If the query has no rows, `rs.next()` is false, which is a third case.

**Transaction and cursor boundaries:** SQLXML typically has a lifecycle within the current transaction and may reference data via the driver/server. Finish reading, close the stream, and call `free()` **before moving the cursor, closing ResultSet/Connection, or committing/rolling back**. Do not return SQLXML/Reader from a method after the connection has returned to the pool.

### 5.1. SQLXML.getString or ResultSet.getString?

`rs.getString("payload")` may work on an XML column depending on the driver; `rs.getSQLXML("payload")` reflects **JDBC's standard SQL XML mapping** and lets you choose among multiple read methods on the instance. If the XML is small and the driver supports it, `getString` is convenient; for large documents, Reader/Source can reduce materialization in the application.

**Do not assume byte-for-byte XML serialization is preserved.** The DBMS may alter the encoding declaration, attribute order, namespace prefixes, whitespace, or how XML content is serialized. To test semantics, parse and compare the data tree/XPath values; only check byte equality if the database/vendor guarantees preserving the exact serialization.

## 6. Four Read Modes and Four Write Modes

| Reading from SQLXML | Result type | When to use |
| --- | --- | --- |
| `getString()` | `String` | Small XML or when the full string is already needed in memory. |
| `getCharacterStream()` | `Reader` | Copying/parsing XML as a character stream. |
| `getBinaryStream()` | `InputStream` | Handling byte-level XML serialization and XML encoding. |
| `getSource(Class<T>)` | `Source` | Integrating DOM, SAX, StAX, or JAXP transformations. |

| Writing to SQLXML | Input type | When to use |
| --- | --- | --- |
| `setString(String)` | `String` | Small XML already validly serialized. |
| `setCharacterStream()` | `Writer` | Generating/copying Unicode XML from a Reader source. |
| `setBinaryStream()` | `OutputStream` | Writing XML bytes with a properly determined encoding. |
| `setResult(Class<T>)` | `Result` | Passing XML through DOM, SAX, StAX, or a transformer pipeline. |

**Pick one method per instance.** Do not use `getSource` and then `getString` on the same SQLXML object to "double-check"; the contract allows only one read. Likewise, do not call `setString` and then `setResult` on an already written object.

### 6.1. Which Source and Result types are supported?

Javadoc specifies four minimum standard variants:

| Form | Read | Write | Meaning |
| --- | --- | --- | --- |
| DOM | `DOMSource` | `DOMResult` | `org.w3c.dom.Node` tree. |
| SAX | `SAXSource` | `SAXResult` | SAX event parsing/handling. |
| StAX | `StAXSource` | `StAXResult` | Pull/event-based XML processing. |
| Stream | `StreamSource` | `StreamResult` | Reader/InputStream/Writer/OutputStream via JAXP. |

`getSource(null)`/`setResult(null)` may return a **vendor-specific implementation**. When you need a specific representation, request it with the corresponding class such as `DOMSource.class` or `StAXResult.class`. Once you have a `Source`, APIs like `Transformer`, `XPath`, or an XML parser can work with the data without treating the entire content merely as a String.

**Security caution:** `sqlxml.getSource(DOMSource.class)` may cause the driver/JAXP to parse the XML internally. You do not necessarily control the parser configuration used inside. For **untrusted XML**, avoid assuming `getSource` prevents XXE on its own; prefer obtaining a `Reader` once and parsing with a **securely configured factory** or choosing a documented secure provider API.

## 7. Complete No-Database Java 17+ Example: Safe XML Parser

Before mixing XML with JDBC, verify that Java handles Vietnamese XML content and **rejects DOCTYPE** when data is untrusted. This example uses only `java.xml` in JDK 17+, requiring no external dependencies.

Create the file **`SafeXmlDemo.java`**:

```java
import java.io.Reader;
import java.io.StringReader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class SafeXmlDemo {
    static Document parseSecurely(Reader input) throws Exception {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newDefaultInstance();
        factory.setNamespaceAware(true);
        factory.setXIncludeAware(false);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void fatalError(SAXParseException error)
                    throws SAXException {
                throw error;
            }
        });
        return builder.parse(new InputSource(input));
    }

    static String text(Element root, String tag) {
        return root.getElementsByTagName(tag)
                .item(0).getTextContent();
    }

    public static void main(String[] args) throws Exception {
        String xml =
                "<note id=\"N-7\"><title>Ti\u1ebfng Vi\u1ec7t &amp; XML</title>"
                + "<body>Xin ch\u00e0o \uD83C\uDF0F</body></note>";

        Document document = parseSecurely(new StringReader(xml));
        Element root = document.getDocumentElement();

        System.out.println("root=" + root.getTagName());
        System.out.println("id=" + root.getAttribute("id"));
        System.out.println("title=" + text(root, "title"));
        System.out.println("body=" + text(root, "body"));

        String malicious =
                "<!DOCTYPE note [<!ENTITY secret SYSTEM "
                + "\"file:///etc/passwd\">]><note>&secret;</note>";

        boolean blocked = false;
        try {
            parseSecurely(new StringReader(malicious));
        } catch (SAXException expected) {
            blocked = true;
        }
        System.out.println("doctypeRejected=" + blocked);
    }
}
```

### 7.1. Running and Results

```bash
javac -encoding UTF-8 SafeXmlDemo.java
java SafeXmlDemo
```

**Exact stdout** verified by running on JDK:

```text
root=note
id=N-7
title=Tiếng Việt & XML
body=Xin chào 🌏
doctypeRejected=true
```

**Explanation:**
1. `newDefaultInstance()` selects the JDK's built-in XML factory, suitable for Java 17+.
2. `setNamespaceAware(true)` supports XML namespaces; `setXIncludeAware(false)` blocks XInclude.
3. The `disallow-doctype-decl` feature rejects `DOCTYPE` in untrusted XML, preventing external entity declarations from the outset.
4. `FEATURE_SECURE_PROCESSING` enables safe processing limits; `ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` are set to empty strings to disallow external resource access from the parser.
5. `parseSecurely` uses `InputSource(Reader)`: it does not automatically open arbitrary URLs/files attached via input.
6. The title element contains `&amp;` in XML but returns the Java text `Tiếng Việt & XML` when parsed.
7. The emoji string passes through Unicode DOM parsing intact without losing diacritics or characters.
8. `doctypeRejected=true` confirms the parser **rejected DOCTYPE** before it could open the resource `file:///etc/passwd`. The program **does not read the file contents** at that path.
9. An ErrorHandler is set so fatal errors do not print uncontrolled extra messages to stderr in the demo.

In the example, `text(root, tag)` assumes the document conforms to the schema and always has the corresponding child element. Production code must check `NodeList.getLength()`, handle multiple namespaces, missing elements, oversized data, and validate against business schemas.

**This is an XML handling example, not a DB connection.** `SQLXML` is the JDBC mapping layer. With XML data in an SQLXML returned by the database, you can obtain a `Reader` and call the same `parseSecurely(reader)`; the integrated program in the next section does that.

## 8. Java 17+ JDBC Program: Real XML Column Mapping

The following example uses **`Connection.createSQLXML()`, `SQLXML.setString`, `PreparedStatement.setSQLXML`, `ResultSet.getSQLXML`, and `SQLXML.getCharacterStream`**, then parses the XML using `SafeXmlDemo`'s hardened method.

**Actually required:** a compatible JDBC driver, a database with an `xml_documents` table, a `payload` column mapped to SQL XML, INSERT/SELECT privileges, and a non-existent ID. The code compiles on JDK 17+ with no extra libraries, but to **run** it requires a suitable JDBC driver and DB. No specific stdout is claimed for every DB.

### 8.1. File JdbcSqlXmlRoundTrip.java

Place this file in the **same directory** as `SafeXmlDemo.java` above:

```java
import java.io.Reader;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLXML;
import java.util.Properties;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class JdbcSqlXmlRoundTrip {

    private static void insert(
            Connection connection, long id, String documentXml)
            throws SQLException {

        SQLXML value = connection.createSQLXML();
        try {
            value.setString(documentXml);

            try (PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO xml_documents (id, payload) VALUES (?, ?)")) {
                ps.setLong(1, id);
                ps.setSQLXML(2, value);

                if (ps.executeUpdate() != 1) {
                    throw new SQLException("Expected one inserted row");
                }
            }
        } finally {
            value.free();
        }
    }

    private static void display(Connection connection, long id)
            throws Exception {

        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT payload FROM xml_documents WHERE id = ?")) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing id: " + id);
                }

                SQLXML value = rs.getSQLXML("payload");
                if (value == null) {
                    System.out.println("xmlIsNull=true");
                    return;
                }

                try {
                    try (Reader reader = value.getCharacterStream()) {
                        Document parsed =
                                SafeXmlDemo.parseSecurely(reader);

                        Element root = parsed.getDocumentElement();
                        System.out.println("root=" + root.getTagName());
                        System.out.println("title=" +
                                SafeXmlDemo.text(root, "title"));
                    }
                } finally {
                    value.free();
                }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java JdbcSqlXmlRoundTrip <jdbc-url> <id>");
            return;
        }

        long id = Long.parseLong(args[1]);

        Properties properties = new Properties();
        String user = System.getenv("DB_USER");
        String password = System.getenv("DB_PASSWORD");

        if (user != null) {
            properties.setProperty("user", user);
        }
        if (password != null) {
            properties.setProperty("password", password);
        }

        String xml =
                "<note><title>Ti\u1ebfng Vi\u1ec7t &amp; XML</title></note>";

        try (Connection connection =
                     DriverManager.getConnection(args[0], properties)) {
            connection.setAutoCommit(false);
            try {
                insert(connection, id, xml);
                display(connection, id);
                connection.commit();
            } catch (Exception error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

### 8.2. Compiling and Running

Assume the appropriate XML table has already been created using the vendor's DDL and `driver.jar` is available (this is just an example name for the actual JDBC driver file).

```bash
javac -encoding UTF-8 SafeXmlDemo.java JdbcSqlXmlRoundTrip.java
java -cp ".:driver.jar" JdbcSqlXmlRoundTrip "$JDBC_URL" 1001
```

The commands above are for **Linux/macOS**; `JDBC_URL` is an environment variable containing the URL without a password. On **PowerShell**, use the `;` classpath separator:

```powershell
javac -encoding UTF-8 SafeXmlDemo.java JdbcSqlXmlRoundTrip.java
java -cp '.;driver.jar' JdbcSqlXmlRoundTrip $env:JDBC_URL 1001
```

If needed, supply `DB_USER`/`DB_PASSWORD` via environment variables on the test machine. For production, prefer a vault/secret manager instead of hard-coding passwords, and do not put credentials into URLs, command lines, or logs.

**Meaning of the steps:**
1. Open a connection and disable auto-commit to keep SQLXML within the same transaction.
2. `insert` creates an empty SQLXML object, writes the XML string **once**, binds it to parameter 2, and executes INSERT.
3. Free the SQLXML used for writing in `finally` right after execute.
4. `display` SELECTs the same id within the transaction, obtains the column's SQLXML, gets a Reader **once**, and parses it with the hardened DOM builder.
5. `Reader` closes before `SQLXML.free()`; the object is freed before ResultSet/Connection closes.
6. Commit when insert+read succeed; roll back on SQL/parser/IO exception and add any rollback error to suppressed exceptions if rollback also fails.
7. Because `id` is the primary key, re-running with the same ID will fail with a duplicate-key error if the previous row committed. Production needs an idempotency strategy or vendor-specific UPDATE/UPSERT.

**Database-dependent stdout:** If the driver/schema fully supports XML and there are no errors, it may print:

```text
root=note
title=Tiếng Việt & XML
```

This is a **conditional expected result**, **not stdout verified on every DB**. The DBMS may reject `createSQLXML()` or the XML column type, or have its own serialization format; do not assume completeness before running a real integration test.

**Java syntax checked:** both `SafeXmlDemo.java` and `JdbcSqlXmlRoundTrip.java` were compiled with a modern JDK; only `SafeXmlDemo` was executed standalone because it does not require a JDBC driver/DB.

## 9. Handling SQL NULL and Invalid XML Values

### 9.1. SQL NULL

Setting SQL NULL in an XML column (if the column permits NULL):

```java
ps.setNull(2, java.sql.Types.SQLXML);
```

This is a snippet with `PreparedStatement ps` and the 2nd SQL parameter. The driver may still throw `SQLFeatureNotSupportedException` if `Types.SQLXML` is not supported.

When reading:

```java
SQLXML value = rs.getSQLXML("payload");
if (value == null) {
    // SQL NULL, no XML content.
}
```

**Distinctions:**
- **No row:** `rs.next() == false`.
- **Row with SQL NULL:** `rs.getSQLXML("payload") == null`.
- **Row with valid XML:** SQLXML is non-null; content might be `<note/>`.
- **Empty string `""`** is usually not a complete XML document; it may be rejected on set/execute depending on the database's XML content model.

Do not silently turn SQL NULL into `<note/>` or vice versa if the application needs to distinguish them for business logic.

### 9.2. When is Invalid XML Detected?

An invalid XML serialization such as:

```xml
<note><title>Missing closing tag</note>
```

may cause `SQLException` during `SQLXML.setString`, `setCharacterStream`, or only at `PreparedStatement.executeUpdate()`. Drivers may validate early or late.

For untrusted input:
- **Safely parse/validate** before sending if you need to guarantee well-formed XML and schema compliance.
- Do not skip server-side checks: the DBMS may still have XML constraints different from the application.
- Distinguish **malformed XML**, **schema invalid**, **SQL data conversion**, **driver unsupported**, and **connection/transaction errors** using SQLState/vendor diagnostics.
- Do not log full sensitive XML payloads in exceptions/traces.

## 10. DOM, SAX, StAX, XPath, and Performance

### 10.1. DOM

`DOMSource`/`DOMResult` models a document as a tree of nodes. Suitable when you need flexible random access or structural edits on documents that are not too large. However, DOM usually **materializes the entire XML** in memory; avoid using DOM for huge XML in resource-constrained applications.

Javadoc illustration:

```java
DOMSource source = sqlxml.getSource(DOMSource.class);
Document document = (Document) source.getNode();
```

This snippet is only safe when the XML/trusted driver parser is controlled; **it is not a hardened parser example for untrusted XML**. For untrusted data, prefer Reader + `SafeXmlDemo.parseSecurely` and apply resource limits.

### 10.2. SAX / StAX

SAX uses streaming callbacks; StAX lets the application pull each XML event. They are suitable when you want to read large XML without building a full DOM.

**StAX parser hardening** example from OWASP guidelines, when processing untrusted XML:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES, false);

factory.setXMLResolver((publicId, systemId, baseURI, namespace) -> {
    throw new XMLStreamException(
            "External references are not allowed");
});

XMLStreamReader xmlReader = factory.createXMLStreamReader(reader);
try {
    while (xmlReader.hasNext()) {
        int event = xmlReader.next();
        // Process event according to XML schema and business needs.
    }
} finally {
    xmlReader.close();
}
```

This is an **internal snippet** assuming you already have `java.io.Reader reader` and import `javax.xml.stream.XMLInputFactory`, `XMLStreamReader`, `XMLStreamException`. It is not a standalone program. `XMLStreamReader.close()` closes the parser and **does not automatically close the underlying `reader`**, so the Reader must be closed separately in an outer try-with-resources.

If the runtime does not support a required security property, **fail closed**—do not catch configuration errors and continue parsing with XXE potentially enabled. StAX `SUPPORT_DTD=false` does not always reject raw `DOCTYPE` tokens; applications need an explicit policy for DTDs and entities.

### 10.3. XPath and namespaces

XPath helps query content from a DOM, e.g., `/note/title/text()`. In real data systems, distinguish:
- **XML namespace URI** differs from namespace prefix.
- Default namespaces can cause simple XPath expressions to not match if `NamespaceContext` is not configured.
- XPath built from user input can lead to **XPath injection** or heavy processing costs. Never concatenate unvalidated input directly into XPath expressions.
- For untrusted XML, parse with a hardened DOM factory before running XPath; do not use XPath overloads that parse input internally with an uncontrolled parser.

### 10.4. Transformer / XSLT

`Transformer` can transform a `Source` into a `Result`. If the XSLT or XML source is untrusted:
- Disable external stylesheet/DTD access via JAXP security properties.
- Use a `URIResolver` that blocks accessing resources outside an allowlist.
- Do not load stylesheets from uncontrolled user-supplied URLs.
- Consider using a safe `SAXSource` from a hardened XMLReader when feeding untrusted XML into a transformer.

**Enabling `FEATURE_SECURE_PROCESSING` alone is not enough to disable all external-resource access in every JAXP provider.** Configure fully per OWASP and test against the actual JDK/vendor library.

## 11. Writing via SQLXML.setResult(...)

Besides setString/Writer, JDBC lets you write XML at the JAXP level:

```java
SQLXML xml = connection.createSQLXML();

try {
    DOMResult result = xml.setResult(DOMResult.class);
    result.setNode(domDocument);

    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_documents (id, payload) VALUES (?, ?)")) {
        ps.setLong(1, id);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

This is a **snippet**, requiring a safely constructed `org.w3c.dom.Document domDocument`, `long id`, and imports for `java.sql.SQLXML`, `java.sql.PreparedStatement`, `javax.xml.transform.dom.DOMResult`. Read the driver documentation to ensure `setResult(DOMResult.class)` and setting the node behave as expected.

**Important note:** When using `setResult(StreamResult.class)` or an XML `Writer/OutputStream`, you must **close all streams before executing the statement**. For DOMResult/SAXResult/StAXResult, you must **finish building the tree or emitting XML events** before binding/executing; check the driver lifecycle. Do not call `setResult` twice on the same SQLXML object.

Depending on the DBMS, `getSource()/setResult()` may perform efficiently thanks to an optimized XML representation without serializing the entire document to a String; however, performance is **not guaranteed** across all drivers. Benchmark with real data sizes.

## 12. ResultSet.updateSQLXML and Saving Changes

With an **updatable ResultSet**, JDBC supports:

```java
rs.updateSQLXML("payload", updatedXml);
rs.updateRow();
```

This is a snippet with a `CONCUR_UPDATABLE` `ResultSet rs` and a valid `SQLXML updatedXml`. `updateSQLXML` modifies the **row buffer** and **does not immediately write to the database**. You need `updateRow()` to apply changes to the current row, or `insertRow()` when working with the insert row if applicable.

**Do not assume updatable ResultSets are supported by default.** The driver/SELECT query/schema may only return `CONCUR_READ_ONLY`; update methods may throw `SQLFeatureNotSupportedException` or `SQLException`. In typical backend applications, `PreparedStatement UPDATE ... SET payload = ? WHERE id = ?` with `setSQLXML` and an explicit transaction is usually simpler and easier to test.

With `CallableStatement`, `getSQLXML` can also read an SQL XML output parameter when supported by the driver/stored procedure; this is a separate integration case.

## 13. Transaction Lifecycle, Exceptions, and Connection Pools

**SQLXML is valid within the transaction in which it was created.** The fact that a particular driver materializes the value does not permit an application to assume SQLXML is independent of the connection. Rules to apply:

1. **Writing:** create SQLXML from the same connection that will call `setSQLXML`, write XML once, complete/close any stream, bind and execute, then call `free()`.
2. **Reading:** while ResultSet/transaction is still open, call `getSQLXML`, pick one getter, finish reading, close the stream, and call `free()` before closing/committing.
3. **Rollback on error:** keep SQL updates and parsing/validation in the same transaction; roll back if policy requires. Do not assume external XML side effects outside the DB will roll back automatically.
4. **Pooling:** do not return a connection to the pool before SQLXML/Reader/ResultSet have finished; avoid carrying an SQLXML object across requests.
5. **Thread safety:** do not share mutable JDBC Connection/SQLXML/Reader/ResultSet objects across threads unless the driver guarantees it. Scope them per operation/request.
6. **Cleanup failures:** `SQLXML.free()` can throw `SQLException`. In `finally` blocks, consider preserving the primary error (adding a suppressed exception) if cleanup also fails; do not ignore resource-release failures in production.
7. **Large XML:** DOM can grow the heap; Reader/StAX reduce application-level materialization, though the driver may still buffer. Measure memory/throughput on a real DB.
8. **Timeout/cancellation:** bound XML size, query duration, and concurrent long XML operations to avoid exhausting the connection pool.
9. **Checking SQL state:** `SQLException.getSQLState()` and `getErrorCode()` help diagnose vendor errors; do not print XML payloads or credentials into logs.

### 13.1. SQLFeatureNotSupportedException

`Connection.createSQLXML()`, `PreparedStatement.setSQLXML`, `ResultSet.getSQLXML`, or `SQLXML` methods may throw `SQLFeatureNotSupportedException` if the driver does not implement them. It is a subclass of `SQLException`, so catch it first if you want dedicated handling:

```java
try {
    SQLXML value = connection.createSQLXML();
    try {
        value.setString("<note/>");
        // Bind and execute within the appropriate connection/transaction scope.
    } finally {
        value.free();
    }
} catch (SQLFeatureNotSupportedException unsupported) {
    // Driver does not support it: check mapping/vendor.
} catch (SQLException databaseError) {
    // Other JDBC errors.
}
```

This is a **snippet**, with `Connection connection` and imports for `SQLXML`, `SQLFeatureNotSupportedException`, `SQLException`. Do not automatically fall back to `setString` on an XML column if the database requires an explicit cast or different vendor-specific binding. **Choose a verified solution** per driver (such as XML text + proper vendor SQL CAST) instead of guessing.

## 14. Security: XXE, SSRF, and XML Bombs

**SQLXML does not automatically make XML trustworthy.** XML in the database might originate from users, partners, imported files, or integration services. Reading XML and feeding it to an insecurely configured parser can cause:
- **XXE:** reading local files or accessing network resources via external entities/DTDs.
- **SSRF:** the server making unwanted outbound requests.
- **Entity expansion / XML bombs:** CPU/memory exhaustion when entity expansion is unbounded.
- **XSLT external access:** stylesheets or transformers loading external resources.
- **Large/deep documents:** tree depth, attribute count, or text size causing DoS even without DOCTYPE.
- **XPath injection:** when XPath expressions are concatenated from untrusted data.

**Recommended default policy:**
- Reject `DOCTYPE` in DOM/SAX when DTDs are not needed; additionally block external DTD/schema/stylesheet access.
- Use Java 17+'s built-in JAXP factories or verify third-party providers and the security features they support.
- Do not ignore errors when setting security properties. If hardening fails, **stop processing untrusted XML**.
- Use a `Reader`/`InputStream` opened from an authorized source; do not accept unvalidated URL/path inputs.
- Enforce limits on size, depth, time, and concurrency on both the application and DB sides.
- Do not include intact XML payloads in logs or exception messages sent to users.

**The `SafeXmlDemo` example rejected DOCTYPE and tested it.** When implementing with other SAX/StAX/DOM/Transformers, follow the OWASP XML External Entity Prevention Cheat Sheet to configure each appropriately; do not infer that hardening one parser type applies to all APIs.

### 14.1. SQL Injection Must Still Be Prevented

`SQLXML` is only a binding type for XML data; it does not make SQL queries safe when built by string concatenation:

```java
// Safe pattern: fixed SQL, data bound via parameters.
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE xml_documents SET payload = ? WHERE id = ?")) {
    ps.setSQLXML(1, sqlxml);
    ps.setLong(2, id);
    ps.executeUpdate();
}
```

This is a **snippet** where `sqlxml` is a completely written SQLXML that has not had `free()` called yet; call `free()` after execute according to the lifecycle. Dynamic table/column names, if any, must use an allowlist—they cannot be bound with `?` and must never concatenate direct user input.

## 15. XML Namespaces, Encoding, and Integrity

### 15.1. XML with namespaces

Example:

```xml
<doc:note xmlns:doc="urn:example:notes">
    <doc:title>Tiếng Việt</doc:title>
</doc:note>
```

When parsing DOM with `setNamespaceAware(true)`, use `getElementsByTagNameNS("urn:example:notes", "title")` when you need accurate namespace querying. `getElementsByTagName("title")` may fail to find `doc:title` because the qualified name includes the prefix. The namespace prefix is syntax; the **namespace URI** is the identifier; an XML database may re-serialize prefixes while preserving meaning.

### 15.2. Character stream vs binary stream

`SQLXML.getCharacterStream` returns a Reader containing Unicode characters. In a Java `Reader`, `char` is normally a UTF-16 unit, not UTF-8 bytes. `SQLXML.getBinaryStream` returns bytes encoded according to XML serialization rules; do not assume every byte stream is UTF-8 if the XML document/declaration specifies a different encoding.

When XML text is a Java `String`, `setString` and `getString` operate on characters. If exporting to a file:
- Use `Files.newBufferedWriter(path, StandardCharsets.UTF_8)` to choose the charset explicitly.
- If the XML declaration contains `encoding="ISO-8859-1"` while the file is written as UTF-8, update the declaration/serialization policy so they match.
- When comparing before/after DB versions, XML serialization may change: whitespace, attribute order, prefix/encoding declarations. When data requires **semantic** comparison, parse and compare structure/values.
- Do not perform ad-hoc Unicode normalization, strip Vietnamese diacritics, or alter `&amp;` escaping just because you are reading XML via JDBC.

### 15.3. Well-formed XML and schemas

A well-formed XML document does not automatically conform to a business schema. If the DB has an XML schema collection or constraint, it may reject a value that a Java parser can parse. If the application validates with XSD:
- Enable JAXP secure-processing and block external schema/DTD access.
- Load schemas only from trusted resources; restrict include/import or resolve via an allowlist.
- Set payload, depth, node count, and validation time limits.
- Ensure Java and the DB agree on schema/version, rather than relying only on XML syntax.

## 16. Performance: SQLXML Does Not Guarantee Absolute Streaming

| Read/write method | Memory in application | Limitations |
| --- | --- | --- |
| `setString/getString` | Holds a materialized XML string. | Easy to understand, not ideal for very large XML. |
| `setCharacterStream/getCharacterStream` | Can process in chunks. | Driver may still buffer; Reader/Writer lifecycle matters. |
| `getSource(DOMSource.class)` | May build the full DOM tree. | Unsuitable for huge XML; parser security must be considered. |
| SAX / StAX | Can iterate events without holding the entire tree. | Business logic is more complex; requires DTD/entity hardening. |
| DB native XML operations | Can use DBMS indexes/XML capabilities. | SQL syntax, indexing, and performance are vendor-dependent. |

JDBC `SQLXML` is an **XML access contract**, not a guarantee that the driver streams chunks over the network. Only load/memory testing on the specific DBMS/driver version can confirm performance.

Some DBs provide indexes/SQL XML query operators to filter/manipulate XML server-side, though syntax varies. If the application frequently queries a few fixed fields, consider dedicated relational columns or indexes instead of always downloading and parsing the whole XML in Java.

## 17. Common Errors and How to Handle Them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `SQLFeatureNotSupportedException` at `createSQLXML` | Driver/DB does not implement XML mapping. | Check driver version and vendor documentation; pick another tested mapping. |
| `SQLException` at `setSQLXML` or execute | Invalid XML, column mismatch, connection/transaction error, or unclosed stream. | Check schema, well-formed XML, Writer closing order, and exception cause. |
| `SQLXML.free()` then `getString()` | Object is already invalid. | Call `free` only at the end of the lifecycle. |
| `getString()` after `getCharacterStream()` | SQLXML was already read once. | Choose one getter or re-query to get a fresh instance. |
| `getSQLXML(...) == null` | SQL column is SQL NULL. | Handle null differently from an empty XML element. |
| `rs.next()` false | No row present. | Check row count/ID; do not confuse with SQL NULL. |
| XXE/SSRF during parsing | Parser allows external entities/DTDs. | Harden factory, reject DOCTYPE, block external access. |
| XML "looks valid" but DB rejects it | DB has its own XML schema/validation. | Distinguish syntax vs schema; test DB constraints. |
| Code works on one DB but fails on another | XML column/SQL casting and driver mapping are not portable. | Check `Types.SQLXML`, vendor docs, and integration tests. |
| XML content loses original byte formatting | DB re-serializes XML. | Compare structural data instead of bytes if semantics are the goal. |
| Large XML causes OOM | `getString`/DOM or full driver buffering. | Reader + StAX/SAX, size limits, profile the driver. |
| `setResult(StreamResult.class)` fails | Writer/OutputStream not closed or transform incomplete. | Complete and close streams before execute. |
| XML not committed | Transaction rolled back or auto-commit disabled. | Commit deliberately; roll back on error. |
| Error after returning connection to pool | SQLXML/Reader still depends on transaction. | Finish reading, close, and free before returning to pool. |
| `ResultSet.updateSQLXML` fails to save | Read-only ResultSet or `updateRow()` not called. | Use PreparedStatement UPDATE or proper updatable result set. |
| JAXB library missing | Jakarta XML Binding is no longer bundled in Java 17. | Declare Jakarta XML Binding dependency if truly needed, or use JDK's built-in JAXP. |
| XML text equality test fails | Prefixes, whitespace, attribute order/encoding changed. | Compare XML structure/values where appropriate. |

## 18. Practical Testing Checklist

**Test 1 — Driver support:** verify `createSQLXML`, `setSQLXML`, `getSQLXML`, and the actual XML column type. Do not conclude "DB supports XML" merely because the driver allows `getString`.

**Test 2 — Unicode round-trip:** write/read Vietnamese text, CJK, emoji, XML escaping, and namespaces. Define policy comparing structural equality vs serialized bytes.

**Test 3 — NULL and missing row:** distinguish `rs.next()==false`, `rs.getSQLXML()==null`, and an empty XML element.

**Test 4 — Single-use:** try calling two getters on the same SQLXML in an integration test; verify the contract/common pitfall and fix code to read once.

**Test 5 — Writer closure:** write with `setCharacterStream()`; verify the stream is closed before execute.

**Test 6 — Transaction lifecycle:** read SQLXML within the transaction before commit/rollback; do not retain the object after the transaction ends.

**Test 7 — Invalid XML:** malformed tags, wrong namespace, XSD invalid; distinguish Java parser exceptions from DBMS exceptions.

**Test 8 — XXE:** pass XML containing DOCTYPE/external entities into the parser in a test environment; verify hardening rejects it without accessing files/network.

**Test 9 — Large document:** measure heap/GC/latency/network/connection pool with production-scale data.

**Test 10 — Updatable ResultSet:** if using `updateSQLXML`, verify the driver provides an updatable cursor and call `updateRow`.

**Test 11 — Portability:** run on the actual product JDBC driver/JDK/DBMS versions; specifically check SQL XML DDL and vendor casts.

**Test 12 — Cleanup failure:** simulate an exception between the statement and `free()`, confirming resources/transactions are handled and the original error is not lost.

**Test 13 — Security limits:** overly deep/large XML, entity expansion, XSLT external URI, and concurrency; apply size/time/allowlist policies.

## 19. Review Questions

**Question 1.** Are SQL `XML` and Java `SQLXML` the same?

**Answer:** No. SQL `XML` is a database data type; `java.sql.SQLXML` is the JDBC interface mapping that column value to Java.

**Question 2.** To write XML via PreparedStatement, what is the basic API sequence?

**Answer:** `connection.createSQLXML()` → `sqlxml.setString(...)` or Writer/Result (once) → `ps.setSQLXML(index, sqlxml)` → `executeUpdate()` → `sqlxml.free()`.

**Question 3.** Can you call `getString` and then `getSource` on the same SQLXML instance?

**Answer:** No. Each SQLXML instance can be read at most once per contract; the first getter transitions it out of the readable state.

**Question 4.** Can you use `try (SQLXML value = ...)`?

**Answer:** No. `SQLXML` is not `AutoCloseable`; use `finally { value.free(); }`.

**Question 5.** Why must you be careful using `getSource(DOMSource.class)` on untrusted XML?

**Answer:** The internal parser may be controlled by the driver/provider and might not enforce the application's XXE security policy. For untrusted XML, parse `getCharacterStream()` with a hardened DocumentBuilder or hardened SAX/StAX parser.

**Question 6.** When does `ResultSet.getSQLXML` return null?

**Answer:** When the SQL column value is NULL; distinguish this from having no row or an empty XML element.

**Question 7.** Why must the Writer returned from `setCharacterStream` be closed before execute?

**Answer:** Javadoc requires XML output streams to be completed/closed prior to statement execution; otherwise `SQLException` may be thrown.

**Question 8.** Does a change in XML serialization after saving to the DB always mean data corruption?

**Answer:** No. The DBMS may re-serialize namespace prefixes, attributes, encoding/whitespace while preserving equivalent XML content; compare according to the data contract.

**Question 9.** Does `updateSQLXML` update the DB immediately?

**Answer:** On an updatable ResultSet, it updates the row buffer; you need `updateRow` or `insertRow` as appropriate.

**Question 10.** Is enabling `FEATURE_SECURE_PROCESSING` alone enough to prevent XXE across all Java XML APIs?

**Answer:** No. You must reject DTDs/external entities, block external access, configure each parser/transformer, and limit resources per OWASP.

**Question 11.** Does Java 17 include JAXB out of the box like pre-Java 8?

**Answer:** No. If Jakarta XML Binding is needed, declare the appropriate dependencies; JAXP DOM/SAX/StAX/Transformer APIs remain in the JDK.

## 20. Pre-Production Checklist

- Confirm the database **has a native XML type/mapping** and the driver supports `Types.SQLXML`, `Connection.createSQLXML`, `setSQLXML`, `getSQLXML`.
- Do not assume SQL DDL `payload XML` works identically on every DBMS.
- Choose **one read/write path** per SQLXML instance; do not repeat getters or setters.
- Keep the XML object within the transaction; call `free()` at the right time and manage cleanup exceptions.
- With `setCharacterStream`/`setBinaryStream`, close the output stream before statement execute.
- With untrusted XML, **harden DOM/SAX/StAX** and fail closed if security configuration is unsupported.
- Do not overlook XXE, external DTD, SSRF, entity expansion, or schema/XSLT external-resource risks.
- Bound XML size, depth, parse/execute time, concurrency, and connection-pool occupancy.
- Bind SQL using `PreparedStatement`; do not concatenate XML text or user input into SQL.
- Handle SQL NULL differently from a non-existent row or an empty XML element.
- Test namespaces, Unicode text, XML escaping, DB schema constraints, and serialization differences.
- Measure driver buffering and DOM/stream memory; do not assume every SQLXML path is streaming.
- With `ResultSet.updateSQLXML`, properly use an updatable cursor and `updateRow`.
- Verify dependency/runtime modules: `java.sql` and `java.xml` are standard Java 17+ APIs; Jakarta XML Binding requires a separate dependency if used.

## 21. Official and Security References

- [Java SE 17 — SQLXML](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): all methods, single-read/write state machine, source/result, transaction validity, and `free()`.
- [Java SE 17 — Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): `createSQLXML()` and transaction lifecycle.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML()`, parameter binding, stream-close requirements.
- [Java SE 17 — ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML()`, `updateSQLXML()`, and updatable ResultSet.
- [Java SE 17 — Types](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Types.html): `Types.SQLXML`.
- [Java SE 17 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): configuring the DOM parser.
- [Java SE 17 — XMLInputFactory](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX streaming XML parsing.
- [Java SE 17 — XMLConstants](https://docs.oracle.com/en/java/javase/17/docs/api/java.xml/javax/xml/XMLConstants.html): security processing, external-access attributes.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): configuration against XXE/SSRF in DOM, SAX, StAX, and transformers.
- [Java SE 25 — SQLXML](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/java/sql/SQLXML.html): reference confirming the API remains supported in modern JDKs.
