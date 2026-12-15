# SQLXML: getString, setString, and Processing In-Memory Data in JDBC

## 1. Lesson Objectives

Some Java applications store XML structures in columns of SQL type `XML`: documents, schema-validated configurations, integration payloads, hierarchical records, or business documents. JDBC represents this value with **`java.sql.SQLXML`**. When XML content **fits in memory**, the two simplest methods are typically:

- **`SQLXML.setString(String xml)`**: supplies XML content as a `String` to a newly created object.
- **`SQLXML.getString()`**: reads XML content from an SQLXML object returned by JDBC, as a `String`.

Although easy to use, these two methods come with unavoidable constraints: each `SQLXML` has **single-read/single-write state**, some drivers use a **logical pointer** to DB data, the object has a **transaction-bound lifetime**, large XML can consume lots of RAM, invalid XML may only fail when the statement executes, and XML from untrusted sources must be parsed safely.

This lesson focuses on **"getString, setString, and processing in-memory data"** under the **SQLXML** topic. Content uses only current JDBC/JAXP knowledge and distinguishes Java 17 from changes introduced in Java SE 26.

After this lesson, you will be able to:

1. Create `SQLXML` via `Connection.createSQLXML()`, write with `setString`, and bind via `PreparedStatement.setSQLXML`.
2. Read via `ResultSet.getSQLXML` then call `getString`, handling SQL `NULL`.
3. Understand the **at-most-once read/write state**: never call `getString` twice or `setString` twice on the same SQLXML.
4. Release resources using `free()`; understand `close()/AutoCloseable` only appeared in Java SE 26, so code targeting Java 17 cannot use `try (SQLXML ...)`.
5. Define "fits in memory" with **deliberate** size bounds, avoiding confusing UTF-16 code units with UTF-8 bytes.
6. Escape user data when constructing XML, validate syntax, and forbid external entities/DTDs for untrusted XML.
7. Distinguish `String` APIs from `getCharacterStream()/setCharacterStream()` and `getSource()/setResult()` for larger XML.
8. Test supported/unsupported paths, one-shot behavior, free, SQL NULL, closed connections, and real database drivers.

The **complete example** in section 8 is Java 17+, requires no DB, and adds no dependencies. It uses Java dynamic proxies to simulate `Connection`, `PreparedStatement`, `ResultSet`, and `SQLXML`. Compiled with `javac --release 17` and run on OpenJDK 24 with **27/27 assertions PASS**. Any code involving a real SQL database is explicitly labeled an **integration snippet** and does not claim to be tested against PostgreSQL/Oracle/SQL Server.

## 2. What is `java.sql.SQLXML`?

`SQLXML` is the mapping of the SQL `XML` type to Java. A database may store XML as text, binary XML, or an optimized representation. JDBC allows the application to process data through a standard interface instead of assuming the database stores XML verbatim as UTF-8 text.

Per the Java SE 26 Javadoc:

- `SQLXML` can be a **logical pointer** to an XML value, not necessarily a copy of data in the JVM.
- An `SQLXML` object is typically valid within the **transaction that created it**.
- XML can be read/written via `String`, `Reader/Writer`, binary streams, `Source/Result`.
- Read and write operations may only occur **at most once** per the conceptual state machine.
- Resources must be released with `free()` or `close()` on Java targets supporting the new method.

Related entry points:

| API | Role | Notes |
| --- | --- | --- |
| `Connection.createSQLXML()` | Creates an **empty** SQLXML for the write path | Driver may report unsupported |
| `SQLXML.setString(xml)` | Sets XML content from a `String` | Write once; validation may be deferred |
| `PreparedStatement.setSQLXML(index, xml)` | Binds SQLXML to an SQL parameter | Must execute before freeing object if driver needs content |
| `ResultSet.getSQLXML(index/label)` | Reads SQL XML column as SQLXML | May return `null` for SQL NULL |
| `SQLXML.getString()` | Returns a `String` containing XML | May materialize full XML on heap; read once |
| `SQLXML.getCharacterStream()` | Gets a `Reader` for XML | Does not guarantee the driver won't buffer |
| `SQLXML.setCharacterStream()` | Gets a `Writer` to supply XML | Must close stream before execute |
| `SQLXML.getSource(SourceClass)` | Passes XML to a JAXP `Source` | May optimize representation but parser must be secured |
| `SQLXML.setResult(ResultClass)` | Writes via a JAXP `Result` | API for DOM/SAX/StAX/Stream |
| `SQLXML.free()` | Releases resources | Call when finished using |
| `SQLXML.close()` | Closes resources; new API in Java SE 26 | **Not** present on `SQLXML` when targeting Java 17 |

`PreparedStatement` parameter indexes and `ResultSet` column indexes start at **1**. For labels, use a unique alias like `xml_doc` in queries.

### How does SQLXML differ from an XML string column?

A `VARCHAR`/`CLOB` column holding an XML string is still a database text type; `SQLXML` corresponds to the **SQL `XML`** type whose semantics are determined by the DB/driver. Not every JDBC driver supports `SQLXML`, even if the database can store XML in a text column.

If the DB uses a `VARCHAR/CLOB` text column, `PreparedStatement.setString`/`setCharacterStream` fits text types better; do not blindly call `setSQLXML` for every column containing `<` and `>`.

## 3. One-Read, One-Write Contract

`SQLXML` is not a mutable StringBuilder for arbitrary getter/setter calls. Java SE 17/26 Javadoc states that **reading and writing XML values to/from an SQLXML object can happen at most once**.

### 3.1. Write path

An `SQLXML` returned by `Connection.createSQLXML()` **starts empty**, allowing the application to populate data:

```java
SQLXML value = connection.createSQLXML();
value.setString("<note><title>Hello</title></note>");
```

The lines above are a snippet requiring a real `Connection`. After `setString`:
- The object becomes **not writable**: do not call `setString` or `setCharacterStream` again.
- The driver **may** simultaneously transition the object to **not readable**. Therefore **do not expect** `value.getString()` right after `value.setString(...)` to work.
- Bind the object via `PreparedStatement.setSQLXML` then execute; only afterward call `free()`.
- If XML is invalid, an error may be thrown immediately in `setString` **or** when the statement executes.

**Do not do:**

```java
SQLXML value = connection.createSQLXML();
value.setString(firstXml);
value.setString(secondXml); // Wrong: object already written once.
```

### 3.2. Read path

An object retrieved from ResultSet already has XML to read:

```java
SQLXML value = resultSet.getSQLXML("xml_doc");
if (value != null) {
    String xml = value.getString(); // Read exactly once.
}
```

After `getString`, the object becomes **not readable**. Calling `getString`, `getCharacterStream`, or `getSource` again on that object may throw `SQLException`. If multiple operations are required, keep the **retrieved `String`** in a sufficiently short scope, or design a query retrieving another SQLXML object; do not call the getter again.

Wrong:

```java
String first = value.getString();
String second = value.getString(); // Not portable, may throw SQLException.
```

Right:

