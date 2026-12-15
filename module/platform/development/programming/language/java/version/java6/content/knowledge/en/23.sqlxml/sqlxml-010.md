# Testing Invalid XML, Nulls, and Incomplete Writes with JDBC SQLXML

`java.sql.SQLXML` represents an SQL XML-typed value via JDBC. An application can create an object with `Connection.createSQLXML()`, write content through `setString()`, `setCharacterStream()`, `setBinaryStream()`, or `setResult()`, bind it via `PreparedStatement.setSQLXML()`, and retrieve it via `ResultSet.getSQLXML()`. This API dates back to JDBC 4.0/Java 6 and **still applies in Java 17+ and current JDKs**.

However, a newly created `SQLXML` object **does not mean it already holds a complete XML document**. Three error-prone scenarios require dedicated testing:

1. **Invalid XML:** e.g., `<root><item></root>`, multiple root elements, empty string, illegal XML characters, or XML containing disallowed structures. Errors may surface during `setString()`/`setResult()`, during `PreparedStatement.setSQLXML()`, or when `execute()`/`executeUpdate()` hands the value to the DBMS.
2. **SQL NULL:** represents **no XML value** in the column—**different** from an empty XML string `""`, an uninitialized `SQLXML` object, and the Java string `"null"`. Typically bound via `setNull(index, Types.SQLXML)`; read back via `getSQLXML(...) == null` and `ResultSet.wasNull()` immediately after the getter.
3. **Incomplete writes:** an `SQLXML` just created via `createSQLXML()` without XML assigned yet, an unclosed `Writer`/`OutputStream` opened via `setCharacterStream()`/`setBinaryStream()`, or an unfinished `Result`. Per the JDBC contract, **write streams must be completed and closed before passing the value for SQL execution**. Never attempt to bind/run INSERT while a document is half-written.

**Correctness does not depend on a fixed exception message:** SQLXML support can vary across DBMSs/drivers. One driver may check syntax immediately, while another defers until execute or database validation. Therefore tests must observe **error stage, SQLState, vendor error code, final stored data**, and **roll back** so erroneous documents are never persisted.

This lesson stays focused on **SQLXML**, covering object states, XML errors, SQL NULL, unclosed streams, security/XXE, standalone Java 17+ tests, and integration tests against a real DBMS. Only currently supported JDBC/JAXP knowledge is used, avoiding outdated assumptions.

## 1. Lesson Objectives

By the end of this lesson, you will:

- Distinguish `SQLXML` that is **uninitialized**, **written**, **actively streaming**, **readable**, and **freed**.
- Recognize *not well-formed* XML (syntactically invalid) versus *well-formed but invalid against an XSD/DTD* (non-compliant with a specific schema).
- Test input categories: valid XML, missing/mismatched tags, multiple roots, empty string, illegal characters, DOCTYPE, Java null, and SQL NULL.
- Write tests to catch the risk of **leaving `Writer`/`OutputStream` unclosed** before `setSQLXML` or `executeUpdate`.
- Bind/read SQL NULL properly via `Types.SQLXML`, `ResultSet.getSQLXML`, and `wasNull`.
- Understand that `SQLException` may arise at **multiple moments**, not only when calling `execute()`.
- Manage `SQLXML.free()` properly in Java 17+ code, and recognize the new API change from **Java 26**.
- Configure JAXP parsers against XXE/DOCTYPE when handling XML from untrusted sources.
- Build integration tests targeting a **specific DBMS/driver/schema**, without treating JDK-only tests as DBMS PASS evidence.
- Reduce resource leaks via `try-with-resources` for `Connection`, `Statement`, `ResultSet`, and streams; call `free()` on `SQLXML` when done.

## 2. The SQLXML Object and Write/Read Methods

| API | Role | What to verify |
| --- | --- | --- |
| `Connection.createSQLXML()` | Creates an object to **write** an XML value. | Initially empty/uninitialized; not yet SQL NULL. |
| `SQLXML.setString(String)` | Writes an XML representation from a String. | Data must be valid XML; do not pass null hoping to bind SQL NULL. |
| `SQLXML.setCharacterStream()` | Obtains a `Writer` for character-based XML content. | Close Writer **before** bind/execute; Reader/Writer differ from bytes. |
| `SQLXML.setBinaryStream()` | Obtains an `OutputStream` for XML data per XML encoding rules. | Byte encoding, BOM/declaration, and closing stream before execute. |
| `SQLXML.setResult(Class)` | Obtains a `Result` to write via DOM, SAX, StAX, or Stream. | Complete parser/result; close stream/writer if applicable. |
| `PreparedStatement.setSQLXML(int, SQLXML)` | Binds an SQLXML object to a parameter. | Driver may detect incomplete state right at bind. |
| `PreparedStatement.setNull(int, Types.SQLXML)` | Binds **SQL NULL** with XML type. | Column must be nullable; driver may not support SQLXML. |
| `ResultSet.getSQLXML(int/String)` | Retrieves XML value from a row. | Returns `null` for SQL NULL; check `wasNull`. |
| `SQLXML.getString()` / `getCharacterStream()` | Reads an XML value. | Readable state/lifetime; pick only **one read path** per object. |
| `SQLXML.getSource(Class)` | Reads as a `Source` (DOM/SAX/StAX/Stream). | Parse/XSLT security, driver support, resource scope. |
| `SQLXML.free()` | Releases SQLXML resources. | Object must not be used further after free. |

SQLXML can be a **logical pointer** to DB data, not necessarily holding the entire XML text in Java memory when `getSQLXML` is called. Java docs state the object is valid within the transaction in which it was created until freed; drivers may impose additional appropriate constraints. Never retain an `SQLXML` reference across commits, connection closes, or requests without a driver contract.

### 2.1. Basic proper INSERT flow

```java
// Integration snippet; connection is a real JDBC Connection.
// In Java 17+, SQLXML is not AutoCloseable yet; use free().
SQLXML xml = connection.createSQLXML();
try {
    xml.setString("<root><name>Hà Nội</name></root>");
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO xml_values (id, payload) VALUES (?, ?)")) {
        ps.setLong(1, 1L);
        ps.setSQLXML(2, xml);
        ps.executeUpdate();
    }
} finally {
    xml.free();
}
```

This is **not a standalone program**: it requires table `xml_values` with an XML column supported by the DBMS/driver. The example string is a valid XML document; the object is kept alive until after `executeUpdate()` before being freed.

### 2.2. Basic read flow

```java
// Snippet inside an open ResultSet positioned on a valid row.
SQLXML value = rs.getSQLXML("payload");
if (value == null) {
    boolean isNull = rs.wasNull(); // Call immediately after getter.
    // SQL NULL value; do not call value.getString().
} else {
    try {
        String xmlText = value.getString(); // Pick one read pass.
        // Use a secure parser if inspecting/structuring XML is needed.
    } finally {
        value.free();
    }
}
```

For large XML content, `getString()` materializes a String and can consume substantial memory. `getCharacterStream()`/`getSource()` may fit better, yet **do not guarantee the driver stream won't buffer the whole payload**. Read within the scope where ResultSet/Connection/transaction remain valid.

