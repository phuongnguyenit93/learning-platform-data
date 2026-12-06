# Reading and Writing SQLXML and Managing Related Resources in JDBC

In JDBC, the **`java.sql.SQLXML`** type represents an XML value stored in a database. When an application needs to store structured configuration, XML documents, or exchange data with XML-based systems, `SQLXML` lets you send and receive values through typed APIs such as `PreparedStatement.setSQLXML(...)` and `ResultSet.getSQLXML(...)`. Beyond reading and writing, developers must also manage the **lifecycle of the `SQLXML` object, its streams/readers/writers, statements, result sets, and connections**.

This lesson belongs to the **Advanced SQL Types** chapter of the **JDBC** module. We will use `DataSource` to obtain connections, `PreparedStatement` for safe parameter binding, `ResultSet` to read data, along with `Connection.createSQLXML()`, `SQLXML.setString()/getString()`, `setCharacterStream()/getCharacterStream()`, `setResult()/getSource()`, and `free()`. The goal is to handle XML data with proper typing and verifiable resource cleanup.

> **Key takeaway:** `SQLXML` is **a JDBC object that holds resources requiring release**, not an endlessly reusable `String`. When creating or retrieving a `SQLXML`, use it within the appropriate connection/result scope and call `free()` in a `finally` block once reading, writing, or binding succeeds.

## 1. What Problem Does `SQLXML` Solve?

Suppose the `integration_document` table stores the XML of an order:

```xml
<order id="1001">
  <customer>42</customer>
  <items>
    <item sku="BOOK-A" quantity="2"/>
  </items>
</order>
```

An application could store XML as `VARCHAR` or `CLOB`; however, when the database provides a **dedicated XML type**, `SQLXML` lets you work with that data type through the JDBC and driver contract.

Distinguish the components that commonly appear:

| Component | Role |
|---|---|
| SQL column type such as `XML` or the equivalent provided by the DBMS | Defines how the database stores, validates, and queries XML values. |
| `java.sql.SQLXML` | Java/JDBC object representing an XML value and providing APIs to access XML content. |
| `Connection.createSQLXML()` | Creates a new `SQLXML` object so the application can write content before passing it to SQL. |
| `PreparedStatement.setSQLXML(index, xml)` | Binds the `SQLXML` value to a `?` placeholder in a SQL statement. |
| `ResultSet.getSQLXML(index/label)` | Retrieves the `SQLXML` object from a result column. May return `null` if the SQL value is `NULL`. |
| `SQLXML.free()` | Requests release of resources held by the XML object. Does not replace `Connection.close()`. |
| `java.sql.Types.SQLXML` | SQL type code used in metadata or when binding a typed `NULL`, where supported by the driver. |

`SQLXML` was added in JDBC 4.0. Not every DBMS has a dedicated XML column type, and not every driver implements all `SQLXML`-related methods identically. SQL examples in this lesson assume a DBMS supporting an `XML` column type; adjust schemas and drivers to match your real environment.

### When Should You Consider SQLXML?

- The system must preserve an XML document intact as a business record or integration message.
- The database has an XML type and requires querying, validating, or indexing XML using DBMS capabilities.
- The JDBC driver supports binding and reading XML as `SQLXML`, avoiding manually concatenating XML into SQL strings.

If the data naturally has a clear tabular structure and requires frequent relational queries, relational columns may still be a better choice. Do not choose XML merely because the `SQLXML` class exists; the storage format should reflect data requirements and manageability.

## 2. Two Directions of Work: Creating to Write and Retrieving to Read

There are two common paths:

```mermaid
flowchart TD
  A["Application builds XML"] --> B["Connection.createSQLXML()"]
  B --> C["setString / setCharacterStream / setResult"]
  C --> D["PreparedStatement.setSQLXML()"]
  D --> E["executeUpdate()"]
  E --> F["SQLXML.free()"]
  G["PreparedStatement.executeQuery()"] --> H["ResultSet.getSQLXML()"]
  H --> I["getString / getCharacterStream / getSource"]
  I --> J["Close Reader / Stream and free()"]
```

**Write direction:**

1. Obtain a `Connection`.
2. Create a `SQLXML` object via `connection.createSQLXML()`.
3. Write data using a driver-supported method, such as `setString(xmlText)`.
4. Bind the object with `preparedStatement.setSQLXML(parameterIndex, sqlxml)`.
5. Execute the SQL statement, and call `commit()` if the application manages transactions manually.
6. Call `sqlxml.free()` when done and close the statement and connection.