```java
String xml = value.getString();
String copyForAnotherStep = xml; // Reuse String if within memory budget.
```

The two correct lines **do not create a deep copy** of the String; they merely hold references to the same immutable String. That is a logical convenience, though the String still occupies the corresponding memory.

### 3.3. Conceptual states

| State | Operation | State after operation |
| --- | --- | --- |
| Writable/new | `setString(xml)` | **Not writable**; may be not readable |
| Writable/new | `setCharacterStream()` | **Not writable**; Writer must be closed |
| Readable | `getString()` | **Not readable**; may be not writable |
| Readable | `getCharacterStream()` | **Not readable**; Reader must be closed |
| Readable | `getSource(...)` | **Not readable**; parser may further process Source |
| Any valid state | `free()` | Resources released |
| Any valid state (Java SE 26+) | `close()` | Resources released |

The state machine is a **JDBC contract**, not implementation fields used inside a real DB. Javadoc notes cases where a driver may make the remaining state unusable after one operation; portable code must assume **one usage path per SQLXML**.

## 4. `free()` and Changes in Java SE 26

An important version-sensitive detail:

- In **Java 17**, `SQLXML` **does not extend `AutoCloseable`** and has no `close()` method in the interface. Thus `try (SQLXML value = ...)` **does not compile** with `javac --release 17`. Use `free()` in `finally`.
- In **Java SE 26**, `SQLXML` **extends `AutoCloseable`** and has a default `close()` calling `free()`. Javadoc marks `close()` **Since: 26**. When targeting Java SE 26+, try-with-resources can be used with `SQLXML`, though transaction/ResultSet/Statement scopes must still be managed.

Java 17-compatible example:

```java
SQLXML data = connection.createSQLXML();
try {
    data.setString(xml);
    try (PreparedStatement ps = connection.prepareStatement(
            "INSERT INTO docs(id, xml_doc) VALUES (?, ?)")) {
        ps.setLong(1, id);
        ps.setSQLXML(2, data);
        ps.executeUpdate();
    }
} finally {
    data.free();
}
```

This is an **integration snippet**; `connection`, `xml`, and `id` must be declared and the DB must support SQL `XML`. The method must handle `SQLException`. In Java 17, `try-with-resources` works for `PreparedStatement`, but not for `SQLXML`.

From Java 26 onward, you can write:

```java
// Java SE 26+ ONLY:
try (SQLXML data = connection.createSQLXML()) {
    data.setString(xml);
    // Bind and execute before ending SQLXML scope.
}
```

Do not rely solely on the IDE's **runtime** version: if a project targets `--release 17`, the compiler must obey the Java 17 API even when running on JDK 26.

### Does `free()` close ResultSet/Connection?

No. `free()` releases the resources of the **SQLXML object**; it does not replace `ResultSet.close`, `PreparedStatement.close`, or `Connection.close`. Each JDBC resource has its own ownership scope. Pooled connections must still close the borrowed logical handle per policy.

Calling `SQLXML.free()` after a prior free usually has no effect if already closed (per documentation), yet the object **must not** be used further. Other operations after closing must result in `SQLException` per the current contract.

## 5. How Much Data "Fits in Memory"?

There is no universal number like "XML under 1 MB is always safe". With `setString`/`getString`, consider:
- Application payload limits (bytes, chars, nodes, nesting depth).
- Coexisting copies: input string, escaped string, SQLXML driver buffer, XML parser document tree, temporary output.
- JVM runtime heap, concurrent requests, and GC pressure.
- Whether the driver buffers/copies, plus DB/network behavior.
- XML character set: ASCII, Vietnamese, emoji, and other code points.

**`String.length()` counts UTF-16 code units**, not Unicode code points or UTF-8 bytes. For example:

```java
"🌿".length() == 2;
"🌿".getBytes(StandardCharsets.UTF_8).length == 4;
```

In Java 17+ with `java.nio.charset.StandardCharsets` imported, both expressions evaluate to true. Vietnamese characters with diacritics can have more UTF-8 bytes than `String.length()`.

### 5.1. A byte limit tailored for the fixture

In the demo, a **32 KiB** budget is simulated purely for illustration:

```java
private static final int MAX_UTF8_BYTES = 32 * 1024;

private static String withinBudget(String xml) {
    if (xml.length() > MAX_UTF8_BYTES
            || xml.getBytes(StandardCharsets.UTF_8).length
                    > MAX_UTF8_BYTES) {
        throw new IllegalArgumentException("XML exceeds budget");
    }
    return xml;
}
```

**Why check chars first?** For each UTF-16 code unit, valid UTF-8 output can produce at least one byte (up to more bytes), so an input already longer than the byte budget certainly won't fit within the budget. Short-circuiting avoids allocating a byte array for overly long inputs in the fixture. However, `getBytes` **still allocates a byte array** to measure length. This approach is reasonable **for data already bounded to small sizes**, not as a streaming solution for multi-GB payloads.

**Budgets must be chosen per product.** 32 KiB is not a JDBC, SQLXML, or PostgreSQL/Oracle limit. A product might pick 64 KiB, 1 MiB, or another threshold based on benchmarks and memory budgets. Do not mistake a tutorial's threshold for production configuration.

### 5.2. Guarding before and after reading

- When the **input** is a String already in the JVM, checking size **before `createSQLXML`/`setString`** prevents sending oversized payloads.
- When **output** comes from the DB, calling `SQLXML.getString()` may have already materialized the entire content before you inspect it. **Checking size after `getString()` cannot guarantee peak memory bounds.**
- If the database could return unbounded large XML, use database-level length/filtering/query limits, the reader/stream path, and parser bounds; design memory/timeout/cancellation policies.

Do not claim `getCharacterStream` always truly streams: a JDBC driver **may buffer** the data internally. Test heap/memory against the actual driver.

### 5.3. String is Unicode characters, not original XML bytes

`getString()` returns a **representation of the XML value as a Java String**. If the DB previously received XML with a different encoding declaration, comments/whitespace/namespace representations may also be handled by the driver/DB in its own way. Do not make byte-for-byte equality a mandatory standard for every database after a round-trip; compare XML semantics/canonicalization per product requirements.

## 6. Building XML from User Data: Safe Escaping and Parsing

If concatenating text into XML:

```java
String unsafe = "<title>" + userText + "</title>";
```

and `userText` contains `&` or `<`, the XML will break or be interpreted as markup. At a minimum when placing data inside **element text**, escape:

```java
static String escapeText(String s) {
    return s.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;");
}
```

**This helper is solely for XML text nodes.** It is not a general-purpose XML serializer: there are also rules for attributes/quotes, control characters, character encoding, namespaces, and document structure. For complex data, prefer building XML with a DOM/StAX writer or a trusted XML library instead of manual string concatenation.

Example:

```java
String title = "Xin chào & Java <17> 🌿";
String xml = "<doc><title>" + escapeText(title)
        + "</title><count>42</count></doc>";
```

The produced XML looks like:

```xml
<doc><title>Xin chào &amp; Java &lt;17&gt; 🌿</title><count>42</count></doc>
```

An XML parser will subsequently read the text node back as exact `Xin chào & Java <17> 🌿`.

### 6.1. `getString` does not prevent XXE

A syntactically XML string can contain DTDs and external entity references. If the application **parses** untrusted XML with DOM/SAX/StAX while external entity resolution is enabled, it risks XXE/SSRF/local-file read. `getString()` is merely a **text-reading API**; it does not make XML safe on its own.

Current OWASP recommendations:
- Disallow DOCTYPE when DTDs are not needed.
- Block external DTDs, external entities, schemas, and stylesheet access via appropriate APIs.
- Use `FEATURE_SECURE_PROCESSING` together with access restrictions; **do not treat it as a substitute** for disabling external entities.
- Do not swallow exceptions when security configuration is rejected.
- Bound size, nesting depth, entity expansion count, and processing time per trust boundary.

### 6.2. Hardened DOM parser for the Java 17 example

```java
static Document secureParse(String xml) throws Exception {
    DocumentBuilderFactory f =
            DocumentBuilderFactory.newDefaultInstance();
    f.setNamespaceAware(true);
    f.setXIncludeAware(false);
    f.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl",
            true);
    f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
    f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
    f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

    DocumentBuilder builder = f.newDocumentBuilder();
    builder.setErrorHandler(new DefaultHandler() {
        @Override
        public void fatalError(SAXParseException error)
                throws SAXException {
            throw error;
        }
    });
    return builder.parse(new InputSource(new StringReader(xml)));
}
```

The method above is part of the complete program in section 8. `newDefaultInstance` uses the JDK's JAXP implementation; for other providers, verify support for security features. If configuration fails, the program **fails closed** rather than proceeding to parse untrusted XML.

In the example, an XML containing `<!DOCTYPE ...>` and an XML with a mismatched end tag are both rejected with `SAXException`. No URL/file access is invoked to "test" XXE.

### 6.3. XML schemas and business rules

**Well-formed** XML does not automatically mean valid against **XSD** or business rules. If the product requires a schema, use a securely configured `SchemaFactory`/`Validator` and restrict external schema access. If users only need to store an XML fragment, check whether the DB requires a document root; XML value semantics depend on the database/SQL type.

Do not rely on `SQLXML.setString` fully validating schema/security before execution. Javadoc notes invalid XML may throw `SQLException` at the setter **or at execute**. Validating in the application before sending can improve UX, though the database remains the final authority.

## 7. JDBC Flow for Inserting and Selecting In-Memory XML Data

### 7.1. Writing SQLXML

Practical sequence:

```text
Input data (validated/escaped)
      |
      v
String XML, within approved budget
      |
      v
Connection.createSQLXML() -> empty SQLXML
      |
      v
SQLXML.setString(xml) -> one write
      |
      v
PreparedStatement.setSQLXML(index, value)
      |
      v
executeUpdate()
      |
      v
SQLXML.free() in finally
```

In Java 17:

```java
SQLXML sqlxml = conn.createSQLXML();
try {
    sqlxml.setString(xml);
    try (PreparedStatement ps = conn.prepareStatement(
            "INSERT INTO docs (id, payload) VALUES (?, ?)")) {
        ps.setInt(1, id);
        ps.setSQLXML(2, sqlxml);
        ps.executeUpdate();
    }
} finally {
    sqlxml.free();
}
```

This is an **integration snippet**, not standalone. It requires a real `conn`, an SQL XML type on column `payload`, and a JDBC driver supporting `SQLXML`. `id`/`xml` are application variables. **SQL syntax and XML data types are database-dependent**; there is no real database in this lesson's demo.

**Note:** Do not call `free()` before `executeUpdate()` because the driver may need to read SQLXML during execute, rather than immediately at `setSQLXML`.

### 7.2. Reading SQLXML

```java
try (PreparedStatement ps = conn.prepareStatement(
        "SELECT payload FROM docs WHERE id = ?")) {
    ps.setInt(1, id);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            SQLXML value = rs.getSQLXML("payload");
            if (value != null) {
                try {
                    String xml = value.getString();
                    // Process xml within memory budget.
                } finally {
                    value.free();
                }
            }
        }
    }
}
```

**SQL `NULL`:** `ResultSet.getSQLXML` can return `null` if the column holds SQL NULL. Do not call `value.free()` or `value.getString()` when value is null.

**Read once:** Variable `xml` is a materialized String. Do not call `value.getString` again afterward.

**Connections and transactions:** For a logical-pointer SQLXML, process it before the transaction containing the object ends. If ResultSet/PreparedStatement is closed or the connection returns to the pool before SQLXML is completely read, behavior may fail. Handle it within nested resource scopes.

## 8. Self-Contained Java 17+ Program: 27 Checks

This program does not connect to a DB. It uses **dynamic proxies** to implement only **the methods needed for testing** from the JDBC interfaces, while other methods throw `SQLFeatureNotSupportedException`. It is not a real driver and **does not** promise full `Reader/Writer/Source/Result` support like a JDBC driver with SQLXML support. Its goal is to simulate **getString/setString, one-shot states, binding, reading, and cleanup** in a database-free environment.

Diagram:

```text
MiniDb (in-memory mock)
  └── Connection proxy
      ├── createSQLXML() -> writable XML object
      │      └── setString(xml) one time
      ├── PreparedStatement proxy (INSERT)
      │      ├── setInt(...)
      │      ├── setSQLXML(...)
      │      └── executeUpdate() -> one row
      └── PreparedStatement proxy (SELECT)
             └── ResultSet proxy
                    └── getSQLXML("payload")
                           └── readable SQLXML object
                                  └── getString() one time
```

### 8.1. Save file `SqlXmlStringDemo.java`