## 3. SQLXML States: Writable and Readable Are Not Forever

Java SE describes two conceptual state pairs: **writable/not writable** and **readable/not readable**.

- An SQLXML created via `Connection.createSQLXML()` can have an XML value written by **one of the write methods**.
- After calling `setString()`, `setCharacterStream()`, `setBinaryStream()`, or `setResult()`, the object becomes **not writable**. Never call another write method on the same instance.
- After calling `getString()`, `getCharacterStream()`, `getBinaryStream()`, or `getSource()`, the object becomes **not readable**. An implementation may also forbid the write direction.
- Once `free()`/`close()` is called, the object is neither readable nor writable. Further calls to other methods result in `SQLException` per contract.
- Never write "read once then read again" as a test expected to pass; **the contract permits only one read**. If data is needed in multiple places, read into an application-managed representation with proper memory bounds.

### 3.1. Simple state diagram

```text
connection.createSQLXML()
        |
        v
   writable object
        |
        +-- setString(...) -------------------+
        |                                     |
        +-- setCharacterStream() -> Writer    |
        |                          write...   |
        |                          close()    |
        |                                     |
        +-- setBinaryStream() -> OutputStream |
        |                          write...   |
        |                          close()    |
        |                                     |
        +-- setResult(...) -> Result completed+
                                              |
                                              v
                             SQLXML value ready for binding
                                              |
                                              v
                             PreparedStatement.setSQLXML(...)
                                              |
                                              v
                                      executeUpdate()
                                              |
                                              v
                                         SQLXML.free()

ResultSet.getSQLXML() -> readable SQLXML -> one getter -> SQLXML.free()
```

This is a **mental model**. Exact state transitions and validation timing are determined by the driver within the API contract. In particular, an SQLXML with a **closed Writer** may still contain *non-well-formed* XML; closing the stream only completes the write operation, **it does not supply missing XML tags**.

### 3.2. API change to know: Java 26

**Java 26 added `SQLXML extends AutoCloseable` and `SQLXML.close()`**, whose default `close()` calls `free()`. This is a current API, **not available in Java 17**. Because this lesson's runnable code uses `javac --release 17`, all runnable examples **call `free()` in `finally`** and avoid `try (SQLXML xml = ...)` (which fails to compile under `--release 17`).

If your codebase **targets Java 26+ exclusively**, try-with-resources with `SQLXML` can be used under the new API. Even then, **Writer/OutputStream** must still be completed/closed before bind/execute and the object must not be used after closing.

## 4. Distinguishing Five Easily Confused Cases

| Input / state | Meaning | Reasonable test expectation |
| --- | --- | --- |
| `"<root/>"` | **Well-formed** XML document with no inner content. | Syntactically valid; DBMS/schema may still reject per specific constraints. |
| `""` (empty string) | No root element; **not a well-formed XML document**. | Parse error; never use in place of SQL NULL. |
| `null` in Java | No Java object/String. | Does not equate to SQL NULL unless bound with the right API. |
| `PreparedStatement.setNull(2, Types.SQLXML)` | Parameter has **SQL NULL** value. | Succeeds if column is nullable and driver supports it; read back via `getSQLXML()==null` and `wasNull()==true`. |
| `connection.createSQLXML()` then bind immediately | `SQLXML` object not yet written/initialized. | Not treated as SQL NULL; test how driver handles invalid/incomplete state. |
| `setCharacterStream()` Writer left unclosed | An **incomplete** write even if content looks like valid XML. | Never bind/execute in this state; JDBC requires closing streams before execute. |
| Writer closed but wrote only `"<root><x>"` | Stream completed yet document is **not well-formed**. | May fail at setter/bind/execute; DB XML column must be tested separately. |

**Do not use `xml.setString(null)` to assign SQL NULL.** Some drivers reject it; others exhibit proprietary behavior. Set null on the **PreparedStatement parameter**, e.g., `setNull(2, Types.SQLXML)`, and test against a nullable column. `ps.setSQLXML(2, null)` may be supported by some drivers, yet explicit `setNull` is clearer when writing portability tests.

An SQL XML column with a `NOT NULL` constraint will reject `setNull` at execute. That is a schema constraint error, **not proof that `SQLXML` lacks SQL NULL support**.

## 5. Invalid XML Scenarios to Test

XML **well-formedness** means the document structure obeys XML syntax: single root, matching tag pairs, valid escaping, proper attribute quoting, and allowed XML characters. **Schema validity** means the document matches a defined XSD/DTD; well-formed XML can still be schema-invalid.

| Fixture | Kind | Meaning |
| --- | --- | --- |
| `<root><name>Hà Nội 😀</name></root>` | Well-formed XML. | Unicode and structural baseline. |
| `<root><x></root>` | Mismatched closing tag. | Parser or DB should detect syntax error. |
| `<root><x>` | Missing closing parts. | Truncated data, stream closed or unclosed. |
| `<one/><two/>` | Two root elements. | Not a well-formed XML document. |
| `""` | Empty string. | No root; not SQL NULL. |
| `"   "` | Whitespace only. | No root. |
| `<root>a & b</root>` | Unescaped `&`. | Needs `&amp;` in XML text content. |
| `<root>\u0000</root>` | NUL/U+0000. | Not a legal character in XML 1.0. |
| `<root><x attr=no/></root>` | Unquoted attribute. | Invalid XML syntax. |
| `<!DOCTYPE root ...>` | Contains DOCTYPE. | May be syntactically valid XML yet **blocked by security policy**. |
| `<root/>` | Empty root. | Valid XML document, distinct from empty string. |
| `<root><x>ok</x></root>` | Complete document. | Tests writing full content and closing stream. |

**Do not classify every "blocked DOCTYPE" as an XML well-formedness error.** A document with DOCTYPE may be well-formed, yet the application proactively **rejects** it to prevent external entity resolution/XXE. Tests should separate *syntax validation* from *security policy rejection*.

### 5.1. Failure path: setter or execute?

Oracle's `SQLXML` documentation notes **invalid/incomplete XML may cause `SQLException` at set**, or **the error may arise only at execute**. Some drivers parse XML into an internal structure before sending; others forward data to the server and rely on the DBMS's XML type/constraints.

Therefore tests must not write:

```java
// Overly rigid and non-portable assertion:
assertThrows(SQLException.class, () -> xml.setString("<root>"));
```

This is test-framework pseudocode, **not a standalone Java snippet**. Never assume errors always occur at `setString`. Test design must cover `setString`, `setSQLXML`, and `executeUpdate`, while rolling back if there is any chance data got written.

Do not treat any random `SQLException` as "XML validation PASS"; the error could be a missing table, permissions, network, unsupported driver feature, wrong column type, or `NOT NULL` table constraint. Run a positive control on the same DB/driver/schema before classifying negative-test errors.

## 6. Incomplete Writes: Testing Writer/OutputStream/Result

For a newly created `SQLXML`, we can obtain a Writer:

```java
// Snippet placed inside a method with valid Connection/PreparedStatement:
SQLXML value = connection.createSQLXML();
try {
    try (Writer writer = value.setCharacterStream()) {
        writer.write("<root><item>done</item></root>");
    }
    preparedStatement.setSQLXML(1, value);
    preparedStatement.executeUpdate();
} finally {
    value.free();
}
```

**Order matters:** finish `write()` → **`writer.close()`** → `setSQLXML()` → `executeUpdate()` → `value.free()`. `Writer.close()` does not replace `SQLXML.free()`: the former finalizes character output; the latter frees the SQLXML resource.

### 6.1. Negative test: Writer still open

```java
// Intentionally buggy snippet; run only in an isolated test with rollback.
SQLXML value = connection.createSQLXML();
Writer writer = value.setCharacterStream();
writer.write("<root/>"); // Well-formed TEXT, yet Writer is unclosed.
try {
    preparedStatement.setSQLXML(1, value);
    preparedStatement.executeUpdate();
    // If no error occurs, record as ACCEPTED_REVIEW; do not mark PASS.
} finally {
    try {
        writer.close();
    } finally {
        value.free();
    }
}
```

Even though the XML string `"<root/>"` is well-formed, **Writer is still open** at bind/execute. Per Java SE, streams **must be closed before execute**, otherwise `SQLException` will occur. `PreparedStatement.setSQLXML` may also throw **right at bind** if Writer/OutputStream/Result is unfinished.

**Technical note:** catch SQLException across **both bind and execute stages** and record SQLState/vendor code. Do not let catching `IOException` from `writer.close()` erase the primary SQL error. The integration program below uses try/finally to free and roll back after negative tests.

### 6.2. Another negative test: Writer closed but XML tag missing

```java
SQLXML value = connection.createSQLXML();
try {
    try (Writer writer = value.setCharacterStream()) {
        writer.write("<root><item>");
    }
    // Writer IS closed, yet XML content remains INVALID.
    preparedStatement.setSQLXML(1, value);
    preparedStatement.executeUpdate();
} finally {
    value.free();
}
```

Two distinct cases:

- **Unclosed Writer:** violates SQLXML output lifecycle.
- **Closed Writer with missing closing XML tags:** violates XML syntax.

Test **each cause separately** to see whether the driver reports errors at the right place; do not lump them into a single "broken stream" conclusion.

### 6.3. `setBinaryStream()` and encoding

`setBinaryStream()` returns an `OutputStream` to write XML as bytes. XML content is interpreted per XML 1.0 encoding rules; check **BOM**, XML declaration, and actual byte encoding. Do not blindly write UTF-8 bytes with an `encoding="UTF-16"` declaration expecting it to work.

`setCharacterStream()` accepts **Unicode characters** from a Java Writer; an XML declaration encoding inside the string does not automatically convert the Java String into matching byte encoding. When testing encodings, record which API is used.

### 6.4. `setResult()` can be incomplete

`setResult(DOMResult.class)`, `setResult(SAXResult.class)`, `setResult(StAXResult.class)`, or `setResult(StreamResult.class)` use different XML writing models.

- `DOMResult`: must supply a complete Node/document before binding.
- `SAXResult`: must emit valid events with `startDocument`/`endDocument` and matching tag stack.
- `StAXResult`: the writer must complete the document and finish flush/close per contract.
- `StreamResult`: if holding a driver-supplied `Writer`/`OutputStream`, it must complete and close as required.
- Never call `setString` additionally after calling `setResult` on the same `SQLXML`.

Do not assume calling `setResult` makes content complete automatically; it merely **selects the write channel**. To test, construct one valid-root document and one variant intentionally missing events/closing; observe the exact failure stage.

## 7. DBMS-Independent XML Checks Using JAXP

Before involving JDBC, you can build a Java 17+ fixture suite to verify *XML syntax* and *security policy*. These are **JDK-only tests**: they do not simulate driver `SQLXML` and **do not conclude the database handled data properly**.

A parser accepting untrusted XML must defend against **XXE (XML External Entity)**, external DTD/schema fetching, and entity expansion bombs. Oracle's JAXP Security Guide advises **explicitly enabling `FEATURE_SECURE_PROCESSING`** and locking down *external access properties*.

In the example below:

- `DocumentBuilderFactory.setNamespaceAware(true)`.
- `FEATURE_SECURE_PROCESSING = true`.
- `"http://apache.org/xml/features/disallow-doctype-decl" = true` to **block DOCTYPE outright**. This is a feature of the parser provider bundled in the JDK and is **not portable across all JAXP implementations**; if unsupported, the factory throws an exception and the program **fails closed** rather than disabling protection to pass tests.
- `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` set to empty strings, blocking external protocols.
- Custom `DefaultHandler` to avoid printing syntax error messages to stdout/stderr inconsistently across parser implementations.

### 7.1. File `XmlBoundaryChecks.java`

```java
import java.io.StringReader;
import java.io.StringWriter;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class XmlBoundaryChecks {
    private static DocumentBuilder secureBuilder() throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException e) throws SAXException { throw e; }
            @Override
            public void fatalError(SAXParseException e) throws SAXException { throw e; }
        });
        return builder;
    }

    private static boolean isWellFormed(String xml) throws Exception {
        if (xml == null) return false;
        try {
            secureBuilder().parse(new InputSource(new StringReader(xml)));
            return true;
        } catch (SAXException expected) {
            return false;
        }
    }

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        check("validUnicodeXml",
                isWellFormed("<root><name>Tiếng Việt 😀</name></root>"));
        check("missingClosingTag",
                !isWellFormed("<root><name></root>"));
        check("emptyStringNotXml",
                !isWellFormed(""));
        check("multipleRoots",
                !isWellFormed("<one/><two/>"));
        check("illegalXmlCharacter",
                !isWellFormed("<root>\u0000</root>"));
        check("doctypeBlocked",
                !isWellFormed("<!DOCTYPE root [<!ENTITY e SYSTEM 'file:///tmp/no.xml'>]>"
                        + "<root>&e;</root>"));
        check("javaNullNotXml",
                !isWellFormed(null));

        StringWriter pending = new StringWriter();
        pending.write("<root><item>");
        check("unfinishedDocument",
                !isWellFormed(pending.toString()));
        pending.write("ok</item></root>");
        check("completedDocument",
                isWellFormed(pending.toString()));
        System.out.println("checks=9");
    }
}
```