**Read direction:**

1. Execute a `SELECT` query using `PreparedStatement`.
2. Advance the `ResultSet` cursor to a row using `rs.next()`.
3. Retrieve `SQLXML` via `rs.getSQLXML("payload")` or `getSQLXML(columnIndex)`.
4. If the value is not `null`, read the content using an appropriate method.
5. Close any stream (if opened), call `sqlxml.free()`, then close `ResultSet`, `PreparedStatement`, and `Connection`.

**Do not reuse a `SQLXML` after `free()`.** Depending on how the driver manages lifecycles, the object may also depend on the connection or `ResultSet` that created it; therefore, avoid returning a `SQLXML` object out of a DAO method after JDBC resources have been closed.

## 3. Preparing the Example Table

Example SQL:

```sql
CREATE TABLE integration_document (
    document_id BIGINT PRIMARY KEY,
    payload XML
);
```

The syntax above illustrates the concept of an `XML` SQL type. **There is no single XML DDL that runs identically across all databases**:

| DBMS | What to Verify |
|---|---|
| PostgreSQL | Has an `xml` type; check how the PostgreSQL JDBC driver supports `SQLXML`, XML validation, and parameter casting when binding. |
| SQL Server | Has an `xml` type; working with `SQLXML` depends on the Microsoft JDBC Driver and environment configuration. |
| Oracle Database | Has `XMLTYPE` and its own APIs; verify how XML is bound and read with the corresponding Oracle driver. |
| MySQL | Lacks an equivalent dedicated XML column type; XML can be stored as text, but do not assume `getSQLXML/setSQLXML` behaves like databases with an XML type. |
| Other DBMSs | Type names, XML variants, size limits, and driver support may differ; check the product documentation. |

**Do not mix DDL into data-writing transactions in practice exercises** before understanding DBMS behavior. Some DBMSs implicitly commit when running `CREATE TABLE`; create the table first, then run `INSERT`/`SELECT` operations.

To try the examples, assume:

- `DataSource dataSource` is configured with a compatible driver.
- The `integration_document` table exists and the `payload` column accepts XML.
- The database account has the required `INSERT`, `SELECT`, and `UPDATE` privileges.
- Input XML data is well-formed according to the database's rules.

## 4. Writing Small XML with `setString()`

For small XML documents, `SQLXML.setString(...)` is the most straightforward way to write content. Use `PreparedStatement` to avoid concatenating XML content directly into SQL statements:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;

public final class XmlWriter {
    private XmlWriter() {
    }

    public static void insert(
            DataSource dataSource,
            long documentId,
            String xmlText
    ) throws SQLException {
        String sql =
                "INSERT INTO integration_document (document_id, payload) "
                + "VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            SQLXML sqlxml = connection.createSQLXML();
            try {
                sqlxml.setString(xmlText);

                ps.setLong(1, documentId);
                ps.setSQLXML(2, sqlxml);
                ps.executeUpdate();

            } finally {
                sqlxml.free();
            }
        }
    }
}
```

Example invocation:

```java
String xml = "<order id=\"1001\">"
        + "<customer>42</customer>"
        + "<items><item sku=\"BOOK-A\" quantity=\"2\"/></items>"
        + "</order>";