```java
import java.io.StringReader;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLXML;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.SAXParseException;
import org.xml.sax.helpers.DefaultHandler;

public final class SqlXmlStringDemo {
    private static final int MAX_UTF8_BYTES = 32 * 1024;
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError(label);
        System.out.println("PASS " + label);
        passed++;
    }

    @FunctionalInterface
    interface SqlCall {
        void run() throws SQLException;
    }

    private static boolean sqlError(SqlCall action) {
        try {
            action.run();
            return false;
        } catch (SQLException expected) {
            return true;
        }
    }

    private static String escapeText(String s) {
        return s.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }

    private static String withinBudget(String xml) {
        if (xml.length() > MAX_UTF8_BYTES
                || xml.getBytes(StandardCharsets.UTF_8).length
                        > MAX_UTF8_BYTES) {
            throw new IllegalArgumentException("XML exceeds budget");
        }
        return xml;
    }

    static Document secureParse(String xml) throws Exception {
        DocumentBuilderFactory f =
                DocumentBuilderFactory.newDefaultInstance();
        f.setNamespaceAware(true);
        f.setXIncludeAware(false);
        f.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        f.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        DocumentBuilder builder = f.newDocumentBuilder();
        builder.setErrorHandler(new DefaultHandler() {
            @Override
            public void fatalError(SAXParseException error)
                    throws SAXException {
                throw error;
            }
        });

        return builder.parse(
                new InputSource(new StringReader(xml)));
    }

    static final class XmlState implements InvocationHandler {
        private String xml;
        private boolean canRead;
        private boolean canWrite;
        private boolean freed;

        XmlState(String xml, boolean canRead, boolean canWrite) {
            this.xml = xml;
            this.canRead = canRead;
            this.canWrite = canWrite;
        }

        static SQLXML output() {
            return new XmlState(null, false, true).proxy();
        }

        static SQLXML input(String xml) {
            return new XmlState(xml, true, false).proxy();
        }

        SQLXML proxy() {
            return (SQLXML) Proxy.newProxyInstance(
                    SqlXmlStringDemo.class.getClassLoader(),
                    new Class<?>[] { SQLXML.class },
                    this);
        }

        String snapshotForStatement() throws SQLException {
            if (freed || xml == null) {
                throw new SQLException(
                        "SQLXML has no complete value");
            }
            return xml;
        }

        @Override
        public Object invoke(Object p, Method m, Object[] args)
                throws SQLException {
            String n = m.getName();

            if (m.getDeclaringClass() == Object.class) {
                return switch (n) {
                    case "toString" -> "sqlxml-mock";
                    case "hashCode" ->
                            System.identityHashCode(p);
                    case "equals" -> p == args[0];
                    default ->
                            throw new IllegalStateException(n);
                };
            }

            if (n.equals("free")) {
                freed = true;
                canRead = false;
                canWrite = false;
                xml = null;
                return null;
            }

            if (freed) {
                throw new SQLException("SQLXML already freed");
            }

            if (n.equals("setString")) {
                if (!canWrite) {
                    throw new SQLException("not writable");
                }
                xml = (String) args[0];
                canWrite = false;
                canRead = false;
                return null;
            }

            if (n.equals("getString")) {
                if (!canRead) {
                    throw new SQLException("not readable");
                }
                canRead = false;
                return xml;
            }

            throw new SQLFeatureNotSupportedException(
                    "Mock only implements string access: " + n);
        }
    }

    @SuppressWarnings("unchecked")
    private static <T> T proxy(
            Class<T> api, InvocationHandler h) {
        return (T) Proxy.newProxyInstance(
                SqlXmlStringDemo.class.getClassLoader(),
                new Class<?>[] { api },
                h);
    }

    static final class MiniDb {
        private String stored;
        private int storedId = -1;
        private final boolean supportsXml;

        MiniDb(boolean supportsXml) {
            this.supportsXml = supportsXml;
        }

        Connection connection() {
            return proxy(Connection.class,
                    new InvocationHandler() {
                boolean closed;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] args)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException(
                                        "closed connection");
                            }
                            if (m.getName().equals(
                                    "createSQLXML")) {
                                if (!supportsXml) {
                                    throw new SQLFeatureNotSupportedException(
                                            "SQLXML unsupported");
                                }
                                yield XmlState.output();
                            }
                            if (m.getName().equals(
                                    "prepareStatement")) {
                                yield statement(
                                        (String) args[0]);
                            }
                            throw new SQLFeatureNotSupportedException(
                                    m.getName());
                        }
                    };
                }
            });
        }

        PreparedStatement statement(String sql) {
            boolean insert = sql.equals(
                    "INSERT INTO docs (id, payload) VALUES (?, ?)");
            boolean select = sql.equals(
                    "SELECT payload FROM docs WHERE id = ?");

            if (!insert && !select) {
                throw new IllegalArgumentException(
                        "Unknown SQL for mock");
            }

            return proxy(PreparedStatement.class,
                    new InvocationHandler() {
                boolean closed;
                Integer id;
                SQLXML bound;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] args)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException(
                                        "statement closed");
                            }
                            yield switch (m.getName()) {
                                case "setInt" -> {
                                    if ((Integer) args[0] != 1) {
                                        throw new SQLException(
                                                "parameter");
                                    }
                                    id = (Integer) args[1];
                                    yield null;
                                }

                                case "setSQLXML" -> {
                                    if (!insert
                                            || (Integer) args[0] != 2) {
                                        throw new SQLException(
                                                "parameter");
                                    }
                                    bound = (SQLXML) args[1];
                                    yield null;
                                }

                                case "executeUpdate" -> {
                                    if (!insert
                                            || id == null
                                            || bound == null) {
                                        throw new SQLException(
                                                "invalid insert");
                                    }
                                    XmlState state = (XmlState)
                                            Proxy.getInvocationHandler(
                                                    bound);
                                    stored =
                                            state.snapshotForStatement();
                                    storedId = id;
                                    yield 1;
                                }

                                case "executeQuery" -> {
                                    if (!select || id == null) {
                                        throw new SQLException(
                                                "invalid select");
                                    }
                                    yield result(id);
                                }

                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }

        ResultSet result(int id) {
            return proxy(ResultSet.class,
                    new InvocationHandler() {
                boolean closed;
                boolean visited;
                boolean row;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] args)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            closed = true;
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException(
                                        "result closed");
                            }
                            yield switch (m.getName()) {
                                case "next" -> {
                                    row = !visited
                                            && (id == storedId
                                                || id == 8);
                                    visited = true;
                                    yield row;
                                }

                                case "getSQLXML" -> {
                                    if (!row) {
                                        throw new SQLException(
                                                "no row");
                                    }
                                    Object col = args[0];
                                    if (!(col.equals(1)
                                            || col.equals(
                                                    "payload"))) {
                                        throw new SQLException(
                                                "unknown column");
                                    }
                                    yield id == 8
                                            ? null
                                            : XmlState.input(stored);
                                }

                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }
    }

    public static void main(String[] args)
            throws Exception {

        String title = "Xin chào & Java <17> 🌿";
        String xml = "<doc><title>"
                + escapeText(title)
                + "</title><count>42</count></doc>";

        check("escaped-ampersand",
                xml.contains("&amp;"));
        check("escaped-angle-brackets",
                xml.contains("&lt;17&gt;"));
        check("unicode-preserved",
                xml.contains("🌿"));
        check("unicode-utf8-differs-from-chars",
                xml.getBytes(StandardCharsets.UTF_8).length
                        > xml.length());
        check("emoji-two-utf16-units",
                "🌿".length() == 2
                && "🌿".getBytes(StandardCharsets.UTF_8)
                        .length == 4);
        check("budget-accept",
                withinBudget(xml).equals(xml));

        boolean largeRejected = false;
        try {
            withinBudget(
                    "<doc>" + "x".repeat(33000) + "</doc>");
        } catch (IllegalArgumentException expected) {
            largeRejected = true;
        }
        check("budget-reject", largeRejected);

        Document document = secureParse(xml);
        check("xml-root",
                document.getDocumentElement()
                        .getTagName().equals("doc"));
        check("xml-text",
                document.getElementsByTagName("title")
                        .item(0).getTextContent()
                        .equals(title));
        check("xml-count",
                document.getElementsByTagName("count")
                        .item(0).getTextContent()
                        .equals("42"));

        boolean doctypeRejected = false;
        try {
            secureParse(
                    "<!DOCTYPE d [<!ENTITY e SYSTEM "
                    + "\"file:///no-secret\">]>"
                    + "<d>&e;</d>");
        } catch (SAXException expected) {
            doctypeRejected = true;
        }
        check("doctype-rejected", doctypeRejected);

        boolean malformedRejected = false;
        try {
            secureParse("<doc><title></doc>");
        } catch (SAXException expected) {
            malformedRejected = true;
        }
        check("malformed-xml-rejected",
                malformedRejected);

        MiniDb db = new MiniDb(true);
        Connection c = db.connection();

        try {
            SQLXML outgoing = c.createSQLXML();
            try {
                outgoing.setString(xml);
                check("setstring-once",
                        sqlError(
                                () -> outgoing.setString(xml)));
                check("written-object-not-readable-in-mock",
                        sqlError(outgoing::getString));

                try (PreparedStatement ps =
                        c.prepareStatement(
                                "INSERT INTO docs (id, payload)"
                                + " VALUES (?, ?)")) {
                    ps.setInt(1, 7);
                    ps.setSQLXML(2, outgoing);
                    check("jdbc-insert-one",
                            ps.executeUpdate() == 1);
                }
            } finally {
                outgoing.free();
                outgoing.free();
            }

            check("freed-outgoing-rejected",
                    sqlError(outgoing::getString));

            try (PreparedStatement ps =
                    c.prepareStatement(
                            "SELECT payload FROM docs WHERE id = ?")) {
                ps.setInt(1, 7);

                try (ResultSet rs = ps.executeQuery()) {
                    check("jdbc-row-exists", rs.next());

                    SQLXML incoming =
                            rs.getSQLXML("payload");
                    check("getsqlxml-not-null",
                            incoming != null);

                    try {
                        check("incoming-read-only",
                                sqlError(
                                        () -> incoming.setString(xml)));

                        String fromDb = incoming.getString();
                        check("getstring-equal",
                                fromDb.equals(xml));
                        check("second-read-rejected",
                                sqlError(incoming::getString));
                    } finally {
                        incoming.free();
                    }

                    check("freed-incoming-rejected",
                            sqlError(incoming::getString));
                    check("resultset-exhausted",
                            !rs.next());
                }
            }

            try (PreparedStatement ps =
                    c.prepareStatement(
                            "SELECT payload FROM docs WHERE id = ?")) {
                ps.setInt(1, 8);

                try (ResultSet rs = ps.executeQuery()) {
                    check("sql-null-row", rs.next());
                    check("sql-null-returns-null",
                            rs.getSQLXML(1) == null);
                }
            }
        } finally {
            c.close();
        }

        check("connection-closed", c.isClosed());

        MiniDb unsupported = new MiniDb(false);
        try (Connection noXml = unsupported.connection()) {
            check("unsupported-create-sqlxml",
                    sqlError(noXml::createSQLXML));
        }

        System.out.println("passed=" + passed);
    }
}
```

