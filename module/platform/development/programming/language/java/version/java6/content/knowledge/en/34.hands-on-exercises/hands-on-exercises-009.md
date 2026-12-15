# JDBC Applications with Unicode, SQLXML, and Exception Classification

## 1. Practice Objectives

A Java application needs to persist Vietnamese names, Japanese/emoji text, and an XML document in a database, then read them back accurately. Along the way it may encounter duplicate keys, lost connections, timeouts, transaction rollbacks, invalid data, or a JDBC driver lacking `SQLXML` support. Catching bare `SQLException` and blindly retrying everything easily causes duplicate rows, lost records, or leaked sensitive details.

The lesson **"JDBC Applications with Unicode, SQLXML, and Exception Classification"**, in the **Hands-on Practice** group under the **Java 6** module, relies strictly on **APIs still applicable in Java SE 26**. The code targets **Java 17** compatibility; the test suite was compiled with `javac --release 17` and run on **OpenJDK 24** with **H2 JDBC 2.5.252** — a **real in-memory database**, not a mocked JDBC layer.

You will master:
- Unicode `String`, explicit UTF-8 byte conversion, and code units vs code points.
- `PreparedStatement.setString`/`setSQLXML`, `Connection.createSQLXML`, and `ResultSet.getSQLXML`.
- Emitting XML via `XMLStreamWriter` to escape special characters.
- Reading XML with a parser hardened against `DOCTYPE`/XXE.
- `SQLXML` one-shot lifecycle/state, closing its `Writer`, and `SQLXML.free`.
- JDBC transactions, commit/rollback, resource cleanup, and ambiguous commit outcomes.
- `SQLException` subtypes, `SQLState`, vendor codes, retryable vs recovery error groups.
- Differences between H2 `CLOB` and PostgreSQL/SQL Server native XML.
- A complete Java 17 program achieving **77/77 PASS assertions across 5 independent JVM runs**.

Processing flow:

```text
Java Unicode String (UTF-16)
       |
XMLStreamWriter -> well-formed escaped XML String
       |
Connection.createSQLXML -> SQLXML.setString/setCharacterStream
       |
PreparedStatement.setString + setSQLXML -> executeUpdate
       |
JDBC transaction COMMIT or ROLLBACK
       |
ResultSet.getString/getSQLXML -> SQLXML.getString
       |
Secure DOM parse, DOCTYPE/XXE disabled
       |
Verify original Unicode text
       |
SQLException subclass + SQLState + vendorCode
       |
Error classification and business-safe recovery policy
```

**Verified scope:** H2 2.5.252 stores XML inside a **`CLOB`**, yet the code exercises the real **`SQLXML` JDBC API**; all 77 assertions executed against a real DB. Do not assume H2 `CLOB` enforces native XML constraints, or that every DB/driver supports identical APIs.

## 2. Java Unicode vs SQL Text vs XML

### 2.1. Java `String` and UTF-8

A Java `String` holds Unicode text represented as UTF-16 code units. `length()` counts code units, not grapheme clusters. Non-BMP characters use surrogate pairs: `"🌸".length()==2`, yet it is one Unicode code point. With non-BMP text and Vietnamese combining marks, byte counts, code point counts, and grapheme counts can all differ.

When converting to bytes, specify the charset explicitly:

```java
String unicode = "Hà Nội, 東京, 🌸";
byte[] utf8 = unicode.getBytes(StandardCharsets.UTF_8);
String restored = new String(utf8, StandardCharsets.UTF_8);
```

This is a snippet requiring `import java.nio.charset.StandardCharsets`. Never rely on charset-less `getBytes()` in file, network, or database paths.

**JDBC text:** `PreparedStatement.setString` takes a Java `String` and the JDBC driver maps it to the SQL character type. You do not manually convert text to byte arrays to store into `VARCHAR`/`TEXT`.

### 2.2. `setString` vs `setNString`

| JDBC API | Target SQL Type | Notes |
| --- | --- | --- |
| `setString` | Character text like `VARCHAR`/`TEXT` | Supports Unicode if DB encoding/column permits |
| `setNString` | National character types like `NCHAR`/`NVARCHAR` | Requires driver and schema support |
| `setCharacterStream` | Large text via `Reader` | Avoids materializing the full string if needed |
| `setNCharacterStream` | National-character stream | Driver/SQL type dependent |
| `setSQLXML` | JDBC SQL XML value | Optional feature; check column and driver |

There is no rule that **"Vietnamese always requires `setNString`."** PostgreSQL UTF-8 stores Unicode in `text`/`varchar` with `setString`; SQL Server distinguishes `VARCHAR`/`NVARCHAR` by encoding/collation. Verify **charset, collation, column length, and driver** for your target DB.

`setUnicodeStream` is deprecated; new code uses `setCharacterStream` or `setNCharacterStream` as appropriate.

### 2.3. Normalization and SQL Collation

Java `equals` compares UTF-16 code units; database equality depends on collation and schema. Visually identical strings can differ in NFC vs NFD. If canonicalization is needed, define an explicit policy with `Normalizer.Form.NFC` and test it; never silently normalize passwords, signatures, or identifiers without a business contract. `VARCHAR(200)` does not always share identical length semantics (UTF-16 units vs Unicode chars vs bytes) across all databases.

## 3. Escape XML with a Writer, Not String Concatenation

`PreparedStatement` protects **SQL syntax**, not XML validity. Manual concatenation such as:

```java
String xml = "<title>" + title + "</title>";
```

breaks if `title` contains `&` or `<`. Use a StAX writer:

```java
StringWriter out = new StringWriter();
XMLStreamWriter writer =
        XMLOutputFactory.newFactory().createXMLStreamWriter(out);
try {
    writer.writeStartElement("document");
    writer.writeStartElement("title");
    writer.writeCharacters(title);
    writer.writeEndElement();
    writer.writeEndElement();
    writer.writeEndDocument();
    writer.flush();
} finally {
    writer.close();
}
String xml = out.toString();
```

This is a snippet requiring `StringWriter`, `XMLStreamWriter`, `XMLOutputFactory`, and `title`. `writeCharacters` escapes XML markup while preserving Vietnamese and emojis cleanly. Never pass unvalidated user text as tag or attribute names.

**Encoding declaration:** `StringWriter` builds a **`String`**, not UTF-8 bytes. The lesson intentionally omits `encoding="UTF-8"` in an XML declaration so a serializer never emits a charset declaration mismatched with byte encoding. When writing to an `OutputStream`, keep byte encoding and the XML declaration consistent.

## 4. `SQLXML` Has Its Own Lifecycle

`SQLXML` belongs to module `java.sql`. Key methods:

| API | Function | Notes |
| --- | --- | --- |
| `Connection.createSQLXML()` | Creates an empty writable `SQLXML` | Driver may throw `SQLFeatureNotSupportedException` |
| `SQLXML.setString(xml)` | Populates XML `String` | Do not call set multiple times |
| `SQLXML.setCharacterStream()` | Writes via `Writer` | Must close `Writer` before JDBC execute |
| `SQLXML.setBinaryStream()` | Writes bytes | Verify charset / XML declaration |
| `SQLXML.setResult(...)` | Writes DOM/SAX/StAX `Result` | Verify driver support |
| `PreparedStatement.setSQLXML(i,x)` | Binds SQL XML value | Depends on driver and column |
| `ResultSet.getSQLXML(column)` | Retrieves XML value from row | May return `null` on SQL `NULL` |
| `SQLXML.getString()` | Reads `String` representation | May materialize entire XML |
| `SQLXML.getCharacterStream()` | Reads via `Reader` | Close stream before `free` |
| `SQLXML.getSource(...)` | Reads XML `Source` | Not secure-configured by default |
| `SQLXML.free()` | Releases `SQLXML` resources | Call inside `finally` |

### 4.1. Read/Write State Machine and Transaction Lifetime