XmlWriter.insert(dataSource, 1001L, xml);
```

**Why must the order be followed strictly?**

1. `connection.createSQLXML()` creates a new XML object compatible with the driver/connection.
2. `sqlxml.setString(xmlText)` populates the object **before binding**.
3. `ps.setSQLXML(2, sqlxml)` binds the XML data to the second parameter without turning XML content into part of the SQL structure.
4. `ps.executeUpdate()` tells the database to execute the `INSERT`.
5. `sqlxml.free()` is called in `finally` regardless of whether execution succeeds or throws a `SQLException`.
6. `try-with-resources` closes `PreparedStatement` and `Connection`.

`SQLXML` is not a standard `AutoCloseable` like `Connection`, `Statement`, or `ResultSet`; thus, you **cannot** replace `free()` with `try (SQLXML xml = ...)`. Use `finally` to release it explicitly.

The example above uses auto-commit as configured on the connection. If the XML write must succeed atomically with other `INSERT/UPDATE` statements, call `connection.setAutoCommit(false)` and issue a single `commit()` after all steps succeed, or `rollback()` on error.

### One SQLXML Object Represents Only One Value

Once you have populated a `SQLXML` with a write method and bound/executed it, do not reuse that object to write a second XML document. When inserting multiple records, create a new `SQLXML` for each value and free it once that record's operation finishes. Some drivers even enforce a write-once or read-once constraint per instance; the safe approach is **one clear lifecycle per value**.

## 5. Reading XML from a ResultSet with `getSQLXML()`

`ResultSet.getSQLXML(...)` returns a `SQLXML` object for the selected column. If the SQL value is `NULL`, the method returns `null`; you do not need to call `rs.wasNull()` solely to distinguish that case.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;

public final class XmlReader {
    private XmlReader() {
    }

    public static String findById(DataSource dataSource, long documentId)
            throws SQLException {

        String sql = "SELECT payload FROM integration_document "
                + "WHERE document_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, documentId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    // No matching row exists.
                    return null;
                }

                SQLXML sqlxml = rs.getSQLXML("payload");
                if (sqlxml == null) {
                    // Row exists, but the column value is SQL NULL.
                    return null;
                }

                try {
                    return sqlxml.getString();
                } finally {
                    sqlxml.free();
                }
            }
        }
    }
}
```

In this example, `null` is returned for both "row not found" and "`payload` column is SQL `NULL`". That is a simple choice for demonstrating the API; if business logic needs to distinguish those two states, the DAO should return a suitable result type such as an `Optional` for row presence with a nullable field for the XML.

`rs.getSQLXML("payload")` uses the **column label in the SQL result**, not the table name. If the query uses `SELECT payload AS document_xml`, call `rs.getSQLXML("document_xml")`. You may also call `rs.getSQLXML(1)` because JDBC column indices are **1-based**.

**Note:** Do not retrieve a `SQLXML` inside `try (ResultSet ...)` and return it directly to the service layer after `ResultSet` and `Connection` have closed. When the data is small, return a `String` or a parsed domain object; when the data is large, process the stream while the JDBC resources remain open.

## 6. When XML Is Large: Use Character Streams

`getString()` allocates a Java string containing the entire XML content and can consume significant memory for very large documents. `SQLXML` provides:

- `setCharacterStream()`: returns a `Writer` to write XML data into the SQLXML object.
- `getCharacterStream()`: returns a `Reader` to read XML content from the SQLXML object.
- `setBinaryStream()` / `getBinaryStream()`: work with byte streams; require handling encoding properly.

**Prefer character streams** when the task only needs text XML and you want to avoid charset confusion. However, not every driver streams directly to/from the server; a driver may still buffer the entire document. Measure with your real driver before claiming memory advantages.

### Writing XML via `Writer`

```java
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;

// Method receives an open Reader; the caller is responsible for closing the source Reader.
public static void insertFromReader(
        DataSource dataSource,
        long documentId,
        Reader source
) throws SQLException, IOException {

    String sql = "INSERT INTO integration_document "
            + "(document_id, payload) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(sql)) {

        SQLXML sqlxml = connection.createSQLXML();
        try {
            // Finish writing and close Writer before executeUpdate().
            try (Writer target = sqlxml.setCharacterStream()) {
                char[] buffer = new char[8192];
                int length;
                while ((length = source.read(buffer)) != -1) {
                    target.write(buffer, 0, length);
                }
            }

            ps.setLong(1, documentId);
            ps.setSQLXML(2, sqlxml);
            ps.executeUpdate();

        } finally {
            sqlxml.free();
        }
    }
}
```

Note that this example places the method inside an appropriate class with the imports shown above. The `source` stream is **supplied by the caller**, so the method does not close it; `target` is the `Writer` obtained from `SQLXML`, which must be closed once writing finishes.

Drivers may use different mechanisms to write XML. If `setCharacterStream()` is unsupported, the driver may throw `SQLFeatureNotSupportedException` or `SQLException`. Fall back to `setString()` when documents are small enough, or use a verified DBMS-specific XML approach.

### Reading XML and Processing Immediately, Never Returning a Disconnected Reader