### 8.2. Build and Run

In the directory containing `SqlXmlStringDemo.java`:

```bash
javac --release 17 -encoding UTF-8 SqlXmlStringDemo.java
java SqlXmlStringDemo
```

Both commands work on Linux/macOS or Windows PowerShell with JDK 17+ on PATH.

**Do not use `try (SQLXML ...)` in this file** because the program targets Java 17. In `MiniDb`, XML values are simulated with a proxy: testing `setString` transitions the mock to not writable and not readable; testing `getString` transitions it to not readable; `free()` clears data and marks the object freed. This is a mock choice aligned with the contract, not a requirement that real drivers implement all flags identically.

### 8.3. Exact Verified Stdout

```text
PASS escaped-ampersand
PASS escaped-angle-brackets
PASS unicode-preserved
PASS unicode-utf8-differs-from-chars
PASS emoji-two-utf16-units
PASS budget-accept
PASS budget-reject
PASS xml-root
PASS xml-text
PASS xml-count
PASS doctype-rejected
PASS malformed-xml-rejected
PASS setstring-once
PASS written-object-not-readable-in-mock
PASS jdbc-insert-one
PASS freed-outgoing-rejected
PASS jdbc-row-exists
PASS getsqlxml-not-null
PASS incoming-read-only
PASS getstring-equal
PASS second-read-rejected
PASS freed-incoming-rejected
PASS resultset-exhausted
PASS sql-null-row
PASS sql-null-returns-null
PASS connection-closed
PASS unsupported-create-sqlxml
passed=27
```

The program was compiled with `javac --release 17` and run on OpenJDK 24: **27/27 checks PASS**.

### 8.4. What Was Tested and What Was Not?

| Group | Checks in demo | Meaning |
| --- | --- | --- |
| XML escaping | `escaped-ampersand`, `escaped-angle-brackets` | Text data is not misinterpreted as markup |
| Unicode | `unicode-preserved`, `emoji-two-utf16-units` | No confusion between UTF-16 and UTF-8 |
| Size budget | `budget-accept/reject` | Application limit enforced before writing |
| XML validity | `xml-root/text/count` | XML is readable with accurate semantic content |
| XXE prevention | `doctype-rejected` | Parser disallows DOCTYPE |
| Bad XML | `malformed-xml-rejected` | Non-well-formed XML is rejected |
| One-shot write | `setstring-once` | Cannot write twice to the same mock SQLXML |
| One-shot read | `second-read-rejected` | Cannot read twice on the same mock SQLXML |
| State separation | `written-object-not-readable-in-mock`, `incoming-read-only` | Do not treat a write object as a read object |
| JDBC bind | `jdbc-insert-one` | `PreparedStatement.setSQLXML` on mock |
| JDBC result | `getsqlxml-not-null`, `getstring-equal` | `ResultSet.getSQLXML`, `getString` on fresh mock |
| SQL NULL | `sql-null-returns-null` | Caller handles null |
| Cleanup | `freed-...`, `connection-closed` | Objects are not reused after free |
| Driver unsupported | `unsupported-create-sqlxml` | Driver may not support SQLXML |

**Evidence limitations:** The demo is a **test double** of the JDBC API, not a database engine; it does not prove a specific driver won't copy XML, when SQL schema validation runs, whether XML serialization preserves bytes, or whether an SQL XML column can be created in every dialect. Integration tests on a real DB/driver are required.

## 9. Integration Code with a Real Database

Suppose the application has a `docs` table with an `id` column and a `payload` column of the XML type in the current dialect. Below is a **method-level JDBC-portable** approach, without claiming SQL XML DDL is portable across DBs.

### 9.1. Inserting Small XML from `String`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLXML;
import java.sql.SQLException;