Per the Java SE 26 Javadoc, `SQLXML` is a stateful resource:
- A newly created object from `createSQLXML` is writable yet uninitialized.
- Write methods (`setString`, `setCharacterStream`, `setBinaryStream`, `setResult`) transition the instance to **not writable**.
- Read methods (`getString`, `getCharacterStream`, `getSource`, `getBinaryStream`) can transition the instance to **not readable**.
- Never assume you can call set/get repeatedly.
- After `free()`, further read/write calls fail. Repeated `free()` calls are allowed and act as no-ops.
- `SQLXML` is scoped to the associated transaction, `ResultSet`, and `Connection`; do not retain it after closing them.

**Recommended pattern:** read `SQLXML` into a `String` or domain model while the `ResultSet` is open, then call `free()` immediately. If multiple reads are needed, read from the copied `String` rather than calling `getString()` repeatedly on the same `SQLXML`.

### 4.2. Subtle Java Version Pitfall: `close()` Added Only in Java 26

`SQLXML.free()` has existed long-term and remains supported. **`SQLXML` extends `AutoCloseable` with a default `close()` only starting in Java SE 26**, not Java 17. Because this program compiles with `javac --release 17`, `try (SQLXML x = ...)` is **incompatible**.

Portable Java 17 solution:

```java
SQLXML xml = connection.createSQLXML();
try {
    xml.setString(xmlText);
    prepared.setSQLXML(3, xml);
    prepared.executeUpdate();
} finally {
    xml.free();
}
```

This snippet assumes `connection`, `prepared`, and `xmlText`. **Keep `SQLXML` alive until after `executeUpdate`**, as drivers may read it at execution time. When targeting Java 26+ APIs, try-with-resources works via `SQLXML.close()` (which delegates to `free()`).

### 4.3. Close the `Writer` Before `setSQLXML`/Execute

```java
SQLXML value = connection.createSQLXML();
try {
    try (Writer writer = value.setCharacterStream()) {
        writer.write(xmlText);
    }
    prepared.setSQLXML(3, value);
    prepared.executeUpdate();
} finally {
    value.free();
}
```

This snippet requires `Writer` and initialized variables. The `PreparedStatement.setSQLXML` Javadoc notes an error can occur if a `Writer`/`OutputStream`/`Result` writing the XML has not been closed yet. The demo exercises this streaming path.

### 4.4. `getSource(DOMSource)` Does Not Replace XML Security

`SQLXML` `getSource`/`setResult` can leverage parser and driver optimizations, yet do not prove the default parser blocks XXE. For untrusted XML, configure DOM/SAX/StAX/XSLT security yourself rather than trusting driver defaults to disable external entities.

## 5. H2 Table Schema in the Exercise

The demo uses:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    body_xml CLOB NOT NULL
);
```

With H2 2.5.252, `Connection.createSQLXML`, `PreparedStatement.setSQLXML`, and `ResultSet.getSQLXML` execute **for real**, though `body_xml` remains a **`CLOB` storing XML text**. `CLOB` **does not** validate XML well-formedness, DTD/XSD, or XML query semantics automatically. The application must emit valid XML and parse it securely.

Connection URL:

```text
jdbc:h2:mem:jdbc_unicode_375;DB_CLOSE_DELAY=-1
```

This starts an in-memory DB **inside the test JVM**; `DB_CLOSE_DELAY=-1` keeps the database alive so a second connection can read committed data after the first commits. Username `sa` with an empty password is **strictly for local H2 testing**, never for production or network-accessible databases.

Schema DDL runs in auto-commit mode; `setAutoCommit(false)` is enabled afterward for DML transactions. **DDL commit/rollback behavior is not portable across databases**, so keep migrations separate from business transactions.

## 6. `PreparedStatement` and Unicode SQL Injection Test

Using bind parameters:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO documents(id,title,body_xml) VALUES(?,?,?)")) {
    ps.setLong(1, id);
    ps.setString(2, title);
    ps.setSQLXML(3, xml);
    ps.executeUpdate();
}
```

Snippet. `PreparedStatement` treats user text strictly as a **parameter value**, never SQL syntax. The demo inserts the malicious-looking title:

```text
O'Connor'); DROP TABLE documents; -- 東京
```

then reads back the exact title and XML while confirming the table remains intact. **SQL placeholders cannot substitute for table or column identifiers**; dynamic identifiers must be allowlisted rather than concatenated from user input.

**Distinction:** SQL parameterization defeats SQL injection, while `XMLStreamWriter.writeCharacters` defeats XML markup injection. You need **both**.

## 7. Secure XML Parsing: Blocking DTDs, XXE, and XML Bombs

The demo reads the `SQLXML` `String` and configures `DocumentBuilderFactory` with:
- `XMLConstants.FEATURE_SECURE_PROCESSING=true`.
- `disallow-doctype-decl=true`.
- External general and parameter entities **false**.
- `ACCESS_EXTERNAL_DTD=""`, `ACCESS_EXTERNAL_SCHEMA=""`.
- `XIncludeAware=false`, `ExpandEntityReferences=false`.
- `EntityResolver` rejecting external lookups.
- `ErrorHandler` throwing parse errors instead of printing payloads.
- A length cap of 64,000 UTF-16 units **for the fixture**.

```java
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
f.setNamespaceAware(true);
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl", true);
f.setFeature(
    "http://xml.org/sax/features/external-general-entities", false);
f.setFeature(
    "http://xml.org/sax/features/external-parameter-entities", false);
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);
```

This is a configuration snippet; the full file creates `newDocumentBuilder`, a deny-all resolver, an error handler, and calls `parse`. If a parser provider rejects an essential security feature, **fail closed** instead of catching and parsing insecurely.

**Verified tests:** rejects `DOCTYPE` with internal entities, external file entities, malformed XML, and oversized inputs. No external files are read and no HTTP sockets are opened. A 64 KB cap **does not replace** depth, event, time, or memory budgets for large XML; production needs additional guards.

## 8. JDBC Transactions and Resource Ownership

`Connection` typically defaults to auto-commit. For multi-statement DML, manage transactions explicitly:

```java
try (Connection con = dataSource.getConnection()) {
    con.setAutoCommit(false);
    try {
        // PreparedStatement DML operations.
        con.commit();
    } catch (SQLException primary) {
        try {
            con.rollback();
        } catch (SQLException secondary) {
            primary.addSuppressed(secondary);
        }
        throw primary;
    }
}
```

This is a **snippet** requiring `DataSource` and DML logic. With framework transaction managers, coordinate properly to avoid unintended commits/rollbacks.

**Cleanup:** close `Connection`, `PreparedStatement`, and `ResultSet` with try-with-resources; call `SQLXML.free()` inside `finally` when targeting Java 17.

**Rollback failure:** preserve the primary `SQLException` and attach any rollback failure via `addSuppressed`. After a connection failure, the connection may be broken; discard or reopen it via pool policy.

**Commit timeout:** if the connection drops during or right after `COMMIT`, the outcome is **ambiguous**: the DB may or may not have committed. Never blindly replay `INSERT`s, payments, or emails; use idempotency keys, reconcile state after reconnecting, and retry an entire transaction only when business-safe.

## 9. Classifying `SQLException`: Subtype First, `SQLState` Second

`SQLException` exposes:
- `getSQLState()` — `SQLState` code (X/Open or SQL:2003), may be `null`.
- `getErrorCode()` — vendor-specific integer, non-portable.
- `getNextException()` — chained JDBC exception list.
- `getCause()` — Java `Throwable` cause, distinct from `getNextException`.
- `getSuppressed()` — cleanup, rollback, and try-with-resources failures.
- `getMessage()` — human-readable text; never regex-parse it as a classifier.

### 9.1. Current Exception Hierarchy