```java
import java.io.IOException;
import java.io.Reader;
import java.sql.ResultSet;
import java.sql.SQLXML;

// rs already points to a valid row and remains open.
SQLXML sqlxml = rs.getSQLXML("payload");
if (sqlxml != null) {
    try {
        try (Reader reader = sqlxml.getCharacterStream()) {
            char[] buffer = new char[8192];
            int n;
            while ((n = reader.read(buffer)) != -1) {
                // Process immediately within the ResultSet and Connection lifecycle.
                // Example: feed buffer[0..n) into a streaming XML parser.
            }
        }
    } finally {
        sqlxml.free();
    }
}
```

This is an **illustrative snippet** and can throw `SQLException` or `IOException`; the enclosing method must handle or declare the appropriate exceptions.

The key point is not the exact buffer size but the **release order**: read the stream while `ResultSet`/`Connection` are valid, close the `Reader`, call `SQLXML.free()`, and only then close the outer JDBC resources.

### Binary Reading/Writing and Encoding Declarations

`XML` can contain a declaration such as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message><text>Xin chào</text></message>
```

If using `setBinaryStream()`, the **bytes** must be encoded consistently with the XML declaration. Do not send UTF-8 bytes when the document declares a different encoding. With `setString()` or `setCharacterStream()`, the application works with Java characters; the driver/DBMS handles the corresponding conversion, though the XML content must still be valid.

When streaming large data, keep in mind:

1. The source document may contain an encoding declaration that must match the actual byte data.
2. `SQLXML.getBinaryStream()` may return bytes in a driver-defined encoding; do not blindly run `new String(bytes)` using the platform default charset.
3. If the XML parser must process raw bytes directly, use an encoding-aware XML parser configured securely.
4. Check whether the driver truly streams or buffers the document before sending.

## 7. Transforming XML with `Source` and `Result`

JDBC integrates with Java XML APIs through two methods:

- `SQLXML.getSource(Class<T extends Source>)`: retrieves XML data as a `Source` for reading.
- `SQLXML.setResult(Class<T extends Result>)`: obtains a `Result` for writing XML content.

In `javax.xml.transform`, common types include:

| Type | Used For | Notes |
|---|---|---|
| `DOMSource` / `DOMResult` | Reading/writing a DOM tree. | May hold the entire document in memory. |
| `SAXSource` / `SAXResult` | Event-based SAX processing. | Requires an appropriate parser/handler. |
| `StreamSource` / `StreamResult` | Reading/writing character or byte streams. | Suitable when linear processing is desired. |
| `StAXSource` / `StAXResult` | Working with Java's XML streaming API. | Depends on driver support and how readers/writers are provided. |

A driver may support only a subset of `Source/Result` types. If a requested type is unsupported, you may receive `SQLFeatureNotSupportedException` or a related JDBC/XML exception. Avoid assuming every transformation works identically across all databases.

### Example: Obtaining `DOMSource` to Inspect Small XML

The snippet below demonstrates obtaining a `Source` after retrieving `SQLXML` from a `ResultSet`:

```java
import javax.xml.transform.Source;
import javax.xml.transform.dom.DOMSource;
import org.w3c.dom.Document;

SQLXML sqlxml = rs.getSQLXML("payload");
if (sqlxml != null) {
    try {
        Source source = sqlxml.getSource(DOMSource.class);
        DOMSource dom = (DOMSource) source;

        org.w3c.dom.Node node = dom.getNode();
        if (node instanceof Document) {
            Document document = (Document) node;
            String rootTag = document.getDocumentElement().getTagName();
            System.out.println("Root tag: " + rootTag);
        }
    } finally {
        sqlxml.free();
    }
}
```

This snippet assumes `rs` points to a valid row, the driver supports `DOMSource`, and the data is small enough for DOM. `DOMSource.getNode()` returns a `Node`; do not assume every driver guarantees it is a `Document`.

**Important security warning:** Requesting `getSource(DOMSource.class)` may cause the driver to parse the XML itself. For untrusted XML, the application often **does not control all internal parser settings inside the driver**. Check the driver documentation on disabling external entities/DTDs; if safety cannot be guaranteed, read the data as a stream/`String` and parse it using a parser **securely configured by the application**.

### Writing XML from a `Result`

`setResult(...)` fits when the application already builds XML using DOM/SAX/StAX or a `Transformer`. Conceptual pattern:

```java
import javax.xml.transform.Transformer;
import javax.xml.transform.TransformerFactory;
import javax.xml.transform.dom.DOMSource;
import javax.xml.transform.stream.StreamResult;