static int insertDocument(
        Connection conn, long id, String xml)
        throws SQLException {

    // Place size/schema/security policy checks here beforehand.
    SQLXML value = conn.createSQLXML();
    try {
        value.setString(xml);

        try (PreparedStatement ps = conn.prepareStatement(
                "INSERT INTO docs(id, payload) VALUES (?, ?)")) {
            ps.setLong(1, id);
            ps.setSQLXML(2, value);
            return ps.executeUpdate();
        }
    } finally {
        value.free();
    }
}
```

This is an **illustrative method requiring a real DB**; `SQLXML` may be rejected by the driver. Invoke from an appropriate transaction boundary. If the database type/driver lacks support, the code may throw `SQLFeatureNotSupportedException`. If XML is invalid, an exception may appear at the setter or at execute.

Why use `ps.setSQLXML` instead of `ps.setString`? Because the column has type **SQL XML** and the driver provides a typed conversion API. Calling `setString` directly on PreparedStatement might require SQL casts or driver-specific conversions; do not assume every DB interprets it the same way.

### 9.2. Reading Small XML into a String

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLXML;
import java.sql.SQLException;

static String readDocument(Connection conn, long id)
        throws SQLException {

    try (PreparedStatement ps = conn.prepareStatement(
            "SELECT payload FROM docs WHERE id = ?")) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null; // No row.
            }

            SQLXML value = rs.getSQLXML(1);
            if (value == null) {
                return null; // Row exists, but SQL NULL.
            }

            try {
                return value.getString();
            } finally {
                value.free();
            }
        }
    }
}
```

**API note:** This method returns `null` for both "no row" and "row with SQL NULL"; if business logic must distinguish them, return a result type with an explicit status rather than conflating the two cases. This method returns a String that remains valid after SQLXML is freed because it has materialized the data, and it **does not** read XML twice.

**Unsafe if XML can be huge:** `getString` may allocate large amounts of memory before the application checks the length. Use DB/query size limits or streaming along with driver testing.

### 9.3. Do not use `SQLXML` arbitrarily after `commit()/rollback()`

`SQLXML` is described by default as a logical pointer valid within the transaction that created it. If the caller commits before finishing reading or before ending the SQLXML lifecycle, the object may cease to be valid. With connection pools, also never hold SQLXML after the borrowed connection has been returned to the pool.

Design order:
1. Borrow connection/transaction.
2. Create/read SQLXML.
3. Complete parsing/binding/executing within that scope.
4. `free()` SQLXML.
5. Commit/roll back and close JDBC resources per ownership.

If a framework manages transactions, follow the framework—do not call commit directly inside helpers and break consistency.

## 10. Larger Data: Reader/Writer and Source/Result

`getString/setString` fits when the **entire XML** is small enough to stay within the memory budget. If XML may exceed that limit, JDBC also provides:

```java
Reader reader = sqlxml.getCharacterStream();
Writer writer = sqlxml.setCharacterStream();

InputStream bytes = sqlxml.getBinaryStream();
OutputStream output = sqlxml.setBinaryStream();
```

These are **illustrative signatures**; per contract, choose **one** reading path or **one** writing path per SQLXML. Never call `getString` and then `getCharacterStream` on the same SQLXML.

### 10.1. Writing with Writer

Example when you have a new SQLXML and want to write in chunks:

```java
SQLXML value = conn.createSQLXML();
try {
    try (Writer writer = value.setCharacterStream()) {
        writer.write("<root>");
        writer.write("<item>");
        writer.write(escapedText);
        writer.write("</item>");
        writer.write("</root>");
    }

    try (PreparedStatement ps = conn.prepareStatement(
            "INSERT INTO docs(id, payload) VALUES (?, ?)")) {
        ps.setLong(1, id);
        ps.setSQLXML(2, value);
        ps.executeUpdate();
    }
} finally {
    value.free();
}
```

This is an **integration snippet**, requiring imports, `conn/id/escapedText`, and a DB. **Close Writer before `executeUpdate`**; JDBC Javadoc states the statement may throw `SQLException` if Writer/OutputStream/Result has not completed/closed. Do not use `setCharacterStream` **after** `setString`.

**No zero-copy guarantee:** A JDBC driver may buffer the Writer before sending the XML; if memory is a critical concern, benchmark and inspect driver characteristics.

### 10.2. Reading with Reader

```java
SQLXML value = rs.getSQLXML("payload");
if (value != null) {
    try {
        try (Reader reader = value.getCharacterStream()) {
            char[] buffer = new char[8192];
            int n;
            while ((n = reader.read(buffer)) != -1) {
                // Feed chunks into a bounded parser/consumer.
            }
        }
    } finally {
        value.free();
    }
}
```

This snippet **does not parse XML by itself**; it illustrates reading character chunks. Do not append all chunks into a `StringBuilder` if the goal is processing large XML independent of heap size: doing so materializes the entire document again.

### 10.3. `getSource()/setResult()` and JAXP

SQLXML supports `Source/Result` for:
- DOM: `DOMSource/DOMResult`.
- SAX: `SAXSource/SAXResult`.
- StAX: `StAXSource/StAXResult`.
- Stream: `StreamSource/StreamResult`.

For large XML, a **SAX/StAX event pipeline** can avoid constructing a full DOM, though only if the driver/source/provider truly supports efficient streaming. `DOMSource` is inherently an in-memory tree and can consume more heap than a String.

**Security still needs configuration:** Do not treat `getSource` as an automatically safe parser. When receiving a `SAXSource` or `StAXSource` from a driver, understand how the parser is configured; if you do not control the parser/DTD policy, consider obtaining a stream and passing it to a hardened JAXP parser.

### 10.4. Securely configured XMLStreamReader

An illustration of the current StAX API for untrusted XML:

```java
XMLInputFactory factory = XMLInputFactory.newDefaultFactory();
factory.setProperty(XMLInputFactory.SUPPORT_DTD, false);
factory.setProperty(
        XMLInputFactory.IS_SUPPORTING_EXTERNAL_ENTITIES,
        false);
factory.setXMLResolver(
        (publicId, systemId, baseURI, namespace) -> {
            throw new XMLStreamException(
                    "External references are not allowed");
        });
```

This snippet requires importing `javax.xml.stream.*` and must create an `XMLStreamReader` over the appropriate input stream/reader, process events, and close the reader. This is an option to **avoid creating a DOM tree**, though you also need limits on event count/depth/characters and driver-specific streaming verification.

## 11. SQLXML and Encoding

When calling `SQLXML.setString/getString`, you are working with **Java `String`**, i.e., Unicode characters inside the JVM. There is no need to declare a Java String as UTF-8. Passing a String directly through the typed JDBC API lets the driver handle interacting with the SQL XML representation.