| Java Exception | Meaning | Appropriate Handling |
| --- | --- | --- |
| `SQLTimeoutException` | Extends `SQLTransientException`; timeout | Check cancellation/outcome before retrying |
| `SQLTransientConnectionException` | Temporary connection failure | Reconnect if safe |
| `SQLTransactionRollbackException` | Serialization/deadlock rollback | Bounded retry of **entire transaction** |
| `SQLTransientException` | Generic transient failure | Evaluate idempotency and context |
| `SQLRecoverableException` | Extends **`SQLException` directly** | At minimum close connection and obtain a fresh one |
| `SQLNonTransientConnectionException` | Connection requires corrective action | Do not retry blindly |
| `SQLIntegrityConstraintViolationException` | PK/unique/FK/check violation | Conflict or reconcile idempotency |
| `SQLDataException` | Data conversion/truncation error | Fix payload/schema |
| `SQLInvalidAuthorizationSpecException` | Credentials/permissions error | Fix config/roles |
| `SQLSyntaxErrorException` | SQL syntax/access rule violation | Fix query/schema |
| `SQLFeatureNotSupportedException` | Driver lacks optional JDBC feature | Change driver/DB/code path |
| `SQLNonTransientException` | Generic non-transient failure | Fix root cause |
| `BatchUpdateException` | Partial batch results | Inspect update counts |
| `SQLWarning` | Warning subtype of `SQLException` | Do not assume the operation failed |

**Crucial:** check `SQLTimeoutException` before `SQLTransientException` so timeout classification is not lost. `SQLRecoverableException` is **not** a transient subtype. It requires a recovery step — at least closing the broken connection and acquiring a new one before considering retrying the entire transaction.

### 9.2. `SQLState` Classes

| `SQLState` prefix | Class semantics | Examples |
| --- | --- | --- |
| `08` | Connection exception | `08006` |
| `40` | Transaction rollback | `40001`, `40P01` |
| `23` | Integrity constraint | `23505` |
| `22` | Data exception | `22001` |
| `28` | Invalid authorization | `28000` |
| `42` | Syntax/access rule | `42601` |
| `0A` | Feature not supported | `0A000` |

The source classifier **checks subclasses first** and falls back to the **first two characters** of `SQLState`. Unrecognized states map to `UNKNOWN` rather than guessing a retry. `SQLState` can be `null`, conventions vary per `DatabaseMetaData.getSQLStateType()`, and vendor-specific codes often need custom mappings.

**Timeouts have no single standard `SQLState`** per `SQLTimeoutException` Javadoc; drivers may report `HYT00` or other codes. `SQLState` `57014` indicates query cancellation from various causes and is **insufficient** to assume a timeout or safe retry. The fixture verifies `SQLException("cancelled","57014")` classifies as `UNKNOWN`.

## 10. Retry Policies Must Not Rely Solely on Class Names

| Classifier Kind | Safe Default |
| --- | --- |
| `QUERY_TIMEOUT` | Inspect outcome; do not replay non-idempotent writes |
| `TRANSIENT_CONNECTION` | Reconnect/health-check + inspect transaction state |
| `RECOVER_CONNECTION` | Close old connection, acquire fresh one, consider full transaction |
| `TRANSACTION_RETRY` | Bounded whole-transaction retry with idempotency + backoff |
| `INTEGRITY` | Domain conflict or reconcile idempotency key |
| `DATA` | Fix payload/column mapping |
| `AUTHENTICATION` | Fix credentials/permissions |
| `SQL_SYNTAX` | Fix query/schema/access rules |
| `UNSUPPORTED` | Use supported API or swap driver/schema |
| `TRANSIENT_OTHER` | Verify retryable context |
| `NON_TRANSIENT_OTHER` | Fix root cause; do not spam retries |
| `UNKNOWN` | Diagnostics/escalation; no automatic retry |

**Never assume "`SQLTransientException` is always safe to retry"** for payments, `INSERT`s lacking idempotency keys, webhooks/emails, or `COMMIT`s with unknown outcomes. Enforce attempt caps, backoff/jitter, and circuit breakers. Use a transactional outbox when external side effects must match DB state.

For `SQLRecoverableException`, Javadoc requires at least closing the current connection, acquiring a new one, and retrying the **entire transaction/branch** when safe; never re-run a statement on a connection marked broken.

On duplicate primary key errors, never retry the exact payload infinitely. If the key is an idempotency token, inspect the existing record before confirming the outcome rather than returning success blindly on `SQLState` `23`.

## 11. `SQLException` Chains, `SQLWarning`, and `BatchUpdateException`

`getNextException()` differs from Java's `getCause()`; `getSuppressed()` can hold rollback failures. A `diagnosticChain(SQLException)` helper should collect bounded entries recording exception class, `SQLState`, vendor code, and correlation/operation IDs — never raw XML, SQL values, or credentials.

`SQLWarning` extends `SQLException`, yet is retrieved via `getWarnings()` after operations that may have succeeded. Do not turn every warning into a fatal error; inspect warnings affecting data fidelity per driver policy.

`BatchUpdateException` provides `getUpdateCounts()`/`getLargeUpdateCounts()`; drivers may stop at the first failure or continue past failed items. `Statement.EXECUTE_FAILED` indicates an item failure in the batch, while `Statement.SUCCESS_NO_INFO` means success with unknown row count. Never retry an entire batch blindly if earlier items already committed or triggered side effects.

## 12. Complete Program — Java 17 + H2 `SQLXML`

`JdbcUnicodeSqlXmlDemo.java` below was **compiled and run on OpenJDK 24** against a **real** H2 database via `DriverManager`. No mocked interfaces, no network listeners, no external database modifications.

Features demonstrated:
1. Unicode titles combining Vietnamese, Japanese, emojis, `&`/`<`, and quotes.
2. Explicit UTF-8 roundtrips, code points vs code units, and NFC idempotence.
3. StAX XML writer and secure DOM parser rejecting `DOCTYPE`/XXE.
4. 13-kind exception classifier by subtype/`SQLState`/vendor code, chained exceptions, warnings, and batches.
5. JDBC connection/metadata, H2 schema creation, and manual DML transactions.
6. `Connection.createSQLXML`, `SQLXML.setString`, `PreparedStatement.setSQLXML`.
7. `ResultSet.getSQLXML`, `getString`, `SQLXML.free`, and semantic XML parsing.
8. Duplicate primary key and rollback preserving committed rows.
9. Streaming `SQLXML` `setCharacterStream` closing the `Writer` before `INSERT`.
10. Unicode SQL-injection-style title bound via `PreparedStatement`, leaving the table intact.
11. Cross-connection readback of committed rows and JDBC resource cleanup.
12. **77/77 PASS** initially and across four additional runs, 77/77 each time.

### 12.1. File `JdbcUnicodeSqlXmlDemo.java`