// connection is open; document is an application-created DOM Document.
// Code resides within SQLException and TransformerException handling.
SQLXML sqlxml = connection.createSQLXML();
try {
    StreamResult target = sqlxml.setResult(StreamResult.class);
    Transformer transformer = TransformerFactory
            .newInstance()
            .newTransformer();
    transformer.transform(new DOMSource(document), target);

    ps.setSQLXML(1, sqlxml);
    ps.executeUpdate();
} finally {
    sqlxml.free();
}
```

This is a **code fragment** illustrating `setResult()`, omitting full variable declarations, DOM construction, and `TransformerFactory` security configuration. `document` must be a valid DOM; `ps` is a `PreparedStatement` with a placeholder matching the XML type. If the driver does not support `StreamResult`, choose a supported write method.

For XML data originating from external sources, both parsers and transformers must be configured securely. Do not treat `DOMSource` or `Transformer` as automatically safe against entities, DTDs, or external resources.

## 8. Distinguishing `free()`, `close()`, and `commit()`

These operations have distinct responsibilities:

| Operation | Effect | What It Does Not Do |
|---|---|---|
| `SQLXML.free()` | Releases resources held by the `SQLXML` object. | Does not commit or roll back data. |
| `Reader.close()` / `Writer.close()` | Closes the corresponding character stream resource. | Does not replace `SQLXML.free()` or `Connection.close()`. |
| `ResultSet.close()` / `Statement.close()` | Closes the cursor and SQL execution resources. | Does not imply all `SQLXML` values were timely released by the application. |
| `Connection.close()` | Closes or returns the connection to the pool; uncommitted transaction behavior depends on the driver/pool. | Not a reliable explicit rollback mechanism. |
| `Connection.commit()` | Commits the uncommitted transaction on the connection. | Does not automatically close Reader, SQLXML, ResultSet, or Statement. |
| `Connection.rollback()` | Requests reverting uncommitted changes in the current transaction. | Does not reclaim all Java-side XML resources in place of `free()`. |

**Close resources in a sensible order:**

```text
When WRITING:
Connection open
  ├─ Statement open
  │    └─ Created SQLXML
  │         ├─ Finish writing XML; close Writer if used
  │         ├─ setSQLXML(...); executeUpdate()
  │         └─ SQLXML.free()
  └─ Commit/rollback per transaction; close Statement and Connection

When READING:
Connection open
  └─ Statement open
       └─ ResultSet open
            └─ SQLXML from getSQLXML()
                 ├─ Read XML; close Reader/InputStream if used
                 └─ SQLXML.free()
            └─ Close ResultSet
       └─ Close Statement
  └─ Close Connection
```

In real code, you can close `Statement` via try-with-resources after finishing with `SQLXML`. Do not call `sqlxml.free()` **before** the driver has consumed the value to write and the associated statement has completed. Do not store a `Reader` or `SQLXML` in a static field for other threads to use after JDBC resources have closed.

### Avoid Masking the Original Exception During Resource Cleanup

`try { ... } finally { xml.free(); }` ensures cleanup is attempted even if reading or writing fails. If `free()` also throws `SQLException`, the cleanup exception could replace the primary exception. For systems that must preserve the original cause, attach cleanup failures to *suppressed exceptions*:

```java
// Illustrating when the primary operation throws SQLException:
SQLException primary = null;
try {
    // JDBC operation that may throw SQLException.
    ps.setSQLXML(2, sqlxml);
    ps.executeUpdate();
} catch (SQLException e) {
    primary = e;
    throw e;
} finally {
    try {
        sqlxml.free();
    } catch (SQLException freeError) {
        if (primary != null) {
            primary.addSuppressed(freeError);
        } else {
            throw freeError;
        }
    }
}
```

This snippet focuses on `SQLException`; if the primary code can also throw `RuntimeException`, the cleanup logic needs a corresponding policy. For `AutoCloseable` resources, `try-with-resources` automatically records close errors as suppressed; `SQLXML` requires calling `free()` via its own API.

## 9. SQLXML and Transactions: Two Independent Responsibilities

A JDBC transaction is controlled on the `Connection`. Using `SQLXML` **does not** alter the atomicity rules of data writes.

Example of writing XML and a required audit record atomically:

```sql
CREATE TABLE document_audit (
    audit_id BIGINT PRIMARY KEY,
    document_id BIGINT NOT NULL,
    action VARCHAR(40) NOT NULL
);
```

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.SQLXML;
import javax.sql.DataSource;

public static void insertWithAudit(
        DataSource dataSource,
        long documentId,
        long auditId,
        String xmlText
) throws SQLException {

    String insertDocument = "INSERT INTO integration_document "
            + "(document_id, payload) VALUES (?, ?)";
    String insertAudit = "INSERT INTO document_audit "
            + "(audit_id, document_id, action) VALUES (?, ?, ?)";

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement docPs =
                         connection.prepareStatement(insertDocument);
                 PreparedStatement auditPs =
                         connection.prepareStatement(insertAudit)) {

                SQLXML sqlxml = connection.createSQLXML();
                try {
                    sqlxml.setString(xmlText);
                    docPs.setLong(1, documentId);
                    docPs.setSQLXML(2, sqlxml);
                    if (docPs.executeUpdate() != 1) {
                        throw new SQLException("Failed to insert document");
                    }
                } finally {
                    sqlxml.free();
                }

                auditPs.setLong(1, auditId);
                auditPs.setLong(2, documentId);
                auditPs.setString(3, "CREATED");
                if (auditPs.executeUpdate() != 1) {
                    throw new SQLException("Failed to insert audit");
                }
            }

            // Shared commit point for both INSERTs.
            connection.commit();

        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
```