### 7.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 XmlBoundaryChecks.java
java XmlBoundaryChecks
```

**Stdout verified on JDK 24:**

```text
validUnicodeXml=PASS
missingClosingTag=PASS
emptyStringNotXml=PASS
multipleRoots=PASS
illegalXmlCharacter=PASS
doctypeBlocked=PASS
javaNullNotXml=PASS
unfinishedDocument=PASS
completedDocument=PASS
checks=9
```

There are **9 PASS assertions and 10 stdout lines** (last line is the count). The example was compiled with `javac --release 17` and ran successfully on OpenJDK 24.

### 7.3. What does this result prove?

- `validUnicodeXml`: a document with Vietnamese and emoji is well-formed XML.
- `missingClosingTag`: parser rejects mismatched closing tags.
- `emptyStringNotXml`: `""` is not a complete XML document.
- `multipleRoots`: lacks a single root.
- `illegalXmlCharacter`: U+0000 is invalid in XML 1.0.
- `doctypeBlocked`: parser blocks DOCTYPE **per security policy**, not claiming every DOCTYPE worldwide is syntactically invalid.
- `javaNullNotXml`: Java null is rejected before the parser; SQL NULL must be tested separately at the JDBC layer.
- `unfinishedDocument`: a `StringWriter` holding text missing closing tags is not yet a valid document.
- `completedDocument`: after appending closing tags, the content becomes well-formed.

**What is NOT proven:** JDK's `StringWriter` **is not** the `Writer` returned by `SQLXML.setCharacterStream()`; `StringWriter.close()` does not reflect the JDBC contract. Only an integration test against a DBMS/driver proves when `setSQLXML/execute` catches an unclosed writer. Nor has any DBMS been marked PASS by this JDK-only program.

## 8. Real JDBC Integration: Testing Four Distinct Branches

The next program uses a real DBMS/driver and a pre-created XML test table:

1. **Positive control:** write valid XML and SELECT it back as `SQLXML`.
2. **SQL NULL:** bind `setNull(Types.SQLXML)`, read back `getSQLXML()==null` and `wasNull()==true`.
3. **Malformed XML:** call `setString("<root><item></root>")` then bind/execute, recording which stage throws `SQLException`. If the system accepts it, mark **ACCEPTED_REVIEW** rather than PASS.
4. **Unclosed Writer:** write `"<root/>"` (syntactically valid) into `SQLXML.setCharacterStream()` while deliberately **leaving Writer unclosed** before bind/execute; observe `SQLException` or cases needing investigation.

We **do not create/drop tables** in the program because DDL may auto-commit on some DBMSs. Each case finishes with its own `rollback()`, preventing an errored case from leaving an aborted transaction that breaks subsequent cases.

### 8.1. Preparing an isolated database

**Conceptual** schema for the test table:

```sql
-- ILLUSTRATIVE DDL ONLY; does not guarantee identical syntax across all DBMSs.
CREATE TABLE jdbc_sqlxml_probe (
    id BIGINT PRIMARY KEY,
    payload XML NULL
);
```

The DBMS must support the **SQL XML type** along with JDBC `SQLXML`; SQL type names, nullability, constraints, and implementations differ across vendors. If the DB lacks a native XML type or the JDBC driver lacks `createSQLXML`/`setSQLXML`, record **UNSUPPORTED**—do not switch the test to a TEXT column and declare XML type PASS.

Prerequisites before running:

- Correct version of JDBC driver JAR on the runtime classpath/module path, properly service-registered.
- Dedicated test database, INSERT/SELECT privileges, table `jdbc_sqlxml_probe` already created allowing SQL NULL.
- Table/engine supporting transactions and rollback for INSERTs.
- `JDBC_URL` provided by you, `JDBC_USER`/`JDBC_PASSWORD` if DB requires them, optional `JDBC_TEST_TABLE`.
- Never use production accounts or real customer data in tests.
- SQLState/error codes will vary across DBMSs and there is no fixed "standard" stdout.

### 8.2. File `JdbcSqlXmlProbe.java`

```java
import java.io.Writer;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import java.sql.Types;
import java.util.Properties;
import java.util.concurrent.ThreadLocalRandom;