```java
import java.io.StringReader;
import java.io.StringWriter;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLIntegrityConstraintViolationException;
import java.sql.SQLInvalidAuthorizationSpecException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLNonTransientException;
import java.sql.SQLRecoverableException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;
import java.sql.SQLWarning;
import java.sql.SQLXML;
import java.sql.Statement;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.stream.XMLOutputFactory;
import javax.xml.stream.XMLStreamWriter;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class JdbcUnicodeSqlXmlDemo {
    private static int passed;
    private static final String URL =
            "jdbc:h2:mem:jdbc_unicode_375;DB_CLOSE_DELAY=-1";
    private static final String TITLE =
            "Tiếng Việt: Hà Nội, 東京, 👩🏽‍💻 & <chào> \"thử\"";
    private static final String NOTE =
            "Đường phố 🌸, café, một ký tự < và dấu &.";

    enum Kind {
        QUERY_TIMEOUT,
        TRANSIENT_CONNECTION,
        RECOVER_CONNECTION,
        NON_TRANSIENT_CONNECTION,
        TRANSACTION_RETRY,
        INTEGRITY,
        DATA,
        AUTHENTICATION,
        SQL_SYNTAX,
        UNSUPPORTED,
        TRANSIENT_OTHER,
        NON_TRANSIENT_OTHER,
        UNKNOWN
    }

    static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    static boolean throwsLike(Class<? extends Throwable> expected,
                              Checked action) {
        try {
            action.run();
            return false;
        } catch (Throwable t) {
            if (!expected.isInstance(t)) {
                throw new AssertionError("Unexpected error " + t, t);
            }
            return true;
        }
    }

    @FunctionalInterface
    interface Checked {
        void run() throws Exception;
    }

    static Kind classify(SQLException e) {
        // Specific subclass checks FIRST: timeout extends transient.
        if (e instanceof SQLTimeoutException)
            return Kind.QUERY_TIMEOUT;
        if (e instanceof SQLRecoverableException)
            return Kind.RECOVER_CONNECTION;
        if (e instanceof SQLTransientConnectionException)
            return Kind.TRANSIENT_CONNECTION;
        if (e instanceof SQLNonTransientConnectionException)
            return Kind.NON_TRANSIENT_CONNECTION;
        if (e instanceof SQLTransactionRollbackException)
            return Kind.TRANSACTION_RETRY;
        if (e instanceof SQLIntegrityConstraintViolationException)
            return Kind.INTEGRITY;
        if (e instanceof SQLDataException)
            return Kind.DATA;
        if (e instanceof SQLInvalidAuthorizationSpecException)
            return Kind.AUTHENTICATION;
        if (e instanceof SQLSyntaxErrorException)
            return Kind.SQL_SYNTAX;
        if (e instanceof SQLFeatureNotSupportedException)
            return Kind.UNSUPPORTED;

        // SQLState prefix is a fallback, not a universal retry policy.
        String state = e.getSQLState();
        if (state != null && state.length() >= 2) {
            return switch (state.substring(0, 2)) {
                case "08" -> Kind.RECOVER_CONNECTION;
                case "40" -> Kind.TRANSACTION_RETRY;
                case "23" -> Kind.INTEGRITY;
                case "22" -> Kind.DATA;
                case "28" -> Kind.AUTHENTICATION;
                case "42" -> Kind.SQL_SYNTAX;
                case "0A" -> Kind.UNSUPPORTED;
                default -> fallback(e);
            };
        }
        return fallback(e);
    }

    private static Kind fallback(SQLException e) {
        if (e instanceof SQLTransientException)
            return Kind.TRANSIENT_OTHER;
        if (e instanceof SQLNonTransientException)
            return Kind.NON_TRANSIENT_OTHER;
        return Kind.UNKNOWN;
    }

    static List<String> diagnosticChain(SQLException e) {
        List<String> result = new ArrayList<>();
        Set<SQLException> seen = new HashSet<>();
        for (SQLException current = e;
             current != null && seen.add(current) && result.size() < 16;
             current = current.getNextException()) {
            result.add(current.getClass().getSimpleName()
                    + "|" + String.valueOf(current.getSQLState())
                    + "|" + current.getErrorCode());
        }
        return List.copyOf(result);
    }

    static String buildXml(String title, String note) throws Exception {
        StringWriter sink = new StringWriter();
        XMLStreamWriter writer =
                XMLOutputFactory.newFactory().createXMLStreamWriter(sink);
        try {
            // XML declaration encoding is intentionally omitted:
            // this output is a Java String, not a UTF-8 byte stream.
            writer.writeStartElement("document");
            writer.writeAttribute("locale", "vi-VN");
            writer.writeStartElement("title");
            writer.writeCharacters(title);
            writer.writeEndElement();
            writer.writeStartElement("note");
            writer.writeCharacters(note);
            writer.writeEndElement();
            writer.writeEndElement();
            writer.writeEndDocument();
            writer.flush();
        } finally {
            writer.close();
        }
        return sink.toString();
    }

    static Document parseXmlSecurely(String xml) throws Exception {
        if (xml.length() > 64_000)
            throw new IllegalArgumentException("XML too large");
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        factory.setFeature(
                "http://xml.org/sax/features/external-general-entities",
                false);
        factory.setFeature(
                "http://xml.org/sax/features/external-parameter-entities",
                false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        DocumentBuilder builder = factory.newDocumentBuilder();
        builder.setEntityResolver((publicId, systemId) -> {
            throw new SAXException("External DTD/entities forbidden");
        });
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void error(SAXParseException e) throws SAXException {
                throw e;
            }
            @Override
            public void fatalError(SAXParseException e)
                    throws SAXException {
                throw e;
            }
        });
        return builder.parse(new InputSource(new StringReader(xml)));
    }

    static String text(Document document, String localName) {
        return document.getDocumentElement()
                .getElementsByTagName(localName)
                .item(0)
                .getTextContent();
    }

    static void testPureUnicodeAndXml() throws Exception {
        check("utf8-roundtrip-title",
                TITLE.equals(new String(TITLE.getBytes(
                        StandardCharsets.UTF_8), StandardCharsets.UTF_8)));
        check("unicode-has-supplementary-codepoints",
                TITLE.codePointCount(0, TITLE.length()) < TITLE.length());
        check("unicode-nfc-idempotent",
                Normalizer.normalize(
                        Normalizer.normalize(TITLE, Normalizer.Form.NFC),
                        Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                                TITLE, Normalizer.Form.NFC)));
        String xml = buildXml(TITLE, NOTE);
        check("xml-escapes-ampersand", xml.contains("&amp;"));
        check("xml-escapes-less-than", xml.contains("&lt;"));
        check("xml-has-locale", xml.contains("locale=\"vi-VN\""));
        Document doc = parseXmlSecurely(xml);
        check("safe-xml-title-unchanged",
                TITLE.equals(text(doc, "title")));
        check("safe-xml-note-unchanged",
                NOTE.equals(text(doc, "note")));
        check("safe-xml-document-root",
                "document".equals(
                        doc.getDocumentElement().getTagName()));
        check("safe-parser-rejects-doctype",
                throwsLike(SAXException.class,
                        () -> parseXmlSecurely(
                                "<!DOCTYPE document [<!ENTITY x 'BAD'>]>"
                                + "<document><title>&x;</title></document>")));
        check("safe-parser-rejects-external-entity",
                throwsLike(SAXException.class,
                        () -> parseXmlSecurely(
                                "<!DOCTYPE document [<!ENTITY x SYSTEM "
                                + "'file:///no/such/file'>]>"
                                + "<document><title>&x;</title></document>")));
        check("safe-parser-rejects-malformed-xml",
                throwsLike(SAXException.class,
                        () -> parseXmlSecurely("<document><title>x</document>")));
        check("safe-parser-rejects-size-limit",
                throwsLike(IllegalArgumentException.class,
                        () -> parseXmlSecurely("<x>" + "a".repeat(64_001)
                                + "</x>")));
    }

    static void testClassification() throws Exception {
        check("classify-timeout-before-transient",
                classify(new SQLTimeoutException("timeout", "HYT00", 101))
                        == Kind.QUERY_TIMEOUT);
        check("classify-recoverable",
                classify(new SQLRecoverableException("reconnect", "08006"))
                        == Kind.RECOVER_CONNECTION);
        check("classify-transient-connection",
                classify(new SQLTransientConnectionException("retry", "08001"))
                        == Kind.TRANSIENT_CONNECTION);
        check("classify-nontransient-connection",
                classify(new SQLNonTransientConnectionException("closed", "08003"))
                        == Kind.NON_TRANSIENT_CONNECTION);
        check("classify-transaction-rollback",
                classify(new SQLTransactionRollbackException("deadlock", "40001"))
                        == Kind.TRANSACTION_RETRY);
        check("classify-integrity",
                classify(new SQLIntegrityConstraintViolationException(
                        "duplicate", "23505")) == Kind.INTEGRITY);
        check("classify-invalid-data",
                classify(new SQLDataException("bad", "22001"))
                        == Kind.DATA);
        check("classify-authentication",
                classify(new SQLInvalidAuthorizationSpecException(
                        "denied", "28000")) == Kind.AUTHENTICATION);
        check("classify-syntax",
                classify(new SQLSyntaxErrorException("syntax", "42601"))
                        == Kind.SQL_SYNTAX);
        check("classify-feature-unsupported",
                classify(new SQLFeatureNotSupportedException("no XML","0A000"))
                        == Kind.UNSUPPORTED);
        check("classify-general-transient",
                classify(new SQLTransientException("try again"))
                        == Kind.TRANSIENT_OTHER);
        check("classify-general-nontransient",
                classify(new SQLNonTransientException("fix request"))
                        == Kind.NON_TRANSIENT_OTHER);
        check("classify-state-08-fallback",
                classify(new SQLException("lost", "08006"))
                        == Kind.RECOVER_CONNECTION);
        check("classify-state-40-fallback",
                classify(new SQLException("rollback", "40P01"))
                        == Kind.TRANSACTION_RETRY);
        check("classify-state-23-fallback",
                classify(new SQLException("duplicate", "23505"))
                        == Kind.INTEGRITY);
        check("classify-state-22-fallback",
                classify(new SQLException("too long", "22001"))
                        == Kind.DATA);
        check("classify-state-28-fallback",
                classify(new SQLException("auth", "28000"))
                        == Kind.AUTHENTICATION);
        check("classify-state-42-fallback",
                classify(new SQLException("syntax", "42601"))
                        == Kind.SQL_SYNTAX);
        check("classify-state-0A-fallback",
                classify(new SQLException("feature", "0A000"))
                        == Kind.UNSUPPORTED);
        check("classify-unknown-null-state",
                classify(new SQLException("unknown"))
                        == Kind.UNKNOWN);
        check("classify-unknown-other-state",
                classify(new SQLException("unknown", "ZZ999"))
                        == Kind.UNKNOWN);
        check("query-cancellation-not-unconditionally-timeout",
                classify(new SQLException("cancelled", "57014"))
                        == Kind.UNKNOWN);
        check("classify-specific-override-sqlstate",
                classify(new SQLIntegrityConstraintViolationException(
                        "driver subclass wins", "ZZ999"))
                        == Kind.INTEGRITY);
        SQLException outer = new SQLException("outer", "08006", 700);
        outer.setNextException(new SQLDataException("nested", "22001", 701));
        check("next-exception-linked",
                outer.getNextException() instanceof SQLDataException);
        check("diagnostics-contains-two",
                diagnosticChain(outer).size() == 2);
        check("diagnostics-root-state-and-code",
                diagnosticChain(outer).get(0).equals(
                        "SQLException|08006|700"));
        check("diagnostics-chained-state-and-code",
                diagnosticChain(outer).get(1).equals(
                        "SQLDataException|22001|701"));
        SQLWarning warning = new SQLWarning("warning", "01000");
        check("sqlwarning-is-sqlexception-subclass",
                warning instanceof SQLException);
        check("sqlwarning-class01",
                warning.getSQLState().startsWith("01"));
        BatchUpdateException batch = new BatchUpdateException(
                "batch", "23505", 10, new int[]{1, 1, Statement.EXECUTE_FAILED});
        check("batch-update-exception-counts",
                batch.getUpdateCounts().length == 3);
        check("batch-update-sqlstate",
                batch.getSQLState().equals("23505"));
        check("batch-update-state-fallback",
                classify(batch) == Kind.INTEGRITY);
    }

    static void initSchema(Connection connection) throws SQLException {
        try (Statement statement = connection.createStatement()) {
            statement.execute("""
                    CREATE TABLE documents (
                        id BIGINT PRIMARY KEY,
                        title VARCHAR(200) NOT NULL,
                        body_xml CLOB NOT NULL
                    )
                    """);
        }
    }

    static int insert(Connection connection, long id,
                      String title, String xml) throws SQLException {
        // SQLXML is transaction-scoped. Java 17: always call free();
        // SQLXML.close()/AutoCloseable support was added only in Java 26.
        SQLXML toBind = connection.createSQLXML();
        try {
            toBind.setString(xml);
            try (PreparedStatement insert = connection.prepareStatement(
                    "INSERT INTO documents(id,title,body_xml) VALUES(?,?,?)")) {
                insert.setQueryTimeout(5);
                insert.setLong(1, id);
                insert.setString(2, title);
                insert.setSQLXML(3, toBind);
                return insert.executeUpdate();
            }
        } finally {
            toBind.free();
        }
    }

    static String[] read(Connection c, long id) throws Exception {
        try (PreparedStatement ps = c.prepareStatement(
                "SELECT title,body_xml FROM documents WHERE id=?")) {
            ps.setQueryTimeout(5);
            ps.setLong(1, id);
            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next())
                    throw new AssertionError("Missing id " + id);
                String title = rows.getString("title");
                SQLXML readXml = rows.getSQLXML("body_xml");
                if (readXml == null)
                    throw new AssertionError("Unexpected NULL XML");
                String xml;
                try {
                    xml = readXml.getString();
                } finally {
                    readXml.free();
                }
                if (rows.next())
                    throw new AssertionError("Unexpected duplicate id");
                return new String[] {title, xml};
            }
        }
    }

    static void testRealJdbc() throws Exception {
        try (Connection connection =
                DriverManager.getConnection(URL, "sa", "")) {
            DatabaseMetaData meta = connection.getMetaData();
            check("real-h2-jdbc-driver-connected",
                    "H2".equals(meta.getDatabaseProductName()));
            check("database-transaction-support",
                    meta.supportsTransactions());
            check("connection-default-autocommit",
                    connection.getAutoCommit());
            initSchema(connection); // DDL stays separate from DML transaction.

            connection.setAutoCommit(false);
            check("explicit-transaction-enabled",
                    !connection.getAutoCommit());
            String xml = buildXml(TITLE, NOTE);
            try {
                check("prepared-sqlxml-insert-one-row",
                        insert(connection, 1L, TITLE, xml) == 1);
                connection.commit();
            } catch (SQLException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }

            String[] read = read(connection, 1L);
            check("db-unicode-varchar-preserved",
                    TITLE.equals(read[0]));
            Document doc = parseXmlSecurely(read[1]);
            check("db-sqlxml-xml-title-preserved",
                    TITLE.equals(text(doc, "title")));
            check("db-sqlxml-xml-note-preserved",
                    NOTE.equals(text(doc, "note")));
            check("db-sqlxml-root-preserved",
                    "document".equals(doc.getDocumentElement().getTagName()));

            SQLXML scratch = connection.createSQLXML();
            check("sqlxml-instance-created", scratch != null);
            try {
                scratch.setString(xml);
                check("sqlxml-write-then-read-at-most-once",
                        scratch.getString() != null);
            } finally {
                scratch.free();
            }
            check("sqlxml-rejects-use-after-free",
                    throwsLike(SQLException.class, scratch::getString));
            scratch.free();
            check("sqlxml-free-is-idempotent",
                    throwsLike(SQLException.class, scratch::getString));

            try {
                insert(connection, 1L, TITLE, xml);
                throw new AssertionError("Duplicate PK unexpectedly accepted");
            } catch (SQLException expected) {
                check("db-duplicate-pk-sqlstate-23",
                        expected.getSQLState() != null
                                && expected.getSQLState().startsWith("23"));
                check("db-duplicate-pk-classified-integrity",
                        classify(expected) == Kind.INTEGRITY);
                check("db-duplicate-pk-has-vendor-code",
                        expected.getErrorCode() != 0);
                connection.rollback();
            }
            check("db-rollback-keeps-committed-row",
                    read(connection, 1L)[0].equals(TITLE));

            try {
                check("prepared-second-row-insert",
                        insert(connection, 2L, "Sẽ rollback", xml) == 1);
                connection.rollback();
            } catch (SQLException failure) {
                connection.rollback();
                throw failure;
            }
            check("db-rolled-back-row-not-visible",
                    noRow(connection, 2L));
            check("db-original-row-still-present",
                    !noRow(connection, 1L));
            // SQLXML streaming path: writer must be closed before setSQLXML.
            String textWithQuotes =
                    "O'Connor'); DROP TABLE documents; -- 東京";
            String dangerousXml = buildXml(textWithQuotes, NOTE);
            SQLXML xmlStreamed = connection.createSQLXML();
            try {
                try (Writer writer = xmlStreamed.setCharacterStream()) {
                    writer.write(dangerousXml);
                }
                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO documents(id,title,body_xml) VALUES(?,?,?)")) {
                    insert.setLong(1, 3L);
                    insert.setString(2, textWithQuotes);
                    insert.setSQLXML(3, xmlStreamed);
                    check("db-sqlxml-writer-stream-insert",
                            insert.executeUpdate() == 1);
                }
            } finally {
                xmlStreamed.free();
            }
            connection.commit();
            check("prepared-statement-defeats-sql-injection",
                    textWithQuotes.equals(read(connection, 3L)[0]));
            check("db-xml-stream-title-roundtrip",
                    textWithQuotes.equals(text(
                            parseXmlSecurely(read(connection, 3L)[1]),
                            "title")));
            check("db-xml-stream-note-roundtrip",
                    NOTE.equals(text(
                            parseXmlSecurely(read(connection, 3L)[1]),
                            "note")));
            try (Connection second =
                    DriverManager.getConnection(URL, "sa", "")) {
                check("other-connection-sees-committed-title",
                        TITLE.equals(read(second, 1L)[0]));
                check("other-connection-sees-committed-xml",
                        TITLE.equals(text(
                                parseXmlSecurely(read(second, 1L)[1]),
                                "title")));
                check("other-connection-sees-committed-stream-row",
                        textWithQuotes.equals(read(second, 3L)[0]));
            }

            try (PreparedStatement ps = connection.prepareStatement(
                    "SELECT title FROM documents WHERE id=?")) {
                ps.setLong(1, 1L);
                try (ResultSet rs = ps.executeQuery()) {
                    check("db-resultset-has-one-row", rs.next());
                    check("db-resultset-title-roundtrip",
                            TITLE.equals(rs.getString(1)));
                    check("db-resultset-no-extra-row", !rs.next());
                }
            }
            PreparedStatement closed =
                    connection.prepareStatement("SELECT 1");
            closed.close();
            check("db-preparedstatement-reports-closed",
                    closed.isClosed());
            connection.commit();
            check("database-connection-still-open-before-close",
                    !connection.isClosed());
        }
    }

    static boolean noRow(Connection connection, long id)
            throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT id FROM documents WHERE id=?")) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                return !rs.next();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        testPureUnicodeAndXml();
        testClassification();
        testRealJdbc();
        System.out.println("passed=" + passed);
    }
}
```