Key points:

- Both `PreparedStatement`s are created from the **same `Connection`**.
- `setAutoCommit(false)` is called before writing; `commit()` runs only after both `INSERT`s succeed.
- `sqlxml.free()` releases the XML resource immediately after the document write statement completes; it **does not commit**.
- If the audit insert fails, `rollback()` requests undoing the uncommitted document change on transaction-supporting databases.
- If `commit()` itself fails due to a connection error, the application may not know whether the DBMS committed. Use idempotency or reconciliation for operations that might be retried.

If the database does not support the `XML` type or the driver does not support `setSQLXML()`, the application must adapt its storage approach before using this code. Also, if the XML column has schema or size constraints, `INSERT` can fail if the XML fails those rules.

## 10. Untrusted XML: Validity and Security

Storing XML from users or external services requires distinguishing three issues:

1. **Well-formed XML:** the data has valid XML syntax, properly closed tags, and a valid root element. A DBMS with an `XML` type usually performs basic well-formedness checks on write.
2. **Schema validation:** does the document conform to an XSD/DTD or business rules? Not every XML column automatically checks an XSD; many DBMSs only enforce well-formed XML.
3. **Parsing safety:** XML may contain `DOCTYPE`, external entities, or structures causing excessive resource consumption. An insecurely configured parser can lead to XXE or excessive *entity expansion*.

`SQLXML` **is not an XML security filter by itself**. Using `PreparedStatement` protects the SQL statement structure when binding data, but does not prevent malicious XML content from affecting parsers during reading, transforming, or validation.

### Pattern for Parsing XML with an Application-Controlled Parser

If you need to parse received XML into a DOM, read the stream and configure `DocumentBuilderFactory` to reject DTDs and external references. Example using a parser that supports these configuration features:

```java
import java.io.Reader;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;
import org.w3c.dom.Document;

public static Document parseTrustedStructure(Reader xmlReader)
        throws Exception {

    DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();

    factory.setNamespaceAware(true);
    factory.setXIncludeAware(false);
    factory.setExpandEntityReferences(false);
    factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);

    // Completely disallow DOCTYPE to prevent loading external entities/DTDs.
    factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true);
    factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false);
    factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false);

    // Prevent the parser from using external URLs/files as DTD/schema sources.
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    return factory.newDocumentBuilder()
            .parse(new InputSource(xmlReader));
}
```

The method name `parseTrustedStructure` emphasizes that the application controls the parser, **not** that the input XML is inherently trusted. Different parsers may reject certain features; **fail closed** (raise an error rather than ignoring protective settings). The template uses `throws Exception` to illustrate all configuration/parsing error types; production code should catch and translate exceptions deliberately.