public final class JdbcSqlXmlProbe {
    private static final String VALID =
            "<root><name>Tiếng Việt 😀 &amp; SQLXML</name></root>";
    private static final String MALFORMED = "<root><item></root>";

    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank())
            throw new IllegalArgumentException("Missing environment variable: " + key);
        return value;
    }

    private static void insert(Connection connection, String table, long id,
                               SQLXML xml) throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(
                "INSERT INTO " + table + " (id, payload) VALUES (?, ?)")) {
            ps.setLong(1, id);
            ps.setSQLXML(2, xml);
            if (ps.executeUpdate() != 1)
                throw new SQLException("Expected exactly one row inserted");
        }
    }

    private static void testValid(Connection connection, String table, long id)
            throws Exception {
        SQLXML xml = connection.createSQLXML();
        try {
            xml.setString(VALID);
            insert(connection, table, id, xml);
            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT payload FROM " + table + " WHERE id = ?")) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) throw new AssertionError("Missing valid row");
                    SQLXML fromDb = rs.getSQLXML(1);
                    if (fromDb == null || rs.wasNull())
                        throw new AssertionError("Valid XML returned as SQL NULL");
                    try {
                        String got = fromDb.getString();
                        if (got == null || !got.contains("Tiếng Việt"))
                            throw new AssertionError("Text content missing");
                        System.out.println("valid=READABLE");
                    } finally {
                        fromDb.free();
                    }
                    if (rs.next()) throw new AssertionError("Duplicate row");
                }
            }
        } finally {
            try { connection.rollback(); }
            finally { xml.free(); }
        }
    }

    private static void testSqlNull(Connection connection, String table, long id)
            throws Exception {
        try {
            try (PreparedStatement ps = connection.prepareStatement(
                    "INSERT INTO " + table + " (id, payload) VALUES (?, ?)")) {
                ps.setLong(1, id);
                ps.setNull(2, Types.SQLXML);
                if (ps.executeUpdate() != 1)
                    throw new SQLException("Expected exactly one NULL row");
            }
            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT payload FROM " + table + " WHERE id = ?")) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) throw new AssertionError("Missing NULL row");
                    SQLXML fromDb = rs.getSQLXML(1);
                    boolean nullFlag = rs.wasNull();
                    if (fromDb != null) fromDb.free();
                    if (fromDb != null || !nullFlag)
                        throw new AssertionError("SQL NULL mapping mismatch");
                    System.out.println("sqlNull=PASS");
                }
            }
        } finally { connection.rollback(); }
    }

    private static void testMalformed(Connection connection, String table, long id)
            throws Exception {
        SQLXML xml = connection.createSQLXML();
        try {
            try {
                xml.setString(MALFORMED);
                insert(connection, table, id, xml);
                System.out.println("malformed=ACCEPTED_REVIEW_DB_XML_TYPE");
            } catch (SQLFeatureNotSupportedException e) {
                System.out.println("malformed=UNSUPPORTED");
            } catch (SQLException e) {
                System.out.println("malformed=REJECTED_SQLSTATE_" + e.getSQLState());
            }
        } finally {
            try { connection.rollback(); }
            finally { xml.free(); }
        }
    }

    private static void testWriterStillOpen(Connection connection, String table, long id)
            throws Exception {
        SQLXML xml = connection.createSQLXML();
        Writer writer = null;
        try {
            writer = xml.setCharacterStream();
            writer.write("<root/>");
            // Intentionally do NOT close writer before setSQLXML/execute.
            try {
                insert(connection, table, id, xml);
                System.out.println("writerOpen=ACCEPTED_REVIEW_DRIVER");
            } catch (SQLFeatureNotSupportedException e) {
                System.out.println("writerOpen=UNSUPPORTED");
            } catch (SQLException e) {
                System.out.println("writerOpen=REJECTED_SQLSTATE_" + e.getSQLState());
            }
        } finally {
            try { connection.rollback(); }
            finally {
                try { if (writer != null) writer.close(); }
                finally { xml.free(); }
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String url = required("JDBC_URL");
        String table = System.getenv().getOrDefault(
                "JDBC_TEST_TABLE", "jdbc_sqlxml_probe");
        if (!table.matches("[A-Za-z_][A-Za-z0-9_]*"))
            throw new IllegalArgumentException("Invalid table identifier");
        Properties props = new Properties();
        String user = System.getenv("JDBC_USER");
        String password = System.getenv("JDBC_PASSWORD");
        if (user != null) props.setProperty("user", user);
        if (password != null) props.setProperty("password", password);
        long baseId = ThreadLocalRandom.current().nextLong(1, Long.MAX_VALUE - 4);

        try (Connection connection = DriverManager.getConnection(url, props)) {
            DatabaseMetaData meta = connection.getMetaData();
            System.out.println("db=" + meta.getDatabaseProductName());
            System.out.println("driver=" + meta.getDriverName());
            if (!meta.supportsTransactions())
                throw new SQLException("This probe needs transactional table");
            boolean previous = connection.getAutoCommit();
            connection.setAutoCommit(false);
            try {
                testValid(connection, table, baseId);
                testSqlNull(connection, table, baseId + 1);
                testMalformed(connection, table, baseId + 2);
                testWriterStillOpen(connection, table, baseId + 3);
            } finally {
                try { connection.rollback(); }
                finally { connection.setAutoCommit(previous); }
            }
        }
    }
}
```

### 8.3. How to Run and Interpret

`JdbcSqlXmlProbe` **cannot succeed without preparing the DBMS/driver/schema first**. It intentionally embeds no credentials, connection URLs, or hypothetical vendor driver names. `insert` uses `PreparedStatement` for data and checks the update count.

- `testValid` creates XML, calls `setString`, binds/executes, then calls `getSQLXML`; reads `getString` **once**, checks basic text, and calls `free`. XML DBMSs may re-serialize whitespace/attribute order, so this does not require byte-for-byte XML serialization equality. If business logic needs structural guarantees, add secure DOM/XPath assertions.
- `testSqlNull` creates a row with `setNull(Types.SQLXML)` and calls `getSQLXML` + `wasNull` immediately after the getter. If the DBMS disallows nullables or the driver lacks the type, that is **unsupported/schema mismatch**, not an "invalid XML" bug.
- `testMalformed` catches SQLExceptions from `setString` **or** `setSQLXML`/**executeUpdate**. If the driver lacks the method, it reports UNSUPPORTED. If accepted, it prints `ACCEPTED_REVIEW_DB_XML_TYPE` to investigate whether the DB column truly has an XML type or text, rather than printing PASS.
- `testWriterStillOpen` deliberately writes syntactically valid `"<root/>"` while **not closing the Writer before bind/execute**. If rejected, it prints the SQLState; if accepted by the driver, it prints `ACCEPTED_REVIEW_DRIVER` to evaluate JDBC compliance.
- Each case has its own `connection.rollback()` in `finally`. If an execution aborts the transaction (e.g., PostgreSQL), rolling back before the next case is essential.
- `SQLXML.free()` is called after the associated JDBC operations, because the object may need to stay alive until execute.
- The code makes no assumptions about driver error languages; `SQLState` may be `null`, and vendor codes should be added to real QA reports.

**Do not misunderstand:** an `SQLException` from `testMalformed` does not prove for certain **the XML syntax itself** was rejected. The positive control must succeed; inspect error codes, server logs, column metadata, and validation policies. In some drivers, `createSQLXML` or `setCharacterStream` may throw `SQLFeatureNotSupportedException` right before the specific `catch` branch; that signals **UNSUPPORTED**, not evidence that an XML test PASSED.

### 8.4. Compilation

```bash
javac --release 17 -encoding UTF-8 JdbcSqlXmlProbe.java
```

Verified to compile successfully on **JDK 24, `--release 17`**, needing no JDBC driver at compile time because the `java.sql` API is in the JDK.

### 8.5. Running Against Your DBMS

On Linux/macOS, only after configuring real environment variables for a **sandbox database**:

```bash
# JDBC_URL/JDBC_USER/JDBC_PASSWORD are supplied by the
# environment or secret manager, never hardcoded in READMEs.
export JDBC_URL
export JDBC_USER
export JDBC_PASSWORD
export JDBC_TEST_TABLE=jdbc_sqlxml_probe

# driver.jar is the properly installed real JDBC driver.
java -cp "driver.jar:." JdbcSqlXmlProbe
```

On Windows PowerShell:

```powershell
# JDBC_URL, JDBC_USER, JDBC_PASSWORD configured beforehand.
$env:JDBC_TEST_TABLE = "jdbc_sqlxml_probe"
java -cp 'driver.jar;.' JdbcSqlXmlProbe
```

The two `export JDBC_URL` commands in Bash do not set a URL by themselves; if the variable is missing, the program reports the missing variable so you do not accidentally connect to a fake address. Windows classpath uses `;`, Linux/macOS uses `:`.

**No DBMS stdout is claimed "verified" in this lesson.** The standalone XML test in section 7 **ran and PASSED**, whereas `JdbcSqlXmlProbe` was **only compiled** because no DBMS/schema/driver or credentials exist in this scope. Output such as `db=...`, `driver=...`, `valid=READABLE`, `sqlNull=PASS`, `malformed=...`, `writerOpen=...` is meaningful only after an actual run, alongside recorded DBMS/driver versions.

## 9. Test Matrix to Record for a Real DBMS

| Case | Init/bind API | Input | Expected / Classification |
| --- | --- | --- | --- |
| Valid XML | `createSQLXML → setString → setSQLXML` | `<root/>` | May INSERT/SELECT successfully if DB supports XML. |
| Unicode XML | `setString`, `getString`/`getSource` | Vietnamese, emoji, `&amp;` | Preserves structure/characters; XML serialization may vary. |
| SQL NULL | `setNull(index, Types.SQLXML)` | NULL | Returns SQL NULL if column nullable; `getSQLXML()==null` and `wasNull`. |
| Java `null` passed to `setString` | `SQLXML.setString(null)` | null | Do not use instead of SQL NULL; note vendor behavior if probed. |
| Empty XML text | `setString("")` | Empty | Not a valid document; do not confuse with NULL. |
| Missing end tag | `setString` | `<root><x>` | Error at setter/bind/execute, or unusual success requiring review. |
| Mismatched tags | `setString` | `<root><x></root>` | Error at driver/DB validation stage. |
| Multiple roots | `setString` | `<a/><b/>` | Detects non-well-formed document. |
| Illegal U+0000 | `setString` | XML containing NUL | Rejects XML 1.0 illegal character. |
| Unclosed Writer | `setCharacterStream` → `setSQLXML` | `<root/>`, Writer OPEN | Must close Writer before execute; observe SQLException. |
| Closed Writer with missing tag | `setCharacterStream` → close → bind | `<root><x>` | Syntax error, not Writer lifecycle error. |
| Unset SQLXML | `createSQLXML` → bind immediately | No document yet | Do not confuse with SQL NULL; test driver rejection. |
| Double write | `setString` twice | Two XML strings | SQLXML is no longer writable after first write. |
| Double read | `getString` then `getSource` | Readable SQLXML | Not portable; contract allows one read only. |
| Read after free | `free` → `getString` | Freed object | SQLException for use-after-free. |
| Driver lacks SQLXML | `createSQLXML`/`setSQLXML` | Any | Record **UNSUPPORTED**; do not mark FAIL on XML data. |

For cases that unexpectedly succeed, the test must record **ACCEPTED_REVIEW**, preserve full SQLState/vendor details, and check whether the SQL column has a native XML type or is storing plain TEXT. Do not assume every DBMS implements the XML data type per SQL standard.

### 9.1. Metadata and driver capabilities

`DatabaseMetaData.getTypeInfo()` can list type codes, yet **is not a guarantee every SQLXML API is fully implemented by the driver**. You can inspect:

```java
// Snippet; connection is a real Connection:
DatabaseMetaData meta = connection.getMetaData();
System.out.println(meta.getDatabaseProductName());
System.out.println(meta.getDatabaseProductVersion());
System.out.println(meta.getDriverName());
System.out.println(meta.getDriverVersion());
```

Inspect `Types.SQLXML`/`getTypeInfo`, `ResultSetMetaData.getColumnType`, `SQLFeatureNotSupportedException`, and actual bind/read behavior. When reporting errors, record **method, stage, SQLState, vendor code, DBMS/driver version, and schema**; avoid merely copying English messages.

## 10. SQL NULL, Empty XML, and Empty XML Elements

| Representation | Has SQL value? | Well-formed XML document? |
| --- | --- | --- |
| SQL `NULL` | No | Not applicable; not an XML document. |
| Java String `null` | No String | Does not automatically become SQL NULL. |
| Fresh `SQLXML` from `createSQLXML` | Content uninitialized | Do not treat as SQL NULL. |
| `""` | Length-0 String | No, missing root element. |
| `"<root/>"` | Has XML value | Yes, an empty root is valid. |
| `"<root></root>"` | Has XML value | Yes, structurally equivalent to self-closing root. |
| `"<root> </root>"` | Has XML value | Yes, contains whitespace text. |

`ResultSet.wasNull()` reflects the **immediately preceding** getter, so it must be called right after `getSQLXML` rather than after another getter. Before calling `getString()`, check if SQLXML is null. Calling `xml.getString()` on Java null throws a Java `NullPointerException`, not a driver `SQLException`.

Some DBMSs treat SQL empty strings differently on text columns; **do not generalize those differences into rules for XML**. Use a real XML column and test.

## 11. XML Parser Security: XXE, DOCTYPE, and Entity Bombs

XML input from users, databases, or integrated systems can still contain **external entity declarations**, DTDs, schema locations, entity expansions, or huge payloads. The SQLXML API **does not guarantee any `Source`/`Result` enforces the application's security policy**.

When the application parses XML itself:

1. Explicitly enable `XMLConstants.FEATURE_SECURE_PROCESSING`.
2. Configure `XMLConstants.ACCESS_EXTERNAL_DTD = ""` and `ACCESS_EXTERNAL_SCHEMA = ""` on supporting factories.
3. For documents not needing DTDs, **block DOCTYPE** using a feature verified for your parser.
4. Control entity expansion/DOM nesting/input size/depth and CPU/RAM resources.
5. Never arbitrarily open network/file paths in entity resolvers; do not enable permissive external protocol access to "fix XML errors".
6. If transforming XML via XSLT, separately configure `TransformerFactory`, external stylesheet access, secure processing, and extension functions.
7. If using SAX/StAX/XMLInputFactory, check security properties **of that specific factory**; do not assume DOM settings carry over to StAX.
8. Do not call the driver's `getSource(DOMSource.class)` assuming its internal parser shares your security settings; driver implementations vary.
9. When storing untrusted XML, apply content validation policies before the DB if required by the product rather than relying solely on the DB XML type.
10. If you do not need entity expansion, blocking DTDs simplifies your threat model.

Do not equate **XSD validation** with **XML well-formedness**. A default `DocumentBuilder` can parse a well-formed document that violates the domain schema. If business logic requires `<invoice>` with mandatory elements, validate XSD (or business schema) per policy and protect external schema access as above.

## 12. Resource Management and When to Call free()

`SQLXML` may hold DB/driver resources, buffers, or locators. `free()` should be called when the XML object is no longer needed; afterward the object is unusable.

### 12.1. Proper resource order

```text
Connection open
  PreparedStatement created
    SQLXML = connection.createSQLXML()
      Writer/OutputStream opened (if needed)
      write(...) completed
      Writer/OutputStream closed
    PreparedStatement.setSQLXML(...)
    PreparedStatement.executeUpdate(...)
    SQLXML.free()
  PreparedStatement closed
Connection commit/rollback per transaction
Connection closed
```

This is the principled order. In real code, use `try/finally` to free XML and `try-with-resources` for JDBC statements/streams. If `free()` throws SQLException during cleanup after a primary error, never silently swallow the important root cause; Java suppressed exceptions or a logging framework help preserve both.

### 12.2. Some anti-patterns

**Using SQLXML after free:**

```java
SQLXML value = connection.createSQLXML();
value.setString("<root/>");
value.free();
preparedStatement.setSQLXML(1, value); // Invalid: already freed.
```

**Writing twice to one SQLXML:**

```java
SQLXML value = connection.createSQLXML();
value.setString("<root/>");
value.setString("<again/>"); // No longer writable; SQLException per contract.
```

**Reading multiple times:**

```java
SQLXML value = resultSet.getSQLXML(1);
String first = value.getString();
String second = value.getString(); // Not portable: object is already not readable.
```

These snippets **illustrate wrong behavior**; do not run them in real apps and remember resource cleanup if used in tests. Any "expect SQLException" test must be run against a specific driver rather than assuming exception messages.

### 12.3. Java 17 versus Java 26 AutoCloseable

`SQLXML.free()` **has existed since Java 6 and still works on Java 17+**. Starting in **Java 26**, `SQLXML` also extends `AutoCloseable` and adds a default `close()` calling `free()`. Therefore:

- Source target `--release 17`: use `try/finally { xml.free(); }`.
- Newer Java 26+ source target: can use `try (SQLXML xml = connection.createSQLXML())`.
- Do not introduce the new `SQLXML.close()` API into code compiled with `--release 17`.
- Regardless of version, XML write streams must still be closed **before execute**; SQLXML.close/free does not complete half-written XML.

## 13. When Is XML Syntactically Valid Yet Still Fails?

An XML document like:

```xml
<invoice currency="USD">
    <amount>-10</amount>
</invoice>
```

is well-formed, yet can violate business rules if `amount` must be non-negative or a schema requires `customerId`. Outcomes differ depending on whether the DBMS has an XML Schema Collection/constraint.

Independent causes to record clearly:

- **SQLXML API feature unsupported:** `createSQLXML/setSQLXML/getSQLXML` not implemented by the driver.
- **XML syntax invalid:** root/tag/escape/Unicode rules broken.
- **Schema or domain invalid:** well-formed yet missing elements/attributes or wrong types per XSD.
- **SQL NULL constraint:** `NOT NULL` column rejects NULL.
- **SQL column type mismatch:** passing an XML object to a TEXT/JSON/binary column with wrong mapping.
- **Driver conversion error:** unsupported encoding/representation.
- **Resource lifecycle error:** unclosed Writer, already-freed SQLXML, repeated read/write on object.
- **Transaction error:** transaction aborted by a prior exception if not rolled back yet.
- **Server limits:** max document size, XML depth, entity/DTD restrictions, or query timeout.
- **Security policy:** rejecting DOCTYPE/external entities even if XML is well-formed.

A good test suite includes a **positive control** on the same schema/driver; if the positive case also fails, negative cases cannot be interpreted as "validation succeeded".

## 14. Testing Procedure on a Real DBMS/Driver

### 14.1. Before running

- Identify DBMS + version, JDBC driver + version, Java runtime + version.
- Confirm the DBMS supports a **native XML type** and the driver maps `Types.SQLXML`; if not, record UNSUPPORTED.
- Create the XML test table **in a sandbox**; never use production tables or store PII.
- Use least-privilege permissions, storage/resource quotas, and rollbacks.
- Confirm `setNull(Types.SQLXML)` fits the nullable column.
- Verify one valid XML can be written and read back; only then run invalid tests.
- Ensure tests never persist bad XML when a driver unexpectedly accepts it, using transaction rollbacks.
- If the driver reports an aborted transaction, roll back between cases.

### 14.2. During execution

- Observe whether errors occur at `createSQLXML()`, `setString()`, `setCharacterStream()`, `setSQLXML()`, `executeUpdate()`, or `getSQLXML()`.
- For invalid XML, do not just check "threw SQLException"; log the **operation** and **SQLState/vendor code** to see the exact nature of the error.
- For SQL NULL, check `getSQLXML()==null` + `wasNull()==true` right after the getter.
- For an open Writer, test with **well-formed XML text** to isolate lifecycle errors from syntax errors.
- For a closed Writer with missing tags, test separately to confirm syntax errors.
- For `setResult(StreamResult.class)` and `StAXResult`, test complete/incomplete writes as supported by the driver.
- For large XML, measure memory and stream/serialization behavior; never assume the XML document is stored as text.
- When an error occurs, roll back and verify the test table retains no inserted rows.

### 14.3. Reporting results

| Status | When to use |
| --- | --- |
| **PASS** | Specific test condition verified by data and assertions. |
| **REJECTED_AT_SET** | Invalid XML threw SQLException at `setString`/`setResult`. |
| **REJECTED_AT_BIND** | Driver rejected at `setSQLXML` due to state/content error. |
| **REJECTED_AT_EXECUTE** | Server/driver rejected during SQL execution. |
| **UNSUPPORTED** | Driver/DBMS does not implement SQLXML method/type for the test. |
| **ACCEPTED_REVIEW** | Bad input or open stream was accepted by the driver; must investigate, never mark PASS. |
| **BLOCKED_BY_ENVIRONMENT** | Missing DBMS/schema/driver/credentials; no integration conclusion. |
| **FAIL** | Product contract violated (e.g., wrong NULL readback or bad data unexpectedly persisted). |

If the driver raises an unrelated `SQLException` for network/authorization/schema, it does not mean `REJECTED_AT_SET` due to invalid XML. **Classify based on cause, stage, and positive controls**.

## 15. Common Errors and Fixes

| Error | Cause | Fix |
| --- | --- | --- |
| `createSQLXML()` succeeds yet immediate bind fails | No XML content assigned yet. | Initialize with **one** valid setter before binding. |
| `setCharacterStream` gives Writer, `execute` fails | Writer unclosed. | Finish writing, close Writer, then bind/execute. |
| Writer closed yet DB still reports malformed | Content missing tags or invalid XML characters. | Validate syntax independently before JDBC. |
| `setString("<root>")` succeeds yet execute fails | Driver defers validation. | Catch SQLException across setter/bind/execute and roll back. |
| `setString("")` treated as NULL | Empty String lacks a root, differs from SQL NULL. | Use `setNull(index, Types.SQLXML)`. |
| `setString(null)` used to store SQL NULL | Confusing Java null with SQL NULL parameter. | Bind SQL NULL on PreparedStatement. |
| `rs.getSQLXML(...).getString()` throws NPE | SQL NULL column makes getter return Java null. | Check SQLXML object and `rs.wasNull` first. |
| Second `getString` fails | SQLXML became not readable after first getter. | Read exactly once or keep an app copy within bounds. |
| Second `setString` fails | SQLXML became not writable. | Create a fresh SQLXML for a new write. |
| `getString` after `free` fails | Object already freed. | Never reuse after free; manage scopes. |
| `try (SQLXML xml = ...)` fails to compile on Java 17 | `SQLXML.close()/AutoCloseable` appeared in Java 26. | On Java 17 use `free()` in finally. |
| XML with DOCTYPE causes parser to open files/network | JAXP external access unlocked. | Explicit secure processing; block DOCTYPE/DTD/XXE. |
| Well-formed XML fails business validation | XSD/domain rules differ from well-formedness. | Validate schema separately with security policy. |
| `setResult(StAXResult.class)` fails at bind | StAX writer hasn't finished document. | End/flush/close per contract before binding. |
| XML output bytes differ despite same structure | DB internally re-serializes XML. | Compare DOM/semantic equivalence where appropriate. |
| DB lacks native SQL XML type | Unsupported feature or wrong column mapping. | Record UNSUPPORTED; do not claim PASS on TEXT. |
| SQL NULL rejected by DB | `NOT NULL` column or different type mapping. | Check DDL and `Types.SQLXML` parameter. |
| Swallowed SQLException leaves test row behind | Missing rollback/finally. | Test in a transactional sandbox and roll back each case. |
| Huge XML causes heap pressure | `getString`/DOM materializes full document. | Use streams/streaming parsers and resource limits. |
| Test fails due to differing DBMS stdout | Error text/SQLState/vendor details differ. | Log diagnostics; do not hardcode English exception messages. |

## 16. Implementation and Testing Checklist

- [ ] Identified actual DBMS/driver/JDK versions and XML column type?
- [ ] Confirmed driver supports `createSQLXML`, `setSQLXML`, and `getSQLXML`?
- [ ] Well-formed XML positive control can INSERT/SELECT in test environment?
- [ ] Fixtures exist for missing tags, mismatched tags, multiple roots, empty string, and illegal XML characters?
- [ ] Distinguished **XML syntax invalid** from **schema invalid** and **DOCTYPE blocked**?
- [ ] Java null / SQL NULL / empty XML text / uninitialized SQLXML tested separately?
- [ ] SQL NULL bound via `setNull(..., Types.SQLXML)` and read back via `wasNull`?
- [ ] Writer/OutputStream/Result all completed and closed **before execute**?
- [ ] Tested **unclosed Writer with well-formed content** to isolate lifecycle errors?
- [ ] Tested closed Writer with XML text still missing closing tags?
- [ ] Tested read-once/write-once and free/use-after-free per driver?
- [ ] On Java 17 targets, using `free()` instead of Java 26's `SQLXML.close()`?
- [ ] JAXP parsers configured with secure processing, external access blocked, and DOCTYPE policy?
- [ ] Never parsing untrusted XML with default parsers lacking verified security settings?
- [ ] SQLExceptions recorded by **stage**, SQLState, and vendor code, not just message?
- [ ] Every negative test rolls back and leaves no bad data persisted?
- [ ] Since DB XML serialization may change, assertions compare structure instead of raw byte text when needed?
- [ ] LOB/large XML read via streams with memory/size bounds?
- [ ] Not treating JDK-only tests as DBMS integration test results?
- [ ] No credentials or sensitive DB details written into READMEs/logs/test artifacts?

## 17. Practice Exercises

**Exercise A — Syntax:** open `XmlBoundaryChecks.java`, add an unescaped fixture `<root>A & B</root>` and an unquoted attribute; verify the parser returns false. Distinguish this error from the DOCTYPE-blocking policy.

**Exercise B — NULL:** in a sandbox with a nullable SQL XML column, compare `setNull(index, Types.SQLXML)`, `setSQLXML(index,null)`, and `setString("")` if permitted by the driver; document each branch and never assume they are identical.

**Exercise C — Unclosed Writer:** try `setCharacterStream`, write `"<root/>"`, and omit closing before `setSQLXML`; record the rejection stage. Close Writer in finally and free SQLXML; never run against a production database.

**Exercise D — Closed but malformed:** use Writer to write `"<root><a>"` then close; how does this differ from the "Writer still open" branch, and does SQLException happen at setter/bind/execute?

**Exercise E — Double use:** with a real driver, call `setString` twice on one `SQLXML` to observe not writable; call `getString` twice on a readable SQLXML to observe not readable. Always free and roll back.

**Exercise F — Secure parsing:** test an XML containing a DOCTYPE referencing `file:` or `http:` in a sandbox; confirm the parser **rejects before accessing external resources**, making no network/file requests.

**Exercise G — DB schema constraints:** construct a well-formed XML violating an application XSD/domain constraint. Distinguish schema errors from malformed XML and null constraints.

**Exercise H — Large XML:** test a large XML document with Vietnamese/emoji on a test DB; compare reading via `getString` and `getCharacterStream` for heap/throughput. Remember the driver may buffer.

**Exercise I — Version compatibility:** compile code using `SQLXML.free()` with `--release 17`. If JDK 26+ is available, try the new `SQLXML.close()` API in a separate target and observe the compile error under `--release 17`.

## 18. Self-Check Questions

**Question 1.** Is an `SQLXML` just returned by `createSQLXML` equal to SQL NULL?

**Answer:** No. It is an object for writing XML whose content has not been initialized yet. SQL NULL must be bound using the appropriate parameter API.

**Question 2.** Must `setString("<root>")` throw SQLException immediately?

**Answer:** No. JDBC allows checking invalid/incomplete XML at set time or at execute time. Tests must watch the entire pipeline.

**Question 3.** Why can `"<root/>"` fail at bind even though it is well-formed itself?

**Answer:** If it was written using `SQLXML.setCharacterStream()` while the Writer is still open, **the output lifecycle is incomplete**.

**Question 4.** Are `""`, `"<root/>"`, and SQL NULL the same?

**Answer:** No. An empty string lacks an XML root; an empty root is well-formed XML; SQL NULL means no value.

**Question 5.** Why should reading SQL NULL check `rs.wasNull()` right after `getSQLXML`?

**Answer:** `wasNull` describes the most recent getter's result; an SQLXML getter on a NULL column may return Java null so `getString` cannot be called directly.

**Question 6.** Once Writer is closed, is the XML guaranteed valid?

**Answer:** No. Writer may have written missing tags or illegal characters; closing Writer only completes the write resource.

**Question 7.** Is using `SQLXML.close()` valid in `--release 17` code?

**Answer:** No. Java 26 newly added AutoCloseable/close to SQLXML. On Java 17, use `SQLXML.free()` in finally.

**Question 8.** Can `SQLXML.getString()` be called as many times as desired?

**Answer:** No. The contract allows only a single read on an SQLXML object; the getter transitions it to not readable.

**Question 9.** Can XML containing DOCTYPE be classified as "not well-formed"?

**Answer:** Not necessarily. DOCTYPE may be syntactically valid, yet **proactively blocked by the parser under security policy** to mitigate XXE risks.

**Question 10.** Why doesn't 9 PASS in the JDK-only test prove the DBMS supports SQLXML?

**Answer:** Because the standalone test uses only JAXP without calling any JDBC driver/DBMS. Conclusions about SQLXML and SQL NULL require integration tests against a specific DBMS/driver/schema.

## 19. Current Official APIs and Guides

- [SQLXML — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): states, set/get methods, incomplete/invalid XML, streams, and `free()/close()` (Java 26+).
- [SQLXML — Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): version suited for `--release 17`, `free()`.
- [Connection — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createSQLXML()` and transaction lifecycle.
- [PreparedStatement — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setSQLXML` and `setNull`.
- [ResultSet — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML` and `wasNull`.
- [Types — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Types.html): `Types.SQLXML` constant.
- [SQLException — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, and exception chaining.
- [JAXP Security Guide — Java SE 25](https://docs.oracle.com/en/java/javase/25/security/java-api-xml-processing-jaxp-security-guide.html): secure processing, external access restrictions, XML parser security.
- [Microsoft JDBC Driver: Programming with SQLXML](https://learn.microsoft.com/en-us/sql/connect/jdbc/programming-with-sqlxml): one specific **vendor** example of SQLXML support/NULL/lifecycle, not a universal contract across all drivers.

**Takeaway:** SQLXML does not automatically become valid XML merely by calling `createSQLXML`. **Invalid XML** may fail at set/bind/execute; **SQL NULL** must be bound via a null parameter rather than an empty string; **XML write Writer/OutputStream/Result must be completed/closed before execute**. For Java 17+ compatibility, manage resources via `SQLXML.free()`; Java 26 separately adds `AutoCloseable/close()`. Always separate standalone JAXP tests from real driver/DBMS tests, and protect parsers against XXE.