### 12.2. Installing the H2 Driver for the Exercise

H2 2.5.252 is H2's 2026-09 release. Place `h2-2.5.252.jar` (the sole dependency) in the same directory as the source; official artifact on Maven Central:

```text
https://repo.maven.apache.org/maven2/com/h2database/h2/2.5.252/h2-2.5.252.jar
```

Maven dependency for `test` scope:

```xml
<dependency>
  <groupId>com.h2database</groupId>
  <artifactId>h2</artifactId>
  <version>2.5.252</version>
  <scope>test</scope>
</dependency>
```

Production needs properly versioned JDBC driver/runtime dependencies, a connection pool, and securely managed credentials; passwordless H2 user `sa` is purely an in-memory test setup.

### 12.3. Running on Windows PowerShell

```powershell
javac --release 17 -encoding UTF-8 -cp h2-2.5.252.jar JdbcUnicodeSqlXmlDemo.java
java -cp ".;h2-2.5.252.jar" JdbcUnicodeSqlXmlDemo
```

Windows classpath separates entries with `;`.

### 12.4. Running on Linux/macOS

```bash
javac --release 17 -encoding UTF-8 -cp h2-2.5.252.jar JdbcUnicodeSqlXmlDemo.java
java -cp ".:h2-2.5.252.jar" JdbcUnicodeSqlXmlDemo
```