To use with `SQLXML`, open the `Reader` while `ResultSet` and `Connection` remain valid, invoke the parser, close the reader, and then call `free()`. For very large XML documents, DOM can consume substantial memory; consider a streaming parser (SAX or StAX) configured against external entity access.

### Size Limits and Content Handling

Beyond XXE, enforce document size limits, nesting depth limits, and processing budgets appropriate for the application. Never construct SQL by concatenating XML content directly into an `INSERT`. If running XPath/XQuery queries with dynamic user input, check how the DBMS parameterizes them to avoid XML-expression injection.

Do not log full XML documents containing personal data or secrets on error; logging record ID, payload size, cause, and driver details is sufficient for diagnosis.

## 11. Support Matrix and Common Pitfalls

| Scenario | Why It Is a Problem | How to Handle |
|---|---|---|
| `connection.createSQLXML()` is unsupported | Driver/DBMS does not implement SQLXML or create support. | Check driver version and column type; consider vendor APIs or storing text under a suitable schema. |
| Calling `getSQLXML()` on a plain text column | Driver may not convert `VARCHAR/CLOB` to `SQLXML`. | Read with a getter matching the column type; do not guess conversions. |
| Calling `setString()` twice on the same `SQLXML` | A SQLXML instance is not an infinitely rewritable XML buffer. | Create a new SQLXML per value, write once, use it, then `free()`. |
| Calling `free()` right after `setSQLXML()` before `executeUpdate()` | The driver may not have consumed the value yet; freeing early breaks binding. | Keep SQLXML alive until the associated statement finishes executing. |
| Returning `SQLXML` or `Reader` from a DAO after closing the connection | Underlying resources or cursor may no longer be valid. | Convert to String/domain object or process the stream within the JDBC lifecycle. |
| Forgetting to close `Reader/Writer` | Resource leak, written data may not be completely flushed. | Use try-with-resources for streams and `free()` for SQLXML. |
| Skipping `SQLXML.free()` because `Connection` is closed | Bypasses the interface's explicit release contract. | Always use `finally` after obtaining or creating SQLXML. |
| Treating `free()` as rollback | Java/JDBC resources and DB transactions are separate concerns. | Use `Connection.commit()/rollback()` per business logic. |
| Using `getString()` for very large XML | Can consume large amounts of Java heap memory. | Evaluate `getCharacterStream()`/`getSource()` and measure real streaming behavior. |
| Using `getSource(DOMSource.class)` on untrusted XML without checking the driver | Risk of XXE or overload from uncontrolled parsing. | Use a securely configured parser, input limits, or a driver-verified safe XML API. |
| Using a binary stream with an encoding mismatching the XML declaration | Parser may misread characters or reject the document. | Align charset, XML declaration, and decoding logic. |
| Assuming an XML column automatically validates XSD | Many systems only enforce well-formed XML or require explicit schema setup. | Verify DBMS validation policy and add business validation. |
| Leaving `autoCommit=true` during multi-step XML + audit writes | The first statement may commit before the second fails. | Disable auto-commit and manage one transaction on the same Connection. |

### Exception Categories

- `SQLException` typically originates from the JDBC driver, connection issues, binding failures, or the DBMS rejecting the XML document.
- `SQLFeatureNotSupportedException` is a `SQLException` subtype thrown when a driver does not support an API/feature; some drivers may report lack of support differently.
- `IOException` can occur when reading/writing `Reader`/`Writer`.
- Parsers/transformers may throw `SAXException`, `ParserConfigurationException`, or `TransformerException`.
- Business failures such as XML violating application rules may require dedicated exceptions in the service layer.

Do not mask the primary exception with a resource-cleanup failure. In manual transactions, if an operation fails before commit, attempt `rollback()` and attach any rollback error as a suppressed exception for diagnostics.

## 12. Hands-On Verification with JDBC

Practice on a DBMS and driver that support `SQLXML`, using an isolated test database.

**Exercise 1 — Write and read small XML.** Create the `integration_document` table with a column type supported by your DBMS. Call `XmlWriter.insert(...)` to insert an XML document, then call `XmlReader.findById(...)` to read it back and inspect its elements and attributes. Compare by **meaningful XML content** rather than byte-for-byte string equality, as the DBMS may alter whitespace or normalize XML.

**Exercise 2 — SQL NULL.** Insert a row with `payload IS NULL` by binding:

```java
import java.sql.Types;

// ps is a PreparedStatement targeting the XML payload column.
ps.setNull(2, Types.SQLXML);
```