An XML file/byte stream may contain a declaration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<note>Xin chào</note>
```

However, this declaration describes the encoding of **byte serialization**. `getString` returns Java characters; do not use the XML declaration to deduce that `String.length()` must equal the UTF-8 byte count. Likewise, `getCharacterStream` returns a character stream, even if the XML inside carries an encoding declaration per how the driver serialized it.

If the application encodes bytes itself:

```java
byte[] bytes = xml.getBytes(StandardCharsets.UTF_8);
```

then the bytes are UTF-8 by application choice. When using `getBinaryStream()/setBinaryStream()`, JDBC defines the XML byte stream per XML 1.0 encoding rules; do not assume every driver stream is UTF-8 if the data/declaration differs.

**Always distinguish**:
- Java heap String size.
- UTF-8 payload bytes.
- XML logical content.
- DB internal storage size.
- Wire/network representation.
- XML parser DOM memory footprint.

## 12. Error States, SQL NULL, and Unsupported Drivers

| Error / symptom | Possibility | Handling |
| --- | --- | --- |
| `createSQLXML` throws `SQLFeatureNotSupportedException` | Driver does not support SQL XML | Use text/CLOB type or a driver-specific solution if product permits |
| Second `setString` throws `SQLException` | SQLXML is already not writable | Create a new SQLXML for a new value |
| Second `getString` throws `SQLException` | SQLXML is already not readable | Reuse the String already read; do not call getter again |
| `getString` after `setString` fails | Driver transitioned object to not readable | Do not use a write object as a read object |
| `getSQLXML` returns `null` | SQL XML column is SQL NULL | Distinguish NULL from empty XML/text |
| `setString` receives invalid XML | Malformed/invalid input | Validate beforehand; still handle SQLException at set/execute |
| `executeUpdate` fails | XML error/permissions/type conversion/unclosed stream | Close Writer/Result, check DB+driver, roll back transaction |
| `getString` runs out of heap | XML too large, multiple copies, concurrent load | Enforce DB limits, stream path, heap measurements |
| Calling get after `free()` | SQLXML object is closed | Do not use references after free |
| Connection returned to pool | SQLXML logical pointer lost valid lifetime | Process before close/commit per contract |
| Parser reads local file/URL | XXE/DTD external resource processing | Disallow DOCTYPE and external access; fail closed |
| XML has unescaped `&`/`<` | Malformed XML/markup injection | Use DOM/StAX serializer or context-appropriate escaping |

Do not use `catch (Exception ignored)` to silently discard XML errors, as the result may be unsaved data, transaction rollback, or a security violation. Distinguish unsupported features, invalid input, database errors, and resource exhaustion.

## 13. Designing Memory Bounds for Production

A production design should have a **request budget**, **database budget**, and **parser budget**, not just a single `xml.length()` check.

### Input from HTTP/file

1. Limit request body bytes **before creating a String** if a hard memory limit is needed.
2. Check content-type and charset; if input is bytes, decode properly.
3. Reject overly large or overly deep XML; validate root/schema.
4. Build XML using a trusted XML builder/serializer when it contains user data.
5. Call `setString` only when the payload fits within the budget.
6. Use `setSQLXML` and execute inside a transaction.
7. Call `free` and close JDBC resources.

**Do not** trust `Content-Length` alone; clients can send chunked transfers or lie. The server/network layer must bound the actual bytes received.

### Output from database

1. Restrict data via the query if the DB supports it and the business use case permits.
2. If XML can be large, avoid `getString` unless reliable size bounds are already enforced.
3. Choose `getCharacterStream` + bounded SAX/StAX processing when the driver genuinely supports it.
4. Control processing time, XML depth, entity expansions, and output size.
5. Avoid DOM for very large payloads when only reading a few nodes.
6. Close Reader, free SQLXML, and close ResultSet/Statement in scope.
7. Benchmark heap+GC under **many concurrent requests**, not just one file.

For example, if each request holds 4 copies of a 1 MiB XML, 100 concurrent requests already consume substantial memory before accounting for parser, buffer, and object overhead. These example numbers merely illustrate the trade-off, not a guarantee about Java String internal representation.

### Should XML data be stored as XML or JSON/text?

The decision depends on schema, query requirements, indexing, vendor capabilities, and ecosystem. `SQLXML` fits when a true SQL XML type is needed. If the application only stores a text string and does not use DB XML functionality, choosing CLOB/VARCHAR can be simpler; conversely, if the DB needs XQuery/XML indexes/schemas, SQL XML can make sense.

Do not choose SQLXML thinking "every JDBC database has identical XML support". The API exists in `java.sql`, yet support remains driver/database-dependent.

## 14. Integration Testing on a Real Database

The mock in section 8 does not test a database's XML SQL type. For production, spin up an appropriate test container/DB instance and run:

| Scenario | Test | Expectation |
| --- | --- | --- |
| Create SQLXML | `Connection.createSQLXML()` | Succeeds or reports unsupported clearly |
| Write within budget | `setString(validXml)`, `setSQLXML`, execute | Insert/update succeeds |
| Read within budget | `getSQLXML`, `getString` | XML content matches semantic test |
| NULL | SQL NULL column | `getSQLXML` returns null |
| One-shot read | Call getter twice | Do not rely on the second call |
| One-shot write | Call setter twice | Do not rely on the second call |
| Cleanup | `free()` after execute/read | No resource leaks |
| Lifetime | Commit/close connection | Do not carry SQLXML across transactions |
| Malformed XML | Broken start/end tags | Rejected at parse/set/execute depending on driver |
| DTD/XXE | Untrusted XML with DOCTYPE | App parser rejects; no external resource access |
| Encoding | Vietnamese, emoji, escaping | Parsed text is accurate |
| XML declaration | `encoding` present in input | No incorrect byte assumptions |
| Size threshold | Input > budget | Blocked before creating SQLXML |
| Large read | Server returns XML exceeding budget | Streaming/query limit policy enforced |
| Stream writing | `setCharacterStream` then close Writer | `setSQLXML` + execute succeeds if driver supports |
| Driver unsupported | XML type/method absent | Fallback per design |
| Transaction rollback | Invalid XML after execute | Clear rollback; no partial updates |
| Pool | Borrowed logical Connection | SQLXML processed before returning to pool |
| Driver upgrade | Upgrade driver/JDK | No regression in XML representation/stream support |

### Comparing XML properly

For stored/retrieved XML, **do not assume raw string equality is a contract for every DB**: databases may normalize whitespace, namespace declarations, or serialization. Tests should compare DOM trees/schemas/semantic values as needed, or use XML canonicalization when required by business logic; only use byte-for-byte equality if the system explicitly contracts to preserve exact text.

The fixture in section 8 uses String equality because the mock **deliberately stores the String verbatim**, not because Java SE forces every SQLXML database to preserve serialization bytes.

## 15. Common Mistakes

**1. Calling `getString` twice on one SQLXML.**  
Wrong because SQLXML is read at most once. Store the read String for reuse.

**2. Calling `setString` twice, thinking the setter replaces the previous value.**  
No. The SQLXML object becomes not writable after the first write; create a new object.

**3. Calling `getString` right after `setString` to self-check.**  
Not portable. The driver may turn a written object into not readable. Validate the XML String **before** setting.

**4. Calling `free()` on SQLXML before PreparedStatement executes.**  
Wrong if the driver needs to read the object during execution. Free after the operation completes.

**5. Calling `setSQLXML` without executing the statement.**  
Binding does not mean the data was saved. You must execute and check the update count/transaction.

**6. Forgetting to close the Writer from `setCharacterStream`.**  
JDBC requires streams/results to be completed/closed before execute; may throw SQLException.

**7. Writing `try (SQLXML x = ...)` in a project targeting Java 17.**  
Will not compile: `SQLXML` only extends `AutoCloseable` starting in Java SE 26. For Java 17, use `free()` in finally.

**8. Omitting `free()` thinking closing Connection is enough.**  
JDBC specifies freeing SQLXML resources; do not rely on implicit cleanup as a policy.

**9. Not checking `getSQLXML(...) == null`.**  
SQL NULL is a valid case, not empty XML.

**10. Using `getString` for huge XML.**  
Materializing the whole XML in the JVM can cause OOM. Use query/size bounds and a stream path if appropriate.

**11. Confusing `String.length()` with UTF-8 byte count.**  
Java String uses UTF-16 code units; emoji and Vietnamese text have different byte lengths.

**12. Believing `getCharacterStream` guarantees O(1) memory.**  
The driver may buffer. Test actual heap/copying/network behavior.

**13. Concatenating raw user input into XML.**  
`&`, `<`, quotes in attributes, and invalid characters can break XML or inject markup. Use an XML serializer/context-appropriate escaping.

**14. Parsing untrusted XML with default `DocumentBuilderFactory.newInstance()` assuming it stops XXE.**  
Not guaranteed. Forbid DOCTYPE/external access, enable secure processing, and fail closed.

**15. Enabling only `FEATURE_SECURE_PROCESSING` and forgetting external entity restrictions.**  
OWASP emphasizes separating both layers of control; secure processing does not replace disallowing external resources.

**16. Confusing SQL XML type with VARCHAR containing XML text.**  
JDBC setSQLXML/getSQLXML depends on the SQL type and driver; use typed APIs matching the schema.

**17. Assuming every JDBC driver supports SQLXML.**  
No. `Connection.createSQLXML` may throw `SQLFeatureNotSupportedException`.

**18. Sending an XML String with DOCTYPE expecting the database to block file access automatically.**  
The application must protect its own parsers and DB/server policy; do not rely on unconfigured XML parsers.

**19. Retaining SQLXML after commit/Connection return to pool.**  
The object has a transaction lifetime by default; process before the boundary and never cache the pointer.

**20. Testing raw XML byte comparison on every database.**  
SQL XML logical content differs from serialized bytes. Compare semantics unless byte preservation is mandated.

**21. Using general regex to validate XML.**  
XML has namespaces/entities/CDATA/encodings; use a hardened JAXP parser/validator.

**22. Catching `SQLException` from invalid XML and committing anyway.**  
If a statement fails, roll back per transaction policy—do not leave partial/unclear state.

**23. Assuming `free()` also closes ResultSet/Statement.**  
No. Each JDBC resource has its own ownership; use try-with-resources for the appropriate types.

**24. Treating a size check on XML after `getString` as a hard memory bound.**  
Too late: the String has already been allocated. Enforce limits at the source or via streams.

## 16. Self-Check Questions

**1. Which method creates an SQLXML for writing?**  
`Connection.createSQLXML()` creates an initially empty SQLXML object.

**2. Which method puts a Java String into SQLXML?**  
`SQLXML.setString(String)`; write once only.

**3. How do you bind it to an SQL statement?**  
`PreparedStatement.setSQLXML(index, sqlXml)`, then execute.

**4. How do you retrieve XML from a ResultSet?**  
`ResultSet.getSQLXML(index/label)` followed by one `getString()` if non-null.

**5. Can `getString()` be called twice?**  
Do not rely on it; JDBC one-shot state means the second call may throw SQLException.

**6. Can you immediately read an SQLXML that just had `setString` called?**  
Not portable. The driver is allowed to make the object not readable.

**7. When should `free()` be called?**  
After finishing bind/execute or reading/parsing the XML, while still within a valid transaction/connection scope.

**8. Can `SQLXML` be used in try-with-resources with `--release 17`?**  
No; `SQLXML` does not extend AutoCloseable in Java 17. Java SE 26 added `close()`/AutoCloseable.

**9. Does `getString()` guarantee XML won't exceed RAM?**  
No. It can materialize large XML; database/driver/query bounds are needed.

**10. Why is `"🌿".length() == 2` while UTF-8 bytes is 4?**  
Because Java String counts UTF-16 code units; that emoji is encoded as a surrogate pair and four UTF-8 bytes.

**11. Why is escaping only `&`, `<`, `>` insufficient for all cases?**  
That helper handles only text-node content; attributes/control characters/namespaces require an appropriate XML writer/serializer.

**12. What are the main risks when parsing untrusted XML?**  
XXE, external entities, SSRF/local-file access, entity expansion, and resource exhaustion. Forbid DOCTYPE/external access and apply limits.

**13. How is SQL NULL in an XML column represented?**  
`ResultSet.getSQLXML` returns `null`; distinguish it from empty XML content.

**14. Why doesn't 27 PASS in the mock guarantee the production driver works?**  
Because the mock does not simulate real SQL types/serialization/server/driver buffering/transactions. Integration tests are required.

**15. When should you switch from getString to a streaming API?**  
When data exceeds the budget or requires incremental processing; you must still verify the driver actually supports memory-saving behavior.

## 17. Current Official Documentation

- [Oracle Java SE 26 — `java.sql.SQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLXML.html): mapping, one-shot states, String/Stream/Source/Result, resource lifetime, and `close()` Since 26.
- [Oracle Java SE 17 — `java.sql.SQLXML`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLXML.html): Java 17 target contract; no AutoCloseable/close in the interface.
- [Oracle Java SE 26 — `Connection.createSQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html#createSQLXML()): new empty SQLXML, may be unsupported.
- [Oracle Java SE 26 — `PreparedStatement.setSQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html#setSQLXML(int,java.sql.SQLXML)): bind SQL XML typed value; error when stream/result is unclosed.
- [Oracle Java SE 26 — `ResultSet.getSQLXML`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html): reading SQL XML column and SQL NULL handling.
- [Oracle Java SE 26 — `SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): when a driver lacks a feature.
- [Oracle Java SE 26 — `DocumentBuilderFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/parsers/DocumentBuilderFactory.html): hardening DOM parsing.
- [Oracle Java SE 26 — `XMLInputFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.xml/javax/xml/stream/XMLInputFactory.html): StAX parsing and external entity settings.
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html): updated guidance to block DTD/XXE and external resources.

**Takeaway:** `SQLXML.getString/setString` is a concise path for **XML small enough to materialize**, not a promise about memory or an arbitrary getter/setter API. Use **one read path or one write path** per SQLXML, check size and well-formedness before writing, protect parsers against XXE, always call `free()` when done in Java 17, handle SQL NULL and unsupported drivers, and integration-test against a real database before deploying.