POSIX classpaths use `:`. Forgetting the driver JAR produces "No suitable driver"; that is not a `SQLXML`/Unicode bug.

### 12.5. Verified Stdout

```text
PASS utf8-roundtrip-title
PASS unicode-has-supplementary-codepoints
PASS unicode-nfc-idempotent
PASS xml-escapes-ampersand
PASS xml-escapes-less-than
PASS xml-has-locale
PASS safe-xml-title-unchanged
PASS safe-xml-note-unchanged
PASS safe-xml-document-root
PASS safe-parser-rejects-doctype
PASS safe-parser-rejects-external-entity
PASS safe-parser-rejects-malformed-xml
PASS safe-parser-rejects-size-limit
PASS classify-timeout-before-transient
PASS classify-recoverable
PASS classify-transient-connection
PASS classify-nontransient-connection
PASS classify-transaction-rollback
PASS classify-integrity
PASS classify-invalid-data
PASS classify-authentication
PASS classify-syntax
PASS classify-feature-unsupported
PASS classify-general-transient
PASS classify-general-nontransient
PASS classify-state-08-fallback
PASS classify-state-40-fallback
PASS classify-state-23-fallback
PASS classify-state-22-fallback
PASS classify-state-28-fallback
PASS classify-state-42-fallback
PASS classify-state-0A-fallback
PASS classify-unknown-null-state
PASS classify-unknown-other-state
PASS query-cancellation-not-unconditionally-timeout
PASS classify-specific-override-sqlstate
PASS next-exception-linked
PASS diagnostics-contains-two
PASS diagnostics-root-state-and-code
PASS diagnostics-chained-state-and-code
PASS sqlwarning-is-sqlexception-subclass
PASS sqlwarning-class01
PASS batch-update-exception-counts
PASS batch-update-sqlstate
PASS batch-update-state-fallback
PASS real-h2-jdbc-driver-connected
PASS database-transaction-support
PASS connection-default-autocommit
PASS explicit-transaction-enabled
PASS prepared-sqlxml-insert-one-row
PASS db-unicode-varchar-preserved
PASS db-sqlxml-xml-title-preserved
PASS db-sqlxml-xml-note-preserved
PASS db-sqlxml-root-preserved
PASS sqlxml-instance-created
PASS sqlxml-write-then-read-at-most-once
PASS sqlxml-rejects-use-after-free
PASS sqlxml-free-is-idempotent
PASS db-duplicate-pk-sqlstate-23
PASS db-duplicate-pk-classified-integrity
PASS db-duplicate-pk-has-vendor-code
PASS db-rollback-keeps-committed-row
PASS prepared-second-row-insert
PASS db-rolled-back-row-not-visible
PASS db-original-row-still-present
PASS db-sqlxml-writer-stream-insert
PASS prepared-statement-defeats-sql-injection
PASS db-xml-stream-title-roundtrip
PASS db-xml-stream-note-roundtrip
PASS other-connection-sees-committed-title
PASS other-connection-sees-committed-xml
PASS other-connection-sees-committed-stream-row
PASS db-resultset-has-one-row
PASS db-resultset-title-roundtrip
PASS db-resultset-no-extra-row
PASS db-preparedstatement-reports-closed
PASS database-connection-still-open-before-close
passed=77
```

**Validation:** `javac --release 17` PASS; OpenJDK 24 + H2 2.5.252 **77/77 PASS**, plus **4 independent JVM runs** achieving **77/77 PASS** each. A fresh H2 in-memory DB is created per process with zero network connections or user data.