Verify `rs.getSQLXML("payload") == null`. If the driver does not support this binding, check its documented equivalent; do not confuse `null` with an empty XML string or the literal XML `"<null/>"`.

**Exercise 3 — Resource release.** Create a `SQLXML`, write a string, bind and execute; call `free()` in `finally`. In a test environment, intentionally call `getString()` after `free()` and record the resulting error/unavailability; never build an application that relies on post-`free()` behavior.

**Exercise 4 — Streaming.** Use `setCharacterStream()` with a controlled large document, then read via `getCharacterStream()`. Measure heap usage and processing time; verify whether there is any difference compared to `getString()`. Base conclusions strictly on your actual driver and DBMS.

**Exercise 5 — Unsupported features.** Test `sqlxml.getSource(DOMSource.class)`, `sqlxml.setResult(StreamResult.class)`, and `getBinaryStream()` in isolated scenarios. Record which methods are supported and which exception types occur when unsupported.

**Exercise 6 — Transaction rollback.** Write an XML document and an audit row in the same transaction, intentionally triggering a duplicate-key error in the audit table. If the table/engine supports transactions and rollback succeeds, verify that the new XML record does not exist after the error.

**Exercise 7 — Unsafe XML.** Use a test document containing a `DOCTYPE` and a harmless external entity in an isolated environment. Confirm that your application-configured parser rejects the document without fetching external files or URLs. Never run external resource-loading tests on production data.

### Self-Check Questions

1. **Why does `SQLXML` need `free()` even when `Connection.close()` is called?** — Because `SQLXML` has its own resource-release contract; closing the connection does not replace timely `SQLXML` cleanup.
2. **When should you use `getString()` vs. trying `getCharacterStream()`?** — `getString()` is simple for small XML; streams suit sequential processing of large documents, though actual memory savings depend on the driver.
3. **Does `PreparedStatement.setSQLXML(...)` commit a transaction?** — No. It only binds a parameter value; transactions are controlled by `Connection` via auto-commit/commit/rollback.
4. **Can you call `free()` before `ps.executeUpdate()`?** — You should not, because the driver may still need the content when executing the statement.
5. **What does `rs.getSQLXML(...)` returning `null` mean?** — The column's SQL value is `NULL`; this differs from a query returning no rows, which must be checked via `rs.next()`.
6. **Why shouldn't untrusted XML be parsed via `DOMSource` without checking the driver?** — The driver may configure its own parser, leaving the application without control over DTD/XXE settings and resource usage.
7. **If a DBMS lacks a dedicated XML type, is using `SQLXML` mandatory?** — No. You can store text/LOB under an appropriate schema, use getters/setters for that type, and validate XML at the application layer.

## 13. DAO/Repository Checklist

- Does the SQL column actually have an XML type supported by the driver, or has the application explicitly chosen another storage approach?
- Is `SQLXML` created via `Connection.createSQLXML()` or obtained via `ResultSet.getSQLXML()`, and always released with `free()` after use?
- Is `SQLXML` kept alive until after `executeUpdate()` when writing, and never returned outside once `ResultSet/Connection` are closed when reading?
- For streams, are `Reader/Writer/InputStream/OutputStream` closed before `free()`, and is XML encoding explicitly managed?
- Is SQL data bound via `PreparedStatement`, and is XML checked for trustworthiness, size, syntax, and parser security?
- If parsing to DOM or using `Source/Result`, does the driver support the requested subtype and are parsers/transformers securely configured?
- When XML and related records must succeed together, do they share one `Connection` and an explicit transaction?
- Are `SQLException`, stream errors, XML errors, and rollback errors preserved with enough diagnostic info without masking the root exception?
- Have write-read round-trips, SQL `NULL`, large documents, and rollback been tested against the target DBMS/driver?

**Remember:** Use `Connection.createSQLXML()` to create an XML value for writing, `PreparedStatement.setSQLXML()` to pass it into SQL, `ResultSet.getSQLXML()` to retrieve results, and `getString()/setString()`, streams, or `Source/Result` to process content. **Close streams, call `SQLXML.free()`, and manage transactions separately via commit/rollback.** Clearly separating XML content, JDBC resources, and transaction boundaries keeps Java handling of advanced SQL types safe, verifiable, and maintainable.