## 13. Understanding the Test Results

| Assertion | What Was Proven |
| --- | --- |
| `utf8-roundtrip-title` | Java Unicode `String` → UTF-8 bytes → `String` matches |
| `unicode-has-supplementary-codepoints` | Non-BMP characters use surrogate pairs |
| `xml-escapes-ampersand`, `xml-escapes-less-than` | StAX writer produces well-formed XML |
| `safe-parser-rejects-doctype` | Rejects `DOCTYPE` |
| `safe-parser-rejects-external-entity` | Blocks external XML entities |
| `safe-parser-rejects-malformed-xml` | Parser detects syntax errors |
| `classify-timeout-before-transient` | `SQLTimeout` checked before `SQLTransient` |
| `classify-recoverable` | `SQLRecoverable` classified distinctly |
| `classify-state-23-fallback` | `SQLState` class 23 fallback |
| `query-cancellation-not-unconditionally-timeout` | Does not blindly treat `57014` as timeout |
| `diagnostics-chained-state-and-code` | JDBC next-exception chain preserved |
| `real-h2-jdbc-driver-connected` | Real JDBC database, not mocked |
| `prepared-sqlxml-insert-one-row` | `createSQLXML/setSQLXML` actually persists |
| `db-sqlxml-xml-title-preserved` | XML Unicode roundtrip |
| `sqlxml-rejects-use-after-free` | `SQLXML` resource invalid after `free` |
| `db-duplicate-pk-classified-integrity` | DB duplicate PK matches `SQLState` class |
| `db-rolled-back-row-not-visible` | Real DML rollback |
| `db-sqlxml-writer-stream-insert` | Streaming `Writer` closed before execute |
| `prepared-statement-defeats-sql-injection` | SQL-like text stays a bound value |
| `other-connection-sees-committed-xml` | Commit visible from a second connection |
| `db-preparedstatement-reports-closed` | JDBC resource cleanup |

**Test limitations:** H2 `CLOB` supports `SQLXML` mapping without native XML constraints, XPath, or indexing. The H2 run does not verify PostgreSQL/SQL Server JDBC drivers, network failover, JTA/XA, production TLS, connection pooling, or performance.

## 14. Porting to PostgreSQL Native XML

PostgreSQL has a native `xml` type, unlike H2's `CLOB` column. Reference DDL for PostgreSQL (not executed in the fixture):

```sql
CREATE TABLE documents (
  id BIGINT PRIMARY KEY,
  title TEXT NOT NULL,
  body_xml XML NOT NULL
);
```

PostgreSQL's native `XML` type **validates XML well-formedness**, though per PostgreSQL docs it **does not perform DTD/XSD schema validation automatically**. When schema validation is required, add application-level validation with secure parser configuration. PostgreSQL distinguishes XML "document" and "content" forms, and session XML options affect conversions. Client/server XML charset handling can normalize encoding declarations, so do not require verbatim lexical XML string equality after a DB roundtrip — verify **parsed semantic content**.

When migrating from H2 to PostgreSQL:
1. Test against a real PostgreSQL server and `pgJDBC` driver.
2. Use the `XML` column type and verify `setSQLXML`/`getSQLXML` driver behavior.
3. Verify client/server UTF-8, XML declarations, and JDBC text/binary mappings.
4. Test duplicate `23505`, rollback `SQLState`s `40001`/`40P01`, cancellation, and timeouts.
5. Never cite H2's **77/77** pass count as proof of PostgreSQL verification.

**SQL Server:** supports native `xml` and `SQLXML` via the Microsoft JDBC Driver; documentation distinguishes readable vs writable `SQLXML` objects. Never assume a `SQLXML` read from a `ResultSet` can be passed back directly as a write parameter; create a fresh writable object from `Connection` and test against the driver.

If a driver lacks `SQLXML` support and the schema only has `CLOB`/`TEXT`, you may use `setCharacterStream`/`setString` paired with a securely configured XML parser, **if business requirements permit**. If native XML/`SQLXML` is mandatory, report unsupported rather than silently degrading.

## 15. Real-World Scenarios and Handling Decisions

### 15.1. Vietnamese/Emoji Turning into `?`

Verify the initial Java `String`, inspect intermediate encode/decode steps for explicit charsets, check DB/client/server charsets/collations, column sizes, JDBC driver conversions, and `SQLState` class `22`. Never fix this by stripping non-ASCII characters or switching blindly to `setNString`.

### 15.2. XML Failing on `&` or `<`

Replace string concatenation with an XML writer instead of trying SQL escaping. Validate XML roots, namespaces, content schemas, and DTD/XXE parser protections. Untrusted raw XML needs size and depth bounds.

### 15.3. `SQLXML` Unsupported

Catch `SQLFeatureNotSupportedException` or `SQLState` class `0A`; identify which method is unsupported (`createSQLXML`/`setSQLXML`/`getSQLXML`/`getSource`), check column types and driver version. Fall back to `CLOB` text with separate validation only if allowed; if native XML is required, switch drivers/databases or fail fast.

### 15.4. `INSERT` Timeout, Unknown `COMMIT` Outcome

Never replay non-idempotent writes. Discard/close untrustworthy connections, verify state via idempotency keys, reconciled reads, and transaction/audit logs. Retry only when business-safe with capped attempts and backoff.

### 15.5. Duplicate PK After Retry

`SQLState` `23` signals a constraint violation, not necessarily an outage. If the key is an idempotency token, inspect the existing record/payload before confirming; if genuinely conflicting, return a conflict.

### 15.6. `SQLRecoverableException` After Connection Drop

Close the broken connection, acquire a new one, and never reuse old `ResultSet`/`SQLXML`/`PreparedStatement` instances; retry only the **entire transaction** with idempotency and outcome verification.

## 16. Common Mistakes

**1. Treating a Java `String` as UTF-8 bytes.** It uses UTF-16 representation.

**2. Calling `String.getBytes()` without a charset.** Pass `StandardCharsets.UTF_8` explicitly when bytes are needed.

**3. Pre-encoding bytes to bind into a SQL text column.** Use `setString` or character streams.

**4. Assuming all Vietnamese text requires `setNString`.** Depends on schema and driver.

**5. Using `String.length` as a grapheme count.** It counts UTF-16 code units.

**6. Assuming SQL collation matches Java `equals`.** They can differ due to normalization or case folding.

**7. Concatenating raw user text into XML.** Ampersands and angle brackets break well-formedness.

**8. Assuming `PreparedStatement` escapes XML.** It handles SQL parameters only.

**9. Writing `encoding="UTF-8"` into an XML declaration while outputting a different charset.** Causes mojibake.

**10. Using a default DOM parser on untrusted XML.** Exposes XXE, SSRF, and DTD risks.

**11. Ignoring security-feature errors and parsing insecurely.** Always fail closed.

**12. Failing to cap XML size, depth, or processing time.** Leaves DoS / XML bomb vulnerabilities.

**13. Calling `getString` on a freed `SQLXML`.** The resource is invalid.

**14. Calling `setString` multiple times on one `SQLXML`.** Write state is one-shot.

**15. Assuming `getString` can be called infinitely.** Read state may be consumed on first read.

**16. Calling `free` before `PreparedStatement.executeUpdate`.** The driver may not have consumed the XML yet.

**17. Forgetting to close the `Writer` before `setSQLXML`.** JDBC may reject it.

**18. Using `try(SQLXML x=...)` in Java 17 code.** `close()`/`AutoCloseable` was added only in Java 26.

**19. Treating H2 `CLOB` as native SQL XML.** The demo merely exercises the `SQLXML` API over `CLOB`.

**20. Assuming every database validates XML against XSD/DTD automatically.** Not true.

**21. Concatenating user input into SQL text.** Use `PreparedStatement` placeholders.

**22. Using `?` for identifiers.** `PreparedStatement` cannot bind table or column names.

**23. Failing to separate DDL migrations from DML transactions.** DDL commit semantics vary across vendors.

**24. Assuming a timeout means the write did not happen.** The outcome may be unknown.

**25. Retrying every `SQLTransientException` infinitely.** Idempotency and capped retries are required.

**26. Confusing `SQLRecoverableException` as a subclass of `SQLTransientException`.** It is not.

**27. Catching `SQLTransient` before `SQLTimeout`.** Loses timeout classification.

**28. Classifying errors by exception message text.** Non-portable across vendors and locales.

**29. Confusing `SQLState` with vendor error codes.** `SQLState` is a string; vendor error code is an `int`.

**30. Treating `SQLState` `57014` as always a timeout.** It can represent other cancellations.

**31. Dropping `getNextException` and suppressed rollback errors.** Loses diagnostic context.

**32. Treating `SQLWarning` as always a statement failure.** Warnings can accompany success.

**33. Retrying an entire batch without inspecting `updateCounts`.** Risks duplicate inserts.

**34. Logging XML, SQL parameter values, or secrets in diagnostics.** Leaks sensitive data.

**35. Sharing `Connection`/`SQLXML` concurrently across threads without checking contracts.** Driver/transaction safety differs.

**36. Closing `ResultSet`/`Connection` late.** Leaks cursors, locks, and pool slots.

**37. Reporting H2 77/77 PASS as PostgreSQL 77/77 PASS.** Each vendor must be tested separately.

## 17. Practice Checklist

- [ ] JDBC driver and database versions pinned and tested.
- [ ] Schema/DB encoding supports required Unicode characters.
- [ ] `setString`/`getString` matched to character SQL columns.
- [ ] Deprecated `setUnicodeStream` avoided.
- [ ] Explicit UTF-8 used whenever converting to/from bytes.
- [ ] Collation, normalization, and column lengths validated.
- [ ] XML generated with an XML writer, never raw text concatenation.
- [ ] DOM/StAX/XML parsers configured to block `DOCTYPE`/XXE/external resources.
- [ ] XML inputs have size, depth, and time budgets.
- [ ] `SQLXML` support verified against driver and column type.
- [ ] `SQLXML` read/write lifecycle respected, calling `free` in `finally` on Java 17.
- [ ] `Writer`/`OutputStream` closed before `setSQLXML`/execute.
- [ ] `PreparedStatement` binds all user values; identifiers are allowlisted.
- [ ] Transaction commit/rollback and cleanup handled cleanly.
- [ ] Rollback failures never mask primary errors.
- [ ] `SQLState`, subtype, `vendorCode`, and `next` chain preserved in diagnostics.
- [ ] Retries allowed only when idempotent and transaction outcome is handled.
- [ ] Broken connections discarded per pool policy.
- [ ] Unsupported `SQLXML` fails explicitly when native XML is required rather than degrading silently.
- [ ] H2 tests never substituted for PostgreSQL/SQL Server integration tests.
- [ ] Raw SQL parameters, credentials, and personal XML excluded from logs.

## 18. Self-Check Questions

**1. Does a Java `String` store UTF-8 bytes?** No, UTF-16 code units.

**2. When should `StandardCharsets.UTF_8` be passed?** Whenever converting `String` to or from bytes.

**3. Should `setNString` be used for all Vietnamese text?** No, it depends on national SQL column types and the driver.

**4. What escapes `&` in XML text?** `XMLStreamWriter.writeCharacters`.

**5. What does `PreparedStatement` protect?** SQL value placeholders, not XML syntax.

**6. Where is a `SQLXML` created from?** `Connection.createSQLXML()`.

**7. How is a `SQLXML` bound?** `PreparedStatement.setSQLXML()`.

**8. How is a `SQLXML` read?** `ResultSet.getSQLXML`, then `getString`/`Source`/`Reader`.

**9. How many times can a `SQLXML` resource be read?** Never assume multiple times; read state may be consumed.

**10. How must `SQLXML` be cleaned up on Java 17?** `free()` inside `finally`.

**11. Which Java version added `SQLXML.close()`/`AutoCloseable`?** Java SE 26.

**12. In the H2 demo, what type is the XML column?** `CLOB`, not a native XML type.

**13. What should be blocked on untrusted XML?** `DOCTYPE`/XXE/external DTDs, XInclude, and resource DoS.

**14. What does `SQLTimeoutException` extend?** `SQLTransientException`.

**15. Is `SQLRecoverableException` a `SQLTransientException`?** No.

**16. What does `SQLState` `23` typically indicate?** Integrity constraint violation.

**17. What does `SQLState` `08` typically indicate?** Connection exception.

**18. Is `getErrorCode` portable?** No, it is vendor-specific.

**19. Does `SQLWarning` extend `SQLException`?** Yes, though with warning semantics.

**20. Does a timeout on `COMMIT` guarantee nothing committed?** No.

**21. On `SQLRecoverableException`, what must be done at minimum?** Close the old connection and obtain a fresh one before considering retrying the whole transaction.

**22. Did the lesson's test run against PostgreSQL?** No; real in-memory H2 2.5.252.

**23. How many assertions run per execution?** 77, across 5 JVM executions.

## 19. Current Reference Documentation

- [Oracle Java SE 26 — SQLXML](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): read/write state, lifetime, `free`, `close() since 26`.
- [Oracle Java SE 26 — Connection](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `createSQLXML`, auto-commit, commit/rollback.
- [Oracle Java SE 26 — PreparedStatement](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): `setString`, `setSQLXML`, streaming, and timeout.
- [Oracle Java SE 26 — ResultSet](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): `getSQLXML` and resource handling.
- [Oracle Java SE 26 — SQLException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): `SQLState`, vendor code, chains.
- [Oracle Java SE 26 — SQLTransientException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientException.html): transient semantics.
- [Oracle Java SE 26 — SQLNonTransientException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientException.html): non-transient errors.
- [Oracle Java SE 26 — SQLRecoverableException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html): recovery with a new connection.
- [Oracle Java SE 26 — SQLTimeoutException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTimeoutException.html): timeout and non-fixed `SQLState`.
- [Oracle Java SE 26 — SQLFeatureNotSupportedException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): optional features, class `0A`.
- [Oracle Java SE 26 — BatchUpdateException](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/BatchUpdateException.html): update counts.
- [Oracle Java SE 26 — XMLConstants](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/XMLConstants.html): external access restrictions.
- [Oracle Java SE 26 — DocumentBuilderFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): secure parser configuration.
- [Oracle Java SE 26 — XMLStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLStreamWriter.html): XML character escaping.
- [H2 Database Engine — Version 2.5.252](https://h2database.github.io/): test DB/driver release.
- [H2 JdbcConnection](https://h2database.github.io/javadoc/org/h2/jdbc/JdbcConnection.html): H2 `createSQLXML` implementation.
- [H2 JdbcResultSet](https://h2database.github.io/javadoc/org/h2/jdbc/JdbcResultSet.html): H2 `getSQLXML`.
- [PostgreSQL XML type](https://www.postgresql.org/docs/current/datatype-xml.html): native XML well-formedness, DTD/XSD limits, and encoding.
- [Microsoft JDBC Driver — Programming with SQLXML](https://learn.microsoft.com/en/sql/connect/jdbc/programming-with-sqlxml?view=sql-server-ver17): SQL Server XML driver semantics.

**Conclusion:** Accurate Unicode requires aligning Java `String`, driver encoding, and database columns; valid XML requires writer escaping and parser security; reliable `SQLXML` depends on JDBC support, read/write state, and lifetime cleanup; and resilient error handling classifies `SQLException` structurally and retries only when business-safe. This hands-on exercise ran against a real H2 database, demonstrating Unicode XML roundtrips, transactions, SQL injection resistance, and JDBC error handling while clearly separating H2 `CLOB` from native XML types in other databases.
